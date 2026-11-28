"""Read committed SQLite rows from byte snapshots without touching live sidecars."""

from contextlib import closing
import sqlite3
import struct


MAX_DATABASE_BYTES = 256 * 1024 * 1024
SQLITE_HEADER = b"SQLite format 3\0"
WAL_MAGIC = {0x377F0682: "<", 0x377F0683: ">"}


def _checksum(data, order, previous=(0, 0)) -> tuple[int, int]:
    first, second = previous
    for left, right in struct.iter_unpack(order + "II", data):
        first = (first + left + second) & 0xFFFFFFFF
        second = (second + right + first) & 0xFFFFFFFF
    return first, second


def _committed_pages(database: bytes, wal: bytes, page_size: int) -> bytearray:
    """Overlay the last fully committed, checksummed generation. See sqlite.org/fileformat2.html."""
    image = bytearray(database)
    if not wal:
        return image
    if len(wal) < 32 or database[18:20] != b"\x02\x02":
        raise ValueError("invalid-wal-header")
    magic, version, wal_page_size, _, salt1, salt2, checksum1, checksum2 = struct.unpack_from(">8I", wal)
    order = WAL_MAGIC.get(magic)
    if order is None or version != 3007000 or wal_page_size != page_size:
        raise ValueError("invalid-wal-header")
    checksum = _checksum(memoryview(wal)[:24], order)
    if checksum != (checksum1, checksum2):
        raise ValueError("invalid-wal-header-checksum")
    frame_size = 24 + page_size
    pending = {}
    view = memoryview(wal)
    for offset in range(32, len(wal) - frame_size + 1, frame_size):
        page, pages_after_commit, frame_salt1, frame_salt2, sum1, sum2 = struct.unpack_from(">6I", wal, offset)
        if (frame_salt1, frame_salt2) != (salt1, salt2):
            break  # Stale frames from a previous WAL generation.
        start = offset + 24
        page_data = view[start:start + page_size]
        checksum = _checksum(page_data, order, _checksum(view[offset:offset + 8], order, checksum))
        if checksum != (sum1, sum2) or not 0 < page <= MAX_DATABASE_BYTES // page_size:
            raise ValueError("invalid-wal-frame")
        pending[page] = page_data
        if pages_after_commit:
            size = pages_after_commit * page_size
            if size > MAX_DATABASE_BYTES:
                raise ValueError("database-too-large")
            if size > len(image):
                image.extend(bytes(size - len(image)))
            else:
                del image[size:]
            for number, content in pending.items():
                if number <= pages_after_commit:
                    position = (number - 1) * page_size
                    image[position:position + page_size] = content
            pending.clear()
    return image


def read_rows(database: bytes, wal: bytes) -> list[tuple[str, str, str, bytes]]:
    if (not database.startswith(SQLITE_HEADER) or len(database) < 100
            or max(len(database), len(wal)) > MAX_DATABASE_BYTES):
        raise ValueError("invalid-sqlite-image")
    page_size = int.from_bytes(database[16:18], "big")
    page_size = 65536 if page_size == 1 else page_size
    if page_size < 512 or page_size > 65536 or page_size & (page_size - 1) or len(database) % page_size:
        raise ValueError("invalid-sqlite-page-size")
    image = _committed_pages(database, wal, page_size)
    if image[18:20] == b"\x02\x02":
        # The private image already contains committed frames and has no WAL sidecar.
        image[18:20] = b"\x01\x01"
    with closing(sqlite3.connect(":memory:")) as connection:
        connection.deserialize(bytes(image))
        connection.execute("PRAGMA trusted_schema=OFF")
        connection.execute("PRAGMA query_only=ON")
        if connection.execute("PRAGMA quick_check").fetchall() != [("ok",)]:
            raise ValueError("sqlite-integrity")
        items = connection.execute("PRAGMA table_info(items)").fetchall()
        if [(row[1], row[2].upper(), row[3], row[5]) for row in items] != [
            ("kind", "TEXT", 1, 1), ("id", "TEXT", 1, 2), ("payload", "BLOB", 1, 0),
        ]:
            raise ValueError("sqlite-items-schema")
        return connection.execute("SELECT kind,id,typeof(payload),CAST(payload AS BLOB) FROM items ORDER BY rowid").fetchall()

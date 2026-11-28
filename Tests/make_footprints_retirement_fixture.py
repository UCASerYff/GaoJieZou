"""Generate the synthetic schema-1 source used to accept the train transfer."""

from __future__ import annotations

import argparse
from base64 import b64decode
from contextlib import closing
from datetime import datetime, timedelta, timezone
from hashlib import sha256
import json
from pathlib import Path
import shutil
import sqlite3
from tempfile import TemporaryDirectory
from uuid import UUID


JPEG = b64decode(
    "/9j/4AAQSkZJRgABAQAAAQABAAD/2wBDAAoHBwgHBgoICAgLCgoLDhgQDg0NDh0VFhEYIx8lJCIfIiEmKzcvJik0KSEiMEExNDk7Pj4+JS5ESUM8SDc9Pjv/"
    "2wBDAQoLCw4NDhwQEBw7KCIoOzs7Ozs7Ozs7Ozs7Ozs7Ozs7Ozs7Ozs7Ozs7Ozs7Ozs7Ozs7Ozs7Ozs7Ozs7Ozs7Ozs7Ozv/"
    "wAARCAAIAAgDASIAAhEBAxEB/8QAFQABAQAAAAAAAAAAAAAAAAAAAAb/xAAUEAEAAAAAAAAAAAAAAAAAAAAA/8QAFAEBAAAAAAAAAAAAAAAAAAAABf/"
    "EABQRAQAAAAAAAAAAAAAAAAAAAAD/2gAMAwEAAhEDEQA/AJ8AYFf/2Q=="
)
PNG = b64decode("iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAQAAAC1HAwCAAAAC0lEQVR42mP8/x8AAwMCAO+jRZkAAAAASUVORK5CYII=")
FIXED_TIME = 817460312.125
COCOA_EPOCH = datetime(2001, 1, 1, tzinfo=timezone.utc)


def uid(number: int) -> str:
    return str(UUID(int=number)).upper()


def json_bytes(value) -> bytes:
    return json.dumps(value, ensure_ascii=False, sort_keys=True, separators=(",", ":"), allow_nan=False).encode("utf-8")


def stored_time(cocoa_seconds: float, platform: str) -> float | str:
    if platform == "mac":
        stamp = COCOA_EPOCH + timedelta(seconds=cocoa_seconds)
        return stamp.isoformat(timespec="seconds").replace("+00:00", "Z")
    return cocoa_seconds


def city(identifier: str, name: str, longitude: float, latitude: float, *, custom=False) -> dict:
    return {
        "id": identifier, "name": name, "longitude": longitude, "latitude": latitude,
        "english": "", "aliases": "", "countryID": "USA" if custom else "CHN", "provinceID": "",
        "province": "", "continent": "北美洲" if custom else "亚洲", "isCustom": custom,
    }


def generate(root: Path, platform: str, *, with_wal=False, moment=FIXED_TIME) -> Path:
    # Reuse of an existing directory could overwrite real data, so refuse it.
    root.mkdir(parents=True, exist_ok=False)
    directory = root / "Integration" / "Modules" / "Footprints"
    photos = directory / "Photos"
    photos.mkdir(parents=True)

    beijing = city("cn-110000", "北京市", 116.4, 39.9)
    wuhan = city("cn-420100", "武汉市", 114.3, 30.6)
    custom = city("custom-" + uid(9), "合成会场", -122.4, 37.8, custom=True)
    trip_id, linked_photo, orphan_photo = uid(100), uid(200), uid(201)
    visit_ids = [uid(n) for n in range(300, 304)]
    depart_at = stored_time(moment - 45, platform)
    arrival_at = stored_time(moment + 215, platform)
    train = {
        "materials": 31, "lifetimeMaterials": 116, "cruiseCount": 7,
        "carriageLevels": {"sleeper": 2, "garden": 1, "observation": 3},
        "carriageOrder": ["observation", "sleeper", "garden"],
        "claimedVisitIDs": visit_ids[:2], "claimedCityIDs": [beijing["id"], wuhan["id"]],
        "claimedPhotoIDs": [linked_photo], "claimedTripIDs": [trip_id], "claimedNoteIDs": visit_ids[:1],
        "lastCruiseAt": depart_at, "routeCityID": wuhan["id"], "currentStation": beijing,
        "journey": {"id": uid(901), "origin": beijing, "destination": wuhan, "startedAt": depart_at,
                    "arrivesAt": arrival_at, "reward": 4, "completed": False},
    }
    meta = {"schema": 1, "datasetVersion": "2026-09-21.1", "residentCityID": beijing["id"],
            "modifiedAt": stored_time(moment, platform),
            "footprintModifiedAt": stored_time(moment - 300, platform), "train": train}
    if platform == "windows":
        meta["preferences"] = {"ownerName": "合成资料", "soundEnabled": False, "animationEnabled": True}
    else:
        meta.update(visits=[], trips=[], customCities=[], attachments=[])
    visits = []
    for identifier, place, date in zip(visit_ids, [beijing, wuhan, custom, beijing], [
        {"precision": "day", "year": 2024, "month": 8, "day": 17},
        {"precision": "month", "year": 2024, "month": 9}, {"precision": "year", "year": 2023},
        {"precision": "unknown"},
    ]):
        visits.append({"id": identifier, "cityID": place["id"], "date": date, "tripID": trip_id,
                       "note": "原足迹备注", "photoIDs": [linked_photo] if not visits else [],
                       "createdAt": stored_time(moment - 500, platform), "modifiedAt": stored_time(moment - 300, platform)})

    records = [("meta", "main", meta), ("city", custom["id"], custom),
               ("trip", trip_id, {"id": trip_id, "name": "合成旅行", "note": "原旅行备注",
                                  "createdAt": stored_time(moment - 600, platform)})]
    records.extend(("visit", visit["id"], visit) for visit in visits)
    assets = []
    for identifier, content, suffix in (
        (linked_photo, JPEG, "jpg"),
        (orphan_photo, PNG if platform == "windows" else JPEG, "png" if platform == "windows" else "jpg"),
    ):
        name = f"{identifier}.{suffix}"
        (photos / name).write_bytes(content)
        asset = {"id": identifier, "filename": name, "size": len(content), "sha256": sha256(content).hexdigest()}
        assets.append(asset)
        records.append(("photo", identifier, asset))

    database = directory / "footprints.sqlite"
    with TemporaryDirectory(prefix="fixture-wal-", dir=root) as staging:
        working = (Path(staging) / database.name) if with_wal else database
        with closing(sqlite3.connect(working)) as db:
            if with_wal:
                assert db.execute("PRAGMA journal_mode=WAL").fetchone()[0] == "wal"
                db.execute("PRAGMA wal_autocheckpoint=0")
            db.execute("CREATE TABLE items (kind TEXT NOT NULL,id TEXT NOT NULL,payload BLOB NOT NULL,PRIMARY KEY(kind,id))")
            db.executemany("INSERT INTO items VALUES (?,?,?)", [
                (kind, key, json_bytes(value).decode("utf-8") if platform == "windows" and kind == "meta" else json_bytes(value))
                for kind, key, value in records
            ])
            db.commit()
            if with_wal:
                db.execute("PRAGMA wal_checkpoint(TRUNCATE)")
                visits[0]["note"] = "仅在已提交 WAL 的备注"
                db.execute("UPDATE items SET payload=? WHERE kind='visit' AND id=?", (json_bytes(visits[0]), visit_ids[0]))
                db.commit()
                for extension in ("", "-wal", "-shm"):
                    shutil.copyfile(str(working) + extension, str(database) + extension)

    manifest = {"platform": platform, "withWAL": with_wal, "tripId": trip_id, "visits": visits, "photos": assets,
                "train": train, "sampleClockCocoa": moment}
    if platform == "windows":
        canonical_train = json.dumps(train, ensure_ascii=True, sort_keys=True, separators=(",", ":"), allow_nan=False)
        manifest["sourceTrainSHA256"] = sha256(canonical_train.encode("ascii")).hexdigest()
    (root / "fixture-manifest.json").write_bytes(json_bytes(manifest) + b"\n")
    return directory


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("root", type=Path, help="A new path for synthetic files")
    parser.add_argument("--platform", required=True, choices=("mac", "windows"))
    parser.add_argument("--with-wal", action="store_true")
    parser.add_argument("--cocoa-now", type=float, default=FIXED_TIME)
    args = parser.parse_args()
    print(generate(args.root, args.platform, with_wal=args.with_wal, moment=args.cocoa_now))

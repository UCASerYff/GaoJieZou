"""Exercise the Windows cleanup verifier on freshly generated synthetic files only."""

from base64 import b64encode
from contextlib import closing, redirect_stderr, redirect_stdout
from hashlib import sha256
import io
import json
import os
from pathlib import Path
import sqlite3
import sys
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

from make_footprints_retirement_fixture import generate, json_bytes

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "windows" / "tools"))
from footprints_cleanup_guard import CleanupPreflightError, DATABASE, RECEIPT, inspect, main
from footprints_cleanup_paths import ReadScope


def _write(path, value):
    path.write_bytes(json_bytes(value))


def _visit(source, assets):
    date = source["date"]
    precision = date["precision"]
    when = None if precision == "unknown" else f"{date['year']:04d}"
    if precision in {"month", "day"}:
        when += f"-{date['month']:02d}"
    if precision == "day":
        when += f"-{date['day']:02d}T00:00:00Z"
    ids = source["photoIDs"]
    return {"id": "rhythm:" + source["id"].lower(), "visitedAt": when, "notes": source["note"],
            "attachments": [assets[key] for key in ids], "legacy": {
                "platform": "windows", "sourceId": source["id"], "cityId": source["cityID"], "photoIds": ids,
                "tripId": source.get("tripID"), "datePrecision": precision, "createdAt": source.get("createdAt"),
                "modifiedAt": source.get("modifiedAt"),
            }}


def _archive_hash(value, *, sort_keys=False):
    encoded = json.dumps(value, ensure_ascii=True, sort_keys=sort_keys, separators=(",", ":"), allow_nan=False)
    return sha256(encoded.encode("ascii")).hexdigest()


def _publish_synthetic_receiver(source, target):
    database = source / DATABASE
    with closing(sqlite3.connect(database.as_uri() + "?mode=ro", uri=True)) as connection:
        raw = connection.execute("SELECT kind,id,typeof(payload),CAST(payload AS BLOB) FROM items ORDER BY rowid").fetchall()
    rows = [{"kind": kind, "id": key, "storage": storage, "payloadBase64": b64encode(payload).decode("ascii")}
            for kind, key, storage, payload in raw]
    types = {kind: [json.loads(payload) for row_kind, _, _, payload in raw if row_kind == kind]
             for kind in ("meta", "photo", "visit", "city", "trip")}
    meta, = types["meta"]
    attachments_path = target / "attachments"
    attachments_path.mkdir(parents=True)
    assets = {}
    for photo in types["photo"]:
        name, digest = photo["filename"], photo["sha256"]
        (attachments_path / digest).write_bytes((source / "Photos" / name).read_bytes())
        assets[photo["id"]] = {"name": name, "size": photo["size"], "sha256": digest}
    fingerprint = _archive_hash(sorted(rows, key=lambda row: (row["kind"], row["id"])))
    visits = [_visit(visit, assets) for visit in types["visit"]]
    train = meta["train"]
    baseline = _archive_hash(train, sort_keys=True)
    archive = {"source": str(database), "fingerprint": fingerprint, "rows": rows, "meta": meta, "assets": assets,
               "trips": types["trip"], "cities": types["city"], "counts": {"visits": len(visits), "photos": len(assets),
                                                                           "trips": len(types["trip"]), "cities": len(types["city"])}}
    _write(target / "library.json", {"schemaVersion": 1, "footprints": visits, "imports": {"rhythmWindows": archive},
                                     "travelTrain": train, "travelTrainMigration": {
                                         "status": "imported", "sourceTrainFingerprint": baseline,
                                         "receiverTrainBaselineFingerprint": baseline}})
    _write(target / RECEIPT, {"schemaVersion": 2, "platform": "windows", "sourceEvidence": "sqlite",
                              "source": str(database), "fingerprint": fingerprint, "visitIds": [v["id"] for v in visits],
                              "assets": list(assets.values()), "train": {"sourceSHA256": baseline,
                                  "receiverBaselineSHA256": baseline, "archiveVerified": True,
                                  "available": True, "outcome": "seeded"}})


def _files(root):
    return {path.relative_to(root): (sha256(path.read_bytes()).hexdigest(), path.stat().st_mtime_ns)
            for path in root.rglob("*") if path.is_file()}


@unittest.skipUnless(os.name == "nt", "Win32 native handle test")
class WindowsCleanupGuardTest(unittest.TestCase):
    def setUp(self):
        self.space = TemporaryDirectory(prefix="synthetic-footprints-guard-")
        self.addCleanup(self.space.cleanup)
        self.root = Path(self.space.name)
        self.roaming = self.root / "roaming"
        self.source = generate(self.roaming / "GaoSeries" / "Rhythm", "windows", with_wal=True)
        self.receiver = self.roaming / "GaoSeries" / "GaoXingCheng"
        _publish_synthetic_receiver(self.source, self.receiver)

    def test_preflight_includes_wal_and_keeps_all_source_and_receiver_bytes(self):
        before = _files(self.root)
        result = inspect(self.source, self.receiver)
        self.assertEqual((result.visit_count, result.photo_count), (4, 2))
        self.assertTrue(any(name == DATABASE + "-wal" for name, _, _ in result.files))
        self.assertEqual(_files(self.root), before)
        self.assertFalse(result.summary()["eligibleForDeletion"])

    def test_explicit_read_only_entry_uses_known_folder_layout(self):
        before = _files(self.root)
        buffer = io.StringIO()
        with patch("footprints_cleanup_guard.roaming_appdata", return_value=self.roaming), redirect_stdout(buffer):
            self.assertEqual(main(["--read-current-user"]), 0)
        result = json.loads(buffer.getvalue())
        self.assertEqual((result["visitCount"], result["photoCount"]), (4, 2))
        self.assertFalse(result["eligibleForDeletion"])
        self.assertNotIn(str(self.root), buffer.getvalue())
        self.assertEqual(_files(self.root), before)

    def test_receipt_target_train_and_receiver_photo_corruption_block(self):
        receipt = self.receiver / RECEIPT
        library = self.receiver / "library.json"
        original_receipt, original_library = receipt.read_bytes(), library.read_bytes()
        proof = json.loads(original_receipt)
        proof["sourceEvidence"] = "verified-import"
        _write(receipt, proof)
        with self.assertRaisesRegex(CleanupPreflightError, "invalid-v2-receipt"):
            inspect(self.source, self.receiver)
        receipt.write_bytes(original_receipt)
        data = json.loads(original_library)
        data["travelTrainMigration"]["status"] = "conflict"
        _write(library, data)
        with self.assertRaisesRegex(CleanupPreflightError, "train-conflict"):
            inspect(self.source, self.receiver)
        library.write_bytes(original_library)
        photo = next((self.receiver / "attachments").iterdir())
        photo.write_bytes(b"x" * photo.stat().st_size)
        with self.assertRaisesRegex(CleanupPreflightError, "receiver-photo-digest"):
            inspect(self.source, self.receiver)

    def test_unknown_files_and_native_hardlink_rejected(self):
        extra = self.source / "unexpected.bin"
        extra.write_bytes(b"synthetic unknown content")
        with self.assertRaisesRegex(CleanupPreflightError, "unexpected-source-entries"):
            inspect(self.source, self.receiver)
        extra.unlink()
        photo = next((self.source / "Photos").iterdir())
        os.link(photo, self.root / "synthetic-link-to-photo")
        with self.assertRaisesRegex(CleanupPreflightError, "unreadable-or-invalid-evidence"):
            inspect(self.source, self.receiver)

    def test_ntfs_named_stream_and_late_wal_write_fail_closed(self):
        source_file = self.source / DATABASE
        stream = source_file.with_name(source_file.name + ":synthetic-extra")
        stream.write_bytes(b"synthetic alternate data")
        with self.assertRaisesRegex(CleanupPreflightError, "unreadable-or-invalid-evidence"):
            inspect(self.source, self.receiver)
        stream.unlink()
        inspect(self.source, self.receiver)
        original = ReadScope.recheck

        def drift(scope, *directories):
            with (self.source / (DATABASE + "-wal")).open("ab") as writer:
                writer.write(b"simulated late WAL write")
            return original(scope, *directories)

        with patch.object(ReadScope, "recheck", drift):
            with self.assertRaisesRegex(CleanupPreflightError, "unreadable-or-invalid-evidence"):
                inspect(self.source, self.receiver)

    def _execute_synthetic(self, approved):
        # Only this test owns these temporary files. No CLI accepts this operation.
        self.assertEqual(self.source.resolve(strict=True),
                         self.root.resolve(strict=True) / "roaming" / "GaoSeries" / "Rhythm"
                         / "Integration" / "Modules" / "Footprints")
        if inspect(self.source, self.receiver) != approved:
            raise CleanupPreflightError("stale-synthetic-plan")
        for name, _, _ in approved.files:
            (self.source / name).unlink()
        for name, _ in approved.directories:
            (self.source / name).rmdir()
        self.source.rmdir()

    def test_test_only_execution_revalidates_and_leaves_neighbors(self):
        parent = self.source.parent
        (parent / "Health").mkdir()
        (parent / "Health" / "health.sqlite").write_bytes(b"synthetic health")
        (parent.parent / "authority.json").write_bytes(b"synthetic authority")
        before = _files(self.root)
        approved = inspect(self.source, self.receiver)
        original = self.receiver / RECEIPT
        original.write_bytes(original.read_bytes() + b"\n")
        with self.assertRaisesRegex(CleanupPreflightError, "stale-synthetic-plan"):
            self._execute_synthetic(approved)
        self.assertTrue(self.source.is_dir())
        updated = inspect(self.source, self.receiver)
        self._execute_synthetic(updated)
        self.assertFalse(self.source.exists())
        after = _files(self.root)
        protected = {path: value for path, value in before.items() if "Health" in path.parts or path.name == "authority.json"}
        self.assertEqual({path: after[path] for path in protected}, protected)


class CleanupEntryTest(unittest.TestCase):
    def test_default_cli_does_not_resolve_real_user_or_offer_an_execute_option(self):
        with patch("footprints_cleanup_guard.roaming_appdata", side_effect=AssertionError("real path requested")):
            buffer = io.StringIO()
            with redirect_stdout(buffer):
                self.assertEqual(main([]), 0)
            self.assertEqual(json.loads(buffer.getvalue()), {"mode": "read-only", "sourceCompared": False,
                                                             "eligibleForDeletion": False})
            with redirect_stderr(io.StringIO()), self.assertRaises(SystemExit) as rejected:
                main(["--execute"])
            self.assertEqual(rejected.exception.code, 2)

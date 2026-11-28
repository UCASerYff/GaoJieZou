from contextlib import closing
from datetime import datetime, timedelta, timezone
import hashlib
import json
from pathlib import Path
import sqlite3

import pytest

from gaojiezou.errors import AppError
from gaojiezou.store import AUTHORITY, RhythmStore


NOW = datetime(2026, 11, 28, 12, tzinfo=timezone.utc)


def test_fresh_rhythm_keeps_v1_authority_without_creating_footprints(tmp_path):
    rhythm = RhythmStore(tmp_path, timezone.utc, lambda: NOW)
    try:
        rhythm.create_library()
        integration = tmp_path / "Integration"
        assert json.loads((integration / "authority.json").read_bytes()) == AUTHORITY
        assert AUTHORITY["modulePaths"] == {"health": "Modules/Health"}
        assert not (integration / "Modules" / "Footprints").exists()
        assert rhythm.health.path.is_file() and rhythm.sleep.path.is_file()
        state = rhythm.snapshot()
        assert "footprints" not in state and "footprints" not in state["counts"]
        assert state["health"]["available"] and state["counts"]["sharedSleep"]
    finally:
        rhythm.health.close()
        rhythm.sleep.close()


def test_retirement_preserves_existing_database_wal_attachments_and_authority(tmp_path, monkeypatch):
    prior = RhythmStore(tmp_path, timezone.utc, lambda: NOW)
    prior.create_library()
    authority = tmp_path / "Integration" / "authority.json"
    old_authority = {**AUTHORITY, "modulePaths": {"health": "Modules/Health", "footprints": "Modules/Footprints"},
                     "transactionID": "synthetic-v1"}
    authority.write_text(json.dumps(old_authority, indent=2), encoding="utf-8")
    authority_before = authority.read_bytes()
    prior.health.close()
    prior.sleep.close()

    legacy = tmp_path / "Integration" / "Modules" / "Footprints"
    root = legacy / "Photos"
    root.mkdir(parents=True)
    photo = b"synthetic original media"
    (root / "photo.png").write_bytes(photo)
    database = legacy / "footprints.sqlite"
    connected = sqlite3.connect
    with closing(connected(database)) as old:
        old.execute("CREATE TABLE items (kind TEXT NOT NULL, id TEXT NOT NULL, payload BLOB NOT NULL, PRIMARY KEY(kind, id))")
        with old:
            old.executemany("INSERT INTO items VALUES (?, ?, ?)", [
                ("meta", "main", json.dumps({"schema": 1, "train": {"materials": 5, "routeCityID": ""}})),
                ("photo", "photo", json.dumps({"id": "photo", "filename": "photo.png", "size": len(photo),
                                               "sha256": hashlib.sha256(photo).hexdigest()}).encode()),
            ])
        assert old.execute("PRAGMA journal_mode=WAL").fetchone()[0] == "wal"
        old.execute("PRAGMA wal_autocheckpoint=0")
        with old:
            old.execute("INSERT INTO items VALUES (?, ?, ?)", (
                "visit", "old-visit", json.dumps({"id": "old-visit", "cityID": "cn-420100", "photoIDs": ["photo"],
                                                  "date": {"precision": "unknown"}})))
        assert database.with_suffix(".sqlite-wal").stat().st_size > 0
        preserved = _file_bytes(legacy)

        def connect_unless_retired(path, *args, **kwargs):
            assert "footprints.sqlite" not in str(path).casefold()
            return connected(path, *args, **kwargs)

        monkeypatch.setattr(sqlite3, "connect", connect_unless_retired)
        upgraded = RhythmStore(tmp_path, timezone.utc, lambda: NOW)
        try:
            assert upgraded.status == "ready" and not upgraded.notice
            assert not hasattr(upgraded, "footprints")
            upgraded.health.save_record({"kind": "water", "amount": 500}, NOW)
            row = upgraded.add_health_sleep(NOW - timedelta(hours=8), NOW)
            state = upgraded.snapshot()
            assert state["health"]["water"] == 500
            assert state["health"]["sleepRecords"][0]["id"] == row["id"]
            assert state["library"]["sleepRecords"][0]["id"] == row["id"]
            assert not state["sleepSyncError"]
            upgraded.prepare_for_exit()
        finally:
            upgraded.health.close()
            upgraded.sleep.close()
        assert authority.read_bytes() == authority_before
        assert _file_bytes(legacy) == preserved


@pytest.mark.parametrize("overrides", [
    {"modulePaths": {"health": "Modules/Health", "unknown": "Modules/Unknown"}},
    {"modulePaths": {"health": "Modules/Health", "footprints": "wrong"}},
    {"modulePaths": {"footprints": "Modules/Footprints"}},
    {"sharedSleepPath": "wrong"},
    {"schemaVersion": True},
])
def test_invalid_authority_leaves_integrated_databases_untouched(tmp_path, overrides):
    rhythm = RhythmStore(tmp_path, timezone.utc, lambda: NOW)
    rhythm.create_library()
    rhythm.health.close()
    rhythm.sleep.close()
    integration = tmp_path / "Integration"
    (integration / "authority.json").write_text(json.dumps({**AUTHORITY, **overrides}), encoding="utf-8")
    before = _file_bytes(integration)

    reopened = RhythmStore(tmp_path, timezone.utc, lambda: NOW)
    try:
        state = reopened.snapshot()
        assert state["health"] is None and not reopened.sleep.is_open
        assert state["sleepSyncError"]
        with pytest.raises(AppError) as protected:
            reopened.add_health_sleep(NOW - timedelta(hours=8), NOW)
        assert protected.value.code == "protected"
        assert _file_bytes(integration) == before
    finally:
        reopened.health.close()
        reopened.sleep.close()


def test_existing_legacy_data_without_main_library_blocks_empty_creation(tmp_path):
    database = tmp_path / "Integration" / "Modules" / "Footprints" / "footprints.sqlite"
    database.parent.mkdir(parents=True)
    database.write_bytes(b"untouched existing data")
    rhythm = RhythmStore(tmp_path, timezone.utc, lambda: NOW)
    with pytest.raises(AppError) as protected:
        rhythm.create_library()
    assert protected.value.code == "protected"
    assert database.read_bytes() == b"untouched existing data"
    assert not (tmp_path / "Integration" / "authority.json").exists()


def _file_bytes(root: Path) -> dict:
    return {path.relative_to(root): (path.read_bytes(), path.stat().st_mtime_ns)
            for path in root.rglob("*") if path.is_file()}

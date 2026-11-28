"""Read-only Windows Footprints retirement evidence check. No deletion command is provided."""

from __future__ import annotations

import argparse
import base64
from collections import Counter
from dataclasses import dataclass
from datetime import date
import hashlib
import json
import math
from pathlib import Path
import re
import sqlite3

from footprints_cleanup_paths import ReadScope, Stamp, roaming_appdata
from footprints_cleanup_sqlite import MAX_DATABASE_BYTES, read_rows


SOURCE_RELATIVE = Path("Integration", "Modules", "Footprints")
DATABASE = "footprints.sqlite"
RECEIPT = "footprints-windows-handoff-v2.json"
SIDE_FILES = frozenset(DATABASE + suffix for suffix in ("-wal", "-shm", "-journal"))
MAX_PHOTO_BYTES = 30 * 1024 * 1024
MAX_TARGET_BYTES = 256 * 1024 * 1024
SHA256 = re.compile(r"[a-f0-9]{64}\Z")
CLAIMS = ("claimedVisitIDs", "claimedCityIDs", "claimedPhotoIDs", "claimedTripIDs", "claimedNoteIDs")
CARRIAGES = {"sleeper", "dining", "observation", "garden", "library"}


class CleanupPreflightError(ValueError):
    """A refusal code that never includes user data or path strings."""


def _require(condition, code: str) -> None:
    if not condition:
        raise CleanupPreflightError(code)


def _object(pairs) -> dict:
    result = dict(pairs)
    _require(len(result) == len(pairs), "duplicate-json-keys")
    return result


def _decode(payload: bytes) -> dict:
    def invalid(_):
        raise CleanupPreflightError("nonfinite-json")

    result = json.loads(payload, object_pairs_hook=_object, parse_constant=invalid)
    _require(isinstance(result, dict), "invalid-json-object")
    return result


def _hash(value, *, ordered=False) -> str:
    content = json.dumps(value, ensure_ascii=True, sort_keys=ordered, separators=(",", ":"), allow_nan=False)
    return hashlib.sha256(content.encode("ascii")).hexdigest()


def _filename(name: str) -> bool:
    return (isinstance(name, str) and bool(name) and not name.endswith((".", " "))
            and not any(char in name for char in '/\\:\0*?"<>|') and not Path(name).is_reserved())


def _index_rows(rows):
    values = {key: {} for key in ("meta", "visit", "trip", "city", "photo")}
    records = []
    for kind, identifier, storage, payload in rows:
        _require(kind in values and isinstance(identifier, str) and 0 < len(identifier) < 200
                 and storage in ("text", "blob") and isinstance(payload, bytes), "unsupported-sqlite-row")
        value = _decode(payload)
        _require(identifier not in values[kind] and (identifier == "main" if kind == "meta" else value.get("id") == identifier),
                 "invalid-row-identity")
        values[kind][identifier] = value
        records.append({"kind": kind, "id": identifier, "storage": storage,
                        "payloadBase64": base64.b64encode(payload).decode("ascii")})
    meta = values["meta"]["main"]
    _require(type(meta.get("schema")) is int and meta["schema"] == 1, "unsupported-old-schema")
    return records, values, meta


def _manifest_asset(value):
    _require(set(value) == {"name", "size", "sha256"}, "invalid-photo-manifest")
    name, size, digest = value["name"], value["size"], value["sha256"]
    _require(_filename(name) and type(size) is int and 0 < size <= MAX_PHOTO_BYTES
             and isinstance(digest, str) and SHA256.fullmatch(digest), "invalid-photo-manifest")
    return name, size, digest


def _visit_date(fields) -> tuple[str, str | None]:
    precision = fields["precision"]
    if precision == "unknown":
        return precision, None
    _require(precision in ("year", "month", "day"), "invalid-visit-date")
    numbers = (fields["year"], fields["month"] if precision != "year" else 1, fields["day"] if precision == "day" else 1)
    _require(all(type(number) is int for number in numbers), "invalid-visit-date")
    iso = date(*numbers).isoformat()
    return precision, {"year": iso[:4], "month": iso[:7], "day": iso + "T00:00:00Z"}[precision]


def _old_visit_index(values, actual_rows, assets) -> set[str]:
    by_id = {row["id"]: row for row in actual_rows}
    _require(len(by_id) == len(actual_rows), "duplicate-receiver-visits")
    identifiers = set()
    for visit in values["visit"].values():
        projected = "rhythm:" + visit["id"].lower()
        _require(projected not in identifiers and projected in by_id, "missing-or-duplicate-legacy-visit")
        identifiers.add(projected)
        row = by_id[projected]
        photo_ids = visit.get("photoIDs", [])
        date_precision, when = _visit_date(visit["date"])
        trip = visit.get("tripID")
        note = visit.get("note")
        legacy = {"platform": "windows", "sourceId": visit["id"], "cityId": visit["cityID"], "tripId": trip,
                  "datePrecision": date_precision, "photoIds": photo_ids, "createdAt": visit.get("createdAt"),
                  "modifiedAt": visit.get("modifiedAt")}
        _require(trip is None or trip in values["trip"], "dangling-source-trip")
        _require(isinstance(photo_ids, list) and all(key in assets for key in photo_ids), "dangling-source-photo")
        _require(all(row["legacy"][key] == value for key, value in legacy.items())
                 and row["visitedAt"] == when and row["notes"] == (note if isinstance(note, str) else "")
                 and row["attachments"] == [assets[key] for key in photo_ids], "legacy-visit-readback-mismatch")
    return identifiers


def _is_id(value) -> bool:
    return isinstance(value, str) and 0 < len(value) < 200


def _number(value, low=-math.inf, high=math.inf) -> bool:
    return type(value) in (int, float) and low <= value <= high and (type(value) is int or math.isfinite(value))


def _station(value) -> bool:
    return (isinstance(value, dict) and _is_id(value.get("id")) and _is_id(value.get("countryID"))
            and _number(value.get("longitude"), -180, 180) and _number(value.get("latitude"), -90, 90))


def _check_train(train) -> None:
    amount, earned, trips = (train.get(key) for key in ("materials", "lifetimeMaterials", "cruiseCount"))
    levels, order, route = (train.get(key) for key in ("carriageLevels", "carriageOrder", "routeCityID"))
    _require(all(type(value) is int and 0 <= value <= 1_000_000 for value in (amount, earned, trips))
             and amount <= earned and isinstance(levels, dict)
             and all(name in CARRIAGES and type(level) is int and 0 <= level <= 4 for name, level in levels.items())
             and isinstance(order, list) and all(name in CARRIAGES for name in order) and len(order) == len(set(order))
             and isinstance(route, str) and len(route) < 200, "invalid-train-state")
    for ids in (train.get(key) for key in CLAIMS):
        _require(isinstance(ids, list) and all(map(_is_id, ids)) and len(ids) == len(set(ids)), "invalid-train-claims")
    current, journey, cruise = (train.get(key) for key in ("currentStation", "journey", "lastCruiseAt"))
    _require((current is None or _station(current)) and (cruise is None or _number(cruise)), "invalid-train-station")
    if journey is not None:
        origin, destination = journey["origin"], journey["destination"]
        start, end = journey["startedAt"], journey["arrivesAt"]
        completed, reward = journey["completed"], journey["reward"]
        _require(_is_id(journey.get("id")) and _station(origin) and _station(destination)
                 and origin["id"] != destination["id"] and _number(start) and _number(end) and 1 <= end - start <= 3600
                 and type(completed) is bool and type(reward) is int and 0 <= reward <= 6 and current is not None
                 and current["id"] == (destination if completed else origin)["id"], "invalid-train-journey")


def _verify_train(meta, library, proof) -> str:
    original = meta.get("train")
    _require("train" not in meta or isinstance(original, dict), "invalid-source-train")
    normalized = {"materials": 0, "lifetimeMaterials": 0, "cruiseCount": 0, "carriageLevels": {},
                  "carriageOrder": [], "routeCityID": "", **{key: [] for key in CLAIMS}, **(original or {})}
    for key in ("lastCruiseAt", "currentStation", "journey"):
        if normalized.get(key) is None:
            normalized.pop(key, None)
    live = library["travelTrain"]
    _check_train(normalized)
    _check_train(live)
    source_hash, baseline = _hash(original, ordered=True), _hash(normalized, ordered=True)
    migration = {"sourceTrainFingerprint": source_hash, "receiverTrainBaselineFingerprint": baseline,
                 "status": "empty" if original is None else "imported"}
    _require(library["travelTrainMigration"] == migration, "train-conflict-or-baseline-mismatch")
    _require(proof["sourceSHA256"] == (None if original is None else source_hash) and proof["receiverBaselineSHA256"] == baseline
             and proof["archiveVerified"] is True and proof["available"] is True
             and proof["outcome"] in (("no-source-train",) if original is None else ("seeded", "retained")), "invalid-train-receipt")
    return _hash(live, ordered=True)


@dataclass(frozen=True)
class Inspection:
    source: Path
    target: Path
    source_identity: Stamp
    parent_identity: Stamp
    target_identity: Stamp
    files: tuple[tuple[str, Stamp, str], ...]
    target_files: tuple[tuple[str, Stamp, str], ...]
    directories: tuple[tuple[str, Stamp], ...]
    fingerprint: str
    visit_count: int
    photo_count: int
    active_train_sha256: str

    def summary(self) -> dict:
        return {"mode": "read-only", "sourceCompared": True, "eligibleForDeletion": False,
                "fingerprint": self.fingerprint, "visitCount": self.visit_count, "photoCount": self.photo_count,
                "requires": ["release-and-installation-attestation", "exclusive-maintenance-window", "separate-execution-approval"]}


def inspect(source: Path, target: Path) -> Inspection:
    try:
        return _inspect(source, target)
    except CleanupPreflightError:
        raise
    except (OSError, sqlite3.Error, ValueError, TypeError, KeyError, AttributeError, OverflowError, RecursionError) as exc:
        raise CleanupPreflightError("unreadable-or-invalid-evidence") from exc


def _inspect(source: Path, target: Path) -> Inspection:
    with ReadScope() as scope:
        source_identity, target_identity = scope.pin(source), scope.pin(target)
        parent_identity = scope.pin(source.parent)
        source_files = {}
        target_files = {}
        names = {item.name for item in source.iterdir()}
        _require(DATABASE in names and names <= {DATABASE, "Photos", *SIDE_FILES}, "unexpected-source-entries")
        for name in sorted(names - {"Photos"}):
            source_files[name] = scope.capture(source / name, limit=MAX_DATABASE_BYTES, load=name in {DATABASE, DATABASE + "-wal"})
        journal = source_files.get(DATABASE + "-journal")
        _require(journal is None or journal.stamp.size == 0, "source-rollback-journal")
        wal = source_files.get(DATABASE + "-wal")
        rows, values, meta = _index_rows(read_rows(source_files[DATABASE].payload, wal.payload if wal else b""))
        fingerprint = _hash(sorted(rows, key=lambda row: (row["kind"], row["id"])))

        photo_dir = source / "Photos"
        photos = set()
        directories = {}
        if "Photos" in names:
            directories["Photos"] = scope.pin(photo_dir)
            photos = {item.name for item in photo_dir.iterdir()}
        assets = {key: {"name": photo["filename"], "size": photo["size"], "sha256": photo["sha256"].lower()}
                  for key, photo in values["photo"].items()}
        _require(photos == {asset["name"] for asset in assets.values()}, "unexpected-or-missing-source-photo")
        for asset in assets.values():
            name, size, digest = _manifest_asset(asset)
            old = "Photos/" + name
            if old not in source_files:
                source_files[old] = scope.capture(photo_dir / name, limit=MAX_PHOTO_BYTES)
            _require((source_files[old].sha256, source_files[old].stamp.size) == (digest, size), "source-photo-digest")
            new = "attachments/" + digest
            if new not in target_files:
                target_files[new] = scope.capture(target / "attachments" / digest, limit=MAX_PHOTO_BYTES)
            _require((target_files[new].sha256, target_files[new].stamp.size) == (digest, size), "receiver-photo-digest")

        for name in ("library.json", RECEIPT):
            target_files[name] = scope.capture(target / name, limit=MAX_TARGET_BYTES, load=True)
        library, proof = (_decode(target_files[name].payload) for name in ("library.json", RECEIPT))
        _require(type(library["schemaVersion"]) is int and library["schemaVersion"] == 1, "unsupported-receiver-schema")
        archived = library["imports"]["rhythmWindows"]
        counts = {"visits": len(values["visit"]), "trips": len(values["trip"]),
                  "cities": len(values["city"]), "photos": len(assets)}
        _require(Path(archived["source"]) == source / DATABASE and proof["source"] == archived["source"]
                 and archived["fingerprint"] == fingerprint and archived["rows"] == rows and archived["meta"] == meta
                 and archived["assets"] == assets and archived["counts"] == counts
                 and archived["trips"] == list(values["trip"].values())
                 and archived["cities"] == list(values["city"].values()), "archive-readback-mismatch")
        visits = _old_visit_index(values, library["footprints"], assets)
        _require(type(proof["schemaVersion"]) is int and proof["schemaVersion"] == 2 and proof["platform"] == "windows"
                 and proof["sourceEvidence"] == "sqlite" and proof["fingerprint"] == fingerprint
                 and Counter(proof["visitIds"]) == Counter(visits)
                 and Counter(map(_manifest_asset, proof["assets"])) == Counter(map(_manifest_asset, assets.values())), "invalid-v2-receipt")
        live_sha = _verify_train(meta, library, proof["train"])
        _require(names == {item.name for item in source.iterdir()} and
                 ("Photos" not in names or photos == {item.name for item in photo_dir.iterdir()}), "source-tree-changed")
        for source_path in (source, *(source / name for name in directories), *(source / name for name in source_files)):
            scope.reject_named_streams(source_path)
        scope.recheck(source, source.parent, target, *((photo_dir,) if "Photos" in names else ()))

        def sealed(files):
            return tuple(sorted((name, file.stamp, file.sha256) for name, file in files.items()))

        return Inspection(source, target, source_identity, parent_identity, target_identity, sealed(source_files),
                          sealed(target_files), tuple(directories.items()), fingerprint, len(visits), len(assets), live_sha)


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--read-current-user", action="store_true", help="Compare evidence at the two official current-user paths")
    args = parser.parse_args(argv)
    if not args.read_current_user:
        print(json.dumps({"mode": "read-only", "sourceCompared": False, "eligibleForDeletion": False}))
        return 0
    try:
        root = roaming_appdata() / "GaoSeries"
        result = inspect(root / "Rhythm" / SOURCE_RELATIVE, root / "GaoXingCheng")
    except (CleanupPreflightError, OSError, ValueError) as exc:
        code = str(exc) if isinstance(exc, CleanupPreflightError) else "known-folder-unavailable"
        print(json.dumps({"mode": "read-only", "eligibleForDeletion": False, "error": code}))
        return 1
    print(json.dumps(result.summary()))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

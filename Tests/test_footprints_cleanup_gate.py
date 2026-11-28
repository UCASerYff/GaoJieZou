"""Exercise the cleanup decision using only synthetic, in-memory evidence."""

from dataclasses import dataclass, replace
import hashlib
from pathlib import PurePosixPath, PureWindowsPath
import unittest


def digest(content: bytes) -> str:
    return hashlib.sha256(content).hexdigest()


MAC_ARCHIVE_FORMAT = "GaoJieZou.mac.sqlite.items"
RECEIVER_BASELINE_SHA256 = digest(b"persisted train baseline")


@dataclass(frozen=True)
class Location:
    platform: str
    user: str
    path: PurePosixPath | PureWindowsPath
    parent_id: str = "volume:modules"
    directory_id: str = "volume:footprints"
    safe_namespace: bool = True


@dataclass(frozen=True)
class Installation:
    identity: str
    binary_sha256: str
    signed: bool = True
    normal_launch_verified: bool = True
    source_retired: bool = True


@dataclass(frozen=True)
class Asset:
    origin_id: str
    name: str
    sha256: str
    size: int


@dataclass(frozen=True)
class Migration:
    fingerprint: str
    visits: tuple[str, ...]
    assets: tuple[Asset, ...]
    train_source_sha256: str | None


@dataclass(frozen=True)
class Receipt:
    schema_version: int
    platform: str
    source_evidence: str
    source: str
    migration: Migration
    receiver_baseline_sha256: str = RECEIVER_BASELINE_SHA256
    outcome: str = "retained"
    available: bool = True
    archive_verified: bool = True
    bytes_sha256: str = digest(b"original v2 receipt")


@dataclass(frozen=True)
class TargetReadback:
    migration: Migration
    identity: str = "destination-volume:library"
    receiver_baseline_sha256: str = RECEIVER_BASELINE_SHA256
    active_train_sha256: str = digest(b"currently playable train")
    library_sha256: str = digest(b"reopened destination with local edits")
    normal_launch_reopened: bool = True
    checked_current_train: bool = True
    unresolved_conflict: bool = False


@dataclass(frozen=True)
class FileIdentity:
    name: str
    identity: str
    sha256: str
    size: int


@dataclass(frozen=True)
class Snapshot:
    location: Location
    installations: tuple[Installation, Installation]
    receipt: Receipt
    source: Migration
    target: TargetReadback
    files: tuple[FileIdentity, ...]
    applications_quiescent: bool
    stable_window: bool
    consistent_sqlite_snapshot: bool


class GateClosed(Exception):
    pass


def _sha256(value) -> bool:
    return isinstance(value, str) and len(value) == 64 and all(c in "0123456789abcdef" for c in value)


def prepare(model) -> Snapshot:
    snapshot = model.read_only_snapshot()
    if snapshot is None or snapshot.location != model.allowed_location or not snapshot.location.safe_namespace:
        raise GateClosed("source identity")
    rhythm, travel = snapshot.installations
    if (rhythm.identity != "GaoJieZou/retired" or travel.identity != "GaoXingCheng/receiver"
            or not rhythm.source_retired or not all(app.signed and app.normal_launch_verified and _sha256(app.binary_sha256)
                                                    for app in snapshot.installations)):
        raise GateClosed("installations")
    if not (snapshot.applications_quiescent and snapshot.stable_window and snapshot.consistent_sqlite_snapshot):
        raise GateClosed("isolation or SQLite snapshot")
    source, target, receipt = snapshot.source, snapshot.target, snapshot.receipt
    outcomes = {"no-source-train"} if source.train_source_sha256 is None else {"seeded", "retained"}
    expected_source = (str(snapshot.location.path / "footprints.sqlite")
                       if snapshot.location.platform == "windows" else MAC_ARCHIVE_FORMAT)
    if (type(receipt.schema_version) is not int or receipt.schema_version != 2
            or receipt.platform != snapshot.location.platform or receipt.source_evidence != "sqlite"
            or receipt.source != expected_source
            or receipt.migration != source or receipt.outcome not in outcomes
            or receipt.available is not True or receipt.archive_verified is not True
            or source.train_source_sha256 is not None and not _sha256(source.train_source_sha256)
            or not all(map(_sha256, (source.fingerprint, receipt.receiver_baseline_sha256, receipt.bytes_sha256)))):
        raise GateClosed("v2 receipt")
    if (target.migration != source or not target.normal_launch_reopened
            or not target.checked_current_train or target.unresolved_conflict
            or target.receiver_baseline_sha256 != receipt.receiver_baseline_sha256
            or not _sha256(target.active_train_sha256) or not _sha256(target.library_sha256)):
        raise GateClosed("receiver readback")
    files = {file.name: file for file in snapshot.files}
    names = {"footprints.sqlite", *(f"Photos/{asset.name}" for asset in source.assets)}
    permitted = names | {"footprints.sqlite-wal", "footprints.sqlite-shm", "footprints.sqlite-journal"}
    journal = files.get("footprints.sqlite-journal")
    if not names <= files.keys() <= permitted or journal and journal.size:
        raise GateClosed("source file inventory")
    for asset in source.assets:
        file = files[f"Photos/{asset.name}"]
        if (file.sha256, file.size) != (asset.sha256, asset.size):
            raise GateClosed("source asset")
    return snapshot


def execute(model, approved_plan: Snapshot | None) -> None:
    if approved_plan is None or prepare(model) != approved_plan:
        raise GateClosed("approval or stale plan")
    model.remove_exact_directory(approved_plan)


class SyntheticMachine:
    def __init__(self, platform="windows"):
        path = (PureWindowsPath("C:/Users/Synthetic/AppData/Roaming/GaoSeries/Rhythm/Integration/Modules/Footprints")
                if platform == "windows" else PurePosixPath("/Users/Synthetic/Library/Group Containers/"
                                                           "5G96498KGJ.com.gaojiezou.rhythm/Integration/Modules/Footprints"))
        self.allowed_location = self.location = Location(platform, "synthetic-user", path)
        self.installations = (Installation("GaoJieZou/retired", digest(b"installed Rhythm executable")),
                              Installation("GaoXingCheng/receiver", digest(b"installed Travel executable")))
        self.entries = {"footprints.sqlite": b"synthetic source database", "footprints.sqlite-wal": b"committed WAL record",
                        "footprints.sqlite-shm": b"WAL index", "Photos/linked.png": b"linked original",
                        "Photos/unlinked.jpg": b"unlinked original"}
        self.replaced_ids = {}
        self.neighbors = {"authority.json": b"existing authority", "Health/health.sqlite": b"health",
                          "SharedSleep/sleep-records.sqlite": b"sleep", "receiver/library.json": b"receiver"}
        assets = tuple(Asset(f"photo-{index}", name.split("/")[1], digest(data), len(data))
                       for index, (name, data) in enumerate(self.entries.items()) if name.startswith("Photos/"))
        self.source = Migration(digest(b"raw SQLite row snapshot including WAL"), ("rhythm:old-visit",),
                                assets, digest(b"old train state"))
        source_marker = str(path / "footprints.sqlite") if platform == "windows" else MAC_ARCHIVE_FORMAT
        self.receipt = Receipt(2, platform, "sqlite", source_marker, self.source)
        self.target = TargetReadback(self.source)
        self.quiescent = self.stable = self.consistent = True
        self.before_removal = None

    def read_only_snapshot(self) -> Snapshot | None:
        if self.entries is None:
            return None
        files = tuple(FileIdentity(name, self.replaced_ids.get(name, f"original:{name}"), digest(data), len(data))
                      for name, data in sorted(self.entries.items()))
        return Snapshot(self.location, self.installations, self.receipt, self.source, self.target, files,
                        self.quiescent, self.stable, self.consistent)

    def remove_exact_directory(self, expected):
        if self.before_removal is not None:
            self.before_removal(self)
        if self.read_only_snapshot() != expected:
            raise GateClosed("changed before removal")
        self.entries = None


class CleanupGateTest(unittest.TestCase):
    def test_plan_is_read_only_and_approval_removes_only_exact_tree_once(self):
        for platform in ("windows", "mac"):
            with self.subTest(platform=platform):
                machine = SyntheticMachine(platform)
                old_entries = machine.entries.copy()
                neighbors = machine.neighbors.copy()
                plan = prepare(machine)
                with self.assertRaises(GateClosed):
                    execute(machine, None)
                self.assertEqual(machine.entries, old_entries)
                execute(machine, plan)
                self.assertIsNone(machine.entries)
                self.assertEqual(machine.neighbors, neighbors)
                with self.assertRaises(GateClosed):
                    execute(machine, plan)

    def test_wrong_namespace_missing_retirement_or_unproven_installation_blocks_plan(self):
        for fault in ("user", "path", "link", "installed", "signature", "retirement", "active", "isolation", "sqlite"):
            with self.subTest(fault=fault):
                machine = SyntheticMachine()
                rhythm, travel = machine.installations
                if fault == "user":
                    machine.location = replace(machine.location, user="another-user")
                elif fault == "path":
                    machine.location = replace(machine.location, path=machine.location.path.parent / "Health")
                elif fault == "link":
                    machine.location = replace(machine.location, safe_namespace=False)
                elif fault == "installed":
                    machine.installations = (rhythm, replace(travel, normal_launch_verified=False))
                elif fault == "signature":
                    machine.installations = (rhythm, replace(travel, signed=False))
                elif fault == "retirement":
                    machine.installations = (replace(rhythm, source_retired=False), travel)
                elif fault == "active":
                    machine.quiescent = False
                elif fault == "isolation":
                    machine.stable = False
                else:
                    machine.consistent = False
                with self.assertRaises(GateClosed):
                    prepare(machine)

    def test_wrong_or_incomplete_receipt_blocks_plan(self):
        for change in ({"schema_version": 1}, {"platform": "mac"}, {"source_evidence": "verified-import"},
                       {"source": ""}, {"source": r"C:\unsafe\footprints.sqlite"},
                       {"outcome": "conflict"}, {"archive_verified": False}, {"available": 1},
                       {"receiver_baseline_sha256": ""}, {"receiver_baseline_sha256": digest(b"wrong baseline")}):
            with self.subTest(change=change):
                machine = SyntheticMachine()
                machine.receipt = replace(machine.receipt, **change)
                with self.assertRaises(GateClosed):
                    prepare(machine)
        machine = SyntheticMachine("mac")
        machine.receipt = replace(machine.receipt, source=str(machine.location.path / "footprints.sqlite"))
        with self.assertRaises(GateClosed):
            prepare(machine)

    def test_migration_and_receiver_live_readback_must_match_source(self):
        for field, value in (("fingerprint", digest(b"different snapshot")), ("train_source_sha256", None),
                             ("visits", ()), ("assets", ())):
            with self.subTest(field=field):
                machine = SyntheticMachine()
                changed = replace(machine.source, **{field: value})
                machine.receipt = replace(machine.receipt, migration=changed)
                with self.assertRaises(GateClosed):
                    prepare(machine)
                machine.receipt = replace(machine.receipt, migration=machine.source)
                machine.target = replace(machine.target, migration=changed)
                with self.assertRaises(GateClosed):
                    prepare(machine)
        for change in ({"unresolved_conflict": True}, {"normal_launch_reopened": False}, {"checked_current_train": False}):
            machine = SyntheticMachine()
            machine.target = replace(machine.target, **change)
            with self.assertRaises(GateClosed):
                prepare(machine)

    def test_validated_absence_of_source_train_still_requires_live_target_train(self):
        machine = SyntheticMachine()
        machine.source = replace(machine.source, train_source_sha256=None)
        machine.target = replace(machine.target, migration=machine.source)
        machine.receipt = replace(machine.receipt, migration=machine.source, outcome="no-source-train")
        self.assertEqual(prepare(machine).receipt.outcome, "no-source-train")
        machine.target = replace(machine.target, checked_current_train=False)
        with self.assertRaises(GateClosed):
            prepare(machine)

    def test_extra_file_or_unverified_unlinked_photo_or_hot_journal_blocks_plan(self):
        for key in ("Photos/unknown.png", "Photos/unlinked.jpg", "footprints.sqlite-journal"):
            with self.subTest(key=key):
                machine = SyntheticMachine()
                machine.entries[key] = b"changed file inventory"
                with self.assertRaises(GateClosed):
                    prepare(machine)

    def test_revalidation_detects_changed_bytes_system_identity_and_destination(self):
        for case in ("database", "wal", "unlinked", "parent", "same-bytes-file", "receipt", "target", "installed-binary"):
            with self.subTest(case=case):
                machine = SyntheticMachine()
                plan = prepare(machine)
                if case in ("database", "wal", "unlinked"):
                    key = {"database": "footprints.sqlite", "wal": "footprints.sqlite-wal", "unlinked": "Photos/unlinked.jpg"}[case]
                    machine.entries[key] = b"same name, changed bytes"
                elif case == "parent":
                    machine.location = replace(machine.location, parent_id="replacement:parent")
                elif case == "same-bytes-file":
                    machine.replaced_ids["footprints.sqlite"] = "replacement:file"
                elif case == "receipt":
                    machine.receipt = replace(machine.receipt, bytes_sha256=digest(b"replaced v2 receipt"))
                elif case == "installed-binary":
                    rhythm, travel = machine.installations
                    machine.installations = (rhythm, replace(travel, binary_sha256=digest(b"another build")))
                else:
                    machine.target = replace(machine.target, library_sha256=digest(b"target edit"))
                with self.assertRaises(GateClosed):
                    execute(machine, plan)
                self.assertIsNotNone(machine.entries)

    def test_late_wal_write_or_process_restart_after_recheck_blocks_removal(self):
        def late_write(machine):
            machine.entries["footprints.sqlite-wal"] += b"new commit"

        def late_restart(machine):
            machine.quiescent = False

        for mutate in (late_write, late_restart):
            with self.subTest(mutate=mutate.__name__):
                machine = SyntheticMachine()
                plan = prepare(machine)
                machine.before_removal = mutate
                with self.assertRaises(GateClosed):
                    execute(machine, plan)
                self.assertIsNotNone(machine.entries)

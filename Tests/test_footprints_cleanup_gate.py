"""Exercise the cleanup decision using only synthetic, in-memory evidence."""

from dataclasses import dataclass, replace
import hashlib
from pathlib import PurePosixPath, PureWindowsPath
import unittest


def digest(content: bytes) -> str:
    return hashlib.sha256(content).hexdigest()


MAC_ARCHIVE_FORMAT = "GaoJieZou.mac.sqlite.items"
MAC_TEAM_ID = "5G96498KGJ"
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
class WindowsRelease:
    trusted_official_release: bool
    approved_msi_sha256: str
    observed_msi_sha256: str
    payload_exe_sha256: str
    installer_registration_verified: bool
    msi_authenticode: str
    exe_authenticode: str


@dataclass(frozen=True)
class Installation:
    identity: str
    binary_sha256: str
    apple_development_verified: bool = False
    apple_team_id: str | None = None
    windows_release: WindowsRelease | None = None
    normal_launch_verified: bool = True
    installed_workflows_verified: bool = True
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
    source_format: str | None = None
    source_path: str | None = None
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


def _installation_verified(app: Installation, platform: str) -> bool:
    if not app.normal_launch_verified or not app.installed_workflows_verified or not _sha256(app.binary_sha256):
        return False
    if platform == "mac":
        return app.apple_development_verified and app.apple_team_id == MAC_TEAM_ID
    release = app.windows_release
    return (platform == "windows" and release is not None
            and release.trusted_official_release and _sha256(release.approved_msi_sha256)
            and release.observed_msi_sha256 == release.approved_msi_sha256
            and release.payload_exe_sha256 == app.binary_sha256
            and release.installer_registration_verified
            and release.msi_authenticode in ("Valid", "NotSigned")
            and release.exe_authenticode in ("Valid", "NotSigned"))


def prepare(model) -> Snapshot:
    snapshot = model.read_only_snapshot()
    if snapshot is None or snapshot.location != model.allowed_location or not snapshot.location.safe_namespace:
        raise GateClosed("source identity")
    rhythm, travel = snapshot.installations
    if (rhythm.identity != "GaoJieZou/retired" or travel.identity != "GaoXingCheng/receiver"
            or not rhythm.source_retired
            or not all(_installation_verified(app, snapshot.location.platform) for app in snapshot.installations)):
        raise GateClosed("installations")
    if not (snapshot.applications_quiescent and snapshot.stable_window and snapshot.consistent_sqlite_snapshot):
        raise GateClosed("isolation or SQLite snapshot")
    source, target, receipt = snapshot.source, snapshot.target, snapshot.receipt
    outcomes = {"no-source-train"} if source.train_source_sha256 is None else {"seeded", "retained"}
    source_path = str(snapshot.location.path / "footprints.sqlite")
    if snapshot.location.platform == "mac":
        source_matches = (receipt.source == receipt.source_format == MAC_ARCHIVE_FORMAT
                          and receipt.source_path == source_path)
    else:
        source_matches = receipt.source == source_path
    if (type(receipt.schema_version) is not int or receipt.schema_version != 2
            or receipt.platform != snapshot.location.platform or receipt.source_evidence != "sqlite"
            or not source_matches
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
        if platform == "windows":
            self.installations = tuple(replace(app, windows_release=WindowsRelease(
                trusted_official_release=True, approved_msi_sha256=digest(app.identity.encode()),
                observed_msi_sha256=digest(app.identity.encode()), payload_exe_sha256=app.binary_sha256,
                installer_registration_verified=True, msi_authenticode="NotSigned", exe_authenticode="NotSigned",
            )) for app in self.installations)
        if platform == "mac":
            self.installations = tuple(replace(app, apple_development_verified=True, apple_team_id=MAC_TEAM_ID)
                                       for app in self.installations)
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
        source_path = str(path / "footprints.sqlite")
        if platform == "mac":
            self.receipt = Receipt(2, platform, "sqlite", MAC_ARCHIVE_FORMAT, self.source,
                                   source_format=MAC_ARCHIVE_FORMAT, source_path=source_path)
        else:
            self.receipt = Receipt(2, platform, "sqlite", source_path, self.source)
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
        for fault in ("user", "path", "link", "installed", "retirement", "active", "isolation", "sqlite"):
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

    def test_windows_approved_release_binds_unsigned_msi_payload_and_installed_binary(self):
        machine = SyntheticMachine()
        execute(machine, prepare(machine))
        self.assertIsNone(machine.entries)
        for index in range(len(machine.installations)):
            for changes in ({"windows_release": None}, {"binary_sha256": ""}, {"installed_workflows_verified": False}):
                with self.subTest(index=index, changes=changes):
                    machine = SyntheticMachine()
                    installations = list(machine.installations)
                    installations[index] = replace(installations[index], **changes)
                    machine.installations = tuple(installations)
                    with self.assertRaisesRegex(GateClosed, "installations"):
                        prepare(machine)
            for field, value in (
                ("trusted_official_release", False),
                ("approved_msi_sha256", ""),
                ("observed_msi_sha256", ""),
                ("observed_msi_sha256", digest(b"unapproved MSI")),
                ("payload_exe_sha256", ""),
                ("payload_exe_sha256", digest(b"different EXE in MSI")),
                ("installer_registration_verified", False),
                ("msi_authenticode", "HashMismatch"),
                ("exe_authenticode", "NotTrusted"),
                ("exe_authenticode", "UnknownError"),
            ):
                with self.subTest(index=index, field=field, value=value):
                    machine = SyntheticMachine()
                    installations = list(machine.installations)
                    app = installations[index]
                    installations[index] = replace(app, windows_release=replace(app.windows_release, **{field: value}))
                    machine.installations = tuple(installations)
                    with self.assertRaisesRegex(GateClosed, "installations"):
                        prepare(machine)

    def test_windows_verified_authenticode_is_accepted_when_present(self):
        machine = SyntheticMachine()
        rhythm, travel = machine.installations
        machine.installations = (rhythm, replace(travel, windows_release=replace(
            travel.windows_release, msi_authenticode="Valid", exe_authenticode="Valid")))
        self.assertEqual(prepare(machine).installations, machine.installations)

    def test_mac_requires_approved_apple_development_on_both_installations(self):
        for index in range(2):
            for changes in ({"apple_development_verified": False}, {"apple_team_id": "OTHERTEAM"}, {"apple_team_id": None}):
                with self.subTest(index=index, changes=changes):
                    machine = SyntheticMachine("mac")
                    installations = list(machine.installations)
                    installations[index] = replace(installations[index], **changes)
                    machine.installations = tuple(installations)
                    with self.assertRaisesRegex(GateClosed, "installations"):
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
        for change in ({"source": "wrong archive"}, {"source_format": None}, {"source_format": "wrong format"},
                       {"source_path": None}, {"source_path": "/Users/Another/footprints.sqlite"},
                       {"source_evidence": "verified-import", "source_path": None}):
            with self.subTest(mac_change=change):
                machine = SyntheticMachine("mac")
                machine.receipt = replace(machine.receipt, **change)
                with self.assertRaisesRegex(GateClosed, "v2 receipt"):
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
                    binary = digest(b"another build")
                    package = digest(b"another official MSI")
                    release = replace(travel.windows_release, approved_msi_sha256=package, observed_msi_sha256=package,
                                      payload_exe_sha256=binary)
                    machine.installations = (rhythm, replace(travel, binary_sha256=binary, windows_release=release))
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

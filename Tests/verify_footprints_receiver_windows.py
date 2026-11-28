"""Verify the retirement fixture against GaoXingCheng's actual Windows importer."""

from __future__ import annotations

import argparse
from contextlib import closing
from hashlib import sha256
import io
import json
import os
from pathlib import Path
import sqlite3
import subprocess
import sys
import tarfile
from tempfile import TemporaryDirectory
from unittest.mock import patch

from make_footprints_retirement_fixture import generate, json_bytes


WINDOWS_102 = "162649b6141f28cebc0c285fa275e74d601bf612"


def read(path):
    return json.loads(path.read_bytes())


def verify(receiver: Path) -> dict:
    with TemporaryDirectory(prefix="rhythm-v2-receiver-") as temporary:
        root = Path(temporary)
        os.environ["APPDATA"] = str(root / "appdata")
        sys.path.insert(0, str(receiver / "windows"))
        from store import Library, LibraryError
        import travel_train

        def refusal(library):
            try:
                library.verify_legacy_handoff()
            except LibraryError:
                return
            raise AssertionError("Ineligible evidence accepted as a live handoff")

        source_root = root / "source"
        source = generate(source_root, "windows", with_wal=True)
        database = source / "footprints.sqlite"
        target = root / "receiver"
        manifest = read(source_root / "fixture-manifest.json")
        proof_path = target / "footprints-windows-handoff-v2.json"
        old_files = [database, database.with_suffix(".sqlite-wal"), *sorted((source / "Photos").iterdir())]
        old_hashes = {path: sha256(path.read_bytes()).hexdigest() for path in old_files}
        expected_assets = {(x["filename"], x["sha256"], x["size"]) for x in manifest["photos"]}
        expected_ids = {"rhythm:" + v["id"].lower() for v in manifest["visits"]}

        library = Library(target, source)
        result = library.import_legacy()[1]
        assert result["added"] == 4 and result["trainStatus"] == "imported"
        proof = read(proof_path)
        assert set(proof) == {"schemaVersion", "platform", "sourceEvidence", "source", "fingerprint", "visitIds", "assets", "train"}
        assert (proof["schemaVersion"], proof["platform"], proof["sourceEvidence"]) == (2, "windows", "sqlite")
        assert Path(proof["source"]) == database.resolve() and set(proof["visitIds"]) == expected_ids
        assert {(x["name"], x["sha256"], x["size"]) for x in proof["assets"]} == expected_assets
        assert proof["train"] == {
            "sourceSHA256": manifest["sourceTrainSHA256"],
            "receiverBaselineSHA256": manifest["sourceTrainSHA256"],
            "archiveVerified": True, "available": True, "outcome": "seeded",
        }
        reopened = Library(target, source)
        saved = read(reopened.path)
        first_visit = next(row for row in saved["footprints"] if row["id"] == "rhythm:" + manifest["visits"][0]["id"].lower())
        assert first_visit["notes"] == manifest["visits"][0]["note"]
        assert first_visit["legacy"]["tripId"] == manifest["tripId"]
        for name, digest, size in expected_assets:
            assert sha256(reopened.attachment_path({"name": name, "sha256": digest, "size": size}).read_bytes()).hexdigest() == digest
        assert saved["travelTrain"] == manifest["train"]
        assert reopened.verify_legacy_handoff()
        subprocess.run([sys.executable, "-B", "-c",
                        "from pathlib import Path; import sys; from store import Library; "
                        "library=Library(Path(sys.argv[1]), Path(sys.argv[2])); assert library.verify_legacy_handoff()",
                        str(target), str(source)], cwd=receiver / "windows", check=True)

        with patch.object(travel_train, "_cocoa", return_value=manifest["train"]["journey"]["arrivesAt"] + 1):
            reopened.train("arrive")
            arrived = read(reopened.path)["travelTrain"]
            reopened.train("arrive")
        assert arrived["journey"]["completed"] and arrived["cruiseCount"] == manifest["train"]["cruiseCount"] + 1
        assert arrived["materials"] == manifest["train"]["materials"] + manifest["train"]["journey"]["reward"]
        assert read(reopened.path)["travelTrain"] == arrived
        assert reopened.import_legacy()[1]["added"] == 0
        assert read(proof_path)["train"]["outcome"] == "retained"
        assert read(reopened.path)["travelTrain"] == arrived and reopened.verify_legacy_handoff()
        assert {path: sha256(path.read_bytes()).hexdigest() for path in old_files} == old_hashes

        archive_target = root / "archive-receiver"
        older_source = root / "receiver-1.02"
        packed = subprocess.check_output(["git", "-C", str(receiver), "archive", "--format=tar", WINDOWS_102, "windows", "app"])
        with tarfile.open(fileobj=io.BytesIO(packed)) as snapshot:
            snapshot.extractall(older_source, filter="data")
        with TemporaryDirectory(prefix="archive-only-source-", dir=root) as old_temporary:
            archived_original = generate(Path(old_temporary) / "fixture", "windows", with_wal=True)
            subprocess.run([sys.executable, "-B", "-c",
                            "from pathlib import Path; import sys; from store import Library; "
                            "library=Library(Path(sys.argv[1]), Path(sys.argv[2])); assert library.import_legacy()[1]['added'] == 4",
                            str(archive_target), str(archived_original)], cwd=older_source / "windows", check=True)
        assert not archived_original.exists()
        assert (archive_target / "footprints-windows-handoff.json").is_file()
        archive = Library(archive_target, archived_original)
        archive.train()
        assert read(archive.path)["travelTrain"] == manifest["train"]
        assert read(archive_target / proof_path.name)["sourceEvidence"] == "verified-import"
        assert (archive_target / "footprints-windows-handoff.json").is_file()
        refusal(archive)

        # A later edit is confined to the synthetic source. Both old and new
        # trains have advanced, so a new migration must preserve both states.
        with closing(sqlite3.connect(database)) as writer, writer:
            meta, storage = writer.execute("SELECT payload,typeof(payload) FROM items WHERE kind='meta'").fetchone()
            changed = json.loads(meta)
            changed["train"]["materials"] += 1
            value = json_bytes(changed)
            writer.execute("UPDATE items SET payload=? WHERE kind='meta'", (value.decode() if storage == "text" else value,))
        assert reopened.import_legacy()[1]["trainStatus"] == "conflict"
        assert read(reopened.path)["travelTrain"] == arrived and not proof_path.exists()
        with closing(sqlite3.connect(database.as_uri() + "?mode=ro", uri=True)) as db:
            assert json.loads(db.execute("SELECT payload FROM items WHERE kind='meta'").fetchone()[0])["train"] == changed["train"]
        refusal(reopened)
        return {"sourceVisits": 4, "sourcePhotos": 2, "walOnlyRecord": True, "v2Contract": True,
                "newProcessReadback": True, "trainSettledOnce": True, "repeatAdded": 0,
                "archiveOnlyRestored": True, "archiveOnlyCleanupRejected": True,
                "dualProgressConflictPreserved": True, "sourceBytesUnchangedBeforeSyntheticConflict": True}


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("receiver", type=Path, help="GaoXingCheng source checkout")
    args = parser.parse_args()
    print(json.dumps(verify(args.receiver.resolve(strict=True)), indent=2))

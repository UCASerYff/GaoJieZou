#!/usr/bin/env python3
import plistlib
from pathlib import Path
import sys
import tempfile
import unittest
from unittest import mock


ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
from check_macos_bundle import verify_layout, verify_linkage


class BundleRetirementTests(unittest.TestCase):
    def setUp(self):
        temporary = tempfile.TemporaryDirectory(prefix="rhythm-mac-bundle-")
        self.addCleanup(temporary.cleanup)
        self.app = Path(temporary.name) / "搞节奏.app"
        for name in ("Frameworks/Rhythm.framework", "Frameworks/RhythmHealth.framework",
                     "PlugIns/GaoJieZouWidgets.appex", "PlugIns/RhythmHealthWidgets.appex"):
            (self.app / "Contents" / name).mkdir(parents=True)

    def test_current_bundle_and_previous_upgrade_shape(self):
        verify_layout(self.app)
        verify_layout(self.app, allow_legacy=True)
        (self.app / "Contents/Frameworks/RhythmFootprints.framework").mkdir()
        with self.assertRaises(ValueError):
            verify_layout(self.app, allow_legacy=True)
        (self.app / "Contents/PlugIns/RhythmFootprintsWidgets.appex").mkdir()
        verify_layout(self.app, allow_legacy=True)
        with self.assertRaises(ValueError):
            verify_layout(self.app)
        (self.app / "Contents/PlugIns/Foreign.appex").mkdir()
        with self.assertRaises(ValueError):
            verify_layout(self.app, allow_legacy=True)

    def test_stale_framework_link_is_refused_even_without_packaged_component(self):
        with mock.patch("check_macos_bundle.subprocess.check_output", return_value="@rpath/RhythmHealth.framework\n") as inspect:
            verify_linkage(self.app)
        self.assertEqual(inspect.call_count, 5)
        self.assertTrue(any(call.args[0][-1].endswith("GaoJianKangWidgets") for call in inspect.call_args_list))
        with mock.patch("check_macos_bundle.subprocess.check_output", return_value="@rpath/RhythmFootprints.framework/Versions/A/RhythmFootprints\n"):
            with self.assertRaisesRegex(ValueError, "Retired Footprints dependency"):
                verify_linkage(self.app)

    def test_release_scheme_identity_is_independent(self):
        metadata = plistlib.loads((ROOT / "Info.plist").read_bytes())
        self.assertEqual(metadata["CFBundleIdentifier"], "com.gaojiezou.rhythm")
        self.assertEqual((metadata["CFBundleShortVersionString"], metadata["CFBundleVersion"]), ("4.14", "16"))
        schemes = {scheme for entry in metadata["CFBundleURLTypes"] for scheme in entry["CFBundleURLSchemes"]}
        self.assertEqual(schemes, {"gaojiezou", "gaojiankang"})

    def test_archival_backup_sources_are_absent_from_host_build(self):
        build = (ROOT / "scripts/build.sh").read_text(encoding="utf-8")
        host_sources = build.split("HOST_SOURCES=(", 1)[1].split(")", 1)[0]
        self.assertEqual({line.strip() for line in host_sources.splitlines() if line.strip()}, {
            '"$ROOT/Host/AppMain.swift"', '"$ROOT/Host/AppLifecycleLog.swift"',
            '"$ROOT/Host/FocusStatusPresentation.swift"', '"$ROOT/Host/ResidentAppController.swift"',
            '"$ROOT/Host/Settings.swift"',
        })
        self.assertNotIn('"$ROOT/Host/"*.swift', build)


if __name__ == "__main__":
    unittest.main()

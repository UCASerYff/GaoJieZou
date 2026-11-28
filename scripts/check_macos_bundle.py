#!/usr/bin/env python3
"""Check shipped components and restrict the old layout to upgrade input."""

import argparse
from pathlib import Path
import subprocess


FRAMEWORKS = {"Rhythm.framework", "RhythmHealth.framework"}
WIDGETS = {"GaoJieZouWidgets.appex", "RhythmHealthWidgets.appex"}
LEGACY_FRAMEWORK = "RhythmFootprints.framework"
LEGACY_WIDGET = "RhythmFootprintsWidgets.appex"


def require_directory(path: Path) -> None:
    if path.is_symlink() or not path.is_dir():
        raise ValueError(f"Invalid bundle directory: {path}")


def member_names(path: Path) -> set[str]:
    require_directory(path)
    names = set()
    for member in path.iterdir():
        require_directory(member)
        names.add(member.name)
    return names


def verify_layout(app: Path, *, allow_legacy: bool = False) -> None:
    require_directory(app)
    contents = app / "Contents"
    require_directory(contents)
    frameworks = member_names(contents / "Frameworks")
    widgets = member_names(contents / "PlugIns")
    if (frameworks, widgets) == (FRAMEWORKS, WIDGETS):
        return
    if allow_legacy and (frameworks, widgets) == (FRAMEWORKS | {LEGACY_FRAMEWORK}, WIDGETS | {LEGACY_WIDGET}):
        return
    raise ValueError(f"Unexpected bundle components for {app}: frameworks={sorted(frameworks)}, widgets={sorted(widgets)}")


def verify_linkage(app: Path) -> None:
    contents = app / "Contents"
    binaries = (
        "MacOS/GaoJieZou",
        "Frameworks/Rhythm.framework/Versions/A/Rhythm",
        "Frameworks/RhythmHealth.framework/Versions/A/RhythmHealth",
        "PlugIns/GaoJieZouWidgets.appex/Contents/MacOS/GaoJieZouWidgets",
        "PlugIns/RhythmHealthWidgets.appex/Contents/MacOS/GaoJianKangWidgets",
    )
    for name in binaries:
        output = subprocess.check_output(["/usr/bin/xcrun", "otool", "-L", str(contents / name)], text=True)
        if LEGACY_FRAMEWORK in output:
            raise ValueError(f"Retired Footprints dependency remains in {name}")


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("app", type=Path)
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument("--allow-legacy", action="store_true")
    mode.add_argument("--check-linkage", action="store_true")
    args = parser.parse_args()
    try:
        verify_layout(args.app, allow_legacy=args.allow_legacy)
        if args.check_linkage:
            verify_linkage(args.app)
    except (OSError, ValueError, subprocess.CalledProcessError) as error:
        parser.exit(1, f"{error}\n")


if __name__ == "__main__":
    main()

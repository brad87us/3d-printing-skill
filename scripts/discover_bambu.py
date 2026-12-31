# fmt: off
# Preserve the exact docstring (also used as CLI help by some tools).
(
    'List candidate Bambu Studio installations; does not execute '
    'binaries or establish provenance.'
)
# fmt: on

import argparse
import json
import os
from pathlib import Path
import shutil
import sys


EXECUTABLE_NAMES = (
    "bambu-studio",
    "BambuStudio",
    "bambustudio",
    "bambu-studio.exe",
    "BambuStudio.exe",
    "AppRun",
    "BambuStudio.AppImage",
)


def search_roots(extra):
    """Return conventional nonrecursive roots plus explicit caller-supplied folders."""
    roots = [
        Path("/opt/BambuStudio"),
        Path("/opt/bambustudio"),
        Path("/usr/local/bin"),
        Path("/usr/bin"),
        Path.home() / ".local/bin",
        Path.home() / ".local/opt/BambuStudio",
        Path("/Applications/BambuStudio.app/Contents/MacOS"),
        *extra,
    ]
    if sys.platform == "win32":
        roots.extend(
            Path(os.environ[key]) / "Bambu Studio"
            for key in ("ProgramFiles", "LocalAppData")
            if os.environ.get(key)
        )
    return roots


def candidate_paths(roots):
    """Find named local files without invoking an executable."""
    paths = []
    for name in EXECUTABLE_NAMES[:-2]:
        candidate = shutil.which(name)
        if candidate:
            paths.append(Path(candidate))
    for root in roots:
        for directory in (root, root / "bin", root / "squashfs-root"):
            if directory.is_dir():
                paths.extend(
                    directory / name
                    for name in EXECUTABLE_NAMES
                    if (directory / name).is_file()
                )
                paths.extend(directory.glob("BambuStudio*.AppImage"))
    return paths


def profile_candidates(path, resolved):
    """List folders containing the three expected vendor-profile categories."""
    candidates = [
        path.parent / "resources/profiles/BBL",
        path.parent / "usr/share/BambuStudio/resources/profiles/BBL",
        path.parent / "usr/share/bambu-studio/resources/profiles/BBL",
        path.parent / "../Resources/profiles/BBL",
        Path("/usr/share/BambuStudio/resources/profiles/BBL"),
        resolved.parent / "resources/profiles/BBL",
    ]
    return sorted(
        {
            str(folder.resolve())
            for folder in candidates
            if all(
                (folder / kind).is_dir() for kind in ("machine", "process", "filament")
            )
        }
    )


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--root",
        action="append",
        type=Path,
        default=[],
        help="Explicit trusted search directory, not recursive",
    )
    args = parser.parse_args()
    results = {}
    for path in candidate_paths(search_roots(args.root)):
        if not path.is_file():
            continue
        resolved = path.resolve()
        if str(resolved) in results:
            continue
        results[str(resolved)] = {
            "entrypoint": str(path.absolute()),
            "resolved_path": str(resolved),
            "executable": os.access(path, os.X_OK),
            "profile_root_candidates": profile_candidates(path, resolved),
            "provenance_verified": False,
        }

    print(
        json.dumps(
            {
                "status": "CANDIDATES_REQUIRE_PROVENANCE_CHECK"
                if results
                else "NO_CANDIDATES_FOUND",
                "candidates": list(results.values()),
                "next": (
                    "Verify release/provenance and exact version before "
                    "executing; inspect official "
                    "resources; use explicit --root for known prior "
                    "installed locations. "
                    "No download or execution performed."
                ),
            },
            indent=2,
        )
    )


if __name__ == "__main__":
    main()

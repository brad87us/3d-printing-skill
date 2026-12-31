#!/usr/bin/env python3
"""Offline advisory comparison; no network, writes, downloads, or installs."""

import argparse
import json
import re
from pathlib import Path

REPO = "https://github.com/brad87us/3d-printing-skill"
MAX_BYTES = 8192
VERSION = re.compile(
    r"v(0|[1-9][0-9]{0,5})\.(0|[1-9][0-9]{0,5})\.(0|[1-9][0-9]{0,5})(?:-beta\.([1-9][0-9]{0,5}))?"
)
SHA256 = re.compile(r"[a-f0-9]{64}")


def version_key(value):
    if not isinstance(value, str) or not (m := VERSION.fullmatch(value)):
        raise ValueError("unsupported version")
    major, minor, patch, beta = m.groups()
    return (int(major), int(minor), int(patch), beta is None, int(beta or 0))


def _strict_object(pairs):
    obj = {}
    for key, val in pairs:
        if key in obj:
            raise ValueError("duplicate manifest key")
        obj[key] = val
    return obj


def parse_manifest(raw):
    if not isinstance(raw, bytes) or len(raw) > MAX_BYTES:
        raise ValueError("invalid manifest size/type")
    data = json.loads(raw.decode("utf-8"), object_pairs_hook=_strict_object)
    if not isinstance(data, dict) or set(data) != {
        "schema_version",
        "skill",
        "stable",
        "beta",
    }:
        raise ValueError("unsupported manifest fields")
    if (
        type(data["schema_version"]) is not int
        or data["schema_version"] != 1
        or data["skill"] != "3d-printing"
    ):
        raise ValueError("unsupported schema or skill")
    for channel in ("stable", "beta"):
        entry = data[channel]
        if entry is None:
            continue
        if not isinstance(entry, dict) or set(entry) != {"version", "sha256"}:
            raise ValueError("unsupported release fields")
        key = version_key(entry["version"])
        if key[3] != (channel == "stable"):
            raise ValueError("channel/version mismatch")
        if not isinstance(entry["sha256"], str) or not SHA256.fullmatch(
            entry["sha256"]
        ):
            raise ValueError("invalid package digest")
    return data


def compare(raw, installed, channel=None, dismissed=None):
    try:
        if channel == "off":
            return {"status": "DISABLED"}
        current = version_key(installed)
        channel = channel or ("stable" if current[3] else "beta")
        if channel not in ("stable", "beta"):
            raise ValueError("unsupported channel")
        dismissed_key = version_key(dismissed) if dismissed is not None else None
        data = parse_manifest(raw)
        choices = [
            data[c]
            for c in (("stable", "beta") if channel == "beta" else ("stable",))
            if data[c] is not None
        ]
        result = {"installed": installed, "channel": channel}
        if not choices:
            return {**result, "status": "NO_RELEASE"}
        chosen = max(choices, key=lambda entry: version_key(entry["version"]))
        newest = chosen["version"]
        result["available"] = newest
        if version_key(newest) <= current:
            return {**result, "status": "CURRENT_OR_NEWER"}
        if dismissed_key is not None and version_key(newest) <= dismissed_key:
            return {**result, "status": "DISMISSED"}
        return {
            **result,
            "status": "UPDATE_AVAILABLE",
            "release_url": f"{REPO}/releases/tag/{newest}",
            "download_url": (
                f"{REPO}/releases/download/{newest}/3d-printing-{newest}.zip"
            ),
            "sha256": chosen["sha256"],
        }
    except (ValueError, TypeError, UnicodeError, RecursionError):
        return {
            "status": "UNKNOWN",
            "reason": "invalid or unsupported release data/version",
        }


def installed_version():
    text = (Path(__file__).resolve().parents[1] / "SKILL.md").read_text(
        encoding="utf-8"
    )
    match = re.search(r"^Workflow version ([^ ]+) \(", text, re.MULTILINE)
    if not match:
        raise ValueError("installed version unavailable")
    return "v" + match.group(1)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "manifest", nargs="?", type=Path, help="local copy of the exact public JSON"
    )
    parser.add_argument(
        "--installed", help="canonical installed version; default from local SKILL.md"
    )
    parser.add_argument("--channel", choices=("beta", "stable", "off"))
    parser.add_argument("--dismissed", help="canonical dismissed release")
    args = parser.parse_args()
    if args.channel == "off":
        result = {"status": "DISABLED"}
    else:
        try:
            if args.manifest is None or not args.manifest.is_file():
                raise ValueError("manifest unavailable")
            with args.manifest.open("rb") as handle:
                raw = handle.read(MAX_BYTES + 1)
            result = compare(
                raw, args.installed or installed_version(), args.channel, args.dismissed
            )
        except (OSError, ValueError, UnicodeError):
            result = {
                "status": "UNKNOWN",
                "reason": "manifest or installed version unavailable",
            }
    print(json.dumps(result, sort_keys=True))
    return 2 if result["status"] == "UNKNOWN" else 0


if __name__ == "__main__":
    raise SystemExit(main())

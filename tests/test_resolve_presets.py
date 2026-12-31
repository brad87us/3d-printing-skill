"""Synthetic preset fixtures; no vendor files, native slicer or printer."""

import importlib.util
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

SCRIPT = Path(
    os.environ.get(
        "PRESET_TEST_SCRIPT",
        Path(__file__).resolve().parents[1] / "scripts" / "resolve_presets.py",
    )
).resolve()
SPEC = importlib.util.spec_from_file_location("preset_test_target", SCRIPT)
MODULE = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(MODULE)


class PresetTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.root = Path(self.temp.name)
        for kind in ("machine", "process", "filament"):
            (self.root / kind).mkdir()

    def preset(self, kind, name, **values):
        (self.root / kind / f"{name}.json").write_text(
            json.dumps({"name": name, **values})
        )

    def test_inheritance_with_overrides(self):
        self.preset("machine", "parent", a=1, b=2)
        self.preset("machine", "child", inherits="parent", b=3)
        value = MODULE.resolve(self.root / "machine", "child")
        self.assertEqual(value, {"name": "child", "a": 1, "b": 3})

    def test_missing_preset(self):
        with self.assertRaisesRegex(ValueError, "Preset not available"):
            MODULE.resolve(self.root / "machine", "missing")

    def test_cycle_rejected(self):
        self.preset("machine", "first", inherits="second")
        self.preset("machine", "second", inherits="first")
        with self.assertRaisesRegex(ValueError, "Circular inheritance"):
            MODULE.resolve(self.root / "machine", "first")

    def test_traversal_rejected(self):
        for name in ("../parent", "nested/name", r"nested\name"):
            with self.subTest(name=name):
                with self.assertRaisesRegex(ValueError, "Invalid preset name"):
                    MODULE.resolve(self.root / "machine", name)

    def test_mismatched_name(self):
        (self.root / "machine" / "wrong.json").write_text('{"name":"other"}')
        with self.assertRaisesRegex(ValueError, "Name mismatch"):
            MODULE.resolve(self.root / "machine", "wrong")

    def command(self, *filaments):
        out = self.root / "output"
        args = [
            sys.executable,
            str(SCRIPT),
            str(self.root),
            str(out),
            "--machine",
            "m",
            "--process",
            "p",
        ]
        for name in filaments:
            args.extend(["--filament", name])
        result = subprocess.run(args, capture_output=True, text=True)
        return out, result

    def test_cli_multiple_filaments(self):
        self.preset("machine", "m")
        self.preset("process", "p")
        self.preset("filament", "f1")
        self.preset("filament", "f2")
        out, result = self.command("f1", "f2")
        self.assertEqual(result.returncode, 0, result.stderr)
        for file, key, expected in (
            ("machine.json", "printer_settings_id", "m"),
            ("process.json", "print_settings_id", "p"),
            ("filament_1.json", "filament_settings_id", ["f1"]),
            ("filament_2.json", "filament_settings_id", ["f2"]),
        ):
            self.assertEqual(json.loads((out / file).read_text())[key], expected)

    def test_cli_failed_resolution_writes_no_profiles(self):
        self.preset("machine", "m")
        self.preset("process", "p")
        self.preset("filament", "f1")
        out, result = self.command("f1", "missing")
        self.assertNotEqual(result.returncode, 0)
        self.assertEqual(list(out.iterdir()), [])

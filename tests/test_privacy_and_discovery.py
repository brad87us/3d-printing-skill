"""Local synthetic archive and candidate executable tests."""

import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest
import zipfile

SCRIPTS = Path(__file__).resolve().parents[1] / "scripts"
sys.path.insert(0, str(SCRIPTS))
import public_3mf_privacy as privacy  # noqa: E402 - test imports require the local scripts path.


def archive(path, core=None, extra=None):
    if core is None:
        core = (
            '<model><metadata name="DesignerUserId">synthetic-id</metadata>'
            '<metadata name="Copyright">synthetic-credit</metadata></model>'
        )
    with zipfile.ZipFile(path, "w") as z:
        z.writestr("[Content_Types].xml", "<Types/>")
        z.writestr("_rels/.rels", "<Relationships/>")
        z.writestr(privacy.CORE, core)
        z.writestr(
            "Metadata/project_settings.config",
            json.dumps({"email": "fixture@example.invalid"}),
        )
        z.writestr("Metadata/model_settings.config", "<config/>")
        for name, content in extra or []:
            z.writestr(name, content)


class PrivacyTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.root = Path(self.temp.name)
        self.source = self.root / "source.3mf"
        archive(self.source)

    def test_scan_does_not_print_identity_values(self):
        with zipfile.ZipFile(self.source) as z:
            result = privacy.scan(z)
        report = json.dumps(result)
        self.assertNotIn("synthetic-id", report)
        self.assertNotIn("synthetic-credit", report)
        self.assertNotIn("fixture@example.invalid", report)
        self.assertEqual(result["status"], "REVIEW_REQUIRED")

    def test_sanitize_preserves_original_and_credit(self):
        original = self.source.read_bytes()
        output = self.root / "sanitized.3mf"
        result = privacy.sanitize(self.source, output)
        self.assertEqual(self.source.read_bytes(), original)
        self.assertEqual(result["changed_members"], [privacy.CORE])
        with zipfile.ZipFile(self.source) as before, zipfile.ZipFile(output) as after:
            for name in before.namelist():
                if name != privacy.CORE:
                    self.assertEqual(before.read(name), after.read(name))
            core = after.read(privacy.CORE)
            self.assertNotIn(b"synthetic-id", core)
            self.assertIn(b"synthetic-credit", core)

    def test_output_already_exists_not_overwritten(self):
        output = self.root / "existing.3mf"
        output.write_bytes(b"fixture")
        with self.assertRaises(ValueError):
            privacy.sanitize(self.source, output)
        self.assertEqual(output.read_bytes(), b"fixture")

    def test_invalid_path_rejected(self):
        archive(self.source, extra=[("../outside.txt", "fixture")])
        with zipfile.ZipFile(self.source) as z:
            with self.assertRaises(ValueError):
                privacy.scan(z)

    def test_duplicate_id_rejected(self):
        archive(
            self.source,
            core=(
                '<model><metadata name="DesignerUserId">a</metadata>'
                '<metadata name="DesignerUserId">b</metadata></model>'
            ),
        )
        with self.assertRaises(ValueError):
            privacy.sanitize(self.source, self.root / "out.3mf")

    def test_arbitrary_sensitive_key_not_echoed(self):
        archive(
            self.source,
            extra=[
                (
                    "Metadata/custom.json",
                    json.dumps({"password_synthetic_private_value": "fixture"}),
                )
            ],
        )
        with zipfile.ZipFile(self.source) as z:
            result = privacy.scan(z)
        self.assertNotIn("synthetic_private_value", json.dumps(result))
        self.assertTrue(result["review_flags"])

    def test_utf16_xml_sanitization_refused(self):
        archive(
            self.source,
            core=(
                '<model><metadata name="DesignerUserId">synthetic-id</metadata></model>'
            ).encode("utf-16"),
        )
        with self.assertRaisesRegex(ValueError, "encoding"):
            privacy.sanitize(self.source, self.root / "out.3mf")

    def test_unknown_binary_marked_unscanned(self):
        archive(self.source, extra=[("Metadata/thumbnail.png", b"fixture")])
        with zipfile.ZipFile(self.source) as z:
            result = privacy.scan(z)
        self.assertTrue(result["unscanned_member_indices"])


class DiscoveryTests(unittest.TestCase):
    def test_candidate_found_without_execution(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            candidate = root / "bambu-studio"
            marker = root / "executed"
            candidate.write_text('#!/bin/sh\ntouch "$(dirname "$0")/executed"\n')
            candidate.chmod(0o700)
            profiles = root / "resources" / "profiles" / "BBL"
            for kind in ("machine", "process", "filament"):
                (profiles / kind).mkdir(parents=True)
            result = subprocess.run(
                [
                    sys.executable,
                    str(SCRIPTS / "discover_bambu.py"),
                    "--root",
                    str(root),
                ],
                capture_output=True,
                text=True,
                timeout=20,
            )
            self.assertEqual(result.returncode, 0, result.stderr)
            rows = json.loads(result.stdout)["candidates"]
            selected = next(
                row for row in rows if row["resolved_path"] == str(candidate.resolve())
            )
            self.assertFalse(selected["provenance_verified"])
            self.assertIn(str(profiles.resolve()), selected["profile_root_candidates"])
            self.assertFalse(marker.exists())


if __name__ == "__main__":
    unittest.main()

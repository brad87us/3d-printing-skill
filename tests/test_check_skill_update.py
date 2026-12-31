import json
import sys
import unittest
from pathlib import Path
import tempfile
import subprocess

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
import check_skill_update as check


def entry(v):
    return {"version": v, "sha256": "a" * 64}


def manifest(stable=None, beta=None):
    return json.dumps(
        {
            "schema_version": 1,
            "skill": "3d-printing",
            "stable": entry(stable) if stable else None,
            "beta": entry(beta) if beta else None,
        }
    ).encode()


class UpdateTests(unittest.TestCase):
    def compare(self, installed, stable=None, beta=None, channel=None, dismissed=None):
        return check.compare(manifest(stable, beta), installed, channel, dismissed)

    def test_numeric_not_lexical(self):
        self.assertEqual(
            self.compare("v0.4.0-beta.9", beta="v0.4.0-beta.10")["status"],
            "UPDATE_AVAILABLE",
        )

    def test_stable_after_beta(self):
        self.assertEqual(
            self.compare("v0.4.0-beta.99", stable="v0.4.0")["available"], "v0.4.0"
        )

    def test_stable_default_excludes_beta(self):
        self.assertEqual(
            self.compare("v0.4.0", stable="v0.4.0", beta="v0.5.0-beta.1")["status"],
            "CURRENT_OR_NEWER",
        )

    def test_beta_default_includes_stable(self):
        self.assertEqual(
            self.compare("v0.4.0-beta.2", stable="v0.5.0", beta="v0.4.0-beta.9")[
                "available"
            ],
            "v0.5.0",
        )

    def test_explicit_beta(self):
        self.assertEqual(
            self.compare("v0.4.0", beta="v0.5.0-beta.1", channel="beta")["status"],
            "UPDATE_AVAILABLE",
        )

    def test_explicit_stable_on_beta(self):
        self.assertEqual(
            self.compare("v0.4.0-beta.2", beta="v0.5.0-beta.1", channel="stable")[
                "status"
            ],
            "NO_RELEASE",
        )

    def test_off(self):
        self.assertEqual(
            check.compare(b"not JSON", "unknown", "off"), {"status": "DISABLED"}
        )

    def test_no_release(self):
        self.assertEqual(self.compare("v0.4.0-beta.2")["status"], "NO_RELEASE")

    def test_no_downgrade(self):
        self.assertEqual(
            self.compare("v1.0.0", stable="v0.9.99")["status"], "CURRENT_OR_NEWER"
        )

    def test_dismissed(self):
        self.assertEqual(
            self.compare(
                "v0.4.0-beta.1", beta="v0.4.0-beta.2", dismissed="v0.4.0-beta.2"
            )["status"],
            "DISMISSED",
        )
        self.assertEqual(
            self.compare(
                "v0.4.0-beta.1", beta="v0.4.0-beta.3", dismissed="v0.4.0-beta.2"
            )["status"],
            "UPDATE_AVAILABLE",
        )

    def test_links_are_constructed(self):
        output = self.compare("v0.4.0-beta.1", beta="v0.4.0-beta.2")
        self.assertEqual(
            output["download_url"],
            "https://github.com/brad87us/3d-printing-skill/releases/download/v0.4.0-beta.2/3d-printing-v0.4.0-beta.2.zip",
        )
        self.assertEqual(
            output["release_url"],
            "https://github.com/brad87us/3d-printing-skill/releases/tag/v0.4.0-beta.2",
        )
        self.assertEqual(output["sha256"], "a" * 64)

    def test_owner_beta2_upgrade_from_corrected_index(self):
        output = self.compare("v0.4.0-beta.2", beta="v0.4.0-beta.3")
        self.assertEqual(output["status"], "UPDATE_AVAILABLE")
        self.assertEqual(
            output["download_url"],
            "https://github.com/brad87us/3d-printing-skill/releases/download/v0.4.0-beta.3/3d-printing-v0.4.0-beta.3.zip",
        )

    def test_bad_inputs(self):
        base = json.loads(manifest(beta="v0.4.0-beta.2"))
        bad = [
            b"",
            b"[]",
            b"\xff",
            b" " * 8193,
            b'{"schema_version":1,"schema_version":1}',
            b"[" * 4096,
        ]
        for field, value in [
            ("schema_version", True),
            ("skill", "other"),
            ("beta", {"version": "v0.4.0-beta.2", "sha256": "bad"}),
            ("stable", entry("v0.4.0-beta.2")),
            ("beta", entry("v0.4.0")),
            ("beta", entry("v0.4.0-beta.02")),
            ("beta", entry("v0.4.0-beta.0")),
            ("beta", entry("v0.4.0-beta.2/../")),
            ("notes", "execute code"),
        ]:
            bad.append(json.dumps({**base, field: value}).encode())
        bad.append(
            json.dumps(
                {**base, "beta": {**base["beta"], "url": "https://attacker.example"}}
            ).encode()
        )
        for raw in bad:
            with self.subTest(raw=raw[:80]):
                self.assertEqual(
                    check.compare(raw, "v0.4.0-beta.1")["status"], "UNKNOWN"
                )

    def test_invalid_installed_or_dismissed(self):
        self.assertEqual(check.compare(manifest(), "v01.0.0")["status"], "UNKNOWN")
        self.assertEqual(
            check.compare(manifest(), "v0.4.0", dismissed="v9999999.0.0")["status"],
            "UNKNOWN",
        )

    def test_cli_off_missing_file_and_live_local_fixture(self):
        script = Path(check.__file__)
        with tempfile.TemporaryDirectory() as tmp:
            missing = Path(tmp) / "missing.json"
            for extra, expected, code in [
                (["--channel", "off"], "DISABLED", 0),
                ([], "UNKNOWN", 2),
            ]:
                p = subprocess.run(
                    [sys.executable, str(script), str(missing), *extra],
                    capture_output=True,
                    text=True,
                )
                self.assertEqual(p.returncode, code)
                self.assertEqual(json.loads(p.stdout)["status"], expected)
            # Exercise local version detection against a genuinely newer fixture.
            local_version = check.installed_version()
            major, minor, patch, is_stable, beta_number = check.version_key(
                local_version
            )
            newer = (
                f"v{major}.{minor}.{patch + 1}"
                if is_stable
                else f"v{major}.{minor}.{patch}-beta.{beta_number + 1}"
            )
            missing.write_bytes(manifest(beta=newer))
            p = subprocess.run(
                [sys.executable, str(script), str(missing)],
                capture_output=True,
                text=True,
            )
            self.assertEqual(p.returncode, 0)
            self.assertEqual(json.loads(p.stdout)["status"], "UPDATE_AVAILABLE")
            self.assertEqual(json.loads(p.stdout)["installed"], local_version)


if __name__ == "__main__":
    unittest.main()

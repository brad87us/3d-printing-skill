# fmt: off
# Preserve the exact docstring (also used as CLI help by some tools).
(
    'Gate tests using synthetic placeholders only; not evidence of '
    'actual physical printing.'
)
# fmt: on

import json
import pathlib
import sys
import tempfile
import unittest
from PIL import Image
from test_native_3mf_compare import fixture, create

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[1] / "scripts"))
import release_preflight as r


class ReleaseTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.p = pathlib.Path(self.tmp.name)
        f = self.p / "synthetic.3mf"
        d = fixture()
        d["Metadata/project_settings.config"] = json.dumps(
            {
                "printer_settings_id": "synthetic",
                "print_settings_id": "synthetic",
                "filament_settings_id": ["synthetic"],
                "curr_bed_type": "synthetic",
            }
        )
        create(f, d)
        photos = []
        for i in range(4):
            n = f"synthetic{i}.png"
            Image.new("RGB", (40, 30), (i, 2, 3)).save(self.p / n)
            photos.append(
                {
                    "file": n,
                    "sha256": r.sha(self.p / n),
                    "role": "cover" if i == 0 else "gallery",
                    "original_capture_id": f"fixture-{i}",
                    "human_confirmed_real_matching_print": True,
                    "image_qa_reviewed": True,
                }
            )
        self.m = {
            "schema_version": "0.3",
            "publication_decision": "prepare_public",
            "platform_evidence_ref": "synthetic",
            "title": "Synthetic",
            "revision": "test",
            "upload_type": "original",
            "license": "synthetic",
            "attestations": {
                k: True
                for k in r.REQUIRED
                + [
                    "uploader_preview_reviewed",
                    "distinct_angles_and_final_revision_manually_reviewed",
                    "photo_upload_constraints_checked",
                ]
            },
            "bom": {"status": "not_applicable", "hardware_confirmed": True},
            "exclusive": {"decision": "not_requested"},
            "model_photos": photos,
            "app_cover_not_provided_reason": "fixture",
            "profiles": [
                {
                    "file": f.name,
                    "sha256": r.sha(f),
                    "physical_tested_file_sha256": r.sha(f),
                    "attestations": {k: True for k in r.PROFILE_FLAGS},
                    "photos": [photos[0]],
                    "privacy_scan_evidence_ref": "synthetic",
                    "privacy_findings_manually_resolved": True,
                }
            ],
        }

    def run_case(self):
        p = self.p / "m.json"
        p.write_text(json.dumps(self.m))
        return r.run(p)

    def test_positive_fixture(self):
        self.assertEqual(
            self.run_case()["status"], "ATTESTATIONS_AND_TESTED_CHECKS_PRESENT"
        )

    def test_unprinted_alternate_profile(self):
        import copy

        p = copy.deepcopy(self.m["profiles"][0])
        p["attestations"]["final_profile_physically_validated"] = False
        self.m["profiles"].append(p)
        self.assertIn(
            "profile 2: final_profile_physically_validated", self.run_case()["blockers"]
        )

    def test_missing_profile_photo(self):
        self.m["profiles"][0]["photos"] = []
        self.assertEqual(self.run_case()["status"], "BLOCKED")

    def test_duplicate_photo(self):
        self.m["model_photos"][1]["original_capture_id"] = self.m["model_photos"][0][
            "original_capture_id"
        ]
        self.assertEqual(self.run_case()["status"], "BLOCKED")

    def test_wrong_hash(self):
        self.m["profiles"][0]["physical_tested_file_sha256"] = "0" * 64
        self.assertEqual(self.run_case()["status"], "BLOCKED")

    def test_bom_double_selected(self):
        self.m["bom"] = {
            "status": "prepared",
            "hardware_confirmed": True,
            "default_selection_reviewed": True,
            "evidence_ref": "synthetic",
            "entries": [
                {
                    "component": "filament",
                    "kind": "required_purchase",
                    "required_quantity": 1,
                    "selected_purchase_quantity": 1,
                    "alternative_group": "spool_refill",
                    "sku": sku,
                }
                for sku in ("a", "b")
            ],
        }
        self.assertEqual(self.run_case()["status"], "BLOCKED")

    def test_multi_profile_and_equivalence(self):
        import copy

        pf = copy.deepcopy(self.m["profiles"][0])
        pf["physical_tested_file_sha256"] = "0" * 64
        pf["equivalence_evidence"] = {
            "original_tested_hash": "0" * 64,
            "public_hash": pf["sha256"],
            "record_ref": "synthetic",
            "geometry_and_print_settings_verified": True,
            "only_authorized_metadata_changes_reviewed": True,
        }
        self.m["profiles"].append(pf)
        self.assertEqual(
            self.run_case()["status"], "ATTESTATIONS_AND_TESTED_CHECKS_PRESENT"
        )
        pf["equivalence_evidence"]["only_authorized_metadata_changes_reviewed"] = False
        self.assertEqual(self.run_case()["status"], "BLOCKED")

    def test_mixed_gate_order(self):
        self.m["schema_version"] = "old"
        self.m["attestations"]["uploader_preview_reviewed"] = False
        self.m["bom"]["hardware_confirmed"] = False
        self.m["exclusive"]["decision"] = "requested"
        self.m["title"] = "x" * 51
        result = self.run_case()
        self.assertEqual(
            result["blockers"],
            [
                "Use schema 0.3; migrate earlier manifest without inventing evidence",
                "Actual hardware/reuse or no hardware not confirmed",
                "Exclusive option requires current terms, permission/"
                "eligibility review and explicit approval",
            ],
        )
        self.assertEqual(
            result["review"],
            [
                "Uploader/editor preview and paste spacing not reviewed",
                "Title exceeds working 50-char target; live limit must be checked",
            ],
        )

    def test_bom_types_and_optional_duplicates(self):
        row = dict(
            component="synthetic",
            kind="required_purchase",
            required_quantity=1,
            selected_purchase_quantity=1,
            sku="fixture",
        )
        self.m["bom"].update(
            status="prepared",
            default_selection_reviewed=True,
            evidence_ref="fixture",
            entries=[row],
        )
        self.assertEqual(
            self.run_case()["status"], "ATTESTATIONS_AND_TESTED_CHECKS_PRESENT"
        )
        for invalid in (True, -1, 1.5):
            with self.subTest(invalid=invalid):
                row["required_quantity"] = invalid
                self.assertEqual(
                    self.run_case()["blockers"],
                    ["BOM row 1: incomplete component/type/unit quantity"],
                )
        row["required_quantity"] = 1
        optional = dict(row, kind="optional_purchase")
        self.m["bom"]["entries"].append(optional)
        self.assertEqual(
            self.run_case()["review"],
            [
                "BOM row 2: optional item default selected without "
                "recorded user choice",
                "BOM row 2: duplicate selected SKU",
            ],
        )

    def test_photo_hash_role_crop_and_missing_file(self):
        photo = self.m["model_photos"][0]
        Image.new("RGB", (30, 30)).save(self.p / photo["file"])
        photo["sha256"] = "0" * 64
        d = self.run_case()
        self.assertIn("model: photo hash missing/mismatched", d["blockers"])
        self.assertIn("model: web cover is not 4:3; verify current crop", d["review"])
        photo["role"] = "gallery"
        photo["file"] = "missing.png"
        d = self.run_case()
        self.assertIn("model: designate exactly one cover photo", d["blockers"])
        self.assertIn("model: missing file: missing.png", d["blockers"])

    def test_profile_review_metadata_thumbnail_and_cache(self):
        pf = self.m["profiles"][0]
        d = fixture()
        d.pop("Metadata/plate_1.png", None)
        d["Metadata/project_settings.config"] = json.dumps(
            {
                "printer_settings_id": "synthetic",
                "print_settings_id": "synthetic",
                "filament_settings_id": ["synthetic"],
                "curr_bed_type": "synthetic",
                "account_id": "synthetic-id",
            }
        )
        d["Metadata/plate_1.gcode"] = b"synthetic"
        path = self.p / pf["file"]
        create(path, d)
        pf["sha256"] = pf["physical_tested_file_sha256"] = r.sha(path)
        pf["privacy_findings_manually_resolved"] = False
        result = self.run_case()
        self.assertEqual(result["status"], "REVIEW")
        self.assertIn(
            "profile 1: cached G-code present; remove/review", result["review"]
        )
        self.assertIn(
            "profile 1: native preview thumbnail missing; desktop review/save required",
            result["review"],
        )
        self.assertIn(
            "profile 1: possible private metadata; review identified fields",
            result["review"],
        )

    def test_cli_pass_review_block_error(self):
        import subprocess

        path = self.p / "m.json"
        for case, status, code in (
            ("pass", "ATTESTATIONS_AND_TESTED_CHECKS_PRESENT", 0),
            ("review", "REVIEW", 3),
            ("block", "BLOCKED", 2),
            ("error", "ERROR", 1),
        ):
            with self.subTest(case=case):
                if case == "review":
                    self.m["attestations"]["uploader_preview_reviewed"] = False
                elif case == "block":
                    self.m["revision"] = None
                elif case == "error":
                    self.m["bom"] = ["invalid"]
                path.write_text(json.dumps(self.m))
                out = subprocess.run(
                    [sys.executable, r.__file__, str(path)],
                    capture_output=True,
                    text=True,
                )
                self.assertEqual(out.returncode, code, out.stdout)
                self.assertEqual(json.loads(out.stdout)["status"], status)
                self.assertEqual(out.stderr, "")

    def test_synthetic_gps_metadata_is_review_only(self):
        photo = self.m["model_photos"][0]
        path = self.p / photo["file"]
        exif = Image.Exif()
        exif[34853] = {1: "N", 2: (0.0, 0.0, 0.0)}
        Image.new("RGB", (40, 30)).save(path, exif=exif)
        photo["sha256"] = r.sha(path)
        d = self.run_case()
        self.assertEqual(d["status"], "REVIEW")
        self.assertEqual(
            d["review"],
            [
                "model: image has GPS metadata",
                "profile 1: image has GPS metadata",
            ],
        )

    def test_malformed_bom_direct_error(self):
        self.m["bom"] = ["malformed"]
        with self.assertRaises(AttributeError):
            self.run_case()

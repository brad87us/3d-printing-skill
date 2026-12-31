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

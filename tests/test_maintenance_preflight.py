"Synthetic offline cases. No live models, accounts, user records, or production writes."

import copy
import hashlib
import importlib.util
import json
from pathlib import Path
import tempfile
import unittest

from PIL import Image

ROOT = Path(__file__).resolve().parents[1]
spec = importlib.util.spec_from_file_location(
    "maintenance", ROOT / "scripts/maintenance_preflight.py"
)
maintenance = importlib.util.module_from_spec(spec)
spec.loader.exec_module(maintenance)


class MaintenanceTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.root = Path(self.temp.name)
        self.path = self.root / "manifest.json"
        self.m = json.loads((ROOT / "assets/maintenance-manifest.json").read_text())
        artifact = self.root / "baseline.bin"
        artifact.write_bytes(b"synthetic bytes; not a real native project")
        self.m.update(
            platform="Example Platform",
            listing_url="https://example.invalid/model/123",
            model_id="123",
            baseline_profile_ids=["p1"],
            intended_profile_ids=["p1"],
            baseline_evidence_ref="synthetic-baseline-record",
            change_set_ref="change-1",
            approved_change_set_ref="change-1",
            changed_fields=["description"],
            approved_fields=["description"],
            platform_evidence_ref="synthetic-rules",
            historical_physical_evidence_ref="synthetic-print-record",
        )
        self.m["attestations"] = {k: True for k in maintenance.FLAGS}
        self.m["production_archives"] = [
            dict(
                profile_id="p1",
                status="retrieved",
                file="baseline.bin",
                sha256=hashlib.sha256(artifact.read_bytes()).hexdigest(),
                evidence_ref="synthetic-archive",
            )
        ]
        self.m["gallery"].update(
            minimum_real_gallery_views_required=3,
            qualifying_distinct_gallery_views=3,
            cover_excluded_from_gallery_count=True,
            evidence_ref="synthetic-gallery",
        )
        self.m["bom"].update(decision="preserved", monetization_changed=False)

    def run_case(self, m=None):
        self.path.write_text(json.dumps(self.m if m is None else m))
        return maintenance.run(self.path)

    def blocked(self, fragment):
        result = self.run_case()
        self.assertEqual(result["status"], "BLOCKED")
        self.assertTrue(any(fragment in x for x in result["blockers"]), result)

    def test_listing_only_unchanged_historical_evidence(self):
        self.assertEqual(
            self.run_case()["status"], "ATTESTATIONS_AND_TESTED_CHECKS_PRESENT"
        )

    def test_blank_template_blocked(self):
        self.assertEqual(
            self.run_case(
                json.loads((ROOT / "assets/maintenance-manifest.json").read_text())
            )["status"],
            "BLOCKED",
        )

    def test_missing_binary_review_not_certified(self):
        self.m["production_archives"][0].update(
            status="not_retrieved",
            sha256=None,
            file=None,
            limitation="No authorized download available",
        )
        self.assertEqual(self.run_case()["status"], "REVIEW")

    def test_not_retrieved_cannot_claim_hash(self):
        self.m["production_archives"][0].update(
            status="not_retrieved", limitation="Unavailable"
        )
        self.blocked("unretrieved archive")

    def test_binary_changed(self):
        (self.root / "baseline.bin").write_bytes(b"unexpected")
        self.blocked("SHA-256 mismatch")

    def test_multiple_profiles_require_archive_coverage(self):
        self.m["baseline_profile_ids"].append("p2")
        self.m["intended_profile_ids"].append("p2")
        self.blocked("one archive status record")
        self.m["production_archives"].append(
            dict(
                profile_id="p2",
                status="not_retrieved",
                evidence_ref="synthetic-listing",
                limitation="Not accessible",
            )
        )
        self.assertEqual(self.run_case()["status"], "REVIEW")

    def test_technical_route(self):
        self.m["revision_class"] = "profile_only"
        self.blocked("technical revision")

    def test_profile_change_blocked(self):
        self.m["intended_profile_ids"] = ["p2"]
        self.blocked("IDs differ")

    def test_license_change_blocked_even_if_approved(self):
        self.m["changed_fields"].append("license")
        self.m["approved_fields"].append("license")
        self.blocked("Out-of-scope")

    def test_unapproved_change(self):
        self.m["changed_fields"].append("tags")
        self.blocked("unapproved field")

    def test_change_set_mismatch(self):
        self.m["approved_change_set_ref"] = "change-0"
        self.blocked("Approved change set")

    def test_gallery_legacy_gate(self):
        self.m["gallery"]["qualifying_distinct_gallery_views"] = 1
        self.blocked("Insufficient")

    def photo(self):
        self.m["changed_fields"].append("gallery")
        self.m["approved_fields"].append("gallery")
        p = self.root / "synthetic.png"
        Image.new("RGB", (20, 20), "red").save(p)
        return {
            "file": p.name,
            "sha256": hashlib.sha256(p.read_bytes()).hexdigest(),
            "original_capture_id": "synthetic-capture",
            "matching_print_reviewed": True,
            "rights_verified": True,
            "rights_evidence_ref": "synthetic-permission",
        }

    def test_photo_permission(self):
        p = self.photo()
        p["rights_verified"] = False
        self.m["gallery"]["new_photos"] = [p]
        self.blocked("photo rights")

    def test_duplicate_capture(self):
        p = self.photo()
        self.m["gallery"]["new_photos"] = [p, copy.deepcopy(p)]
        self.blocked("distinct original capture")

    def test_photo_checks_only(self):
        self.m["gallery"]["new_photos"] = [self.photo()]
        self.assertEqual(
            self.run_case()["status"], "ATTESTATIONS_AND_TESTED_CHECKS_PRESENT"
        )

    def test_bom_separate_permissions(self):
        self.m["changed_fields"].append("bom")
        self.m["approved_fields"].append("bom")
        self.m["bom"].update(
            decision="changed",
            actual_items_and_quantities_reviewed=True,
            monetization_changed=True,
            separate_owner_approval_ref="owner",
        )
        self.blocked("upstream_permission_evidence_ref")
        self.m["bom"].update(
            current_terms_ref="terms",
            upstream_permission_evidence_ref="rights",
            eligibility_review_ref="program",
        )
        self.assertEqual(self.run_case()["status"], "REVIEW")

    def test_bom_without_scope(self):
        self.m["bom"].update(
            decision="changed", actual_items_and_quantities_reviewed=True
        )
        self.blocked("change scope disagree")

    def test_visual_preview_gate(self):
        self.m["attestations"]["editor_preview_rendered_reviewed"] = False
        self.blocked("editor_preview_rendered_reviewed")


if __name__ == "__main__":
    unittest.main()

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

    def test_multi_issue_order_and_invalid_scope(self):
        self.m["schema_version"] = "old"
        self.m["baseline_profile_ids"] = ["p1", "p1"]
        self.m["changed_fields"] = None
        self.m["production_archives"][0].update(
            status="not_retrieved", limitation="synthetic absent"
        )
        self.m["gallery"]["qualifying_distinct_gallery_views"] = True
        self.m["bom"].update(decision="changed", monetization_changed=True)
        d = self.run_case()
        self.assertEqual(d["status"], "BLOCKED")
        self.assertEqual(
            d["blockers"][:6],
            [
                "Use schema 0.4-maintenance; do not invent missing evidence",
                "Baseline profile IDs must be nonempty, unique strings",
                "Intended profile IDs differ from baseline",
                "Changed and approved field lists required",
                "Do not claim a retrieved hash/file for an unretrieved archive",
                "Exactly one archive status record per baseline profile is required",
            ],
        )
        self.assertEqual(
            d["review"],
            [
                "Profile p1: production binary equality unverified; "
                "preserve existing file/profile, no binary claim",
                "Verify actual live BOM and creator-support status; payout not proved",
            ],
        )

    def test_gallery_boundary_and_bad_types(self):
        for count in (3, 4):
            with self.subTest(count=count):
                self.m["gallery"]["qualifying_distinct_gallery_views"] = count
                self.assertEqual(
                    self.run_case()["status"], "ATTESTATIONS_AND_TESTED_CHECKS_PRESENT"
                )
        for count in (True, -1, None, "3"):
            with self.subTest(count=count):
                self.m["gallery"]["qualifying_distinct_gallery_views"] = count
                self.blocked("actual count must be recorded")

    def test_duplicate_archive_and_missing_profile_id(self):
        self.m["production_archives"].append(
            copy.deepcopy(self.m["production_archives"][0])
        )
        self.blocked("one archive status record")
        self.m["production_archives"][1]["profile_id"] = None
        self.blocked("requires profile ID")

    def test_photo_without_scope_hash_and_file_errors(self):
        p = self.photo()
        self.m["changed_fields"] = ["description"]
        self.m["gallery"]["new_photos"] = [p]
        self.blocked("without an approved media change")
        self.m["changed_fields"].append("gallery")
        p["sha256"] = "0" * 64
        self.blocked("file hash mismatch")
        p["file"] = "missing.png"
        self.blocked("file cannot be verified")

    def test_archive_provenance_and_missing_file(self):
        a = self.m["production_archives"][0]
        a["evidence_ref"] = None
        a["file"] = "missing.bin"
        d = self.run_case()
        self.assertEqual(
            d["blockers"],
            [
                "Retrieved production file requires provenance and SHA-256",
                "Production archive unavailable for local check",
            ],
        )

    def test_bom_modes_and_monetization_shape(self):
        self.m["bom"].update(decision="not_applicable", monetization_changed=False)
        self.assertEqual(
            self.run_case()["status"], "ATTESTATIONS_AND_TESTED_CHECKS_PRESENT"
        )
        self.m["bom"]["monetization_changed"] = 1
        self.blocked("Record whether monetization changes")
        self.m["bom"].update(decision="preserved", monetization_changed=True)
        self.blocked("Monetization change requires explicit BOM change scope")

    def test_cli_pass_review_block_error(self):
        import subprocess
        import sys

        for case, status, code in (
            ("pass", "ATTESTATIONS_AND_TESTED_CHECKS_PRESENT", 0),
            ("review", "REVIEW", 3),
            ("block", "BLOCKED", 2),
            ("error", "ERROR", 1),
        ):
            with self.subTest(case=case):
                if case == "review":
                    self.m["production_archives"][0].update(
                        status="not_retrieved",
                        sha256=None,
                        file=None,
                        limitation="synthetic",
                    )
                elif case == "block":
                    self.m["changed_fields"] = None
                elif case == "error":
                    self.m["production_archives"] = ["malformed"]
                self.path.write_text(json.dumps(self.m))
                out = subprocess.run(
                    [
                        sys.executable,
                        str(ROOT / "scripts/maintenance_preflight.py"),
                        str(self.path),
                    ],
                    capture_output=True,
                    text=True,
                )
                self.assertEqual(out.returncode, code, out.stdout)
                self.assertEqual(json.loads(out.stdout)["status"], status)
                self.assertEqual(out.stderr, "")

    def test_malformed_gallery_and_archive_direct_error(self):
        self.m["gallery"]["new_photos"] = "invalid"
        self.blocked("New photos must be a list")
        self.m["production_archives"] = ["invalid"]
        with self.assertRaises(AttributeError):
            self.run_case()


if __name__ == "__main__":
    unittest.main()

# fmt: off
# Preserve the exact docstring (also used as CLI help by some tools).
(
    'Offline listing-only maintenance attestation check; never edits '
    'or certifies a listing.'
)
# fmt: on

import argparse
import hashlib
import json
import re
import sys
from pathlib import Path

ALLOWED_FIELDS = {
    "title",
    "description",
    "category",
    "tags",
    "cover",
    "gallery",
    "profile_description",
    "profile_photos",
    "instructions",
    "compatibility",
    "bom",
}
FLAGS = (
    "owner_edit_authorized",
    "current_rules_reviewed",
    "baseline_claims_and_historical_evidence_reviewed",
    "no_new_unverified_claims",
    "files_and_profile_settings_unchanged",
    "license_and_upstream_attribution_unchanged",
    "non_bom_program_enrollment_unchanged",
    "photo_provenance_and_gallery_reviewed",
    "privacy_reviewed",
    "editor_preview_rendered_reviewed",
)


def present(v):
    return isinstance(v, str) and bool(v.strip())


def hash_ok(v):
    return isinstance(v, str) and re.fullmatch(r"[0-9a-fA-F]{64}", v) is not None


def actual_hash(base, name):
    if not present(name):
        raise ValueError("file path missing")
    p = (base / name).resolve()
    h = hashlib.sha256()
    with p.open("rb") as f:
        for chunk in iter(lambda: f.read(1024 * 1024), b""):
            h.update(chunk)
    return h.hexdigest()


def _check_listing_scope(m, blockers):
    if m.get("schema_version") != "0.4-maintenance":
        blockers.append("Use schema 0.4-maintenance; do not invent missing evidence")
    if m.get("revision_class") != "listing_only":
        blockers.append(
            (
                "Listing-only gate cannot authorize a technical revision; "
                "use full release preflight and protected-feature checks"
            )
        )
    for k in (
        "platform",
        "listing_url",
        "model_id",
        "baseline_evidence_ref",
        "change_set_ref",
        "approved_change_set_ref",
        "platform_evidence_ref",
        "historical_physical_evidence_ref",
    ):
        if not present(m.get(k)):
            blockers.append(k + ": missing record")
    if m.get("change_set_ref") != m.get("approved_change_set_ref"):
        blockers.append("Approved change set does not match intended change set")
    for flag in FLAGS:
        if m.get("attestations", {}).get(flag) is not True:
            blockers.append(flag)
    ids, intended = m.get("baseline_profile_ids"), m.get("intended_profile_ids")
    if (
        not isinstance(ids, list)
        or not ids
        or not all(present(i) for i in ids)
        or len(ids) != len(set(ids))
    ):
        blockers.append("Baseline profile IDs must be nonempty, unique strings")
    if (
        not isinstance(intended, list)
        or not all(present(i) for i in intended)
        or not isinstance(ids, list)
        or sorted(map(str, ids)) != sorted(map(str, intended))
    ):
        blockers.append("Intended profile IDs differ from baseline")
    changed, approved = m.get("changed_fields"), m.get("approved_fields")
    if (
        not isinstance(changed, list)
        or not changed
        or not all(present(v) for v in changed)
        or not isinstance(approved, list)
        or not all(present(v) for v in approved)
    ):
        blockers.append("Changed and approved field lists required")
        changed = []
    elif not set(changed) <= ALLOWED_FIELDS or not set(changed) <= set(approved):
        blockers.append(
            (
                "Out-of-scope or unapproved field; no files/license/program "
                "changes through listing-only gate"
            )
        )
    return ids, changed


def _check_archives(m, base, ids, blockers, review, observations):
    archives = m.get("production_archives")
    if not isinstance(archives, list) or not archives:
        blockers.append("Record production archive status for each baseline profile")
        archives = []
    recorded = []
    for a in archives:
        pid = a.get("profile_id")
        if not present(pid):
            blockers.append("Production archive requires profile ID")
            continue
        recorded.append(pid)
        if a.get("status") == "retrieved":
            if not present(a.get("evidence_ref")) or not hash_ok(a.get("sha256")):
                blockers.append(
                    "Retrieved production file requires provenance and SHA-256"
                )
            try:
                h = actual_hash(base, a.get("file"))
                if h != str(a.get("sha256")).lower():
                    blockers.append("Production archive SHA-256 mismatch")
                observations.append({"profile_id": pid, "production_archive_sha256": h})
            except (OSError, ValueError):
                blockers.append("Production archive unavailable for local check")
        elif a.get("status") == "not_retrieved":
            if not present(a.get("limitation")) or not present(a.get("evidence_ref")):
                blockers.append(
                    (
                        "Unretrieved baseline requires observed identity "
                        "evidence and limitation"
                    )
                )
            if a.get("sha256") or a.get("file"):
                blockers.append(
                    "Do not claim a retrieved hash/file for an unretrieved archive"
                )
            review.append(
                (
                    f"Profile {pid}: production binary equality unverified; "
                    "preserve existing file/profile, no binary claim"
                )
            )
        else:
            blockers.append("Production archive status required")
    if not isinstance(ids, list) or sorted(recorded) != sorted(map(str, ids)):
        blockers.append(
            "Exactly one archive status record per baseline profile is required"
        )


def _check_gallery(m, base, changed, blockers):
    g = m.get("gallery") or {}
    minimum, count = (
        g.get("minimum_real_gallery_views_required"),
        g.get("qualifying_distinct_gallery_views"),
    )
    if type(minimum) is not int or minimum < 0 or type(count) is not int or count < 0:
        blockers.append(
            "Current editor/gallery requirements and actual count must be recorded"
        )
    elif count < minimum:
        blockers.append("Insufficient qualifying gallery views")
    if g.get("cover_excluded_from_gallery_count") is not True or not present(
        g.get("evidence_ref")
    ):
        blockers.append(
            "Gallery count must distinguish cover and be supported by evidence"
        )
    seen_ids, seen_hashes = set(), set()
    new = g.get("new_photos", [])
    if not isinstance(new, list):
        blockers.append("New photos must be a list")
        new = []
    if new and not set(changed).intersection({"cover", "gallery", "profile_photos"}):
        blockers.append("New photos supplied without an approved media change")
    for i, p in enumerate(new, 1):
        label = f"New photo {i}"
        cap, h = p.get("original_capture_id"), p.get("sha256")
        if (
            not present(cap)
            or cap in seen_ids
            or not hash_ok(h)
            or str(h).lower() in seen_hashes
        ):
            blockers.append(label + ": distinct original capture and SHA-256 required")
        if present(cap):
            seen_ids.add(cap)
        if hash_ok(h):
            seen_hashes.add(h.lower())
        if (
            p.get("matching_print_reviewed") is not True
            or p.get("rights_verified") is not True
            or not present(p.get("rights_evidence_ref"))
        ):
            blockers.append(
                label
                + (
                    ": matching genuine print and photo rights/permission "
                    "require verified evidence"
                )
            )
        try:
            if actual_hash(base, p.get("file")) != str(h).lower():
                blockers.append(label + ": file hash mismatch")
            from PIL import Image

            with Image.open((base / p["file"]).resolve()) as im:
                im.verify()
        except (OSError, ValueError, ImportError, KeyError, TypeError):
            blockers.append(label + ": file cannot be verified")


def _check_bom(m, changed, blockers, review):
    bom = m.get("bom") or {}
    decision = bom.get("decision")
    if decision not in ("preserved", "changed", "not_applicable"):
        blockers.append("BOM decision missing")
    if ("bom" in changed) != (decision == "changed"):
        blockers.append("BOM decision and change scope disagree")
    if (
        decision == "changed"
        and bom.get("actual_items_and_quantities_reviewed") is not True
    ):
        blockers.append("Changed BOM requires actual item/default quantity review")
    if type(bom.get("monetization_changed")) is not bool:
        blockers.append("Record whether monetization changes")
    if bom.get("monetization_changed") is True:
        if decision != "changed":
            blockers.append("Monetization change requires explicit BOM change scope")
        for field in (
            "separate_owner_approval_ref",
            "current_terms_ref",
            "upstream_permission_evidence_ref",
            "eligibility_review_ref",
        ):
            if not present(bom.get(field)):
                blockers.append("Monetization change: " + field + " missing")
        review.append(
            "Verify actual live BOM and creator-support status; payout not proved"
        )


def run(manifest):
    m = json.loads(manifest.read_text())
    base = manifest.resolve().parent
    blockers, review, observations = [], [], []
    ids, changed = _check_listing_scope(m, blockers)
    _check_archives(m, base, ids, blockers, review, observations)
    _check_gallery(m, base, changed, blockers)
    _check_bom(m, changed, blockers, review)
    status = (
        "BLOCKED"
        if blockers
        else "REVIEW"
        if review
        else "ATTESTATIONS_AND_TESTED_CHECKS_PRESENT"
    )
    return {
        "status": status,
        "blockers": blockers,
        "review": review,
        "observations": observations,
        "limitations": (
            "Listing-only pre-submission check. No independent proof of "
            "rights, owner authority, genuine photos, historical fit, "
            "binary preservation on server, current platform rules, actual "
            "public display or payout. No public action or release approval."
        ),
    }


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("manifest", type=Path)
    args = parser.parse_args()
    try:
        result = run(args.manifest)
        print(json.dumps(result, indent=2))
        sys.exit(
            {"BLOCKED": 2, "REVIEW": 3, "ATTESTATIONS_AND_TESTED_CHECKS_PRESENT": 0}[
                result["status"]
            ]
        )
    except Exception as exc:
        print(json.dumps({"status": "ERROR", "error_type": type(exc).__name__}))
        sys.exit(1)

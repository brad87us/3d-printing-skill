"""Prototype local release preflight. Never uploads, edits, or certifies files."""

import argparse
import hashlib
import json
import math
import re
import sys
import zipfile
import xml.etree.ElementTree as ET
from pathlib import Path, PurePosixPath
from PIL import Image
from public_3mf_privacy import scan

REQUIRED = [
    "user_ready_to_share",
    "current_platform_rules_reviewed",
    "rights_verified",
    "license_user_approved",
    "listing_user_approved",
    "final_model_physically_validated",
    "photo_content_reviewed",
    "private_data_reviewed",
    "public_metadata_scan_reviewed",
]
PROFILE_FLAGS = [
    "final_profile_physically_validated",
    "exact_profile_resliced",
    "desktop_visual_reviewed",
    "warnings_reviewed",
    "profile_photo_content_reviewed",
    "print_affecting_settings_verified",
]
KEY_PATTERN = re.compile(
    r"(password|access.?token|api.?key|wifi|serial.?number|device.?id|account.?id|user.?id|hostname|ip.?address)",
    re.I,
)
PATH_PATTERN = re.compile(r"(^[A-Za-z]:[\\/]|^/home/|^/Users/|^/workspace/|^\\\\)")


def sha(p):
    h = hashlib.sha256()
    with p.open("rb") as f:
        for block in iter(lambda: f.read(1024 * 1024), b""):
            h.update(block)
    return h.hexdigest()


def inspect_photo(p):
    with Image.open(p) as im:
        im.verify()
    with Image.open(p) as im:
        exif = im.getexif()
        return {
            "format": im.format,
            "size_px": list(im.size),
            "gps_metadata_present": 34853 in exif,
        }


def inspect_native(p):
    with zipfile.ZipFile(p) as z:
        names = z.namelist()
        if len(names) != len(set(names)):
            raise ValueError("duplicate members")
        if any(
            PurePosixPath(n).is_absolute()
            or ".." in PurePosixPath(n).parts
            or "\\" in n
            for n in names
        ):
            raise ValueError("unsafe member path")
        if sum(i.file_size for i in z.infolist()) > 512 * 1024 * 1024:
            raise ValueError("prototype package size limit exceeded")
        bad = z.testzip()
        if bad:
            raise ValueError("CRC failure")
        required = {
            "[Content_Types].xml",
            "_rels/.rels",
            "3D/3dmodel.model",
            "Metadata/project_settings.config",
            "Metadata/model_settings.config",
        }
        if not required <= set(names):
            raise ValueError("expected native Bambu project parts missing")
        d = json.loads(z.read("Metadata/project_settings.config"))
        root = ET.fromstring(z.read("3D/3dmodel.model"))
        r = ET.fromstring(z.read("Metadata/model_settings.config"))
        flags = []
        for k, v in d.items():
            if KEY_PATTERN.search(k) and v not in (None, "", [], {}, "0", 0, False):
                flags.append("project_settings:" + k)
            if isinstance(v, str) and PATH_PATTERN.search(v):
                flags.append("project_settings:path:" + k)
        for m in root.findall("./{*}metadata"):
            k = m.get("name", "")
            v = m.text or ""
            if KEY_PATTERN.search(k) and v:
                flags.append("core_metadata:" + k)
        for m in r.findall(".//metadata"):
            k = m.get("key", "")
            v = m.get("value", "")
            if (KEY_PATTERN.search(k) and v) or PATH_PATTERN.search(v):
                flags.append("model_settings:" + k)
        return {
            "printer": d.get("printer_settings_id"),
            "process": d.get("print_settings_id"),
            "filaments": d.get("filament_settings_id"),
            "bed_type": d.get("curr_bed_type"),
            "plate_count": len(r.findall("plate")),
            "thumbnail_members": [
                n for n in names if "Metadata/" in n and n.lower().endswith(".png")
            ],
            "cached_gcode_members": [
                n for n in names if n.lower().endswith((".gcode", ".gcode.3mf"))
            ],
            "metadata_review_flags": sorted(set(flags)),
        }


def _check_bom(m, blockers, review):
    bom = m.get("bom") or {}
    if bom.get("hardware_confirmed") is not True:
        blockers.append("Actual hardware/reuse or no hardware not confirmed")
    status = bom.get("status")
    if status not in ("not_applicable", "omitted_by_choice", "prepared"):
        blockers.append("BOM decision missing")
    if status == "prepared":
        if not bom.get("entries"):
            blockers.append("Prepared BOM has no entries")
        if bom.get("default_selection_reviewed") is not True or not bom.get(
            "evidence_ref"
        ):
            review.append("BOM preview/default quantities not verified")
        groups = {}
        skus = set()

        def count(v):
            return type(v) is int and v >= 0

        for i, e in enumerate(bom.get("entries", []), 1):
            label = f"BOM row {i}"
            kind = e.get("kind")
            qty = e.get("required_quantity")
            selected = e.get("selected_purchase_quantity")
            if (
                not e.get("component")
                or kind
                not in ("printed", "reused", "required_purchase", "optional_purchase")
                or not count(qty)
                or not count(selected)
            ):
                blockers.append(label + ": incomplete component/type/unit quantity")
                continue
            if kind in ("printed", "reused") and selected:
                blockers.append(
                    label + ": printed/reused hardware should not require new purchase"
                )
            if kind == "required_purchase" and qty < 1:
                blockers.append(label + ": required item quantity missing")
            if (
                kind == "optional_purchase"
                and selected
                and not e.get("user_selected_optional")
            ):
                review.append(
                    label
                    + ": optional item default selected without recorded user choice"
                )
            group = e.get("alternative_group")
            if group and selected:
                groups[group] = groups.get(group, 0) + 1
            if e.get("sku") and selected:
                if e["sku"] in skus:
                    review.append(label + ": duplicate selected SKU")
                skus.add(e["sku"])
            for k in ("consumed_g", "package_g"):
                v = e.get(k)
                if v is not None and (
                    type(v) not in (int, float) or not math.isfinite(v) or v < 0
                ):
                    blockers.append(label + ": invalid " + k)
            if e.get("package_g") is not None and not e.get("sku"):
                review.append(label + ": package without specific SKU")
        if any(n > 1 for n in groups.values()):
            blockers.append(
                (
                    "BOM selects multiple alternatives in same group; "
                    "choose one or correct actual requirements"
                )
            )
    elif bom.get("entries"):
        review.append("BOM entries supplied despite omitted/not-applicable decision")


def _check_exclusive(m, blockers):
    ex = m.get("exclusive") or {}
    if ex.get("decision") not in ("not_requested", "requested"):
        blockers.append("Exclusive program decision missing")
    if ex.get("decision") == "requested" and (
        ex.get("user_approved") is not True
        or ex.get("current_terms_and_eligibility_reviewed") is not True
        or ex.get("license_permissions_reviewed") is not True
        or not ex.get("evidence_ref")
    ):
        blockers.append(
            (
                "Exclusive option requires current terms, permission/"
                "eligibility review and explicit approval"
            )
        )


def _check_model_photos(m, photos, blockers, review):
    model_photos = m.get("model_photos", [])
    # Conservative skill policy: four distinct captures, including cover, from actual
    # release print.
    if len(model_photos) < 4:
        blockers.append(
            (
                "model: real cover plus three distinct additional "
                "actual-print photos required by skill"
            )
        )
    if sum(x.get("role") == "cover" for x in model_photos) != 1:
        blockers.append("model: designate exactly one cover photo")
    if sum(x.get("role") == "gallery" for x in model_photos) < 3:
        blockers.append("model: at least three additional gallery angles required")
    ids = [x.get("original_capture_id") for x in model_photos]
    hashes = [x.get("sha256") for x in model_photos]
    if len(model_photos) >= 4 and (
        any(not x for x in ids)
        or len(set(ids)) != len(ids)
        or any(not x for x in hashes)
        or len(set(hashes)) != len(hashes)
    ):
        blockers.append(
            (
                "model: photos must map to distinct original captures and "
                "unique file hashes"
            )
        )
    if (
        m.get("attestations", {}).get(
            "distinct_angles_and_final_revision_manually_reviewed"
        )
        is not True
    ):
        blockers.append("model: distinct angles/revision not manually reviewed")
    if m.get("attestations", {}).get("photo_upload_constraints_checked") is not True:
        blockers.append(
            "model: current image upload dimensions/format/size/crop not checked"
        )
    photos(model_photos, "model")
    if m.get("app_cover"):
        if m["app_cover"].get("role") != "app_cover":
            blockers.append(
                "App cover must use app_cover role outside distinct gallery count"
            )
        photos([m["app_cover"]], "app cover")
    elif not m.get("app_cover_not_provided_reason"):
        review.append("Optional app cover not prepared; explain or provide")


def _check_profiles(m, resolve, photos, blockers, review, results):
    if not m.get("profiles"):
        blockers.append("no tested profile")
    for i, pf in enumerate(m.get("profiles", []), 1):
        label = f"profile {i}"
        for f in PROFILE_FLAGS:
            if pf.get("attestations", {}).get(f) is not True:
                blockers.append(label + ": " + f)
        photos(pf.get("photos", []), label)
        try:
            path = resolve(pf["file"])
            h = sha(path)
            if pf.get("sha256") != h:
                blockers.append(label + ": file hash missing/mismatch")
            if pf.get("physical_tested_file_sha256") != h:
                eq = pf.get("equivalence_evidence") or {}
                if (
                    not pf.get("physical_tested_file_sha256")
                    or eq.get("original_tested_hash")
                    != pf.get("physical_tested_file_sha256")
                    or eq.get("public_hash") != h
                    or not eq.get("record_ref")
                    or eq.get("geometry_and_print_settings_verified") is not True
                    or eq.get("only_authorized_metadata_changes_reviewed") is not True
                ):
                    blockers.append(
                        label
                        + (
                            ": no physical-evidence binding to exact file "
                            "or documented metadata-only equivalence"
                        )
                    )
            data = inspect_native(path)
            if not all(
                data.get(k)
                for k in ["printer", "process", "filaments", "bed_type", "plate_count"]
            ):
                blockers.append(label + ": required configuration missing")
            if data["cached_gcode_members"]:
                review.append(label + ": cached G-code present; remove/review")
            if not data["thumbnail_members"]:
                review.append(
                    label
                    + ": native preview thumbnail missing; desktop review/save required"
                )
            privacy_resolved = pf.get(
                "privacy_findings_manually_resolved"
            ) is True and bool(pf.get("privacy_scan_evidence_ref"))
            if data["metadata_review_flags"] and not privacy_resolved:
                review.append(
                    label + ": possible private metadata; review identified fields"
                )
            with zipfile.ZipFile(path) as z:
                privacy = scan(z)
            if (
                privacy["review_flags"] or privacy["unscanned_member_indices"]
            ) and not privacy_resolved:
                review.append(
                    label
                    + (
                        ": privacy scan has fields or unscanned members "
                        "requiring manual review; see counts"
                    )
                )
            results.append(
                {
                    "profile": path.name,
                    "sha256": h,
                    "privacy_findings_resolution_attested": privacy_resolved,
                    "privacy_review_flag_count": len(privacy["review_flags"]),
                    "privacy_unscanned_member_count": len(
                        privacy["unscanned_member_indices"]
                    ),
                    **data,
                }
            )
        except Exception as e:
            blockers.append(label + ": " + str(e))


def run(manifest):
    m = json.loads(manifest.read_text())
    root = manifest.resolve().parent
    blockers = []
    review = []
    results = []

    def resolve(f):
        p = (root / f).resolve()
        if not p.is_file():
            raise ValueError("missing file: " + str(f))
        return p

    def photos(entries, kind):
        if not entries:
            blockers.append(kind + ": matching real print photo not supplied")
        for entry in entries:
            try:
                p = resolve(entry["file"])
                result = inspect_photo(p)
                if entry.get("sha256") != sha(p):
                    blockers.append(kind + ": photo hash missing/mismatched")
                if entry.get("human_confirmed_real_matching_print") is not True:
                    blockers.append(kind + ": real matching print not attested")
                if entry.get("image_qa_reviewed") is not True:
                    blockers.append(kind + ": image QA not reviewed")
                if not entry.get("original_capture_id"):
                    blockers.append(kind + ": original capture reference missing")
                if result["gps_metadata_present"]:
                    review.append(kind + ": image has GPS metadata")
                ratio = entry.get("role")
                w, h = result["size_px"]
                if ratio == "cover" and w * 3 != h * 4:
                    review.append(kind + ": web cover is not 4:3; verify current crop")
                if ratio == "app_cover" and w * 4 != h * 3:
                    review.append(kind + ": app cover is not 3:4; verify current crop")
                results.append({"photo": p.name, **result})
            except Exception as e:
                blockers.append(kind + ": " + str(e))

    if m.get("schema_version") != "0.3":
        blockers.append(
            "Use schema 0.3; migrate earlier manifest without inventing evidence"
        )
    if m.get("publication_decision") != "prepare_public":
        blockers.append("Affirmative publication preparation decision missing")
    if not m.get("platform_evidence_ref"):
        blockers.append("Current platform rules/form evidence reference missing")
    if m.get("attestations", {}).get("uploader_preview_reviewed") is not True:
        review.append("Uploader/editor preview and paste spacing not reviewed")
    _check_bom(m, blockers, review)
    _check_exclusive(m, blockers)
    for flag in REQUIRED:
        if m.get("attestations", {}).get(flag) is not True:
            blockers.append(flag)
    if not m.get("revision"):
        blockers.append("revision missing")
    if not m.get("license"):
        blockers.append("license missing")
    if not m.get("upload_type"):
        blockers.append("upload type missing")
    if m.get("upload_type") not in ("original", "remix", "profile_only"):
        blockers.append("upload type not recognized")
    if m.get("upload_type") in ("remix", "profile_only") and not m.get("source_url"):
        blockers.append("upstream source URL missing")
    if not m.get("title"):
        blockers.append("title missing")
    elif len(m["title"]) > 50:
        review.append(
            "Title exceeds working 50-char target; live limit must be checked"
        )
    _check_model_photos(m, photos, blockers, review)
    _check_profiles(m, resolve, photos, blockers, review, results)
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
        "observations": results,
        "limitations": (
            "Not approval, physical/photo authenticity verification, "
            "license review, full privacy/security audit, slicer validation "
            "or MakerWorld acceptance. Human attestations are required and "
            "not independently proved here."
        ),
    }


if __name__ == "__main__":
    a = argparse.ArgumentParser(description=__doc__)
    a.add_argument("manifest", type=Path)
    x = a.parse_args()
    try:
        d = run(x.manifest)
        print(json.dumps(d, indent=2))
        sys.exit(2 if d["status"] == "BLOCKED" else 3 if d["status"] == "REVIEW" else 0)
    except Exception as e:
        print(json.dumps({"status": "ERROR", "error": str(e)}))
        sys.exit(1)

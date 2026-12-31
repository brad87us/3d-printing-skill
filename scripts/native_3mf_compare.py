# fmt: off
# Preserve the exact docstring (also used as CLI help by some tools).
(
    'Read-only bounded 3MF archive delta reporter. Not a slicer or '
    'equivalence certification.'
)
# fmt: on

import argparse
from decimal import Decimal
import hashlib
import json
import re
import stat
import zipfile
from pathlib import Path, PurePosixPath
import xml.etree.ElementTree as ET

MAX_MEMBERS = 2048
MAX_MEMBER = 64 * 1024 * 1024
MAX_TOTAL = 256 * 1024 * 1024
MAX_ARCHIVE = 256 * 1024 * 1024
MODEL_NS = "http://schemas.microsoft.com/3dmanufacturing/core/2015/02"
MODEL = re.compile(r"3D/(?:Objects/)?[^/]+\.model$")
PLATE_JSON = re.compile(r"Metadata/plate_\d+\.json$")
IMAGE = re.compile(
    r"Metadata/(?:plate(?:_no_light)?_\d+|top_\d+|pick_\d+|thumbnail(?:_small|_middle)?|cover)\.png$"
)
CACHED = re.compile(r"Metadata/plate_\d+\.gcode(?:\.md5)?$")
CUSTOM_CODE = {"Metadata/custom_gcode_per_layer.xml"}
STRUCTURE = {"[Content_Types].xml", "_rels/.rels", "3D/_rels/3dmodel.model.rels"}
CONFIG = {
    "Metadata/project_settings.config",
    "Metadata/model_settings.config",
    "Metadata/slice_info.config",
}
REQUIRED = {
    "[Content_Types].xml",
    "_rels/.rels",
    "3D/3dmodel.model",
    "Metadata/project_settings.config",
    "Metadata/model_settings.config",
}


def digest(b):
    return hashlib.sha256(b).hexdigest()


def file_hash(p):
    if p.stat().st_size > MAX_ARCHIVE:
        raise ValueError("Archive size limit")
    h = hashlib.sha256()
    with p.open("rb") as f:
        for chunk in iter(lambda: f.read(1024 * 1024), b""):
            h.update(chunk)
    return h.hexdigest()


def pairs(items):
    d = {}
    for k, v in items:
        if k in d:
            raise ValueError("Duplicate JSON key")
        d[k] = v
    return d


def reject_constant(_):
    raise ValueError("Non-finite JSON constant")


def typed(v):
    if isinstance(v, Decimal):
        return ["decimal", str(v)]
    if isinstance(v, dict):
        return ["object", [[k, typed(v[k])] for k in sorted(v)]]
    if isinstance(v, list):
        return ["array", [typed(x) for x in v]]
    return [type(v).__name__, v]


def json_bytes(raw):
    value = json.loads(
        raw,
        object_pairs_hook=pairs,
        parse_float=Decimal,
        parse_constant=reject_constant,
    )
    if not isinstance(value, dict):
        raise ValueError("Expected JSON object")
    return json.dumps(typed(value), separators=(",", ":"), allow_nan=False).encode()


def xml_bytes(raw):
    # Require UTF-8 and reject DTD/entities before parsing (including UTF-16 evasion).
    s = raw.decode("utf-8-sig")
    if "\x00" in s or "<!DOCTYPE" in s.upper() or "<!ENTITY" in s.upper():
        raise ValueError("Unsupported XML declaration")
    root = ET.fromstring(s)
    # Preserve element order, all attribute values and meaningful text.
    # Do NOT normalize numerics, remap IDs or transforms.
    if root.tag == "{" + MODEL_NS + "}model":
        if root.find("{" + MODEL_NS + "}resources") is None:
            raise ValueError("Missing model resources")
    return ET.canonicalize(
        xml_data=s, strip_text=False, rewrite_prefixes=False
    ).encode()


def structural_xml(raw):
    # Keep whitespace conservative; unfamiliar formatting may require review.
    s = raw.decode("utf-8-sig")
    if "\x00" in s or "<!DOCTYPE" in s.upper() or "<!ENTITY" in s.upper():
        raise ValueError("Unsupported XML declaration")
    root = ET.fromstring(s)
    # Canonicalization itself preserves meaningful text; formatting-only whitespace
    # deliberately remains reviewable, not silently erased in unknown extensions.
    return root, xml_bytes(raw)


def kind(name):
    if (
        MODEL.fullmatch(name)
        or name in CONFIG
        or PLATE_JSON.fullmatch(name)
        or name in CUSTOM_CODE
    ):
        return "print_relevant"
    if name in STRUCTURE:
        return "package_structure"
    if IMAGE.fullmatch(name):
        return "presentation"
    if CACHED.fullmatch(name):
        return "cached_gcode"
    return "unknown"


def inspect(path):
    h = file_hash(path)
    records = {}
    with zipfile.ZipFile(path) as z:
        infos = z.infolist()
        if len(infos) > MAX_MEMBERS or sum(x.file_size for x in infos) > MAX_TOTAL:
            raise ValueError("Archive resource limit")
        seen = set()
        for i in infos:
            n = i.filename
            pp = PurePosixPath(n.rstrip("/"))
            if (
                not n
                or n.startswith("/")
                or "\\" in n
                or ":" in n
                or any(x in ("", ".", "..") for x in n.rstrip("/").split("/"))
                or str(pp) != n.rstrip("/")
                or i.orig_filename != n
                or n.casefold().rstrip("/") in seen
                or stat.S_ISLNK(i.external_attr >> 16)
                or i.flag_bits & 1
            ):
                raise ValueError("Unsafe, ambiguous or duplicate archive member")
            seen.add(n.casefold().rstrip("/"))
            if i.file_size > MAX_MEMBER:
                raise ValueError("Member size limit")
            if i.is_dir():
                continue
            raw = z.read(i)  # zipfile verifies CRC; never extract an archive.
            k = kind(n)
            canonical = None
            if n == "Metadata/project_settings.config" or PLATE_JSON.fullmatch(n):
                canonical = json_bytes(raw)
            elif (
                MODEL.fullmatch(n) or n in STRUCTURE or n in CUSTOM_CODE or n in CONFIG
            ):
                root, canonical = structural_xml(raw)
                if n == "3D/3dmodel.model" and (
                    root.tag != "{" + MODEL_NS + "}model"
                    or root.find("{" + MODEL_NS + "}build") is None
                ):
                    raise ValueError("Unsupported core 3MF model")
                if n == "Metadata/model_settings.config" and (
                    root.tag != "config"
                    or not root.findall("object")
                    or not root.findall("plate")
                ):
                    raise ValueError("Unsupported Bambu model setting structure")
            rec = {
                "category": k,
                "sha256": digest(raw),
                "canonical_sha256": digest(canonical)
                if canonical is not None
                else None,
            }
            if n == "Metadata/project_settings.config":
                # Hash exact canonical field representations without emitting values.
                fields = json.loads(
                    raw,
                    object_pairs_hook=pairs,
                    parse_float=Decimal,
                    parse_constant=reject_constant,
                )
                rec["field_fingerprints"] = {
                    key: digest(json.dumps(typed(val), separators=(",", ":")).encode())
                    for key, val in fields.items()
                }
            records[n] = rec
    if not REQUIRED.issubset(records):
        raise ValueError("Missing required Bambu native project members")
    return h, records


def compare(before, after):
    ha, a = inspect(before)
    hb, b = inspect(after)
    changes, blockers, review = [], [], []
    for name in sorted(a.keys() | b.keys()):
        x, y = a.get(name), b.get(name)
        k = kind(name)
        if k == "unknown":
            review.append({"member": name, "reason": "unsupported member semantics"})
        if k == "cached_gcode":
            review.append(
                {
                    "member": name,
                    "reason": "cached toolpath present; validate or remove separately",
                }
            )
        if x and y and x["sha256"] == y["sha256"]:
            continue
        if (
            x
            and y
            and x["canonical_sha256"] is not None
            and x["canonical_sha256"] == y["canonical_sha256"]
        ):
            state = "canonical_serialization_only"
        else:
            state = "changed" if x and y else "added" if y else "removed"
        change = {"member": name, "category": k, "state": state}
        if name == "Metadata/project_settings.config" and x and y:
            u, v = x["field_fingerprints"], y["field_fingerprints"]
            changed_keys = [
                key for key in u.keys() | v.keys() if u.get(key) != v.get(key)
            ]
            provenance = {"account_id", "user_id", "designer_id", "author", "designer"}
            # Classification is diagnostic only; never waive a config mismatch.
            change["project_delta_counts"] = {
                "known_provenance_keys": sum(key in provenance for key in changed_keys),
                "other_potentially_print_affecting_or_unknown_keys": sum(
                    key not in provenance for key in changed_keys
                ),
            }
        changes.append(change)
        if state == "canonical_serialization_only":
            continue
        if k in ("print_relevant", "package_structure"):
            blockers.append(name)
        elif k == "presentation":
            review.append(
                {
                    "member": name,
                    "reason": "image content/provenance requires visual review",
                }
            )
        # Unknown and cached entries have already been flagged above.
    if not any(kind(n) == "presentation" for n in b):
        review.append({"reason": "no recognized native thumbnails in candidate"})
    status = (
        "FAIL" if blockers else "REVIEW" if review else "PASS_COMPARED_MEMBERS_ONLY"
    )
    return {
        "status": status,
        "mode": "strict_native_or_distribution_delta",
        "baseline_sha256": ha,
        "candidate_sha256": hb,
        "byte_identical": ha == hb,
        "baseline_member_count": len(a),
        "candidate_member_count": len(b),
        "changes": changes,
        "print_or_structure_deltas": blockers,
        "review_items": review,
        "limitations": [
            (
                "No effective inherited settings, transform composition, "
                "geometry validity, actual support paths or physical fit "
                "certified."
            ),
            (
                "Compared serialized model mesh/transform attributes and "
                "settings; no ID remapping, numeric tolerance or general "
                "canonical equivalence."
            ),
            (
                "No authorized layout/configuration exception: intended "
                "print-affecting changes still fail strict comparison and "
                "require independent expected-delta review."
            ),
            (
                "Thumbnail names/presence do not authenticate rendered "
                "contents; no privacy or license certification."
            ),
        ],
    }


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("baseline", type=Path)
    p.add_argument("candidate", type=Path)
    a = p.parse_args()
    try:
        result = compare(a.baseline, a.candidate)
        print(json.dumps(result, indent=2))
        return {"FAIL": 2, "REVIEW": 3, "PASS_COMPARED_MEMBERS_ONLY": 0}[
            result["status"]
        ]
    except (
        OSError,
        ValueError,
        RuntimeError,
        zipfile.BadZipFile,
        ET.ParseError,
        RecursionError,
    ):
        # Do not print raw metadata values or account strings on errors.
        print(
            json.dumps(
                {
                    "status": "ERROR",
                    "reason": "Invalid, unsupported or resource-limited archive",
                }
            )
        )
        return 1


if __name__ == "__main__":
    raise SystemExit(main())

# fmt: off
# Preserve the exact docstring (also used as CLI help by some tools).
(
    'Read-only native 3MF privacy triage; optional narrowly scoped '
    'metadata-only copy.\n'
    'No values in reports. No guarantees of anonymization, rights '
    'clearance or slicer equivalence.\n'
)
# fmt: on

import argparse
import copy
import hashlib
import json
import os
import re
import stat
import tempfile
import zipfile
from pathlib import Path, PurePosixPath
import xml.etree.ElementTree as ET

MAX = 512 * 1024 * 1024
TEXT_LIMIT = 64 * 1024 * 1024
CORE = "3D/3dmodel.model"
KEY = re.compile(
    r"password|access.?token|api.?key|wifi|serial.?number|device.?id|account.?id|user.?id|hostname|ip.?address|email|author|creator|designer|copyright|license",
    re.I,
)
PATH = re.compile(
    (
        r"(?i)(?:[A-Z]:[\\/](?:Users|Documents and Settings)[\\/]|/(?:home|"
        r"Users|workspace)/|\\\\[^\\]+\\)"
    )
)
EMAIL = re.compile(r"[\w.+-]+@[\w.-]+\.[A-Za-z]{2,}")
TARGET = re.compile(rb'(<metadata\s+name="DesignerUserId"\s*>)([^<]*)(</metadata\s*>)')


def sha(b):
    return hashlib.sha256(b).hexdigest()


def file_sha(p):
    h = hashlib.sha256()
    with p.open("rb") as f:
        for b in iter(lambda: f.read(1024 * 1024), b""):
            h.update(b)
    return h.hexdigest()


# Only fixed field labels can appear in reports. Arbitrary input keys may
# themselves contain sensitive values, even if they look like identifiers.
SAFE_FIELD_LABELS = frozenset(
    {
        "DesignerUserId",
        "Copyright",
        "License",
        "license",
        "author",
        "creator",
        "designer",
        "email",
        "password",
        "access_token",
        "api_key",
        "serial_number",
        "device_id",
        "account_id",
        "user_id",
        "hostname",
        "ip_address",
        "wifi",
        "plater_name",
        "name",
        "source_file",
        "Title",
        "Description",
        "archive_entry_metadata",
        "member_name",
        "archive_comment",
        "metadata",
        "root",
        "value",
    }
)


def safe_key(key):
    return key if key in SAFE_FIELD_LABELS else "[redacted key]"


def nonempty(x):
    return x not in (None, "", [], {}, "0", 0, False)


def xml(raw):
    # Refuse unsupported encodings so byte-level declaration checks remain valid.
    if b"\x00" in raw:
        raise ValueError("Unsupported XML encoding")
    raw.decode("utf-8-sig")
    if b"<!DOCTYPE" in raw.upper() or b"<!ENTITY" in raw.upper():
        raise ValueError("Unsupported XML declaration")
    return ET.fromstring(raw)


def safe_archive(z):
    names = z.namelist()
    if len(names) != len(set(names)):
        raise ValueError("Duplicate archive member name")
    if any(
        PurePosixPath(n).is_absolute()
        or ".." in PurePosixPath(n).parts
        or "\\" in n
        or re.match(r"^[A-Za-z]:", n)
        for n in names
    ):
        raise ValueError("Unsafe member path")
    if any(
        i.flag_bits & 1 or stat.S_ISLNK(i.external_attr >> 16) for i in z.infolist()
    ):
        raise ValueError("Encrypted or symlink archive entry")
    if sum(i.file_size for i in z.infolist()) > MAX:
        raise ValueError("Archive expansion budget exceeded")
    required = {
        "[Content_Types].xml",
        "_rels/.rels",
        CORE,
        "Metadata/project_settings.config",
        "Metadata/model_settings.config",
    }
    if not required <= set(names):
        raise ValueError("Expected native Bambu project parts missing")
    if z.testzip() is not None:
        raise ValueError("Archive CRC failure")
    return names


def scan(z):
    names = safe_archive(z)
    flags = []
    skipped = []

    def flag(n, k, kind):
        # Do not expose actual member names: they may contain personal paths.
        entry = {
            "member_index": names.index(n) if n in names else None,
            "field": safe_key(str(k)),
            "kind": kind,
        }
        if entry not in flags:
            flags.append(entry)

    def inspect_val(n, k, v):
        if isinstance(v, str) and v.strip():
            if PATH.search(v):
                flag(n, k, "possible_private_path")
            if EMAIL.search(v):
                flag(n, k, "possible_email")
        if KEY.search(str(k)) and nonempty(v):
            flag(n, k, "identity_rights_or_sensitive_field_review")
        if str(k) in (
            "plater_name",
            "name",
            "source_file",
            "Title",
            "Description",
        ) and nonempty(v):
            flag(n, k, "user_facing_name_review")

    def walk(n, d, k="root"):
        if isinstance(d, dict):
            for kk, v in d.items():
                inspect_val(n, kk, v)
                walk(n, v, kk)
        elif isinstance(d, list):
            for v in d:
                walk(n, v, k)
        elif isinstance(d, str):
            inspect_val(n, k, d)

    for n in names:
        i = z.getinfo(n)
        if i.comment or i.extra:
            flag(n, "archive_entry_metadata", "archive_comment_or_extra_review")
        if PATH.search(n) or EMAIL.search(n):
            flag(n, "member_name", "possible_private_member_name")
        if n.endswith("/"):
            continue
        if not n.lower().endswith(
            (".json", ".xml", ".model", ".config", ".rels", ".txt")
        ):
            skipped.append(names.index(n))
            continue
        if i.file_size > TEXT_LIMIT:
            skipped.append(names.index(n))
            continue
        raw = z.read(n)
        stripped = raw.lstrip()
        if n.lower().endswith(".json") or stripped.startswith((b"{", b"[")):
            try:
                walk(n, json.loads(raw))
            except (UnicodeDecodeError, json.JSONDecodeError):
                skipped.append(names.index(n))
        elif stripped.startswith(b"<"):
            try:
                for e in xml(raw).iter():
                    local = e.tag.split("}")[-1]
                    if local == "metadata":
                        inspect_val(
                            n,
                            e.get("name", e.get("key", "metadata")),
                            e.get("value", e.text or ""),
                        )
                    for k, v in e.attrib.items():
                        inspect_val(n, k.split("}")[-1], v)
            except (ET.ParseError, ValueError):
                skipped.append(names.index(n))
        else:
            skipped.append(names.index(n))
    if z.comment:
        flag(None, "archive_comment", "archive_comment_or_extra_review")
    return {
        "review_flags": flags,
        "unscanned_member_indices": skipped,
        "cached_gcode_count": sum(
            n.lower().endswith((".gcode", ".gcode.3mf")) for n in names
        ),
        "member_count": len(names),
        "status": "REVIEW_REQUIRED",
    }


def clear_designer_id(raw):
    root = xml(raw)
    matches = [
        e for e in root.findall("./{*}metadata") if e.get("name") == "DesignerUserId"
    ]
    found = list(TARGET.finditer(raw))
    if (
        len(matches) != 1
        or len(found) != 1
        or len(matches[0])
        or not (matches[0].text or "").strip()
    ):
        raise ValueError(
            (
                "Expected exactly one nonempty, supported top-level "
                "DesignerUserId; no automatic rewrite"
            )
        )
    m = found[0]
    # Verify only the selected parsed node changes; preserve all other original XML
    # bytes.
    new = raw[: m.start(2)] + raw[m.end(2) :]
    matches[0].text = None
    if ET.tostring(root) != ET.tostring(xml(new)):
        raise ValueError("Metadata-only XML check failed")
    return new


def sanitize(src, dst):
    if src.resolve() == dst.resolve() or dst.exists():
        raise ValueError("Output must be a new distinct path")
    if dst.suffix.lower() != ".3mf":
        raise ValueError("Output must have .3mf extension")
    before = file_sha(src)
    with zipfile.ZipFile(src) as zin:
        names = safe_archive(zin)
        if any("signature" in n.lower() for n in names):
            raise ValueError("Signed archive: no modification")
        original = zin.read(CORE)
        updated = clear_designer_id(original)
        manifest_before = {i.filename: sha(zin.read(i)) for i in zin.infolist()}
        # Temporary output in destination folder, exclusive final creation. No
        # overwrite.
        fd, tmp = tempfile.mkstemp(dir=dst.parent, suffix=".3mf")
        os.close(fd)
        try:
            with zipfile.ZipFile(tmp, "w") as zout:
                zout.comment = zin.comment
                for info in zin.infolist():
                    zout.writestr(
                        copy.copy(info),
                        updated if info.filename == CORE else zin.read(info),
                    )
            with zipfile.ZipFile(tmp) as z:
                if safe_archive(z) != names:
                    raise ValueError("Member names/order changed")
                after = {n: sha(z.read(n)) for n in names}
                changed = [n for n in names if manifest_before[n] != after[n]]
                if changed != [CORE] or z.read(CORE) != updated:
                    raise ValueError("Unexpected archive content change")
                result = scan(z)
            if file_sha(src) != before:
                raise ValueError("Source changed during processing")
            os.link(tmp, dst)
        finally:
            os.unlink(tmp)
    return {
        **result,
        "input_sha256": before,
        "output_sha256": file_sha(dst),
        "changed_members": [CORE],
        "cleared_fields": ["DesignerUserId"],
        "all_other_member_payloads_byte_identical": True,
        "requires": (
            "Independent reopen and slice of exact output, confirm geometry/"
            "settings/metadata rights and remaining privacy review; no "
            "automatic physical equivalence or publication."
        ),
    }


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("input", type=Path)
    p.add_argument(
        "--clear-designer-user-id-to",
        type=Path,
        help=(
            "Explicitly authorized new public copy; never changes source or "
            "rights/credits"
        ),
    )
    a = p.parse_args()
    try:
        if a.clear_designer_user_id_to:
            r = sanitize(a.input, a.clear_designer_user_id_to)
        else:
            with zipfile.ZipFile(a.input) as z:
                r = scan(z)
            r["input_sha256"] = file_sha(a.input)
        r["limitations"] = (
            "Heuristic text/key review only; encrypted/embedded/private "
            "image data, EXIF, hidden content, arbitrary binary and "
            "G-code semantics not audited. Review actual filenames, "
            "values and photos privately. Never remove required "
            "attribution/license. No upload."
        )
        print(json.dumps(r, indent=2))
        return 3
    except Exception as e:
        # Avoid exposing raw values or filenames from parser exceptions.
        print(
            json.dumps(
                {
                    "status": "ERROR",
                    "error_type": type(e).__name__,
                    "detail": str(e)
                    if type(e) is ValueError and not isinstance(e, json.JSONDecodeError)
                    else "Could not safely process input; inspect privately.",
                }
            )
        )
        return 1


if __name__ == "__main__":
    raise SystemExit(main())

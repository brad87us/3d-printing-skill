"""Summarize a Bambu native input / independent sliced QA result; no printer actions.
Serialized configuration comparisons are not proof of effective toolpaths.
"""

import argparse
import hashlib
import json
import math
import zipfile
import xml.etree.ElementTree as ET
from pathlib import Path

KEYS = (
    "printer_settings_id print_settings_id filament_settings_id "
    "filament_colour curr_bed_type nozzle_diameter layer_height wall_loops "
    "sparse_infill_density sparse_infill_pattern bottom_shell_layers "
    "top_shell_layers enable_support brim_type xy_hole_compensation "
    "xy_contour_compensation elefant_foot_compensation nozzle_temperature"
).split()


def sha(p):
    h = hashlib.sha256()
    with p.open("rb") as f:
        for b in iter(lambda: f.read(1024 * 1024), b""):
            h.update(b)
    return h.hexdigest()


def finite(x):
    return type(x) in (float, int) and math.isfinite(x) and x >= 0


def metadata(el):
    d = {}
    for m in el.findall("metadata"):
        k = m.get("key")
        if k is not None:
            if k in d:
                raise ValueError("Repeated metadata key " + k)
            d[k] = m.get("value")
    return d


def read_native(p):
    with zipfile.ZipFile(p) as z:
        n = z.namelist()
        if len(n) != len(set(n)):
            raise ValueError("Duplicate ZIP members")
        for member in (
            "Metadata/project_settings.config",
            "Metadata/model_settings.config",
        ):
            if z.getinfo(member).file_size > 32 * 1024 * 1024:
                raise ValueError("Metadata size limit")
        settings = json.loads(z.read("Metadata/project_settings.config"))
        raw = z.read("Metadata/model_settings.config")
        if b"<!DOCTYPE" in raw.upper() or b"<!ENTITY" in raw.upper():
            raise ValueError("Unexpected XML declaration")
        root = ET.fromstring(raw)
        objs = {}
        for o in root.findall("object"):
            oid = o.get("id")
            if oid in objs or oid is None:
                raise ValueError("Duplicate/missing object id")
            parts = {}
            for part in o.findall("part"):
                pid = part.get("id")
                if pid in parts or pid is None:
                    raise ValueError("Duplicate/missing part id")
                parts[pid] = {
                    "subtype": part.get("subtype"),
                    "metadata": metadata(part),
                }
            objs[oid] = {"metadata": metadata(o), "parts": parts}
        plates = {}
        for plate in root.findall("plate"):
            md = metadata(plate)
            pid = md.get("plater_id")
            if pid in plates or pid is None:
                raise ValueError("Duplicate/missing plate id")
            plates[pid] = {
                "instances": sorted(
                    (metadata(i).get("object_id"), metadata(i).get("instance_id"))
                    for i in plate.findall("model_instance")
                ),
                "mapping_metadata": {
                    k: v
                    for k, v in md.items()
                    if "filament" in k.lower() or "extruder" in k.lower()
                },
                "configuration_metadata": {
                    k: v
                    for k, v in md.items()
                    if k in KEYS
                    or k in ("bed_type", "plate_type")
                    or "support" in k.lower()
                },
            }
        if not objs or not plates:
            raise ValueError("Missing object/plate metadata")
        return settings, objs, plates


def instance_settings(settings, objs, plates):
    """Report serialized support/bed values on every explicitly mapped instance.
    No precedence or inheritance inferred. Unknown mappings must be reviewed.
    """
    out = []
    for plate, data in sorted(plates.items()):
        seen = set()
        for oid, iid in data["instances"]:
            key = (oid, iid)
            if oid not in objs or iid is None or key in seen:
                raise ValueError("Missing, unknown or duplicate plate instance")
            seen.add(key)
            obj = objs[oid]

            def narrow(d):
                return {
                    k: v
                    for k, v in d.items()
                    if "support" in k.lower()
                    or k in ("curr_bed_type", "bed_type", "plate_type")
                }

            out.append(
                {
                    "plate_id": plate,
                    "object_id": oid,
                    "instance_id": iid,
                    "global_serialized": narrow(settings),
                    "plate_serialized": narrow(data["configuration_metadata"]),
                    "object_serialized": narrow(obj["metadata"]),
                    "part_serialized": {
                        k: narrow(v["metadata"]) for k, v in obj["parts"].items()
                    },
                }
            )
    return out


def diff(a, b):
    return sorted(
        k for k in a.keys() | b.keys() if k not in a or k not in b or a[k] != b[k]
    )


def num(x, label):
    if not finite(x):
        raise ValueError("Missing/invalid " + label)
    return x


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("input", type=Path)
    p.add_argument("sliced", type=Path)
    p.add_argument("result", type=Path)
    p.add_argument(
        "--input-sha256",
        required=True,
        help="Hash recorded immediately before independent slice",
    )
    p.add_argument("--cli-exit-code", type=int, required=True)
    p.add_argument("--expected-plates", nargs="+", type=int, required=True)
    p.add_argument(
        "--expected-settings",
        type=Path,
        help=(
            "Optional JSON mapping of independently intended serialized "
            "project settings"
        ),
    )
    p.add_argument(
        "--expected-instance-settings",
        type=Path,
        help=(
            "Optional independently specified exact list of serialized "
            "per-instance scope observations (not effective settings)"
        ),
    )
    p.add_argument(
        "--log",
        type=Path,
        help=(
            "Optional operational log reference/hash only, never "
            "interpreted as plate warnings"
        ),
    )
    a = p.parse_args()
    try:
        original_hash = sha(a.input)
        sliced_hash = sha(a.sliced)
        if a.input.resolve() == a.sliced.resolve() or original_hash == sliced_hash:
            raise ValueError(
                "Need distinct independently sliced QA output, not the deliverable"
            )
        before, ob, pb = read_native(a.input)
        after, oa, pa = read_native(a.sliced)
        inst_before = instance_settings(before, ob, pb)
        inst_after = instance_settings(after, oa, pa)
        r = json.loads(a.result.read_text())
        fail = []
        review = []
        plates = []
        ids = []
        total_g = 0
        total_sec = 0
        if inst_before != inst_after:
            review.append(
                (
                    "Serialized per-instance support or bed scope changed; "
                    "inspect effective behavior"
                )
            )
        if a.expected_instance_settings:
            intended = json.loads(a.expected_instance_settings.read_text())
            if (
                not isinstance(intended, list)
                or not intended
                or intended != inst_before
                or intended != inst_after
            ):
                fail.append("Expected per-instance scope observations mismatch")
        if any(not x["global_serialized"] for x in inst_before):
            review.append("Missing serialized global support/bed observations")
        if not inst_before:
            review.append("No mapped instances for support/bed scope review")
        for row in inst_before:
            beds = [
                v
                for scope in (
                    "global_serialized",
                    "plate_serialized",
                    "object_serialized",
                )
                for k, v in row[scope].items()
                if k in ("curr_bed_type", "bed_type", "plate_type")
                and v not in (None, "")
            ]
            if len({json.dumps(v, sort_keys=True) for v in beds}) > 1:
                review.append(
                    (
                        f"Plate {row['plate_id']} / object "
                        f"{row['object_id']} / instance {row['instance_id']}:"
                        " conflicting serialized bed fields; verify native "
                        "effective bed"
                    )
                )
        if original_hash != a.input_sha256.lower():
            fail.append("Input hash mismatch")
        if (
            a.cli_exit_code != 0
            or type(r.get("return_code")) is not int
            or r["return_code"] != 0
        ):
            fail.append("CLI or result return code not success")
        if len(a.expected_plates) != len(set(a.expected_plates)) or any(
            i < 1 for i in a.expected_plates
        ):
            raise ValueError("Expected plate IDs must be distinct positive integers")
        for s in r.get("sliced_plates", []):
            pid = s.get("id")
            if type(pid) is not int or pid in ids:
                raise ValueError("Invalid/duplicate sliced plate ID")
            ids.append(pid)
            warning = s.get("warning_message")
            if not isinstance(warning, str) or warning.strip():
                review.append(f"Plate {pid}: warning or warning field unknown")
            t = num(s.get("total_predication"), "total_predication")
            total_sec += t
            fil = []
            fids = set()
            for f in s.get("filaments", []):
                fid = f.get("id")
                if type(fid) is not int or fid < 1 or fid in fids:
                    raise ValueError("Invalid/duplicate filament ID")
                fids.add(fid)
                g = num(f.get("total_used_g"), "total_used_g")
                total_g += g
                fil.append(
                    {
                        "id": fid,
                        "filament_id": f.get("filament_id"),
                        "total_used_g": g,
                        "main_used_g": f.get("main_used_g"),
                    }
                )
            if not fil:
                review.append(f"Plate {pid}: filament totals missing")
            plates.append(
                {
                    "id": pid,
                    "duration_seconds": t,
                    "filaments": fil,
                    "warning_message": warning,
                    "feature_type_times": s.get("feature_type_times"),
                    "objects": s.get("objects"),
                }
            )
        if set(ids) != set(a.expected_plates) or not set(map(str, ids)).issubset(pb):
            fail.append("Expected/input/sliced result plate IDs disagree")
        if pb != pa:
            review.append(
                (
                    "Plate instance, filament-map-mode or selected "
                    "serialized plate configuration metadata changed"
                )
            )
        od = diff(ob, oa)
        if od:
            review.append(
                (
                    "Object/part metadata changed; inspect IDs, overrides, "
                    "transforms and filament assignment"
                )
            )
        changed = diff(before, after)
        critical = [k for k in changed if k in KEYS]
        absent = [k for k in KEYS if k not in before or k not in after]
        if critical:
            fail.append("Core serialized settings changed")
        if absent:
            review.append("Some core serialized settings missing")
        if set(changed) - set(critical):
            review.append("Other serialized settings changed; inspect significance")
        expected = (
            json.loads(a.expected_settings.read_text()) if a.expected_settings else {}
        )
        if not isinstance(expected, dict):
            raise ValueError("Expected settings must be JSON object")
        mismatch = [
            k
            for k, v in expected.items()
            if k not in before or k not in after or before[k] != v or after[k] != v
        ]
        if mismatch:
            fail.append("Independently specified expected settings mismatch")
        if not expected:
            review.append("No independent intended-settings mapping supplied")
        # Explicitly describe association rather than implying result.json proves which
        # file was sliced.
        summary = {
            "status": "FAIL"
            if fail
            else "REVIEW"
            if review
            else "PASS_TESTED_CHECKS_ONLY",
            "input_sha256": original_hash,
            "qa_output_sha256": sliced_hash,
            "result_sha256": sha(a.result),
            "operational_log": {"filename": a.log.name, "sha256": sha(a.log)}
            if a.log
            else None,
            "cli_exit_code": a.cli_exit_code,
            "result_return_code": r.get("return_code"),
            "result_error_string": r.get("error_string"),
            "expected_plate_ids": a.expected_plates,
            "plates": plates,
            "total_print_seconds_sum": total_sec,
            "total_filament_g_sum": total_g,
            "core_serialized_settings": {k: before[k] for k in KEYS if k in before},
            "core_changed_keys": critical,
            "all_changed_setting_keys": changed,
            "missing_core_keys": absent,
            "expected_setting_mismatches": mismatch,
            "changed_object_ids": od,
            "plate_metadata_equal": pb == pa,
            "instance_scope_observations_before": inst_before,
            "instance_scope_observations_after": inst_after,
            "failures": fail,
            "review_items": review,
            "not_checked": [
                (
                    "result provenance depends on caller recording fresh "
                    "isolated invocation; hashes alone do not bind result "
                    "to source"
                ),
                "effective toolpaths or inherited/per-object behavior",
                "geometry or placement beyond listed metadata",
                (
                    "plate reserved zones, collisions, support removal, AMS "
                    "mapping or thumbnail acceptance"
                ),
                "operational log content must be inspected independently",
                "physical validation",
            ],
        }
        print(json.dumps(summary, indent=2, allow_nan=False))
        return 2 if fail else 3 if review else 0
    except Exception as e:
        print(json.dumps({"status": "ERROR", "error": str(e)}))
        return 1


if __name__ == "__main__":
    raise SystemExit(main())

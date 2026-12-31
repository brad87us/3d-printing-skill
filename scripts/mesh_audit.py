"""Read-only prototype: STL and 3MF mesh topology and dimensional inspection.
Not a printability certification. STL requires explicit units. No repairs.
"""

from pathlib import Path
import argparse
import collections
import hashlib
import json
import math
import posixpath
import re
import struct
import zipfile
import xml.etree.ElementTree as ET
import numpy as np

UNITS = {
    "micron": 0.001,
    "millimeter": 1.0,
    "centimeter": 10.0,
    "inch": 25.4,
    "foot": 304.8,
    "meter": 1000.0,
}
MAX_BYTES = 256 * 1024 * 1024
# Conservative prototype limits for recursively instantiated geometry.
MAX_INSTANCES = 10000
MAX_EXPANDED_VERTICES = 2_000_000
MAX_EXPANDED_TRIANGLES = 4_000_000


def parse_xml(raw):
    """Reject unsupported DTD/entity declarations before parsing XML."""
    # This prototype accepts UTF-8 XML only. Reject NUL bytes (including
    # UTF-16/32 encodings) rather than miss a declaration in another encoding.
    if b"\x00" in raw:
        raise ValueError("Unsupported XML encoding")
    raw.decode("utf-8-sig")
    if b"<!DOCTYPE" in raw.upper() or b"<!ENTITY" in raw.upper():
        raise ValueError("Unexpected XML declaration")
    return ET.fromstring(raw)


def stl(path, unit):
    if unit is None:
        raise ValueError("STL has no units; explicitly supply --stl-units.")
    if path.stat().st_size > MAX_BYTES:
        raise ValueError("Input exceeds prototype size limit")
    data = path.read_bytes()
    if len(data) >= 84 and 84 + 50 * struct.unpack_from("<I", data, 80)[0] == len(data):
        dtype = np.dtype(
            [("normal", "<f4", (3,)), ("verts", "<f4", (3, 3)), ("attr", "<u2")]
        )
        verts = np.frombuffer(data, dtype=dtype, offset=84)["verts"].astype(float)
    else:
        s = data.decode("ascii")
        verts = np.array(
            re.findall(r"^\s*vertex\s+(\S+)\s+(\S+)\s+(\S+)\s*$", s, re.M), dtype=float
        )
        verts = verts.reshape(-1, 3, 3)
    points = verts.reshape(-1, 3) * UNITS[unit]
    return [
        {
            "name": path.stem,
            "mesh": points,
            "faces": np.arange(len(points)).reshape(-1, 3),
            "build_item": 1,
        }
    ], {"units": unit, "unit_source": "explicit STL units", "warnings": []}


def local(tag):
    return tag.split("}")[-1]


def attr(el, name, default=None):
    return next((v for k, v in el.attrib.items() if local(k) == name), default)


def transform(s):
    # 3MF serialized row-vector affine matrix: 3 rotation rows plus translation row.
    out = np.eye(4)
    if s:
        a = np.array([float(v) for v in s.split()]).reshape(4, 3)
        out[:, :3] = a
    if not np.isfinite(out).all() or abs(np.linalg.det(out[:3, :3])) < 1e-12:
        raise ValueError("Invalid transform")
    return out


def three_mf(path):
    with zipfile.ZipFile(path) as z:
        names = z.namelist()
        if len(set(names)) != len(names):
            raise ValueError("Duplicate ZIP member names")
        if sum(i.file_size for i in z.infolist()) > MAX_BYTES:
            raise ValueError("Uncompressed package exceeds prototype limit")
        rel = parse_xml(z.read("_rels/.rels"))
        targets = [
            r.get("Target") for r in rel if r.get("Type", "").endswith("/3dmodel")
        ]
        if len(targets) != 1:
            raise ValueError("Expected one primary 3MF model relationship")
        rootname = targets[0].lstrip("/")
        cache = {}
        notices = []

        def get_doc(member):
            if member not in cache:
                raw = z.read(member)
                xml = parse_xml(raw)
                unit = xml.get("unit", "millimeter")
                if unit not in UNITS:
                    raise ValueError("Unknown 3MF unit " + unit)
                objects = xml.findall("./{*}resources/{*}object")
                objs = {obj.get("id"): obj for obj in objects}
                if None in objs or len(objs) != len(objects):
                    raise ValueError("Missing or duplicate 3MF object ID")
                cache[member] = (xml, unit, objs)
            return cache[member]

        root, unit, objs = get_doc(rootname)
        leaves = []
        instance_count = vertex_count = triangle_count = 0

        def visit(member, ident, world, item, trail):
            nonlocal instance_count, vertex_count, triangle_count
            instance_count += 1
            if instance_count > MAX_INSTANCES:
                raise ValueError("Expanded component instance budget exceeded")
            key = (member, ident)
            if key in trail or len(trail) > 64:
                raise ValueError("Cyclic or deeply nested component graph")
            _, u, objects = get_doc(member)
            if u != unit:
                raise ValueError("Mixed model-part units not supported in prototype")
            o = objects[ident]
            mesh = o.find("./{*}mesh")
            comps = o.find("./{*}components")
            if (mesh is None) == (comps is None):
                raise ValueError("Expected mesh XOR components")
            if mesh is not None:
                v = np.array(
                    [
                        [float(p.get(k)) for k in "xyz"]
                        for p in mesh.findall("./{*}vertices/{*}vertex")
                    ]
                )
                f = np.array(
                    [
                        [int(t.get(k)) for k in ("v1", "v2", "v3")]
                        for t in mesh.findall("./{*}triangles/{*}triangle")
                    ]
                )
                if not len(v) or not len(f):
                    raise ValueError("Empty 3MF mesh")
                if not np.isfinite(v).all() or f.min() < 0 or f.max() >= len(v):
                    raise ValueError("Non-finite vertices or invalid face references")
                vertex_count += len(v)
                triangle_count += len(f)
                if (
                    vertex_count > MAX_EXPANDED_VERTICES
                    or triangle_count > MAX_EXPANDED_TRIANGLES
                ):
                    raise ValueError("Expanded mesh geometry budget exceeded")
                transformed = (np.c_[v, np.ones(len(v))] @ world)[:, :3] * UNITS[unit]
                if not np.isfinite(transformed).all():
                    raise ValueError("Non-finite transformed vertices")
                # A reflection flips winding in world coordinates. Correct audit winding
                # only;
                # record reflection so it remains visible. Original bytes unmodified.
                mirrored = np.linalg.det(world[:3, :3]) < 0
                if mirrored:
                    f = f[:, [0, 2, 1]]
                leaves.append(
                    {
                        "name": o.get("name", member + ":" + ident),
                        "mesh": transformed,
                        "faces": f,
                        "build_item": item,
                        "mirrored_transform": bool(mirrored),
                    }
                )
            else:
                for c in comps.findall("./{*}component"):
                    target = attr(c, "path")
                    if target:
                        target = (
                            target.lstrip("/")
                            if target.startswith("/")
                            else posixpath.normpath(
                                posixpath.join(posixpath.dirname(member), target)
                            )
                        )
                    else:
                        target = member
                    visit(
                        target,
                        c.get("objectid"),
                        transform(c.get("transform")) @ world,
                        item,
                        trail + (key,),
                    )

        for i, b in enumerate(root.findall("./{*}build/{*}item"), 1):
            if b.get("printable") == "0":
                notices.append(
                    f"Build item {i} marked non-printable; included in geometry audit"
                )
            member = attr(b, "path", rootname).lstrip("/")
            visit(member, b.get("objectid"), transform(b.get("transform")), i, ())
        if not leaves:
            raise ValueError("No build meshes found")
        if any("Metadata/model_settings.config" == n for n in names):
            notices.append(
                (
                    "Bambu metadata present; build transforms are "
                    "package-global, NOT interpreted as individual physical "
                    "plate placement."
                )
            )
        return leaves, {
            "units": unit,
            "unit_source": "3MF model unit (default millimeter)",
            "warnings": notices,
        }


def audit(m):
    v, f = m["mesh"], m["faces"]
    if (
        v.ndim != 2
        or v.shape[1] != 3
        or f.ndim != 2
        or f.shape[1] != 3
        or not len(v)
        or not len(f)
    ):
        raise ValueError("Invalid vertex/face array")
    if not np.isfinite(v).all() or np.min(f) < 0 or np.max(f) >= len(v):
        raise ValueError("Non-finite vertices or invalid face references")
    # Only exact vertex welding, no proximity merge (does not hide intentional gaps).
    verts, idx = np.unique(v, axis=0, return_inverse=True)
    faces = idx[f]
    used = verts[np.unique(faces)]
    low, high = used.min(axis=0), used.max(axis=0)
    cross = np.cross(
        verts[faces[:, 1]] - verts[faces[:, 0]], verts[faces[:, 2]] - verts[faces[:, 0]]
    )
    degenerate = np.linalg.norm(cross, axis=1) <= 1e-12
    _, counts = np.unique(np.sort(faces, axis=1), axis=0, return_counts=True)
    parent = list(range(len(faces)))

    def find(x):
        while parent[x] != x:
            parent[x] = parent[parent[x]]
            x = parent[x]
        return x

    def union(a, b):
        a, b = find(a), find(b)
        if a != b:
            parent[b] = a

    edges = collections.defaultdict(list)
    incident = collections.defaultdict(set)
    for i, (a, b, c) in enumerate(faces):
        for u in (a, b, c):
            incident[int(u)].add(i)
        for u, w in ((a, b), (b, c), (c, a)):
            u, w = int(u), int(w)
            edges[tuple(sorted((u, w)))].append((i, 1 if u < w else -1))
    boundary = nonmanifold = bad_winding = 0
    # Vertex fan links detect shells touching only at a point.
    links = collections.defaultdict(lambda: collections.defaultdict(set))
    for (a, b), items in edges.items():
        if len(items) == 1:
            boundary += 1
        elif len(items) > 2:
            nonmanifold += 1
        elif items[0][1] == items[1][1]:
            bad_winding += 1
        ids = [i for i, _ in items]
        for i in ids[1:]:
            union(ids[0], i)
            for u in (a, b):
                links[u][ids[0]].add(i)
                links[u][i].add(ids[0])
    split_fans = 0
    for vtx, ids in incident.items():
        unseen = set(ids)
        stack = [unseen.pop()]
        while stack:
            new = links[vtx][stack.pop()] & unseen
            unseen -= new
            stack.extend(new)
        if unseen:
            split_fans += 1
    groups = collections.defaultdict(list)
    for i in range(len(faces)):
        groups[find(i)].append(i)
    shells = []
    for g in groups.values():
        xyz = verts[faces[g]]
        center = xyz.reshape(-1, 3).mean(axis=0)
        xyz = xyz - center
        vol = float(
            np.einsum("ij,ij->i", xyz[:, 0], np.cross(xyz[:, 1], xyz[:, 2])).sum() / 6
        )
        shells.append({"triangles": len(g), "signed_volume_mm3": round(vol, 8)})
    defects = {
        "boundary_edges": boundary,
        "nonmanifold_edges": nonmanifold,
        "inconsistent_winding_edges": bad_winding,
        "split_vertex_fans": split_fans,
        "degenerate_faces": int(degenerate.sum()),
        "duplicate_faces": int((counts - 1).sum()),
    }
    warnings = []
    if len(shells) > 1:
        warnings.append(
            (
                "Multiple edge-connected shells: confirm intentional solids "
                "or enclosed cavities; counts alone do not prove "
                "disconnection of material."
            )
        )
    if any(s["signed_volume_mm3"] <= 0 for s in shells):
        warnings.append(
            (
                "Nonpositive signed shell volume: investigate winding, "
                "enclosed cavity or invalid geometry."
            )
        )
    return {
        **{k: v for k, v in m.items() if k not in ("mesh", "faces")},
        "triangles": len(faces),
        "vertices_exact_welded": len(verts),
        "bounds_mm": [low.tolist(), high.tolist()],
        "extents_mm": (high - low).tolist(),
        "shell_count": len(shells),
        "shells": shells,
        "defects": defects,
        "topology_pass": not any(defects.values()),
        "warnings": warnings,
    }


def run(path, unit=None):
    leaves, meta = (
        stl(path, unit)
        if path.suffix.lower() == ".stl"
        else three_mf(path)
        if path.suffix.lower() == ".3mf"
        else (_ for _ in ()).throw(ValueError("Only STL/3MF supported"))
    )
    return {
        "file": path.name,
        "sha256": hashlib.sha256(path.read_bytes()).hexdigest(),
        **meta,
        "mesh_count": len(leaves),
        "build_item_count": len(set(m["build_item"] for m in leaves)),
        "meshes": [audit(m) for m in leaves],
        "not_checked": [
            "self/inter-mesh intersections",
            "wall thickness",
            "near-coincident vertices",
            "material continuity across shells",
            "fit tolerances",
            "plate-relative placement",
            "slicer settings",
            "physical fit/strength",
        ],
    }


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("file", type=Path)
    p.add_argument("--stl-units", choices=UNITS)
    p.add_argument(
        "--expected-shells",
        type=int,
        help="Expected shell count for a SINGLE mesh only",
    )
    p.add_argument(
        "--expected-extents-mm",
        type=float,
        nargs=3,
        help="Expected XYZ dimensions of a SINGLE mesh",
    )
    p.add_argument("--dimension-tol-mm", type=float, default=0.05)
    args = p.parse_args()
    try:
        r = run(args.file, args.stl_units)
        if not math.isfinite(args.dimension_tol_mm) or args.dimension_tol_mm < 0:
            raise ValueError("Expected finite nonnegative dimension tolerance")
        if args.expected_extents_mm is not None and (
            not np.isfinite(args.expected_extents_mm).all()
            or np.any(np.array(args.expected_extents_mm) < 0)
        ):
            raise ValueError("Expected finite nonnegative dimensions")
        if (
            args.expected_shells is not None or args.expected_extents_mm is not None
        ) and r["mesh_count"] != 1:
            raise ValueError(
                (
                    "Singular expectations require one mesh; use per-part "
                    "checks for assemblies"
                )
            )
        expectation = []
        if args.expected_shells is not None:
            expectation.append(
                {
                    "check": "shell_count",
                    "expected": args.expected_shells,
                    "observed": r["meshes"][0]["shell_count"],
                    "pass": r["meshes"][0]["shell_count"] == args.expected_shells,
                }
            )
        if args.expected_extents_mm is not None:
            actual = r["meshes"][0]["extents_mm"]
            expectation.append(
                {
                    "check": "extents_mm",
                    "expected": args.expected_extents_mm,
                    "observed": actual,
                    "tolerance_mm": args.dimension_tol_mm,
                    "pass": bool(
                        np.all(
                            np.abs(np.array(actual) - args.expected_extents_mm)
                            <= args.dimension_tol_mm
                        )
                    ),
                }
            )
        r["expectations"] = expectation
        fail = not all(m["topology_pass"] for m in r["meshes"]) or any(
            not x["pass"] for x in expectation
        )
        review = any(m["warnings"] for m in r["meshes"]) or any(r["warnings"])
        r["status"] = (
            "FAIL" if fail else "REVIEW" if review else "PASS_TESTED_CHECKS_ONLY"
        )
        print(json.dumps(r, indent=2, allow_nan=False))
        return 2 if fail else 3 if review else 0
    except Exception as e:
        print(json.dumps({"status": "ERROR", "error": str(e)}, indent=2))
        return 1


if __name__ == "__main__":
    raise SystemExit(main())

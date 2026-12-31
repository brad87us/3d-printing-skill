# fmt: off
# Preserve the exact docstring (also used as CLI help by some tools).
(
    'Compare selected STL/3MF mesh leaves: unordered triangle match or'
    ' sampled solid intervals.\n'
    'Read only. Explicit millimeter frame; no scaling/rotation '
    'registration, no fit/strength certification.\n'
)
# fmt: on

import argparse
import hashlib
import itertools
import json
from pathlib import Path
import numpy as np
from scipy.spatial import cKDTree
from scipy.sparse import csr_matrix
from scipy.sparse.csgraph import maximum_bipartite_matching
from mesh_audit import stl, three_mf, audit, UNITS


def load(path, units, index):
    leaves, meta = (
        stl(path, units)
        if path.suffix.lower() == ".stl"
        else three_mf(path)
        if path.suffix.lower() == ".3mf"
        else (_ for _ in ()).throw(ValueError("STL/3MF only"))
    )
    if index is None:
        if len(leaves) != 1:
            raise ValueError(
                (
                    "Multiple mesh leaves: select explicitly with 1-based "
                    "mesh index; compare remaining leaves separately"
                )
            )
        index = 1
    if not 1 <= index <= len(leaves):
        raise ValueError("Invalid mesh index")
    m = leaves[index - 1]
    a = audit(m)
    if not a["topology_pass"]:
        raise ValueError(
            "Selected mesh has topology defects; inspect mesh audit before regression"
        )
    return m["mesh"][m["faces"]], {
        "file": path.name,
        "sha256": hashlib.sha256(path.read_bytes()).hexdigest(),
        "leaf": index,
        "leaf_count": len(leaves),
        "mirrored": m.get("mirrored_transform", False),
        "warnings": meta["warnings"] + a["warnings"],
    }


def _candidate_errors(a, b, candidates):
    """Yield ordered candidate pairs and exact six-permutation distances."""
    perms = list(itertools.permutations(range(3)))
    pairs = ((i, j) for i, ids in enumerate(candidates) for j in ids)
    # Keep the original scalar path for unusual direct-call inputs, dtypes,
    # custom floating-point error handling and extreme coordinates that could
    # overflow the vectorized norm. Normal STL/3MF arrays are float64.
    safe_magnitude = np.sqrt(np.finfo(np.float64).max) / 4
    if not (
        type(a) is np.ndarray
        and type(b) is np.ndarray
        and a.dtype == b.dtype == np.float64
        and a.shape[1:] == b.shape[1:] == (3, 3)
        and np.geterr()
        == {"divide": "warn", "over": "warn", "under": "ignore", "invalid": "warn"}
        and np.max(np.abs(a), initial=0.0) <= safe_magnitude
        and np.max(np.abs(b), initial=0.0) <= safe_magnitude
    ):
        for i, j in pairs:
            err = min(
                float(np.linalg.norm(a[i] - b[j, list(p)], axis=1).max()) for p in perms
            )
            yield i, j, err
        return

    # Limit temporary coordinate arrays to 4096 pairs, independent of the
    # candidate graph size. Preserve pair order for the sparse matching step.
    while block := list(itertools.islice(pairs, 4096)):
        i, j = np.asarray(block).T
        delta = a[i][:, None] - b[j][:, perms]
        distances = np.linalg.norm(delta, axis=-1).max(axis=2).min(axis=1)
        for (row, col), err in zip(block, distances):
            yield row, col, float(err)


def triangles(a, b, tol):
    # Centroid search is necessary, not sufficient. Compare six vertex permutations;
    # find a one-to-one match (not just bidirectional nearest neighbors).
    if len(a) != len(b):
        return {
            "match": False,
            "reason": "triangle count differs",
            "counts": [len(a), len(b)],
        }
    if len(a) > 250000:
        raise ValueError("Triangle limit for this prototype")
    tree = cKDTree(b.mean(axis=1))
    if (
        int(tree.query_ball_point(a.mean(axis=1), tol, return_length=True).sum())
        > 3000000
    ):
        raise ValueError(
            "Too many possible triangle pairs; use smaller tolerance or different tool"
        )
    candidates = tree.query_ball_point(a.mean(axis=1), tol)
    rows = []
    cols = []
    errors = {}
    for i, j, err in _candidate_errors(a, b, candidates):
        if err <= tol:
            rows.append(i)
            cols.append(j)
            errors[i, j] = err
    g = csr_matrix(
        (np.ones(len(rows), dtype=np.int8), (rows, cols)), shape=(len(a), len(b))
    )
    match = maximum_bipartite_matching(g, perm_type="column")
    n = int(np.count_nonzero(match >= 0))
    return {
        "match": n == len(a),
        "matched_triangles": n,
        "triangles": len(a),
        "max_matched_vertex_distance_mm": max(
            (errors[i, int(j)] for i, j in enumerate(match) if j >= 0), default=None
        ),
    }


def intervals(tri, axis, uv, lo, hi):
    # Intersect full solid, then clip intervals to protected region. Refuse edge/vertex
    # or coincident crossings instead of inferring occupancy from ambiguous parity.
    other = [i for i in range(3) if i != axis]
    proj = tri[:, :, other]
    p = proj[:, 0]
    e = proj[:, 1] - p
    f = proj[:, 2] - p
    q = np.array(uv) - p
    d = e[:, 0] * f[:, 1] - e[:, 1] * f[:, 0]
    eps = 1e-9
    # detect rays on projected parallel triangle segments (coplanar/grazing)
    for i in range(3):
        aa = proj[:, i]
        bb = proj[:, (i + 1) % 3]
        edge = bb - aa
        v = np.array(uv) - aa
        length2 = (edge * edge).sum(axis=1)
        t = np.divide(
            (v * edge).sum(axis=1),
            length2,
            out=np.zeros_like(length2),
            where=length2 > 0,
        )
        dist = np.linalg.norm(v - np.clip(t, 0, 1)[:, None] * edge, axis=1)
        if np.any((np.abs(d) < 1e-12) & (dist < eps)):
            return None
    valid = np.abs(d) > 1e-12
    u = np.divide(
        q[:, 0] * f[:, 1] - q[:, 1] * f[:, 0], d, out=np.zeros_like(d), where=valid
    )
    v = np.divide(
        e[:, 0] * q[:, 1] - e[:, 1] * q[:, 0], d, out=np.zeros_like(d), where=valid
    )
    hit = valid & (u >= -eps) & (v >= -eps) & (u + v <= 1 + eps)
    if np.any(hit & ((u < eps) | (v < eps) | (u + v > 1 - eps))):
        return None
    z = np.sort(
        tri[hit, 0, axis]
        + u[hit] * (tri[hit, 1, axis] - tri[hit, 0, axis])
        + v[hit] * (tri[hit, 2, axis] - tri[hit, 0, axis])
    )
    if len(z) % 2 or np.any(np.diff(z) < eps):
        return None
    return [
        [max(float(x), lo), min(float(y), hi)]
        for x, y in z.reshape(-1, 2)
        if min(y, hi) > max(x, lo)
    ]


def region(a, b, axis, bounds, step, tol):
    low = np.array(bounds[:3])
    high = np.array(bounds[3:])
    other = [i for i in range(3) if i != axis]
    if np.any(high <= low) or step <= 0:
        raise ValueError("Positive region extents and sample spacing required")
    counts = np.ceil((high - low) / step)[other]
    if np.prod(counts) > 20000 or np.prod(counts) * (len(a) + len(b)) > 30000000:
        raise ValueError(
            "Sampling budget exceeded; select a smaller region or coarser grid"
        )
    grids = [
        low[i] + (np.arange(int(n)) + 0.4713) * (high[i] - low[i]) / n
        for i, n in zip(other, counts)
    ]
    bad = []
    ambiguous = []
    n_bad = n_amb = n_occupied = n_valid = 0
    maxerr = 0.0
    for uv in itertools.product(*grids):
        x = intervals(a, axis, uv, low[axis], high[axis])
        y = intervals(b, axis, uv, low[axis], high[axis])
        point = list(map(float, uv))
        if x is None or y is None:
            n_amb += 1
            if len(ambiguous) < 20:
                ambiguous.append(point)
            continue
        n_valid += 1
        if x or y:
            n_occupied += 1
        err = (
            float(np.max(np.abs(np.array(x) - np.array(y))))
            if len(x) == len(y) and x
            else 0.0
        )
        maxerr = max(maxerr, err)
        if len(x) != len(y) or err > tol:
            n_bad += 1
            if len(bad) < 20:
                bad.append(
                    {
                        "uv_mm": point,
                        "baseline_intervals_mm": x,
                        "candidate_intervals_mm": y,
                    }
                )
    return {
        "sampled_rays": n_valid + n_amb,
        "valid_rays": n_valid,
        "occupied_rays": n_occupied,
        "mismatch_count": n_bad,
        "ambiguous_count": n_amb,
        "max_equal_count_endpoint_error_mm": maxerr,
        "mismatch_examples": bad,
        "ambiguous_examples_uv_mm": ambiguous,
        "match": n_bad == 0 and n_amb == 0 and n_occupied > 0,
    }


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("baseline", type=Path)
    p.add_argument("candidate", type=Path)
    p.add_argument("--baseline-units", choices=UNITS)
    p.add_argument("--candidate-units", choices=UNITS)
    p.add_argument("--baseline-leaf", type=int)
    p.add_argument("--candidate-leaf", type=int)
    p.add_argument("--tolerance-mm", type=float, required=True)
    align = p.add_mutually_exclusive_group()
    align.add_argument("--normalize-min", action="store_true")
    align.add_argument("--candidate-offset-mm", type=float, nargs=3)
    p.add_argument(
        "--region-mm",
        type=float,
        nargs=6,
        metavar=("XMIN", "YMIN", "ZMIN", "XMAX", "YMAX", "ZMAX"),
    )
    p.add_argument("--axis", choices="xyz")
    p.add_argument("--step-mm", type=float)
    args = p.parse_args()
    try:
        if not np.isfinite(args.tolerance_mm) or args.tolerance_mm <= 0:
            raise ValueError("Positive finite tolerance required")
        a, ma = load(args.baseline, args.baseline_units, args.baseline_leaf)
        b, mb = load(args.candidate, args.candidate_units, args.candidate_leaf)
        if args.normalize_min and args.region_mm:
            raise ValueError(
                (
                    "Protected-region comparison needs shared explicit "
                    "datum; min normalization prohibited"
                )
            )
        t = np.array(args.candidate_offset_mm or [0, 0, 0], dtype=float)
        if args.normalize_min:
            t = a.reshape(-1, 3).min(axis=0) - b.reshape(-1, 3).min(axis=0)
        if not np.isfinite(t).all():
            raise ValueError("Nonfinite offset")
        b = b + t
        review = (
            bool(ma["warnings"] or mb["warnings"])
            or ma["mirrored"] != mb["mirrored"]
            or ma["leaf_count"] != 1
            or mb["leaf_count"] != 1
        )
        if args.region_mm is not None:
            if (
                args.axis is None
                or args.step_mm is None
                or not np.isfinite([*args.region_mm, args.step_mm]).all()
            ):
                raise ValueError("Region requires finite bounds, axis and step")
            r = region(
                a,
                b,
                "xyz".index(args.axis),
                args.region_mm,
                args.step_mm,
                args.tolerance_mm,
            )
            fail = r["mismatch_count"] > 0
            review = review or not r["match"]
            mode = "sampled_region"
        else:
            if args.axis or args.step_mm is not None:
                raise ValueError("Axis and step require region")
            r = triangles(a, b, args.tolerance_mm)
            fail = not r["match"]
            mode = "one_to_one_triangle_match"
        print(
            json.dumps(
                {
                    "status": "FAIL"
                    if fail
                    else "REVIEW"
                    if review
                    else "PASS_TESTED_CHECKS_ONLY",
                    "mode": mode,
                    "baseline": ma,
                    "candidate": mb,
                    "candidate_offset_mm": t.tolist(),
                    "tolerance_mm": args.tolerance_mm,
                    "region_mm": args.region_mm,
                    "axis": args.axis,
                    "max_grid_step_mm": args.step_mm,
                    "result": r,
                    "region_approval_not_inferred": True,
                    "not_checked": [
                        "unsampled geometry for region mode",
                        "triangle winding equivalence",
                        "symmetry-hidden rotations/reflections",
                        "self/inter-mesh intersection",
                        "wall thickness",
                        "slicer settings/plate placement",
                        "physical fit/strength",
                    ],
                },
                indent=2,
                allow_nan=False,
            )
        )
        return 2 if fail else 3 if review else 0
    except Exception as e:
        print(json.dumps({"status": "ERROR", "error": str(e)}))
        return 1


if __name__ == "__main__":
    raise SystemExit(main())

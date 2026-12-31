"""Independent cross-section verification of actual exported coupon geometry.
Requires the current prototype mesh_audit.py alongside this script or on PYTHONPATH.
"""

from pathlib import Path
import argparse
import collections
import json
import numpy as np
from mesh_audit import three_mf


def section_circles(m, z):
    # Section triangles strictly between vertex planes. Connect endpoints by 1e-5 mm
    # grid.
    adj = collections.defaultdict(set)
    coords = {}
    for tri in m["mesh"][m["faces"]]:
        pts = []
        for a, b in zip(tri, np.roll(tri, -1, axis=0)):
            if (a[2] - z) * (b[2] - z) < 0:
                t = (z - a[2]) / (b[2] - a[2])
                pts.append((a + t * (b - a))[:2])
        if len(pts) == 2:
            ka, kb = [tuple(np.round(p, 5)) for p in pts]
            if ka == kb:
                continue
            coords[ka] = pts[0]
            coords[kb] = pts[1]
            adj[ka].add(kb)
            adj[kb].add(ka)
    seen = set()
    circles = []
    loops = 0
    for key in adj:
        if key in seen:
            continue
        stack = [key]
        gp = []
        seen.add(key)
        while stack:
            k = stack.pop()
            gp.append(k)
            for nxt in adj[k] - seen:
                seen.add(nxt)
                stack.append(nxt)
        if any(len(adj[k]) != 2 for k in gp):
            raise ValueError("Section has non-closed graph")
        p = np.array([coords[k] for k in gp])
        loops += 1
        center = p.mean(axis=0)
        x = p - center
        fit = np.linalg.lstsq(
            np.c_[2 * x, np.ones(len(x))], (x * x).sum(1), rcond=None
        )[0]
        r = np.sqrt(fit[2] + (fit[:2] ** 2).sum())
        res = np.max(abs(np.linalg.norm(x - fit[:2], axis=1) - r))
        if res < 0.01 and len(p) > 16:
            circles.append(
                {
                    "diameter_mm": float(2 * r),
                    "center_xy_mm": (center + fit[:2]).tolist(),
                    "max_radial_residual_mm": float(res),
                }
            )
    return loops, sorted(circles, key=lambda c: c["diameter_mm"])


def main():
    p = argparse.ArgumentParser()
    p.add_argument("project", type=Path)
    a = p.parse_args()
    meshes, _ = three_mf(a.project)
    assert len(meshes) == 2
    strip = max(meshes, key=lambda m: np.ptp(m["mesh"], axis=0).max())
    pin = next(m for m in meshes if m is not strip)
    out = {}
    for n, m, z, expected, loop_count in [
        ("strip", strip, 2.0, [6.1, 6.2, 6.3, 6.4, 6.5], 6),
        ("pin", pin, 5.0, [6.0], 1),
    ]:
        count, c = section_circles(m, z)
        assert count == loop_count and len(c) == len(expected), (n, count, c)
        assert np.allclose(
            [x["diameter_mm"] for x in c], expected, atol=0.01, rtol=0
        ), (n, c)
        if n == "strip":
            centers = np.array([x["center_xy_mm"] for x in c])
            assert np.allclose(
                np.linalg.norm(np.diff(centers, axis=0), axis=1), 10.0, atol=0.01
            )
        out[n] = {
            "cross_section_z_mm": z,
            "loop_count": count,
            "expected_diameters_mm": expected,
            "circles": c,
        }
        lo = m["mesh"].min(0)
        hi = m["mesh"].max(0)
        assert (
            np.all(lo >= -1e-4) and np.all(hi <= [256, 256, 250]) and abs(lo[2]) < 1e-4
        )
        out[n]["bounds_mm"] = [lo.tolist(), hi.tolist()]
    a0, a1 = map(np.array, out["strip"]["bounds_mm"])
    b0, b1 = map(np.array, out["pin"]["bounds_mm"])
    assert np.any(a1[:2] < b0[:2]) or np.any(b1[:2] < a0[:2]), (
        "2D bounding boxes overlap"
    )
    out["status"] = "PASS_TESTED_SECTION_FEATURES_AND_SINGLE_PLATE_BOUNDS"
    print(json.dumps(out, indent=2))


if __name__ == "__main__":
    main()

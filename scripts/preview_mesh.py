"""Geometry-derived static orthographic isometric preview (not a slicer preview)."""

import argparse
from pathlib import Path
import numpy as np
import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
from mesh_audit import stl, three_mf


def render(ax, path):
    ms, _ = stl(path, "millimeter") if path.suffix == ".stl" else three_mf(path)
    xyz = np.concatenate([m["mesh"][m["faces"]] for m in ms])
    camera = np.array([1.0, -1.5, 1.2])
    camera /= np.linalg.norm(camera)
    right = np.cross([0, 0, 1], camera)
    right /= np.linalg.norm(right)
    up = np.cross(camera, right)
    vertices = xyz @ np.array([right, up, camera]).T
    # Per-pixel depth buffer, avoiding misleading painter-order artifacts.
    lo = vertices[:, :, :2].reshape(-1, 2).min(axis=0)
    hi = vertices[:, :, :2].reshape(-1, 2).max(axis=0)
    scale = 720 / max(hi - lo)
    xy = (vertices[:, :, :2] - lo) * scale + 12
    width, height = np.ceil((hi - lo) * scale + 24).astype(int)
    depth = np.full((height, width), -np.inf)
    rgb = np.full((height, width, 3), 255, dtype=np.uint8)
    norm = np.cross(xyz[:, 1] - xyz[:, 0], xyz[:, 2] - xyz[:, 0])
    norm /= np.maximum(np.linalg.norm(norm, axis=1)[:, None], 1e-15)
    light = np.array([0.2, -0.6, 1.0])
    light /= np.linalg.norm(light)
    shade = 0.36 + 0.64 * np.maximum(0, norm @ light)
    color = (
        np.clip(np.array([0.34, 0.64, 0.79])[None, :] * shade[:, None] + 0.10, 0, 1)
        * 255
    ).astype(np.uint8)
    for tri, z, c in zip(xy, vertices[:, :, 2], color):
        a, b, d = tri
        x0, y0 = np.maximum(0, np.floor(tri.min(axis=0)).astype(int))
        x1, y1 = np.minimum(
            [width - 1, height - 1], np.ceil(tri.max(axis=0)).astype(int)
        )
        if x0 > x1 or y0 > y1:
            continue
        u = b - a
        v = d - a
        den = u[0] * v[1] - u[1] * v[0]
        if abs(den) < 1e-12:
            continue
        yy, xx = np.ogrid[y0 : y1 + 1, x0 : x1 + 1]
        px = xx + 0.5 - a[0]
        py = yy + 0.5 - a[1]
        w1 = (px * v[1] - py * v[0]) / den
        w2 = (u[0] * py - u[1] * px) / den
        w0 = 1 - w1 - w2
        zz = w0 * z[0] + w1 * z[1] + w2 * z[2]
        crop = depth[y0 : y1 + 1, x0 : x1 + 1]
        pixels = rgb[y0 : y1 + 1, x0 : x1 + 1]
        visible = (w0 >= -1e-7) & (w1 >= -1e-7) & (w2 >= -1e-7) & (zz > crop)
        crop[visible] = zz[visible]
        pixels[visible] = c
    ax.imshow(rgb, origin="lower")
    ax.set_aspect("equal")
    ax.axis("off")
    ext = xyz.reshape(-1, 3).max(0) - xyz.reshape(-1, 3).min(0)
    ax.set_title(
        path.stem.replace("_", " ")
        + "\n"
        + " × ".join(f"{d:g}" for d in np.round(ext, 2))
        + " mm",
        fontsize=10,
    )


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("output", type=Path)
    p.add_argument("inputs", type=Path, nargs="+")
    a = p.parse_args()
    fig, axs = plt.subplots(
        1, len(a.inputs), figsize=(4 * len(a.inputs), 4), squeeze=False
    )
    for ax, path in zip(axs.flat, a.inputs):
        render(ax, path)
    fig.suptitle(
        "Exported geometry preview — not a physical print or sliced toolpath",
        fontsize=12,
    )
    fig.tight_layout()
    fig.savefig(a.output, dpi=160, bbox_inches="tight", facecolor="white")

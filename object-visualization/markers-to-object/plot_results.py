"""Draw the four reconstructions side by side for a client-facing page.

Reads the STL files and ``metrics.json`` that ``rebuild.py`` wrote. No Slicer
needed: matplotlib is already in the venv.
"""

from __future__ import annotations

import json
import pathlib

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402
import numpy as np  # noqa: E402
from mpl_toolkits.mplot3d.art3d import Poly3DCollection  # noqa: E402

HERE = pathlib.Path(__file__).resolve().parent
OUT = HERE / "out"
ORDER = ("hull", "alpha", "hoppe", "flat")
COLOURS = {"hull": "#4c72b0", "alpha": "#dd8452",
           "hoppe": "#55a868", "flat": "#8c8c8c"}


def read_stl(path):
    """Triangles from a binary STL, as an (n, 3, 3) float array."""
    raw = path.read_bytes()
    count = int.from_bytes(raw[80:84], "little")
    body = np.frombuffer(raw[84:84 + count * 50], dtype=np.uint8)
    body = body.reshape(count, 50)
    return body[:, 12:48].copy().view("<f4").reshape(count, 3, 3).astype(float)


def main():
    metrics_path = OUT / "metrics.json"
    if not metrics_path.exists():
        raise SystemExit(f"missing {metrics_path}; run rebuild.py first")
    metrics = json.loads(metrics_path.read_text(encoding="utf-8"))
    measured = json.loads((OUT / "measured.json").read_text(encoding="utf-8"))
    points = np.asarray([entry["true_xyz"] for entry in measured["points"]
                         if "true_xyz" in entry], float)

    low = points.min(axis=0) - 5.0
    high = points.max(axis=0) + 5.0
    spans = np.maximum(high - low, 1.0)
    figure = plt.figure(figsize=(10, 8.5))
    for index, name in enumerate(ORDER, start=1):
        axis = figure.add_subplot(2, 2, index, projection="3d")
        triangles = read_stl(OUT / f"{name}.stl")
        axis.add_collection3d(Poly3DCollection(
            triangles, facecolor=COLOURS[name], edgecolor="none", alpha=0.65))
        axis.scatter(points[:, 0], points[:, 1], points[:, 2],
                     s=5, c="black", depthshade=False)
        axis.set_xlim(low[0], high[0])
        axis.set_ylim(low[1], high[1])
        axis.set_zlim(low[2], high[2])
        axis.set_box_aspect(tuple(spans))
        axis.set_xlabel("x (mm)", fontsize=7)
        axis.set_ylabel("y (mm)", fontsize=7)
        axis.set_zlabel("z (mm)", fontsize=7)
        axis.tick_params(labelsize=6)
        info = metrics["methods"][name]
        if info["mean_mm"] is None:
            subtitle = "plate plane, no height"
        else:
            subtitle = (f"mean {info['mean_mm']:.2f} mm, "
                        f"max {info['max_mm']:.2f} mm")
        axis.set_title(f"{name}\n{subtitle}", fontsize=9)
        axis.view_init(elev=22, azim=-60)

    figure.suptitle(
        f"Markers to object: the same {metrics['markers']} markers on a "
        f"{metrics['object']}, four surfaces\n"
        f"single-view (x, y) error: "
        f"{metrics['single_view_mm']['mean']:.2f} mm mean / "
        f"{metrics['single_view_mm']['max']:.2f} mm max",
        fontsize=10,
    )
    figure.tight_layout(rect=(0, 0, 1, 0.93))
    path = OUT / "comparison.png"
    figure.savefig(path, dpi=150)
    print(f"comparison: {path}")

    slicer_montage(metrics)


def _crop_white(image, margin=20):
    """Trim the empty background so each panel fills its tile."""
    grey = image[..., :3].mean(axis=2)
    mask = grey < 0.94
    if not mask.any():
        return image
    rows = np.where(mask.any(axis=1))[0]
    columns = np.where(mask.any(axis=0))[0]
    top = max(int(rows[0]) - margin, 0)
    bottom = min(int(rows[-1]) + margin, image.shape[0])
    left = max(int(columns[0]) - margin, 0)
    right = min(int(columns[-1]) + margin, image.shape[1])
    return image[top:bottom, left:right]


def slicer_montage(metrics):
    """The Slicer 3D views side by side, with the ground truth if available."""
    names = []
    if (OUT / "view-real.png").exists():
        names.append("real")
    names.extend(ORDER)

    images = {}
    for name in names:
        path = OUT / f"view-{name}.png"
        if not path.exists():
            raise SystemExit(f"missing {path}; run rebuild.py first")
        images[name] = _crop_white(plt.imread(path))

    height = max(image.shape[0] for image in images.values())
    width = max(image.shape[1] for image in images.values())
    panels = names + ["summary"]
    columns = 3 if len(panels) > 4 else 2
    rows = (len(panels) + columns - 1) // columns
    figure, axes = plt.subplots(rows, columns, figsize=(12, 4.0 * rows))
    axes = np.atleast_2d(axes)
    for index, name in enumerate(names):
        axis = axes.flat[index]
        image = images[name]
        canvas = np.ones((height, width, image.shape[2]))
        top = (height - image.shape[0]) // 2
        left = (width - image.shape[1]) // 2
        canvas[top:top + image.shape[0], left:left + image.shape[1]] = image
        axis.imshow(canvas)
        axis.axis("off")
        if name == "real":
            axis.set_title("real (ground truth)", fontsize=11)
        else:
            info = metrics["methods"][name]
            axis.set_title(f"{name} — {info['mean_mm']:.2f} mm mean, "
                           f"{info['max_mm']:.2f} mm max", fontsize=11)

    summary = axes.flat[len(names)]
    summary.axis("off")
    lines = [
        f"object: {metrics['object']}",
        f"markers: {metrics['markers']}",
        f"plate residual: {metrics['plate_residual_mm']['mean']:.3f} mm",
        "single-view (x, y): "
        f"{metrics['single_view_mm']['mean']:.2f} / "
        f"{metrics['single_view_mm']['max']:.2f} mm",
        "",
        "distance to the visible surface",
        "(mean / max mm, cover):",
    ]
    for name in ORDER:
        info = metrics["methods"][name]
        lines.append(f"  {name:<6} {info['mean_mm']:6.2f} / {info['max_mm']:5.2f}"
                     f"  {info['coverage'] * 100:3.0f}%")
    summary.text(0.02, 0.95, "\n".join(lines), va="top", ha="left",
                 family="monospace", fontsize=9)

    for axis in axes.flat[len(names) + 1:]:
        axis.axis("off")

    figure.suptitle(
        f"Slicer 3D view: the same {metrics['markers']} markers on a "
        f"{metrics['object']}, four surfaces\n"
        f"single-view (x, y) error: "
        f"{metrics['single_view_mm']['mean']:.2f} mm mean / "
        f"{metrics['single_view_mm']['max']:.2f} mm max",
        fontsize=12,
    )
    figure.tight_layout(rect=(0, 0, 1, 0.93))
    path = OUT / "slicer-3d.png"
    figure.savefig(path, dpi=150)
    print(f"slicer montage: {path}")


if __name__ == "__main__":
    main()

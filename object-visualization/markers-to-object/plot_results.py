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

    figure = plt.figure(figsize=(10, 8.5))
    for index, name in enumerate(ORDER, start=1):
        axis = figure.add_subplot(2, 2, index, projection="3d")
        triangles = read_stl(OUT / f"{name}.stl")
        axis.add_collection3d(Poly3DCollection(
            triangles, facecolor=COLOURS[name], edgecolor="none", alpha=0.65))
        axis.scatter(points[:, 0], points[:, 1], points[:, 2],
                     s=5, c="black", depthshade=False)
        axis.set_xlim(-45, 45)
        axis.set_ylim(-45, 45)
        axis.set_zlim(-2, 30)
        axis.set_box_aspect((1, 1, 0.4))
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
        "Markers to object: the same 61 markers, four surfaces\n"
        f"single-view (x, y) error: "
        f"{metrics['single_view_mm']['mean']:.2f} mm mean / "
        f"{metrics['single_view_mm']['max']:.2f} mm max",
        fontsize=10,
    )
    figure.tight_layout(rect=(0, 0, 1, 0.93))
    path = OUT / "comparison.png"
    figure.savefig(path, dpi=150)
    print(f"comparison: {path}")


if __name__ == "__main__":
    main()

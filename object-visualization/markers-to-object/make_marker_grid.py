"""The marker clouds themselves: n markers, with (x, y) or (x, y, z).

Three counts by two input modes, coloured by height. The point of the picture
is that the left column has no height at all: every marker sits on z = 0, so
no method can recover the organ from it. The right column is the same liver
sampled in 3D.

Writes ``results/sweep/markers-grid.png``.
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
SWEEP = HERE / "results" / "sweep"
INPUTS = {
    70: SWEEP / "inputs" / "markers-70.json",
    174: SWEEP / "inputs" / "markers-174.json",
    278: SWEEP / "inputs" / "markers-278.json",
}
COUNTS = (70, 174, 278)


def read_stl(path):
    raw = path.read_bytes()
    count = int.from_bytes(raw[80:84], "little")
    body = np.frombuffer(raw[84:84 + count * 50], dtype=np.uint8)
    body = body.reshape(count, 50)
    return body[:, 12:48].copy().view("<f4").reshape(count, 3, 3).astype(float)


def main():
    summary = json.loads((SWEEP / "summary.json").read_text(encoding="utf-8"))
    by_count = {item["markers"]: item for item in summary["sets"]}
    clouds = {}
    for count, path in INPUTS.items():
        doc = json.loads(path.read_text(encoding="utf-8"))
        clouds[count] = np.asarray([item["xyz"] for item in doc["object"]], float)

    top = max(points[:, 2].max() for points in clouds.values())

    figure = plt.figure(figsize=(11, 12))
    for row, count in enumerate(COUNTS):
        points = clouds[count]
        for column, mode in enumerate(("xy", "xyz")):
            axis = figure.add_subplot(3, 2, row * 2 + column + 1,
                                      projection="3d")
            z = points[:, 2].copy()
            if mode == "xy":
                z = np.zeros_like(z)
            method = "alpha" if mode == "xyz" else "flat"
            mesh_path = SWEEP / "meshes" / f"{count}-{mode}-{method}.stl"
            if mesh_path.exists():
                triangles = read_stl(mesh_path)
                axis.add_collection3d(Poly3DCollection(
                    triangles, facecolor="#9aa4ad", edgecolor="none",
                    alpha=0.35))
            scatter = axis.scatter(points[:, 0], points[:, 1], z,
                                   c=z, cmap="viridis", vmin=0.0, vmax=top,
                                   s=10, depthshade=False)
            axis.set_xlim(points[:, 0].min() - 5, points[:, 0].max() + 5)
            axis.set_ylim(points[:, 1].min() - 5, points[:, 1].max() + 5)
            axis.set_zlim(0, top + 5)
            axis.set_box_aspect((1.0, 0.9, 0.75))
            axis.view_init(elev=22, azim=-62)
            axis.tick_params(labelsize=7)
            axis.set_xlabel("x (mm)", fontsize=8)
            axis.set_ylabel("y (mm)", fontsize=8)
            axis.set_zlabel("z (mm)", fontsize=8)

            if mode == "xyz":
                alpha = by_count[count]["xyz"]["alpha"]
                subtitle = (f"z = 0 … {points[:, 2].max():.1f} mm · "
                            f"alpha {alpha['mean_mm']:.2f} mm · "
                            f"{alpha['coverage'] * 100:.0f}%")
                title = f"n = {count} markers · (x, y, z)"
            else:
                subtitle = "z = 0 mm · every method ≈ 49.8 mm · 0%"
                title = f"n = {count} markers · (x, y) only"
            axis.set_title(f"{title}\n{subtitle}", fontsize=10)

    figure.colorbar(scatter, ax=figure.axes, shrink=0.4, pad=0.02,
                    label="height z (mm)")
    figure.suptitle(
        "The same liver sampled with n markers, with and without z",
        fontsize=13)
    path = SWEEP / "markers-grid.png"
    figure.savefig(path, dpi=150, bbox_inches="tight")
    print(f"marker grid: {path}")


if __name__ == "__main__":
    main()

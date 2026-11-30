"""One page with the object and every result, for sending to a client.

Reads the frozen images and numbers under ``results/`` and writes
``results/summary.png``: the input scene, the ground truth, the four
surfaces, the marker-count sweep and the numbers.
"""

from __future__ import annotations

import json
import pathlib

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402
import numpy as np  # noqa: E402

HERE = pathlib.Path(__file__).resolve().parent
RESULTS = HERE / "results"
REAL = RESULTS / "real-liver"
SWEEP = RESULTS / "sweep"

TOP = (
    ("input scene", REAL / "scene.png"),
    ("real (ground truth)", REAL / "views" / "view-real.png"),
    ("hull", REAL / "views" / "view-hull.png"),
    ("alpha", REAL / "views" / "view-alpha.png"),
    ("hoppe", REAL / "views" / "view-hoppe.png"),
    ("flat", REAL / "views" / "view-flat.png"),
)
METHODS = ("hull", "alpha", "hoppe", "flat")


def crop(image, margin=15):
    grey = image[..., :3].mean(axis=2)
    mask = grey < 0.94
    if not mask.any():
        return image
    rows = np.where(mask.any(axis=1))[0]
    columns = np.where(mask.any(axis=0))[0]
    return image[max(int(rows[0]) - margin, 0):int(rows[-1]) + margin,
                 max(int(columns[0]) - margin, 0):int(columns[-1]) + margin]


def main():
    metrics = json.loads((REAL / "metrics.json").read_text(encoding="utf-8"))
    sweep = json.loads((SWEEP / "summary.json").read_text(encoding="utf-8"))

    images = {}
    for name, path in TOP:
        if not path.exists():
            raise SystemExit(f"missing {path}")
        image = plt.imread(path)
        if image.ndim == 2:
            image = np.stack([image, image, image], axis=-1)
        images[name] = crop(image)

    height = max(image.shape[0] for image in images.values())
    width = max(image.shape[1] for image in images.values())

    figure = plt.figure(figsize=(19, 9.2))
    grid = figure.add_gridspec(2, 6, height_ratios=(1.0, 1.0),
                               hspace=0.12, wspace=0.06)

    for index, (name, _path) in enumerate(TOP):
        axis = figure.add_subplot(grid[0, index])
        image = images[name]
        canvas = np.ones((height, width, image.shape[2]))
        top = (height - image.shape[0]) // 2
        left = (width - image.shape[1]) // 2
        canvas[top:top + image.shape[0], left:left + image.shape[1]] = image
        axis.imshow(canvas)
        axis.axis("off")
        if name in metrics["methods"]:
            info = metrics["methods"][name]
            axis.set_title(f"{name}\n{info['mean_mm']:.2f} / "
                           f"{info['max_mm']:.2f} mm · "
                           f"{info['coverage'] * 100:.0f}%", fontsize=10)
        else:
            axis.set_title(name, fontsize=10)

    sweep_axis = figure.add_subplot(grid[1, :3])
    counts = [item["markers"] for item in sweep["sets"]]
    for name, colour in (("hull", "#4c72b0"), ("alpha", "#dd8452"),
                         ("hoppe", "#55a868")):
        means = [item["xyz"][name]["mean_mm"] for item in sweep["sets"]]
        sweep_axis.plot(counts, means, "o-", color=colour, label=name)
    sweep_axis.set_yscale("log")
    sweep_axis.set_ylabel("mean distance (mm)")
    sweep_axis.set_xlabel("markers (xyz mode; without z every method is the plane)")
    sweep_axis.set_xticks(counts)
    sweep_axis.grid(True, alpha=0.3)
    sweep_axis.legend(fontsize=8)
    sweep_axis.set_title("more markers help alpha and hoppe, not hull",
                         fontsize=10)

    coverage_axis = figure.add_subplot(grid[1, 3:4])
    for name, colour in (("hull", "#4c72b0"), ("alpha", "#dd8452"),
                         ("hoppe", "#55a868")):
        cover = [item["xyz"][name]["coverage"] * 100.0
                 for item in sweep["sets"]]
        coverage_axis.plot(counts, cover, "o-", color=colour, label=name)
    coverage_axis.set_ylim(0, 100)
    coverage_axis.set_ylabel("coverage (%)")
    coverage_axis.set_xlabel("markers")
    coverage_axis.set_xticks(counts)
    coverage_axis.grid(True, alpha=0.3)
    coverage_axis.legend(fontsize=8)

    text_axis = figure.add_subplot(grid[1, 4:])
    text_axis.axis("off")
    lines = [
        f"object: {metrics['object']}",
        f"markers: {metrics['markers']}",
        f"plate residual: {metrics['plate_residual_mm']['mean']:.3f} mm",
        "",
        "single-view (x, y):",
        f"  {metrics['single_view_mm']['mean']:.2f} / "
        f"{metrics['single_view_mm']['max']:.2f} mm",
        "",
        "distance to the true surface",
        "  mean / max (mm)   cover",
    ]
    for name in METHODS:
        info = metrics["methods"][name]
        lines.append(f"  {name:<6} {info['mean_mm']:6.2f} / "
                     f"{info['max_mm']:5.2f}   {info['coverage'] * 100:3.0f}%")
    lines.extend([
        "",
        "Without z every method is the",
        "plate plane (~49.8 mm, 0% cover).",
        "Hull stays ~2.6 mm at any count:",
        "the porta hepatis is concave.",
    ])
    text_axis.text(0.0, 1.0, "\n".join(lines), va="top", ha="left",
                   family="monospace", fontsize=10)

    figure.suptitle(
        "Markers to object: BodyParts3D liver, 83 markers, four surfaces",
        fontsize=14,
    )
    figure.tight_layout(rect=(0, 0, 1, 0.95))
    path = RESULTS / "summary.png"
    figure.savefig(path, dpi=150)
    print(f"summary: {path}")


if __name__ == "__main__":
    main()

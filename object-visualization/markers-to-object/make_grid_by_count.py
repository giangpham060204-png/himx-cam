"""The 3-row grid: one row per marker count, one column per method.

The layout and styling follow ``slicer-3d.png``: cropped Slicer 3D views,
light background, a title with the mean and max distance under each panel.
The first column is the real liver, repeated as the reference for each row.

Writes ``results/sweep/grid-by-count.png``.
"""

from __future__ import annotations

import json
import pathlib

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402
import numpy as np  # noqa: E402

HERE = pathlib.Path(__file__).resolve().parent
SWEEP = HERE / "results" / "sweep"
REAL = HERE / "results" / "real-liver" / "views" / "view-real.png"
COUNTS = (70, 174, 278)
METHODS = ("hull", "alpha", "hoppe", "flat")


def crop(image, margin=12):
    grey = image[..., :3].mean(axis=2)
    mask = grey < 0.94
    if not mask.any():
        return image
    rows = np.where(mask.any(axis=1))[0]
    columns = np.where(mask.any(axis=0))[0]
    return image[max(int(rows[0]) - margin, 0):int(rows[-1]) + margin,
                 max(int(columns[0]) - margin, 0):int(columns[-1]) + margin]


def read(path):
    image = plt.imread(path)
    if image.ndim == 2:
        image = np.stack([image, image, image], axis=-1)
    return crop(image)


def canvas(image, height, width):
    out = np.ones((height, width, image.shape[2]))
    top = (height - image.shape[0]) // 2
    left = (width - image.shape[1]) // 2
    out[top:top + image.shape[0], left:left + image.shape[1]] = image
    return out


def main():
    summary = json.loads((SWEEP / "summary.json").read_text(encoding="utf-8"))
    by_count = {item["markers"]: item for item in summary["sets"]}

    real = read(REAL)
    views = {}
    for count in COUNTS:
        for method in METHODS:
            views[(count, method)] = read(
                SWEEP / "method-views" / f"{count}-{method}.png")

    height = max(image.shape[0] for image in views.values())
    width = max(image.shape[1] for image in views.values())

    figure = plt.figure(figsize=(20, 11.5))
    grid = figure.add_gridspec(3, 5, hspace=0.22, wspace=0.05)

    for row, count in enumerate(COUNTS):
        axis = figure.add_subplot(grid[row, 0])
        axis.imshow(canvas(real, height, width))
        axis.axis("off")
        if row == 0:
            axis.set_title("real (ground truth)", fontsize=11)
        for column, method in enumerate(METHODS, start=1):
            axis = figure.add_subplot(grid[row, column])
            axis.imshow(canvas(views[(count, method)], height, width))
            axis.axis("off")
            info = by_count[count]["xyz"][method]
            axis.set_title(f"{method} — {info['mean_mm']:.2f} mm mean, "
                           f"{info['max_mm']:.2f} mm max", fontsize=10)

    for row, count in enumerate(COUNTS):
        y = 0.80 - row * 0.283
        figure.text(0.012, y, f"n = {count}\nmarkers", fontsize=12,
                    va="center", ha="left", rotation=90)

    figure.suptitle(
        "BodyParts3D liver: the same four surfaces at 70, 174 and 278 markers\n"
        "markers are true 3D points; the error is measured on 400 points of "
        "the visible surface",
        fontsize=13,
    )
    figure.tight_layout(rect=(0.03, 0, 1, 0.93))
    path = SWEEP / "grid-by-count.png"
    figure.savefig(path, dpi=150)
    print(f"grid by count: {path}")


if __name__ == "__main__":
    main()

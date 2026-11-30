"""A Slicer-style montage of the marker-count grid, like slicer-3d.png.

Top: the real liver. Then one row per marker count and one column per input
mode, each panel a Slicer 3D view of the surface that input supports, with its
number underneath.

Writes ``results/sweep/sweep-montage.png``.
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
REAL = HERE / "results" / "real-liver"
COUNTS = (70, 174, 278)
METHOD = {"xy": "flat", "xyz": "alpha"}
MODE_TITLE = {"xy": "(x, y) — z = 0", "xyz": "(x, y, z)"}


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


def main():
    summary = json.loads((SWEEP / "summary.json").read_text(encoding="utf-8"))
    by_count = {item["markers"]: item for item in summary["sets"]}

    images = {"real": read(REAL / "views" / "view-real.png")}
    for count in COUNTS:
        for mode in ("xy", "xyz"):
            images[(count, mode)] = read(
                SWEEP / "views" / f"{count}-{mode}.png")

    height = max(image.shape[0] for image in images.values())
    width = max(image.shape[1] for image in images.values())

    figure = plt.figure(figsize=(12, 15))
    grid = figure.add_gridspec(4, 2, height_ratios=(1.35, 1, 1, 1),
                               hspace=0.30, wspace=0.08)

    top = figure.add_subplot(grid[0, :])
    top.imshow(_canvas(images["real"], height, width))
    top.axis("off")
    top.set_title("real (ground truth) — BodyParts3D liver, "
                  "110 mm wide, 83.5 mm tall", fontsize=11)

    for row, count in enumerate(COUNTS):
        for column, mode in enumerate(("xy", "xyz")):
            axis = figure.add_subplot(grid[row + 1, column])
            axis.imshow(_canvas(images[(count, mode)], height, width))
            axis.axis("off")
            info = by_count[count][mode][METHOD[mode]]
            if info["status"] == "ok":
                detail = (f"{info['mean_mm']:.2f} mm mean · "
                          f"{info['coverage'] * 100:.0f}% covered")
            else:
                detail = info["status"]
            axis.set_title(f"n = {count} · {MODE_TITLE[mode]}\n"
                           f"{METHOD[mode]} — {detail}", fontsize=10)

    figure.suptitle(
        "The same liver sampled with n markers: (x, y) only versus (x, y, z)\n"
        "the plane column is what one camera measures; the 3D column is what "
        "a depth source enables",
        fontsize=12,
    )
    figure.tight_layout(rect=(0, 0, 1, 0.94))
    path = SWEEP / "sweep-montage.png"
    figure.savefig(path, dpi=150)
    print(f"sweep montage: {path}")


def _canvas(image, height, width):
    canvas = np.ones((height, width, image.shape[2]))
    top = (height - image.shape[0]) // 2
    left = (width - image.shape[1]) // 2
    canvas[top:top + image.shape[0], left:left + image.shape[1]] = image
    return canvas


if __name__ == "__main__":
    main()

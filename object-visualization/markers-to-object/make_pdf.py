"""Build the short client PDF from the saved result images.

Run from the repo root with the project venv:

    .venv/bin/python object-visualization/markers-to-object/make_pdf.py

Writes ``results/marker-to-object.pdf``. Four pages: the count grid, the
four methods, prior approaches, and the results with the limitations.
"""

from __future__ import annotations

import pathlib
import textwrap

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402
import numpy as np  # noqa: E402
from matplotlib.backends.backend_pdf import PdfPages  # noqa: E402

HERE = pathlib.Path(__file__).resolve().parent
RESULTS = HERE / "results"
SWEEP = RESULTS / "sweep"
OUT = RESULTS / "marker-to-object.pdf"

PAGE = (8.27, 11.69)  # A4 portrait
LANDSCAPE = (11.69, 8.27)  # A4 landscape
INK = "#1d1d1d"
GREY = "#555555"


def crop_white(image, margin=8):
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
    # A contiguous copy: the PDF backend mis-tiles a strided slice when it
    # resamples the image at 300 dpi.
    return np.ascontiguousarray(image[top:bottom, left:right])


def text(figure, x, y, body, size=9.4, width=100, colour=INK, **kwargs):
    wrapped = textwrap.fill(body, width=width)
    figure.text(x, y, wrapped, fontsize=size, color=colour, va="top",
                ha="left", linespacing=1.45, **kwargs)
    return len(wrapped.splitlines())


def page_grid(pdf):
    figure = plt.figure(figsize=LANDSCAPE)
    figure.text(0.045, 0.945, "Marker-Based Surface Reconstruction of a Liver",
                fontsize=18, fontweight="bold", color=INK, va="top")
    figure.text(0.045, 0.895,
                "Hull, alpha shape and implicit surface compared against a "
                "real liver mesh",
                fontsize=11, color=GREY, va="top")
    text(figure, 0.045, 0.850,
         "A BodyParts3D liver, 110 mm wide and 83.5 mm tall, sampled with 83 "
         "markers. Each method rebuilds the surface the markers see; the "
         "error is measured on 400 points of the true surface.",
         size=9.8, width=130)

    axis = figure.add_axes((0.025, 0.160, 0.95, 0.640))
    axis.imshow(crop_white(plt.imread(SWEEP / "grid-by-count.png")))
    axis.axis("off")

    text(figure, 0.045, 0.125,
         "One row per marker count (70, 174, 278). Columns: the real liver "
         "and the four reconstructions. Spheres are the markers; the surface "
         "is what each method builds from them. In the flat column the "
         "spheres float at their true heights above the plane.",
         size=8.6, colour=GREY, width=150)
    pdf.savefig(figure, dpi=300)
    plt.close(figure)


def page_methods(pdf):
    figure = plt.figure(figsize=PAGE)
    figure.text(0.075, 0.94, "Methods", fontsize=16, fontweight="bold",
                color=INK, va="top")

    methods = [
        ("Flat — baseline",
         "Markers are placed on the plate plane (z = 0) and triangulated. "
         "This is exactly what one camera and the plate homography measure. "
         "Height is discarded, so the mean error equals the organ's height: "
         "48.3 mm."),
        ("Hull — convex envelope",
         "A 3D Delaunay triangulation of the markers, keeping only the outer "
         "boundary. It assumes the object is convex. Concavities are bridged: "
         "the porta hepatis gives a 14–16 mm error, and adding markers does "
         "not help (2.69 → 2.54 mm mean, 48 → 64% coverage)."),
        ("Alpha shape — density-scaled envelope",
         "The same triangulation, keeping only tetrahedra whose circumsphere "
         "radius is below alpha (2.5 × mean marker spacing). It enters "
         "concavities when markers are dense. One global alpha leaves holes "
         "where markers are sparse (24.8 mm max at 70 markers), and the "
         "surface is not watertight."),
        ("Hoppe — implicit surface",
         "A normal is estimated per marker from its 20 nearest neighbours; a "
         "signed distance field is sampled on a 2.55 mm grid, its zero level "
         "extracted with marching cubes, then smoothed. It interpolates "
         "everywhere, so it folds and bridges between sparse points and "
         "invents the unseen underside. Point-distance metrics flatter it: a "
         "folded surface still lies close to the samples."),
    ]

    y = 0.885
    for name, body in methods:
        figure.text(0.075, y, name, fontsize=11.5, fontweight="bold",
                    color=INK, va="top")
        y -= 0.030
        lines = text(figure, 0.075, y, body, size=10.2, width=92)
        y -= 0.0205 * lines + 0.045

    pdf.savefig(figure, dpi=300)
    plt.close(figure)


def page_prior(pdf):
    figure = plt.figure(figsize=PAGE)
    figure.text(0.075, 0.94, "Prior approaches", fontsize=16,
                fontweight="bold", color=INK, va="top")
    text(figure, 0.075, 0.898,
         "Methods that already acquire or reconstruct a soft-tissue surface in "
         "surgery, with the accuracy each reports and the limitation that "
         "keeps it out of routine use.", size=9.4, width=105)

    rows = [
        ("CMM / CNC\ntouch probe",
         "Point-by-point contact on a\nrigid part",
         "sub-mm",
         "Rigid parts only; no soft\ntissue"),
        ("Tracked pointer",
         "Hand-held pointer with an\noptical tracker",
         "3.5–4.4 mm surface error\n(liver, kidney)",
         "Tissue indentation;\noperator-dependent"),
        ("da Vinci touch",
         "Instrument tip traces the\norgan; calibrated kinematics",
         "3.7 mm RMS target error\n(kidney)",
         "Needs a preoperative\nmodel; deformation"),
        ("Laser scan /\nconoprobe",
         "Projected light or a non-\ncontact distance sensor",
         "1.5–3.3 mm surface error",
         "Line of sight; cost; still\nneeds a model"),
        ("Stereo endoscopy",
         "Two views, dense matching",
         "Millimetre on textured\ntissue",
         "Fails on homogeneous,\nwet, bloody surfaces"),
        ("Structured light",
         "Projected pattern and a\ncamera",
         "Dense; robust to\nfeatureless surfaces",
         "Projector and baseline;\nminiaturisation"),
        ("Shape model /\ntemplate",
         "Fit a population model to\nsparse landmarks",
         "~2 mm with 12 landmarks;\n~5 mm at a tumour",
         "Needs a shape model;\ngeneric-template bias"),
        ("Visual hull",
         "Many silhouettes around\nthe object",
         "1–2% of the bounding box",
         "Concavities lost; clean\nsegmentation"),
    ]
    table = figure.add_axes((0.04, 0.30, 0.92, 0.54))
    table.axis("off")
    grid = table.table(
        cellText=rows,
        colLabels=("Approach", "What it does", "Reported accuracy",
                   "Limitation in surgery"),
        colWidths=(0.19, 0.27, 0.22, 0.32),
        cellLoc="left", loc="center")
    grid.auto_set_font_size(False)
    grid.set_fontsize(7.8)
    for (row, column), cell in grid.get_celld().items():
        cell.set_edgecolor("#d0d0d0")
        cell.set_height(0.105)
        cell.PAD = 0.04
        if row == 0:
            cell.set_text_props(fontweight="bold")
            cell.set_facecolor("#f2f2f2")

    text(figure, 0.075, 0.255,
         "Surface and target errors as published; none were measured in this "
         "work. Sources: tracked pointer, laser scanner and conoprobe "
         "comparison (2012); da Vinci touch-based registration (2020); "
         "in-vivo liver series (2024); sparse shape-model fitting (2016); "
         "eye-in-hand visual hull (2009).", size=7.6, colour=GREY, width=130)

    text(figure, 0.075, 0.170,
         "Every approach that reaches millimetre accuracy needs a "
         "preoperative model, a second viewpoint, or contact. None of them "
         "works from one camera and a sparse marker set alone. This work "
         "isolates the reconstruction step: it takes the 3D markers as given "
         "and measures what each method does with them.", size=9.4, width=105)

    pdf.savefig(figure, dpi=300)
    plt.close(figure)


def page_results(pdf):
    figure = plt.figure(figsize=PAGE)
    figure.text(0.075, 0.94, "Results", fontsize=16, fontweight="bold",
                color=INK, va="top")
    text(figure, 0.075, 0.905,
         "83 markers, error against 400 points of the visible surface. "
         "Cover is the fraction of those points within 1 mm of the mesh.",
         size=9.2, width=105)

    rows = [("Hull", "2.26", "14.20", "52%"),
            ("Alpha", "1.19", "9.35", "67%"),
            ("Hoppe", "0.89", "7.64", "71%"),
            ("Flat", "48.26", "83.53", "0%")]
    table = figure.add_axes((0.30, 0.755, 0.40, 0.135))
    table.axis("off")
    grid = table.table(cellText=rows,
                       colLabels=("Method", "Mean mm", "Max mm", "Cover"),
                       cellLoc="center", loc="center")
    grid.auto_set_font_size(False)
    grid.set_fontsize(9)
    grid.scale(1.0, 1.35)
    for (row, column), cell in grid.get_celld().items():
        cell.set_edgecolor("#d0d0d0")
        if row == 0:
            cell.set_text_props(fontweight="bold")
            cell.set_facecolor("#f2f2f2")

    axis = figure.add_axes((0.06, 0.47, 0.88, 0.24))
    axis.imshow(crop_white(plt.imread(SWEEP / "error-vs-count.png")))
    axis.axis("off")
    text(figure, 0.075, 0.445,
         "Mean error against marker count. In the (x, y) mode every method "
         "collapses to the plate plane (49.8 mm). With (x, y, z), alpha and "
         "hoppe converge; hull does not.", size=8.4, colour=GREY, width=115)

    figure.text(0.075, 0.365, "Limitations", fontsize=12,
                fontweight="bold", color=INK, va="top")
    bullets = [
        "Markers are sampled from the same mesh used as ground truth. "
        "Placement, detection and depth measurement are not validated.",
        "One camera and the plate homography measure two coordinates; height "
        "must come from the arm, a template, or a second view.",
        "Only the visible surface is reconstructed. The underside is missing "
        "or invented.",
        "The liver is a scaled BodyParts3D model; there is no tissue "
        "deformation, motion or real optics.",
        "The metric does not penalise folds or non-watertight meshes; "
        "coverage at 1 mm is reported with it.",
    ]
    y = 0.335
    for bullet in bullets:
        lines = text(figure, 0.075, y, "•  " + bullet, size=9.2, width=104)
        y -= 0.0195 * lines + 0.012
    pdf.savefig(figure, dpi=300)
    plt.close(figure)


def main():
    metadata = {"Title": "Marker-Based Surface Reconstruction of a Liver",
                "Subject": "Hull, alpha shape and implicit surface against a "
                           "real liver mesh",
                "Creator": "markers-to-object"}
    with PdfPages(OUT, metadata=metadata) as pdf:
        page_grid(pdf)
        page_methods(pdf)
        page_prior(pdf)
        page_results(pdf)
    print(f"pdf: {OUT}")


if __name__ == "__main__":
    main()

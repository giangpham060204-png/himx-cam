"""Turn a real organ mesh into the same marker/truth files the demo uses.

Run inside Slicer (it owns vtk):

    Slicer --no-splash --python-script mesh_prep.py -- \
        --mesh assets/liver-bodyparts3d.obj \
        --object-name "BodyParts3D liver" --width 110

What it does:

1. Poses the mesh: body +y (the diaphragmatic surface) becomes world +z, the
   footprint is centred on the origin, the lowest point sits on z = 0, and the
   whole thing is scaled to ``--width`` millimetres.
2. Casts one ray per millimetre from above and keeps the first hit. That is
   the surface the camera can see; the underside is never sampled.
3. Samples markers on that height field and 400 truth points for the error
   check.
4. Writes ``out/truth.json`` (markers + camera + plate), the truth samples in
   the same file, and ``out/real-liver.vtp`` for the ground-truth panel.

The mesh is never modified on disk; only the posed copy is written.
"""

from __future__ import annotations

import argparse
import json
import math
import pathlib
import sys

import numpy as np
import vtk

HERE = pathlib.Path(__file__).resolve().parent
OUT = HERE / "out"

WIDTH = 320
FOCAL = 500.0
CENTRE = (160.0, 160.0)
CAMERA_Z = 500.0
PLATE_MM = [(-75.0, 55.0), (75.0, 55.0), (-75.0, -55.0), (75.0, -55.0)]


def parse_args():
    argv = sys.argv[1:]
    if "--" in argv:
        argv = argv[argv.index("--") + 1:]
    parser = argparse.ArgumentParser()
    parser.add_argument("--mesh", required=True)
    parser.add_argument("--object-name", dest="name", default="real organ")
    parser.add_argument("--width", type=float, default=110.0)
    parser.add_argument("--grid", type=float, default=0.8)
    parser.add_argument("--spacing", type=float, default=6.5)
    parser.add_argument("--minimum", type=float, default=5.5)
    parser.add_argument("--samples", type=int, default=400)
    return parser.parse_args(argv)


def pose(polydata, width):
    """Body (x, y, z) -> world (x, -z, y), centred, sitting on z = 0."""
    points = np.asarray([polydata.GetPoint(i)
                         for i in range(polydata.GetNumberOfPoints())])
    rotation = np.array([[1.0, 0.0, 0.0],
                         [0.0, 0.0, -1.0],
                         [0.0, 1.0, 0.0]])
    rotated = points @ rotation.T
    span = rotated[:, 0].max() - rotated[:, 0].min()
    scale = width / span
    scaled = rotated * scale
    centre_x = (scaled[:, 0].max() + scaled[:, 0].min()) / 2.0
    centre_y = (scaled[:, 1].max() + scaled[:, 1].min()) / 2.0
    lowest = scaled[:, 2].min()
    translated = scaled - np.array([centre_x, centre_y, lowest])

    matrix = vtk.vtkMatrix4x4()
    for row in range(3):
        for column in range(3):
            matrix.SetElement(row, column, rotation[row, column] * scale)
    matrix.SetElement(0, 3, -centre_x)
    matrix.SetElement(1, 3, -centre_y)
    matrix.SetElement(2, 3, -lowest)
    transform = vtk.vtkTransform()
    transform.SetMatrix(matrix)
    warped = vtk.vtkTransformPolyDataFilter()
    warped.SetTransform(transform)
    warped.SetInputData(polydata)
    warped.Update()
    return warped.GetOutput(), translated, scale


def height_field(polydata, grid):
    """Topmost hit per grid cell, plus the mask of cells that hit."""
    locator = vtk.vtkCellLocator()
    locator.SetDataSet(polydata)
    locator.BuildLocator()
    bounds = polydata.GetBounds()
    xs = np.arange(bounds[0], bounds[1] + grid, grid)
    ys = np.arange(bounds[2], bounds[3] + grid, grid)
    z_top = bounds[5] + 10.0
    z_bottom = bounds[4] - 10.0

    height = np.full((len(ys), len(xs)), np.nan)
    for row, y in enumerate(ys):
        for column, x in enumerate(xs):
            t = vtk.reference(0.0)
            hit = [0.0, 0.0, 0.0]
            pcoords = [0.0, 0.0, 0.0]
            sub_id = vtk.reference(0)
            found = locator.IntersectWithLine(
                (x, y, z_top), (x, y, z_bottom), 0.01,
                t, hit, pcoords, sub_id)
            if found:
                height[row, column] = hit[2]
    return xs, ys, height


def sample_markers(xs, ys, height, rng, spacing, minimum):
    """Jittered grid over the valid cells, thinned to a minimum distance."""
    candidates = []
    x0, x1 = xs[0], xs[-1]
    y0, y1 = ys[0], ys[-1]
    y = y0
    while y <= y1:
        x = x0
        while x <= x1:
            px = x + rng.uniform(-spacing / 3.0, spacing / 3.0)
            py = y + rng.uniform(-spacing / 3.0, spacing / 3.0)
            column = int(round((px - x0) / (xs[1] - xs[0])))
            row = int(round((py - y0) / (ys[1] - ys[0])))
            if 0 <= row < height.shape[0] and 0 <= column < height.shape[1]:
                z = height[row, column]
                if not math.isnan(z):
                    candidates.append((float(px), float(py), float(z)))
            x += spacing
        y += spacing
    kept = []
    for point in candidates:
        if all((point[0] - other[0]) ** 2 + (point[1] - other[1]) ** 2
               >= minimum ** 2 for other in kept):
            kept.append(point)
    kept.sort(key=lambda point: (round(point[1] / 5.0), point[0]))
    return np.asarray(kept, float)


def main():
    args = parse_args()
    reader = vtk.vtkOBJReader()
    reader.SetFileName(args.mesh)
    if not reader.GetFileName():
        raise SystemExit(f"cannot read {args.mesh}")
    reader.Update()
    if reader.GetOutput().GetNumberOfPoints() == 0:
        raise SystemExit(f"{args.mesh} holds no points")

    posed, points, scale = pose(reader.GetOutput(), args.width)
    xs, ys, height = height_field(posed, args.grid)
    valid = ~np.isnan(height)
    if valid.sum() < 20:
        raise SystemExit("the height field has too few hits; check the pose")

    rng = np.random.default_rng(5)
    markers = sample_markers(xs, ys, height, rng, args.spacing, args.minimum)
    if len(markers) < 10:
        raise SystemExit("too few markers on the visible surface")

    flat = height[valid]
    sample_rng = np.random.default_rng(9)
    samples = []
    while len(samples) < args.samples:
        column = sample_rng.integers(0, len(xs))
        row = sample_rng.integers(0, len(ys))
        z = height[row, column]
        if not math.isnan(z):
            samples.append((float(xs[column]), float(ys[row]), float(z)))
    samples = np.asarray(samples, float)

    OUT.mkdir(parents=True, exist_ok=True)
    truth = {
        "camera": {"width": WIDTH, "height": 320, "focal": FOCAL,
                   "centre": list(CENTRE), "z": CAMERA_Z},
        "object_name": args.name,
        "plate_mm": [list(point) for point in PLATE_MM],
        "object": [{"id": index + 1,
                    "xyz": [float(value) for value in point]}
                   for index, point in enumerate(markers)],
        "surface_samples": [[float(value) for value in point]
                            for point in samples],
        "mesh": {"file": "real-liver.vtp", "scale": float(scale),
                 "width_mm": args.width},
    }
    (OUT / "mesh-truth.json").write_text(json.dumps(truth, indent=2), encoding="utf-8")

    writer = vtk.vtkXMLPolyDataWriter()
    writer.SetFileName(str(OUT / "real-liver.vtp"))
    writer.SetInputData(posed)
    writer.SetDataModeToBinary()
    writer.Write()

    print(f"mesh: {args.mesh}")
    print(f"posed: width {args.width:.0f} mm, height {flat.max():.1f} mm, "
          f"footprint {valid.sum() * args.grid ** 2:.0f} mm2")
    print(f"markers: {len(markers)}, truth samples: {len(samples)}")
    print(f"wrote: {OUT / 'mesh-truth.json'} and {OUT / 'real-liver.vtp'}")


if __name__ == "__main__":
    main()
    try:
        import slicer  # noqa: PLC0415
    except ImportError:
        pass
    else:
        slicer.app.quit()

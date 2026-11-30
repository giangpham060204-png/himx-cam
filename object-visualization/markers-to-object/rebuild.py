"""Build a surface from marker points, with three methods side by side.

Run inside Slicer (it owns vtk):

    Slicer --no-splash --python-script rebuild.py

Inputs come from ``out/measured.json``. Two point sets are used:

* the true 3D points, which is what a depth source would provide;
* the single-view plate ``(x, y)`` at ``z = 0``, which is what one camera
  actually supports.

Every method writes an STL and the summary compares them against the true
points, so the numbers in the table mean the same thing for each method.
"""

from __future__ import annotations

import json
import pathlib

import numpy as np
import vtk

HERE = pathlib.Path(__file__).resolve().parent
OUT = HERE / "out"


def cloud(points):
    vtk_points = vtk.vtkPoints()
    for point in np.asarray(points, float):
        vtk_points.InsertNextPoint(*point)
    poly = vtk.vtkPolyData()
    poly.SetPoints(vtk_points)
    glyph = vtk.vtkVertexGlyphFilter()
    glyph.SetInputData(poly)
    glyph.Update()
    return glyph.GetOutput()


def only_surface(delaunay):
    surface = vtk.vtkDataSetSurfaceFilter()
    surface.SetInputData(delaunay)
    surface.Update()
    return surface.GetOutput()


def mean_spacing(points):
    points = np.asarray(points, float)
    if len(points) < 2:
        return 1.0
    distances = np.linalg.norm(points[:, None, :] - points[None, :, :], axis=2)
    np.fill_diagonal(distances, np.inf)
    return float(np.mean(np.min(distances, axis=1)))


def hull(points):
    delaunay = vtk.vtkDelaunay3D()
    delaunay.SetInputData(cloud(points))
    delaunay.SetTolerance(0.0)
    delaunay.Update()
    return only_surface(delaunay.GetOutput())


def alpha(points, factor=2.5):
    spacing = mean_spacing(points)
    delaunay = vtk.vtkDelaunay3D()
    delaunay.SetInputData(cloud(points))
    delaunay.SetTolerance(0.0)
    delaunay.SetAlpha(factor * spacing)
    delaunay.Update()
    return only_surface(delaunay.GetOutput())


def hoppe(points):
    spacing = mean_spacing(points)
    reconstruct = vtk.vtkSurfaceReconstructionFilter()
    reconstruct.SetInputData(cloud(points))
    reconstruct.SetSampleSpacing(max(spacing / 3.0, 0.5))
    reconstruct.Update()
    cubes = vtk.vtkMarchingCubes()
    cubes.SetInputConnection(reconstruct.GetOutputPort())
    cubes.SetValue(0, 0.0)
    cubes.Update()
    return cubes.GetOutput()


def flat(points_xy):
    points = [(float(x), float(y), 0.0) for x, y in points_xy]
    triangulate = vtk.vtkDelaunay2D()
    triangulate.SetInputData(cloud(points))
    triangulate.Update()
    return triangulate.GetOutput()


def write_stl(poly, path):
    writer = vtk.vtkSTLWriter()
    writer.SetFileName(str(path))
    writer.SetInputData(poly)
    writer.SetFileTypeToBinary()
    writer.Write()


def dome_samples(count=400, seed=11):
    """Points on the analytic dome, away from the marker rings.

    The markers only prove that the surface passes through the markers. The
    honest question is how far the surface is from the object *between* them,
    so the samples come from the known dome, not from the marker list.
    """
    rng = np.random.default_rng(seed)
    radius, height = 35.0, 25.0
    fractions = rng.uniform(0.0, 1.0, count)
    angles = rng.uniform(0.0, 2.0 * np.pi, count)
    radii = radius * fractions
    z = height * np.sqrt(np.maximum(0.0, 1.0 - (radii / radius) ** 2))
    return np.stack([radii * np.cos(angles), radii * np.sin(angles), z], axis=1)


def distances(poly, samples):
    probe = vtk.vtkImplicitPolyDataDistance()
    probe.SetInput(poly)
    values = [abs(float(probe.EvaluateFunction(*point))) for point in samples]
    return float(np.mean(values)), float(np.max(values))


METHODS = {
    "hull": hull,
    "alpha": alpha,
    "hoppe": hoppe,
}


def main():
    measured_path = OUT / "measured.json"
    if not measured_path.exists():
        raise SystemExit(f"missing {measured_path}; run find_markers.py first")
    measured = json.loads(measured_path.read_text(encoding="utf-8"))
    points = measured["points"]

    truth = np.asarray([entry["true_xyz"] for entry in points
                        if "true_xyz" in entry], float)
    plate_xy = np.asarray([entry["plate_xy"] for entry in points], float)
    if len(truth) < 4:
        raise SystemExit("not enough markers with a known 3D position")

    lateral = np.linalg.norm(
        plate_xy[:len(truth)] - truth[:, :2], axis=1) if len(plate_xy) == len(truth) else None

    lines = [
        "markers-to-object: reconstruction summary",
        f"markers: {len(truth)} with a true position",
        f"plate homography residual: "
        f"{measured['plate_residual_mm']['mean']:.3f} mm mean, "
        f"{measured['plate_residual_mm']['max']:.3f} mm max",
    ]
    if lateral is not None:
        lines.append(f"single-view (x, y) error: {lateral.mean():.2f} mm mean, "
                     f"{lateral.max():.2f} mm max")
    lines.append("")
    lines.append(f"{'method':<8}{'verts':>8}{'tris':>8}"
                 f"{'mean|d|':>10}{'max|d|':>10}")
    lines.append("-" * 44)

    samples = dome_samples()
    metrics = {}
    for name, method in METHODS.items():
        poly = method(truth)
        write_stl(poly, OUT / f"{name}.stl")
        mean, maximum = distances(poly, samples)
        metrics[name] = {"verts": poly.GetNumberOfPoints(),
                         "tris": poly.GetNumberOfPolys(),
                         "mean_mm": mean, "max_mm": maximum}
        lines.append(f"{name:<8}{poly.GetNumberOfPoints():>8}"
                     f"{poly.GetNumberOfPolys():>8}{mean:>10.2f}{maximum:>10.2f}")

    sheet = flat(plate_xy)
    write_stl(sheet, OUT / "flat.stl")
    mean, maximum = distances(sheet, samples)
    metrics["flat"] = {"verts": sheet.GetNumberOfPoints(),
                       "tris": sheet.GetNumberOfPolys(),
                       "mean_mm": mean, "max_mm": maximum}
    lines.append(f"{'flat':<8}{sheet.GetNumberOfPoints():>8}"
                 f"{sheet.GetNumberOfPolys():>8}{mean:>10.2f}{maximum:>10.2f}")

    (OUT / "metrics.json").write_text(json.dumps({
        "markers": int(len(truth)),
        "plate_residual_mm": measured["plate_residual_mm"],
        "single_view_mm": None if lateral is None else {
            "mean": float(lateral.mean()), "max": float(lateral.max())},
        "methods": metrics,
    }, indent=2), encoding="utf-8")

    lines.extend([
        "",
        "mean|d| and max|d| are the distance from 400 points on the true dome",
        "surface to the mesh, in millimetres. Lower is better. The markers",
        "themselves are not used as samples: a mesh that passes through them",
        "says nothing about the surface between them.",
        "",
        "flat is what one camera view supports: the plate plane, with the",
        "markers' heights still unknown.",
    ])

    summary = "\n".join(lines) + "\n"
    (OUT / "summary.txt").write_text(summary, encoding="utf-8")
    print(summary)


if __name__ == "__main__":
    main()
    try:
        import slicer  # noqa: PLC0415 - only exists inside Slicer
    except ImportError:
        pass
    else:
        slicer.app.quit()

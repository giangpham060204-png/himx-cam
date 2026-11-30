"""Build a surface from marker points, with three methods side by side.

Run inside Slicer (it owns vtk):

    Slicer --no-splash --python-script rebuild.py

Inputs come from ``out/measured.json``. Two point sets are used:

* the true 3D points, which is what a depth source would provide;
* the single-view plate ``(x, y)`` at ``z = 0``, which is what one camera
  actually supports.

Every method writes an STL, the summary compares them against the true liver
surface, and a Slicer 3D view of all four is saved for the client.
"""

from __future__ import annotations

import json
import pathlib
import sys

import numpy as np
import vtk

HERE = pathlib.Path(__file__).resolve().parent
OUT = HERE / "out"
sys.path.insert(0, str(HERE))

import liver  # noqa: E402

COLOURS = {
    "real": (0.62, 0.42, 0.36),
    "hull": (0.30, 0.45, 0.69),
    "alpha": (0.87, 0.52, 0.32),
    "hoppe": (0.33, 0.66, 0.41),
    "flat": (0.55, 0.55, 0.55),
}
ORDER = ("hull", "alpha", "hoppe", "flat")
SPACING_MM = 135.0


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
    # Hoppe's field is noisy between sparse points; a light sinc smooth takes
    # the staircase off without moving the surface more than a fraction of a
    # millimetre.
    smooth = vtk.vtkWindowedSincPolyDataFilter()
    smooth.SetInputData(cubes.GetOutput())
    smooth.SetNumberOfIterations(15)
    smooth.SetPassBand(0.1)
    smooth.BoundarySmoothingOn()
    smooth.NonManifoldSmoothingOn()
    smooth.Update()
    return smooth.GetOutput()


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


def distances(poly, samples):
    probe = vtk.vtkImplicitPolyDataDistance()
    probe.SetInput(poly)
    values = np.asarray([abs(float(probe.EvaluateFunction(*point)))
                         for point in samples])
    coverage = float(np.mean(values <= 1.0))
    return float(np.mean(values)), float(np.max(values)), coverage


def _hide_decorations(renderer):
    """Hide the orientation cube and its letters, keep the model actors."""
    props = renderer.GetViewProps()
    props.InitTraversal()
    for _ in range(props.GetNumberOfItems()):
        prop = props.GetNextProp()
        if not prop.GetVisibility():
            continue
        if prop.IsA("vtkFollower") or prop.IsA("vtkCornerAnnotation"):
            prop.VisibilityOff()
            continue
        try:
            colour = tuple(round(value, 2) for value in prop.GetProperty().GetColor())
        except AttributeError:
            continue
        if colour == (1.0, 0.0, 1.0):
            prop.VisibilityOff()


def _capture(window, path):
    renderer = window.GetRenderers().GetFirstRenderer()
    renderer.SetBackground(0.97, 0.97, 0.97)
    renderer.SetBackground2(0.97, 0.97, 0.97)
    renderer.SetGradientBackground(False)
    window.Render()
    grabber = vtk.vtkWindowToImageFilter()
    grabber.SetInput(window)
    grabber.ReadFrontBufferOff()
    grabber.Update()
    writer = vtk.vtkPNGWriter()
    writer.SetFileName(str(path))
    writer.SetInputConnection(grabber.GetOutputPort())
    writer.Write()


def slicer_views(truth):
    """One Slicer 3D view per surface, saved for the montage."""
    import slicer  # noqa: PLC0415 - only exists inside Slicer

    layout = slicer.app.layoutManager()
    layout.setLayout(slicer.vtkMRMLLayoutNode.SlicerLayoutOneUp3DView)
    view = layout.threeDWidget(0).threeDView()
    view.setGradientBackground(False)
    view_node = view.mrmlViewNode()
    view_node.SetBackgroundColor(0.97, 0.97, 0.97)
    view_node.SetBackgroundColor2(0.97, 0.97, 0.97)

    window = view.renderWindow()
    renderer = window.GetRenderers().GetFirstRenderer()
    renderer.SetBackground(0.97, 0.97, 0.97)
    renderer.SetBackground2(0.97, 0.97, 0.97)
    renderer.SetGradientBackground(False)
    entries = []
    real_path = OUT / "real-liver.vtp"
    if real_path.exists() and truth.get("mesh"):
        entries.append(("real", real_path, False))
    else:
        stale = OUT / "view-real.png"
        if stale.exists():
            stale.unlink()
    entries.extend((name, OUT / f"{name}.stl", True) for name in ORDER)

    paths = []
    for name, model_path, edges in entries:
        slicer.mrmlScene.Clear()
        model = slicer.util.loadModel(str(model_path))
        model.SetName(name)
        display = model.GetDisplayNode()
        display.SetColor(*COLOURS[name])
        display.SetEdgeVisibility(edges)
        display.SetEdgeColor(0.25, 0.25, 0.25)
        display.SetLighting(True)

        window.Render()
        _hide_decorations(renderer)
        renderer.ResetCamera()
        camera = view.cameraNode().GetCamera()
        camera.Azimuth(25.0)
        camera.Elevation(28.0)
        camera.Dolly(1.1)
        renderer.ResetCameraClippingRange()
        window.Render()
        _hide_decorations(renderer)

        path = OUT / f"view-{name}.png"
        _capture(window, path)
        paths.append(path)
    return paths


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

    lateral = np.linalg.norm(plate_xy - truth[:, :2], axis=1)

    truth_doc = {}
    truth_path = OUT / "truth.json"
    if truth_path.exists():
        truth_doc = json.loads(truth_path.read_text(encoding="utf-8"))
    object_name = truth_doc.get("object_name", "mock liver")

    lines = [
        "markers-to-object: reconstruction summary",
        f"object: {object_name}",
        f"markers: {len(truth)} with a true position",
        f"plate homography residual: "
        f"{measured['plate_residual_mm']['mean']:.3f} mm mean, "
        f"{measured['plate_residual_mm']['max']:.3f} mm max",
        f"single-view (x, y) error: {lateral.mean():.2f} mm mean, "
        f"{lateral.max():.2f} mm max",
        "",
        f"{'method':<8}{'verts':>8}{'tris':>8}{'mean|d|':>10}{'max|d|':>10}"
        f"{'cover':>8}",
        "-" * 52,
    ]

    if truth_doc.get("surface_samples"):
        samples = np.asarray(truth_doc["surface_samples"], float)
    else:
        samples = liver.surface_samples()
    metrics = {}
    for name, method in (("hull", hull), ("alpha", alpha), ("hoppe", hoppe)):
        poly = method(truth)
        write_stl(poly, OUT / f"{name}.stl")
        mean, maximum, coverage = distances(poly, samples)
        metrics[name] = {"verts": poly.GetNumberOfPoints(),
                         "tris": poly.GetNumberOfPolys(),
                         "mean_mm": mean, "max_mm": maximum,
                         "coverage": coverage}
        lines.append(f"{name:<8}{poly.GetNumberOfPoints():>8}"
                     f"{poly.GetNumberOfPolys():>8}{mean:>10.2f}"
                     f"{maximum:>10.2f}{coverage * 100:>7.0f}%")

    sheet = flat(plate_xy)
    write_stl(sheet, OUT / "flat.stl")
    mean, maximum, coverage = distances(sheet, samples)
    metrics["flat"] = {"verts": sheet.GetNumberOfPoints(),
                       "tris": sheet.GetNumberOfPolys(),
                       "mean_mm": mean, "max_mm": maximum,
                       "coverage": coverage}
    lines.append(f"{'flat':<8}{sheet.GetNumberOfPoints():>8}"
                 f"{sheet.GetNumberOfPolys():>8}{mean:>10.2f}"
                 f"{maximum:>10.2f}{coverage * 100:>7.0f}%")

    (OUT / "metrics.json").write_text(json.dumps({
        "object": object_name,
        "markers": int(len(truth)),
        "plate_residual_mm": measured["plate_residual_mm"],
        "single_view_mm": {"mean": float(lateral.mean()),
                           "max": float(lateral.max())},
        "methods": metrics,
    }, indent=2), encoding="utf-8")

    lines.extend([
        "",
        "mean|d| and max|d| are the distance from 400 points on the true liver",
        "surface to the mesh, in millimetres. Lower is better. cover is the",
        "fraction of those points within 1 mm of the mesh: a torn surface can",
        "still have a low distance near its tear edges, and cover shows it.",
        "",
        "flat is what one camera view supports: the plate plane, with the",
        "markers' heights still unknown.",
    ])
    summary = "\n".join(lines) + "\n"
    (OUT / "summary.txt").write_text(summary, encoding="utf-8")
    print(summary)

    paths = slicer_views(truth_doc)
    print("slicer views: " + ", ".join(str(path) for path in paths))


if __name__ == "__main__":
    main()
    try:
        import slicer  # noqa: PLC0415 - only exists inside Slicer
    except ImportError:
        pass
    else:
        slicer.app.quit()

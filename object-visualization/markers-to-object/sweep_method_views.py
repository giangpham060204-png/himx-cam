"""One Slicer 3D view per marker count and method, for the 3-row grid.

Run inside Slicer after ``sweep.py`` has written the meshes:

    Slicer --no-splash --python-script sweep_method_views.py

Writes ``results/sweep/method-views/{n}-{method}.png`` for n = 70, 174, 278 and
method = hull, alpha, hoppe, flat. The markers are the true 3D points, so the
only thing that changes between a row and the next is how many there are.
"""

from __future__ import annotations

import json
import pathlib

import numpy as np
import vtk

HERE = pathlib.Path(__file__).resolve().parent
SWEEP = HERE / "results" / "sweep"
VIEWS = SWEEP / "method-views"
COUNTS = (70, 174, 278)
METHODS = ("hull", "alpha", "hoppe", "flat")
COLOURS = {
    "hull": (0.30, 0.45, 0.69),
    "alpha": (0.87, 0.52, 0.32),
    "hoppe": (0.33, 0.66, 0.41),
    "flat": (0.55, 0.55, 0.55),
}
INPUTS = {
    70: SWEEP / "inputs" / "markers-70.json",
    174: SWEEP / "inputs" / "markers-174.json",
    278: SWEEP / "inputs" / "markers-278.json",
}


def hide_decorations(renderer):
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
            colour = tuple(round(value, 2)
                           for value in prop.GetProperty().GetColor())
        except AttributeError:
            continue
        if colour == (1.0, 0.0, 1.0):
            prop.VisibilityOff()


def add_markers(renderer, points):
    vtk_points = vtk.vtkPoints()
    for point in points:
        vtk_points.InsertNextPoint(*point)
    poly = vtk.vtkPolyData()
    poly.SetPoints(vtk_points)
    sphere = vtk.vtkSphereSource()
    sphere.SetRadius(1.1)
    sphere.SetThetaResolution(8)
    sphere.SetPhiResolution(8)
    glyph = vtk.vtkGlyph3D()
    glyph.SetInputData(poly)
    glyph.SetSourceConnection(sphere.GetOutputPort())
    glyph.Update()
    mapper = vtk.vtkPolyDataMapper()
    mapper.SetInputConnection(glyph.GetOutputPort())
    actor = vtk.vtkActor()
    actor.SetMapper(mapper)
    actor.GetProperty().SetColor(0.10, 0.10, 0.10)
    renderer.AddActor(actor)
    return actor


def capture(window, path):
    renderer = window.GetRenderers().GetFirstRenderer()
    renderer.SetBackground(0.97, 0.97, 0.97)
    renderer.SetBackground2(0.97, 0.97, 0.97)
    renderer.SetGradientBackground(False)
    window.Render()
    grabber = vtk.vtkWindowToImageFilter()
    grabber.SetInput(window)
    grabber.SetScale(2)
    grabber.ReadFrontBufferOff()
    grabber.Update()
    writer = vtk.vtkPNGWriter()
    writer.SetFileName(str(path))
    writer.SetInputConnection(grabber.GetOutputPort())
    writer.Write()


def main():
    import slicer  # noqa: PLC0415

    VIEWS.mkdir(parents=True, exist_ok=True)
    layout = slicer.app.layoutManager()
    layout.setLayout(slicer.vtkMRMLLayoutNode.SlicerLayoutOneUp3DView)
    view = layout.threeDWidget(0).threeDView()
    view.setGradientBackground(False)
    view_node = view.mrmlViewNode()
    view_node.SetBackgroundColor(0.97, 0.97, 0.97)
    view_node.SetBackgroundColor2(0.97, 0.97, 0.97)
    window = view.renderWindow()
    renderer = window.GetRenderers().GetFirstRenderer()

    # One framing for every panel: the union of the markers and the real
    # liver, so a cap and the organ are drawn at the same scale and angle.
    real_path = HERE / "out" / "real-liver.vtp"
    lows, highs = [], []
    for input_path in INPUTS.values():
        doc = json.loads(input_path.read_text(encoding="utf-8"))
        points = np.asarray([item["xyz"] for item in doc["object"]], float)
        lows.append(points.min(axis=0))
        highs.append(points.max(axis=0))
    if real_path.exists():
        probe = vtk.vtkXMLPolyDataReader()
        probe.SetFileName(str(real_path))
        probe.Update()
        bounds = probe.GetOutput().GetBounds()
        lows.append(np.array([bounds[0], bounds[2], bounds[4]]))
        highs.append(np.array([bounds[1], bounds[3], bounds[5]]))
    low = np.min(np.asarray(lows), axis=0) - 4.0
    high = np.max(np.asarray(highs), axis=0) + 4.0
    frame = (low[0], high[0], low[1], high[1], low[2], high[2])

    marker_actor = None
    for count, input_path in INPUTS.items():
        doc = json.loads(input_path.read_text(encoding="utf-8"))
        markers = np.asarray([item["xyz"] for item in doc["object"]], float)
        for method in METHODS:
            mesh_path = SWEEP / "meshes" / f"{count}-xyz-{method}.stl"
            if not mesh_path.exists():
                print(f"missing {mesh_path}")
                continue
            if marker_actor is not None:
                renderer.RemoveActor(marker_actor)
            slicer.mrmlScene.Clear()

            model = slicer.util.loadModel(str(mesh_path))
            # STL has no coordinate system; Slicer reads it as LPS and flips
            # it. The marker spheres are added in RAS, so undo the flip or the
            # dots and the surface are 180 degrees apart.
            transform = slicer.mrmlScene.AddNewNodeByClass("vtkMRMLTransformNode")
            matrix = vtk.vtkMatrix4x4()
            matrix.SetElement(0, 0, -1.0)
            matrix.SetElement(1, 1, -1.0)
            transform.SetMatrixTransformToParent(matrix)
            model.SetAndObserveTransformNodeID(transform.GetID())
            display = model.GetDisplayNode()
            display.SetColor(*COLOURS[method])
            display.SetLighting(method != "flat")
            display.SetEdgeVisibility(method in ("hull", "alpha", "hoppe"))
            display.SetEdgeColor(0.25, 0.25, 0.25)
            marker_actor = add_markers(renderer, markers)

            window.Render()
            hide_decorations(renderer)
            renderer.ResetCamera(*frame)
            camera = view.cameraNode().GetCamera()
            camera.Azimuth(25.0)
            camera.Elevation(55.0)
            renderer.ResetCameraClippingRange()
            window.Render()
            hide_decorations(renderer)

            path = VIEWS / f"{count}-{method}.png"
            capture(window, path)
            print(f"view: {path}")

    if real_path.exists():
        if marker_actor is not None:
            renderer.RemoveActor(marker_actor)
            marker_actor = None
        slicer.mrmlScene.Clear()
        model = slicer.util.loadModel(str(real_path))
        transform = slicer.mrmlScene.AddNewNodeByClass("vtkMRMLTransformNode")
        matrix = vtk.vtkMatrix4x4()
        matrix.SetElement(0, 0, -1.0)
        matrix.SetElement(1, 1, -1.0)
        transform.SetMatrixTransformToParent(matrix)
        model.SetAndObserveTransformNodeID(transform.GetID())
        model.GetDisplayNode().SetColor(0.62, 0.42, 0.36)
        real_markers = np.asarray(
            [item["xyz"] for item in json.loads(
                INPUTS[278].read_text(encoding="utf-8"))["object"]], float)
        marker_actor = add_markers(renderer, real_markers)
        window.Render()
        hide_decorations(renderer)
        renderer.ResetCamera(*frame)
        camera = view.cameraNode().GetCamera()
        camera.Azimuth(25.0)
        camera.Elevation(55.0)
        renderer.ResetCameraClippingRange()
        window.Render()
        hide_decorations(renderer)
        path = VIEWS / "real.png"
        capture(window, path)
        print(f"view: {path}")


if __name__ == "__main__":
    main()
    try:
        import slicer  # noqa: PLC0415
    except ImportError:
        pass
    else:
        slicer.app.quit()

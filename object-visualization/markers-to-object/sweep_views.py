"""One Slicer 3D view per marker-count and input-mode cell.

Run inside Slicer after ``sweep.py`` has written the meshes:

    Slicer --no-splash --python-script sweep_views.py

Reads ``results/sweep/meshes/{n}-{mode}-hoppe.stl`` and the matching marker
set in ``results/sweep/inputs/``, then writes
``results/sweep/views/{n}-{mode}.png``. The xyz panels show the true 3D
markers; the xy panels show the plane position (z = 0) that one camera and the
plate homography actually measure.
"""

from __future__ import annotations

import json
import pathlib

import numpy as np
import vtk

HERE = pathlib.Path(__file__).resolve().parent
SWEEP = HERE / "results" / "sweep"
VIEWS = SWEEP / "views"
INPUTS = {
    70: SWEEP / "inputs" / "markers-70.json",
    174: SWEEP / "inputs" / "markers-174.json",
    278: SWEEP / "inputs" / "markers-278.json",
}
COLOURS = {"xyz": (0.33, 0.66, 0.41), "xy": (0.55, 0.55, 0.55)}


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
    sphere.SetRadius(1.3)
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
    actor.GetProperty().SetColor(0.12, 0.12, 0.12)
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

    marker_actor = None
    for count, input_path in INPUTS.items():
        doc = json.loads(input_path.read_text(encoding="utf-8"))
        markers = np.asarray([item["xyz"] for item in doc["object"]], float)
        for mode in ("xy", "xyz"):
            if marker_actor is not None:
                renderer.RemoveActor(marker_actor)
                marker_actor = None
            method = "alpha" if mode == "xyz" else "flat"
            mesh_path = SWEEP / "meshes" / f"{count}-{mode}-{method}.stl"
            if not mesh_path.exists():
                print(f"missing {mesh_path}")
                continue
            slicer.mrmlScene.Clear()
            model = slicer.util.loadModel(str(mesh_path))
            # Slicer reads STL as LPS and flips it; the marker spheres are in
            # RAS. Undo the flip so the dots sit on the surface.
            transform = slicer.mrmlScene.AddNewNodeByClass("vtkMRMLTransformNode")
            matrix = vtk.vtkMatrix4x4()
            matrix.SetElement(0, 0, -1.0)
            matrix.SetElement(1, 1, -1.0)
            transform.SetMatrixTransformToParent(matrix)
            model.SetAndObserveTransformNodeID(transform.GetID())
            colour = (0.87, 0.52, 0.32) if mode == "xyz" else (0.55, 0.55, 0.55)
            model.GetDisplayNode().SetColor(*colour)
            model.GetDisplayNode().SetLighting(mode == "xyz")
            model.GetDisplayNode().SetEdgeVisibility(mode == "xyz")
            model.GetDisplayNode().SetEdgeColor(0.25, 0.25, 0.25)

            points = markers.copy()
            if mode == "xy":
                points[:, 2] = 0.0
            marker_actor = add_markers(renderer, points)

            window.Render()
            hide_decorations(renderer)
            renderer.ResetCamera()
            camera = view.cameraNode().GetCamera()
            camera.Azimuth(25.0)
            camera.Elevation(80.0 if mode == "xy" else 55.0)
            renderer.ResetCameraClippingRange()
            window.Render()
            hide_decorations(renderer)
            path = VIEWS / f"{count}-{mode}.png"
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

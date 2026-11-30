# Markers to object

A sandbox for turning marker positions seen in camera images into a 3D
object surface. It exists to compare reconstruction methods on the same
marker set and to show, with numbers, what one camera view can and cannot
measure. The mock object is a **liver** — two lobes, a notch and a fissure —
because a convex dome flatters the convex hull and a liver does not.

## The one thing to know

A marker's pixel gives two coordinates. The third — depth — does not come
from the image. The plate homography maps a pixel to the **plane** the plate
lies on, so a marker above that plane is placed further out than it really
is. The error grows with height: 25 mm above the plate, 500 mm from the
camera, a point 35 mm off-axis lands about 1.8 mm too far out.

So every method is run twice:

* **true** — the 3D points the demo scene was built from. This is what a
  depth source would give: the arm, a second calibrated view, or a template.
* **single-view** — the `(x, y)` the plate mapping actually measures, with
  `z = 0`.

The gap between the two is the depth problem, drawn to scale.

## Pipeline

1. `make_scene.py` renders `out/scene.png`: a plate with four square markers
   and a mock liver (`liver.py`) carrying round markers, plus `out/truth.json`
   with the exact 3D points and their pixels.
2. `find_markers.py` detects squares and circles in the image, fits the plate
   homography through the four squares, and maps every circle to plate
   millimetres. Writes `out/measured.json` and prints the error against the
   truth.
3. `rebuild.py` (inside Slicer) builds surfaces with three methods and writes
   STL files, `out/summary.txt` and `out/metrics.json`.
4. `plot_results.py` draws two pictures: `out/comparison.png` (the four
   surfaces side by side) and `out/slicer-3d.png` (the same four, each from a
   real Slicer 3D view, with its error). The Slicer montage is the picture to
   send to a client.

No new dependencies: `numpy` and `cv2` are in `.venv`; `vtk` comes with
Slicer.

## Methods compared

| Method | What it is | Good at | Loses |
|---|---|---|---|
| `hull` | `vtkDelaunay3D` | the outer envelope, robust | every concavity |
| `alpha` | `vtkDelaunay3D` with an alpha | a tight surface where points are dense | holes where they are not |
| `hoppe` | `vtkSurfaceReconstructionFilter` + marching cubes + light smoothing | a smooth, closed surface | fine detail; can bridge gaps and fold the surface where points are thin |

`flat` is also written: a `vtkDelaunay2D` sheet from the single-view
`(x, y)` at `z = 0`. That is the surface a single camera view actually
supports.

A Vietnamese walk-through — what to open, what each number means, and why
there are four methods — is in `HUONG-DAN.md`.

## Running

```bash
object-visualization/markers-to-object/run_demo.sh
```

or step by step:

```bash
.venv/bin/python object-visualization/markers-to-object/make_scene.py
.venv/bin/python object-visualization/markers-to-object/find_markers.py
DISPLAY=:100 ~/Downloads/Slicer-5.12.3-linux-amd64/Slicer --no-splash \
  --python-script object-visualization/markers-to-object/rebuild.py
```

Outputs land in `out/` (git-ignored).

## What the demo measured

Mock liver, 73 markers about 6 mm apart, camera 500 mm above the plate:

| Step | Number |
|---|---|
| plate homography residual | 0.000 mm |
| single-view `(x, y)` error | 1.12 mm mean, 2.46 mm max |
| `hull` vs the true liver | 1.79 mm mean, 8.62 mm max |
| `alpha` vs the true liver | 1.13 mm mean, 13.64 mm max |
| `hoppe` vs the true liver | 0.79 mm mean, 7.17 mm max |
| plate plane vs the true liver | 21.18 mm mean, 33.97 mm max |

The last row is the point: one camera view, with the plate mapping alone,
supports a plane whose error is the object's height. The three methods only
become comparable once that height is supplied — here by the scene, in a real
system by the arm, a second calibrated view, or a template.

Two numbers to read carefully:

* `hull`'s **max** is the notch: the convex hull bridges the concavity that
  the liver has and the markers trace. The mean is small because most of the
  liver is convex; the error is concentrated where it is not.
* `hoppe`'s mean is the lowest and its picture is the roughest. It reaches
  the points but folds the surface where they are thin, and it closes the
  unseen bottom. A low mean does not mean a good shape.

## Adding a method

Add a function in `rebuild.py` that takes an `N x 3` numpy array and returns
a `vtkPolyData`, then register it in `METHODS`. The STL, the summary table
and the distance check are automatic.

## Limits of this demo

* The scene is synthetic, and the organ is a procedural mock — two rotated
  ellipses and a groove, not anatomy. The point is the pipeline and the
  arithmetic, not the camera or the anatomy.
* The four plate squares are matched to their millimetres by image order
  (top-left, top-right, bottom-left, bottom-right). A real plate has labels
  or a fixed click order, which is what the existing module already does.
* Square versus circle is decided by blob area. That is a demo
  simplification; a real detector would use a tag dictionary.

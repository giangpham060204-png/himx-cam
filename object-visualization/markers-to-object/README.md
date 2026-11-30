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

## Real liver (BodyParts3D)

`run_real.sh` swaps the mock for a real liver surface. The mesh is the seven
Couinaud segments of **BodyParts3D 4.0** (DBCLS, CC BY 4.0 — see
`assets/ASSETS.md`), merged, posed with the diaphragmatic surface up, scaled
to 110 mm wide and placed on `z = 0`. `mesh_prep.py` casts one ray per
millimetre from above, samples 83 markers on the visible surface and writes
`out/real-liver.vtp` for the ground-truth panel.

| Step | Number |
|---|---|
| markers | 83, on a 5,382 mm² footprint, 83.5 mm tall |
| single-view `(x, y)` error | 3.87 mm mean, 8.57 mm max |
| `hull` vs the true liver | 2.26 mm mean, 14.20 mm max, 52% covered |
| `alpha` vs the true liver | 1.19 mm mean, 9.35 mm max, 67% covered |
| `hoppe` vs the true liver | 0.89 mm mean, 7.64 mm max, 71% covered |
| plate plane vs the true liver | 48.26 mm mean, 83.53 mm max, 0% covered |

The numbers move for real reasons: the liver is 83.5 mm tall (the mock is 34),
so the single-view error and `flat` grow; the porta hepatis is a deep cleft,
so `hull` bridges 14 mm; `hoppe` reaches the points but folds inside the
cleft, where the markers are sparse.

`cover` is the fraction of the 400 truth points within 1 mm of the mesh. It
is there because a distance measure flatters a torn surface: a point near a
hole still has a mesh edge close by. `hoppe` scores 71%, not 100%, and the
picture shows why.

The mesh loads in Slicer like any model (`File → Add Data`, or drag the
`.obj`/`.vtp` in). That was checked on this install: 62,669 vertices,
114,234 faces.

## Marker-count sweep

`sweep.py` runs the four methods on the same liver with 70, 174 and 278
markers, once with true 3D markers (`xyz`) and once with the plane position
only (`xy`, z = 0). The 400 truth points are the same for every row.

| markers | mode | hull | alpha | hoppe | flat |
|---|---|---|---|---|---|
| 70 (<100) | xyz | 2.69 / 48% | 1.69 / 57% | 1.16 / 57% | 49.85 / 0% |
| 174 (>100) | xyz | 2.59 / 56% | 0.77 / 81% | 0.48 / 86% | 49.83 / 0% |
| 278 (>200) | xyz | 2.54 / 64% | 0.42 / 90% | 0.35 / 94% | 49.83 / 0% |
| any | xy | degenerate | degenerate | 49.83 / 0% | 49.83 / 0% |

Cells are `mean mm / coverage`. Two findings:

* **Without z, the method does not matter**: every surface collapses to the
  plate plane, about 49.8 mm mean and 0% coverage. Hull and alpha are
  degenerate because all the points are coplanar.
* **With z, density helps alpha and hoppe, not hull**: hull stays near 2.6 mm
  and its coverage only moves 48 → 64%, because the porta hepatis is a
  concavity. No number of markers makes a convex hull concave.

The plot is `results/sweep/error-vs-count.png`; the raw numbers are
`results/sweep/summary.json` and `summary.md`.

`results/summary.png` puts the object, the four surfaces, the sweep and the
numbers on one page — the picture to send. `results/sweep/sweep-montage.png`
is the same style for the count grid: real liver, then 70 / 174 / 278 rows
and `(x, y)` / `(x, y, z)` columns. `results/sweep/grid-by-count.png` is the
`slicer-3d.png` layout with one row per marker count: real, then the four
methods, with the markers drawn on each surface. `results/sweep/markers-grid.png` shows the
marker clouds themselves with height colour.

## Running

```bash
object-visualization/markers-to-object/run_demo.sh     # procedural mock
object-visualization/markers-to-object/run_real.sh     # real BodyParts3D liver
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

Mock liver, 52 markers about 8 mm apart, camera 500 mm above the plate:

| Step | Number |
|---|---|
| plate homography residual | 0.000 mm |
| single-view `(x, y)` error | 1.09 mm mean, 2.21 mm max |
| `hull` vs the true liver | 1.79 mm mean, 8.31 mm max |
| `alpha` vs the true liver | 1.15 mm mean, 8.93 mm max |
| `hoppe` vs the true liver | 0.81 mm mean, 8.21 mm max |
| plate plane vs the true liver | 21.15 mm mean, 33.97 mm max |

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

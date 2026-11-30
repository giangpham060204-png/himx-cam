# Saved results

Two runs, both produced on 2026-11-30 from the code at this commit. They are
deterministic: running `run_demo.sh` or `run_real.sh` again gives the same
numbers and the same meshes.

## PDF summary

`marker-to-object.pdf` — four pages: the marker-count grid, the four methods
with their limitations, prior approaches in surgery, and the results table
with the sweep plot and the limitation list. Images are embedded at 300 dpi. Regenerate with `.venv/bin/python make_pdf.py`.

## One-page summary

`summary.png` is the picture to send: input scene, ground truth, the four
surfaces with their numbers, the marker-count sweep and the table. Regenerate
it with `.venv/bin/python make_summary_image.py` from the repo root.

| Folder | Object | Markers |
|---|---|---|
| `mock/` | procedural mock liver (`liver.py`) | 52 |
| `real-liver/` | BodyParts3D 4.0 liver, seven Couinaud segments merged | 83 |
| `sweep/` | the same liver at 70 / 174 / 278 markers, `xyz` vs `xy` | 70–278 |

## Files in each folder

| File | What it is |
|---|---|
| `slicer-3d.png` | the picture for the client: real/ground truth plus the four surfaces, each from a real Slicer 3D view |
| `comparison.png` | the same four surfaces drawn with matplotlib |
| `scene.png` | the input image: four plate squares, round markers |
| `summary.txt` | the table, as text |
| `metrics.json` | the same numbers, machine-readable |
| `truth.json` | the markers' true 3D positions and the truth samples used for scoring |
| `measured.json` | detected pixels, the plate homography result and the lateral error |
| `*.stl` | the four meshes (`hull`, `alpha`, `hoppe`, `flat`) |

## Mock liver

```
plate homography residual   0.000 mm
single-view (x, y)          1.09 mm mean, 2.21 mm max
hull                        1.79 mm mean,  8.31 mm max, 53% cover
alpha                       1.15 mm mean,  8.93 mm max, 60% cover
hoppe                       0.81 mm mean,  8.21 mm max, 74% cover
flat                       21.15 mm mean, 33.97 mm max,  0% cover
```

## Real liver (BodyParts3D)

Posed with the diaphragmatic surface up, scaled to 110 mm wide, 83.5 mm tall,
5,382 mm² footprint.

```
plate homography residual   0.000 mm
single-view (x, y)          3.87 mm mean, 8.57 mm max
hull                        2.26 mm mean, 14.20 mm max, 52% cover
alpha                       1.19 mm mean,  9.35 mm max, 67% cover
hoppe                       0.89 mm mean,  7.64 mm max, 71% cover
flat                       48.26 mm mean, 83.53 mm max,  0% cover
```

`cover` is the fraction of the 400 truth points within 1 mm of the mesh. The
distance alone flatters a torn surface: a point near a hole still has a mesh
edge close by.

The posed ground-truth mesh (`out/real-liver.vtp`, ~4 MB) is not copied here;
`mesh_prep.py` regenerates it from `assets/liver-bodyparts3d.obj`.

## Marker-count sweep (`sweep/`)

`sweep.py` with the sets in `sweep/inputs/`. Same 400 truth points in every
row; `xyz` uses the true 3D markers, `xy` uses the plane position with
`z = 0`.

| markers | mode | hull | alpha | hoppe | flat |
|---|---|---|---|---|---|
| 70 (<100) | xyz | 2.69 / 48% | 1.69 / 57% | 1.16 / 57% | 49.85 / 0% |
| 174 (>100) | xyz | 2.59 / 56% | 0.77 / 81% | 0.48 / 86% | 49.83 / 0% |
| 278 (>200) | xyz | 2.54 / 64% | 0.42 / 90% | 0.35 / 94% | 49.83 / 0% |
| any | xy | degenerate | degenerate | 49.83 / 0% | 49.83 / 0% |

See `error-vs-count.png` for the plot, `summary.json` / `summary.md` for the
raw numbers.

## Grid by marker count (`sweep/grid-by-count.png`)

The same layout as `slicer-3d.png`, with one row per marker count: `real`
then `hull`, `alpha`, `hoppe`, `flat`, each a Slicer 3D view with its mean and
max under it. Rows: 70, 174, 278 markers. The markers are drawn as spheres on
each surface, so a row shows both the density and what each method does with
it. In the `flat` column the spheres float at their true heights above the
plane — that is the missing z, drawn.

## Slicer-style grid (`sweep/sweep-montage.png`)

The same layout as `slicer-3d.png`: the real liver on top, then one row per
marker count (70 / 174 / 278) and one column per input mode. Each cell is a
Slicer 3D view of the surface that input supports — `flat` in the `(x, y)`
column, `alpha` in the `(x, y, z)` column — with the mean error and coverage
under it. The `(x, y)` column is rendered near top-down so the plane and the
markers are both visible.

## Marker grid (`sweep/markers-grid.png`)

The same liver sampled with 70, 174 and 278 markers, in `(x, y)` (z = 0) and
`(x, y, z)`, coloured by height. Each cell also shows the surface that input
supports: `flat` in the plane column, `alpha` in the 3D column. The left
column is the answer to "one camera": no height, so every method collapses to
about 49.8 mm mean and 0% coverage.

The six individual Slicer views are in `sweep/views/` (alpha or flat surface
plus the markers).

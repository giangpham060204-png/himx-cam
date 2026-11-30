"""Sweep marker count and input mode through the four reconstruction methods.

Run inside Slicer:

    Slicer --no-splash --python-script sweep.py -- \
        --sets 50:/tmp/opencode/sweep/markers-50.json \
               150:/tmp/opencode/sweep/markers-150.json \
               250:/tmp/opencode/sweep/markers-250.json \
        --out /tmp/opencode/sweep

Each set is a ``mesh_prep.py`` output. Two modes are run per set:

* ``xyz`` — the true 3D marker positions, as a depth source would give them.
* ``xy``  — only the plane position, ``z = 0``, which is what one camera and
  the plate homography actually measure.

The error is always measured against the same 400 points on the true liver
surface, so the sets are comparable.
"""

from __future__ import annotations

import argparse
import json
import pathlib
import sys

import numpy as np

HERE = pathlib.Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))

import rebuild  # noqa: E402

METHODS = (
    ("hull", lambda points: rebuild.hull(points)),
    ("alpha", lambda points: rebuild.alpha(points)),
    ("hoppe", lambda points: rebuild.hoppe(points)),
    ("flat", lambda points: rebuild.flat(points[:, :2])),
)


def parse_args():
    argv = sys.argv[1:]
    if "--" in argv:
        argv = argv[argv.index("--") + 1:]
    parser = argparse.ArgumentParser()
    parser.add_argument("--sets", nargs="+", required=True,
                        help="label:path pairs")
    parser.add_argument("--out", default=str(HERE / "out" / "sweep"))
    return parser.parse_args(argv)


def measure(points, samples, mesh_dir=None, stem=""):
    rows = {}
    for name, method in METHODS:
        try:
            poly = method(points)
        except Exception as exc:  # noqa: BLE001 - reported, not hidden
            rows[name] = {"status": f"failed: {exc}"}
            continue
        if poly.GetNumberOfPolys() == 0:
            rows[name] = {"status": "degenerate (coplanar points)"}
            continue
        if mesh_dir is not None:
            mesh_dir.mkdir(parents=True, exist_ok=True)
            rebuild.write_stl(poly, mesh_dir / f"{stem}-{name}.stl")
        mean, maximum, coverage = rebuild.distances(poly, samples)
        rows[name] = {
            "status": "ok",
            "verts": poly.GetNumberOfPoints(),
            "tris": poly.GetNumberOfPolys(),
            "mean_mm": mean,
            "max_mm": maximum,
            "coverage": coverage,
        }
    return rows


def main():
    args = parse_args()
    out_dir = pathlib.Path(args.out)
    out_dir.mkdir(parents=True, exist_ok=True)

    mesh_dir = out_dir / "meshes"
    sets = []
    for entry in args.sets:
        label, path = entry.split(":", 1)
        doc = json.loads(pathlib.Path(path).read_text(encoding="utf-8"))
        markers = np.asarray([item["xyz"] for item in doc["object"]], float)
        samples = np.asarray(doc["surface_samples"], float)
        xy = np.column_stack([markers[:, :2], np.zeros(len(markers))])
        sets.append({
            "label": label,
            "markers": int(len(markers)),
            "xyz": measure(markers, samples, mesh_dir,
                            f"{len(markers)}-xyz"),
            "xy": measure(xy, samples, mesh_dir,
                          f"{len(markers)}-xy"),
        })

    summary = {
        "object": "BodyParts3D liver",
        "truth_samples": 400,
        "sets": sets,
    }
    (out_dir / "summary.json").write_text(
        json.dumps(summary, indent=2), encoding="utf-8")

    lines = [
        "# Marker-count sweep",
        "",
        "| markers | mode | method | mean mm | max mm | cover |",
        "|---|---|---|---|---|---|",
    ]
    for item in sets:
        for mode in ("xyz", "xy"):
            for name, _ in METHODS:
                row = item[mode][name]
                if row["status"] != "ok":
                    lines.append(f"| {item['markers']} | {mode} | {name} | "
                                 f"— | — | {row['status']} |")
                else:
                    lines.append(
                        f"| {item['markers']} | {mode} | {name} | "
                        f"{row['mean_mm']:.2f} | {row['max_mm']:.2f} | "
                        f"{row['coverage'] * 100:.0f}% |")
    (out_dir / "summary.md").write_text("\n".join(lines) + "\n",
                                        encoding="utf-8")
    print("\n".join(lines))


if __name__ == "__main__":
    main()
    try:
        import slicer  # noqa: PLC0415
    except ImportError:
        pass
    else:
        slicer.app.quit()

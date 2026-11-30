"""Render a synthetic scene for the marker-to-object experiments.

A plate with four square markers sits on z = 0; an object carries round
markers. By default the object is the procedural mock liver in ``liver.py``;
with ``--from out/mesh-truth.json`` it is a prepared real mesh (``mesh_prep.py``).

The camera is a plain pinhole 500 mm above the plate, so the arithmetic is
easy to check by hand: one millimetre at z = 0 is one pixel.

Everything is deterministic. A change in the pipeline shows up as a change in
the numbers, not in the scene.
"""

from __future__ import annotations

import argparse
import json
import pathlib

import cv2
import numpy as np

import liver

HERE = pathlib.Path(__file__).resolve().parent
OUT = HERE / "out"

WIDTH = HEIGHT = 320
FOCAL = 500.0
CENTRE = (160.0, 160.0)
CAMERA_Z = 500.0

# Plate millimetres, in the order the detector will see them in the image:
# top-left, top-right, bottom-left, bottom-right.
PLATE_MM = [(-75.0, 55.0), (75.0, 55.0), (-75.0, -55.0), (75.0, -55.0)]


def project(points, camera=None):
    """Pixels for 3D points, with the camera looking down -Z from CAMERA_Z."""
    camera = camera or {}
    focal = float(camera.get("focal", FOCAL))
    centre = camera.get("centre") or list(CENTRE)
    camera_z = float(camera.get("z", CAMERA_Z))
    points = np.asarray(points, float)
    depth = camera_z - points[:, 2]
    return np.stack(
        [float(centre[0]) + focal * points[:, 0] / depth,
         float(centre[1]) - focal * points[:, 1] / depth],
        axis=1,
    )


def render(plate_pixels, object_pixels):
    """A grayscale picture with four 7x7 squares and round dots."""
    rng = np.random.default_rng(7)
    image = 90.0 + rng.normal(0.0, 6.0, (HEIGHT, WIDTH))
    image = np.clip(image, 0.0, 255.0).astype(np.uint8)
    for u, v in plate_pixels:
        left, top = int(round(u)) - 3, int(round(v)) - 3
        cv2.rectangle(image, (left, top), (left + 6, top + 6), 235, -1)
    for u, v in object_pixels:
        cv2.circle(image, (int(round(u)), int(round(v))), 2, 235, -1)
    image = cv2.GaussianBlur(image, (3, 3), 0.6)
    return image


def parse_args():
    parser = argparse.ArgumentParser()
    parser.add_argument("--from", dest="source",
                        help="mesh_prep.py output; default is the mock liver")
    return parser.parse_args()


def main():
    args = parse_args()
    OUT.mkdir(parents=True, exist_ok=True)

    source = None
    if args.source:
        source = json.loads(pathlib.Path(args.source).read_text(encoding="utf-8"))
        camera = source.get("camera", {})
        plate_mm = [tuple(point) for point in source["plate_mm"]]
        points = np.asarray([entry["xyz"] for entry in source["object"]], float)
        name = source.get("object_name", "real organ")
    else:
        camera = {}
        plate_mm = PLATE_MM
        points = liver.markers()
        name = "mock liver"

    plate_points = [(x, y, 0.0) for x, y in plate_mm]
    plate_pixels = project(plate_points, camera)
    object_pixels = project(points, camera)

    image = render(plate_pixels, object_pixels)
    scene_path = OUT / "scene.png"
    cv2.imwrite(str(scene_path), image)

    truth = {
        "camera": {
            "width": WIDTH, "height": HEIGHT,
            "focal": float(camera.get("focal", FOCAL)),
            "centre": camera.get("centre") or list(CENTRE),
            "z": float(camera.get("z", CAMERA_Z)),
        },
        "object_name": name,
        "plate_mm": [list(point) for point in plate_mm],
        "plate_pixels": [[float(u), float(v)] for u, v in plate_pixels],
        "object": [
            {"id": index + 1,
             "xyz": [float(value) for value in point],
             "pixel": [float(u), float(v)]}
            for index, (point, (u, v)) in enumerate(zip(points, object_pixels))
        ],
    }
    if source and source.get("surface_samples"):
        truth["surface_samples"] = source["surface_samples"]
    if source and source.get("mesh"):
        truth["mesh"] = source["mesh"]
    truth_path = OUT / "truth.json"
    truth_path.write_text(json.dumps(truth, indent=2), encoding="utf-8")

    print(f"object: {name}")
    print(f"scene: {scene_path}")
    print(f"truth: {truth_path}  ({len(points)} markers, "
          f"{len(plate_mm)} plate markers)")


if __name__ == "__main__":
    main()

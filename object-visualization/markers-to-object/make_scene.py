"""Render a synthetic scene for the marker-to-object experiments.

A plate with four square markers sits on z = 0; a mock liver (two lobes, a
notch and a fissure) carries round markers. The camera is a plain pinhole
500 mm above the plate, so the arithmetic is easy to check by hand: one
millimetre at z = 0 is one pixel.

Everything is deterministic. A change in the pipeline shows up as a change in
the numbers, not in the scene.
"""

from __future__ import annotations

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


def project(points):
    """Pixels for 3D points, with the camera looking down -Z from CAMERA_Z."""
    points = np.asarray(points, float)
    depth = CAMERA_Z - points[:, 2]
    return np.stack(
        [CENTRE[0] + FOCAL * points[:, 0] / depth,
         CENTRE[1] - FOCAL * points[:, 1] / depth],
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
        cv2.circle(image, (int(round(u)), int(round(v))), 1, 235, -1)
    image = cv2.GaussianBlur(image, (3, 3), 0.6)
    return image


def main():
    OUT.mkdir(parents=True, exist_ok=True)

    plate_points = [(x, y, 0.0) for x, y in PLATE_MM]
    plate_pixels = project(plate_points)
    liver_points = liver.markers()
    liver_pixels = project(liver_points)

    image = render(plate_pixels, liver_pixels)
    scene_path = OUT / "scene.png"
    cv2.imwrite(str(scene_path), image)

    truth = {
        "camera": {
            "width": WIDTH, "height": HEIGHT, "focal": FOCAL,
            "centre": list(CENTRE), "z": CAMERA_Z,
        },
        "object_name": "mock liver",
        "plate_mm": [list(point) for point in PLATE_MM],
        "plate_pixels": [[float(u), float(v)] for u, v in plate_pixels],
        "object": [
            {"id": index + 1,
             "xyz": [float(value) for value in point],
             "pixel": [float(u), float(v)]}
            for index, (point, (u, v)) in enumerate(zip(liver_points, liver_pixels))
        ],
    }
    truth_path = OUT / "truth.json"
    truth_path.write_text(json.dumps(truth, indent=2), encoding="utf-8")

    print(f"scene: {scene_path}")
    print(f"truth: {truth_path}  ({len(liver_points)} liver markers, "
          f"{len(PLATE_MM)} plate markers)")


if __name__ == "__main__":
    main()

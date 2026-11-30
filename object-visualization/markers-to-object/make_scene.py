"""Render a synthetic scene for the marker-to-object experiments.

A plate with four square markers sits on z = 0; a dome carries round markers.
The camera is a plain pinhole 500 mm above the plate, so the arithmetic is
easy to check by hand: one millimetre at z = 0 is one pixel.

Everything is deterministic. A change in the pipeline shows up as a change in
the numbers, not in the scene.
"""

from __future__ import annotations

import json
import math
import pathlib

import cv2
import numpy as np

HERE = pathlib.Path(__file__).resolve().parent
OUT = HERE / "out"

WIDTH = HEIGHT = 320
FOCAL = 500.0
CENTRE = (160.0, 160.0)
CAMERA_Z = 500.0

# Plate millimetres, in the order the detector will see them in the image:
# top-left, top-right, bottom-left, bottom-right.
PLATE_MM = [(-55.0, 50.0), (55.0, 50.0), (-55.0, -50.0), (55.0, -50.0)]

DOME_RADIUS = 35.0
DOME_HEIGHT = 25.0
DOME_RINGS = 4


def project(points):
    """Pixels for 3D points, with the camera looking down -Z from CAMERA_Z."""
    points = np.asarray(points, float)
    depth = CAMERA_Z - points[:, 2]
    return np.stack(
        [CENTRE[0] + FOCAL * points[:, 0] / depth,
         CENTRE[1] - FOCAL * points[:, 1] / depth],
        axis=1,
    )


def dome_points():
    """A closed dome: one top point, then rings down to the rim at z = 0."""
    points = [(0.0, 0.0, DOME_HEIGHT)]
    for ring in range(1, DOME_RINGS + 1):
        radius = DOME_RADIUS * ring / DOME_RINGS
        z = DOME_HEIGHT * math.sqrt(max(0.0, 1.0 - (radius / DOME_RADIUS) ** 2))
        count = 6 * ring
        for index in range(count):
            angle = 2.0 * math.pi * index / count
            points.append((radius * math.cos(angle), radius * math.sin(angle), z))
    return np.asarray(points, float)


def render(plate_pixels, dome_pixels):
    """A grayscale picture with four 7x7 squares and round dots."""
    rng = np.random.default_rng(7)
    image = 90.0 + rng.normal(0.0, 6.0, (HEIGHT, WIDTH))
    image = np.clip(image, 0.0, 255.0).astype(np.uint8)
    for u, v in plate_pixels:
        left, top = int(round(u)) - 3, int(round(v)) - 3
        cv2.rectangle(image, (left, top), (left + 6, top + 6), 235, -1)
    for u, v in dome_pixels:
        cv2.circle(image, (int(round(u)), int(round(v))), 2, 235, -1)
    image = cv2.GaussianBlur(image, (3, 3), 0.6)
    return image


def main():
    OUT.mkdir(parents=True, exist_ok=True)

    plate_points = [(x, y, 0.0) for x, y in PLATE_MM]
    plate_pixels = project(plate_points)
    dome = dome_points()
    dome_pixels = project(dome)

    image = render(plate_pixels, dome_pixels)
    scene_path = OUT / "scene.png"
    cv2.imwrite(str(scene_path), image)

    truth = {
        "camera": {
            "width": WIDTH, "height": HEIGHT, "focal": FOCAL,
            "centre": list(CENTRE), "z": CAMERA_Z,
        },
        "plate_mm": [list(point) for point in PLATE_MM],
        "plate_pixels": [[float(u), float(v)] for u, v in plate_pixels],
        "object": [
            {"id": index + 1,
             "xyz": [float(value) for value in point],
             "pixel": [float(u), float(v)]}
            for index, (point, (u, v)) in enumerate(zip(dome, dome_pixels))
        ],
    }
    truth_path = OUT / "truth.json"
    truth_path.write_text(json.dumps(truth, indent=2), encoding="utf-8")

    print(f"scene: {scene_path}")
    print(f"truth: {truth_path}  ({len(dome)} object markers, "
          f"{len(PLATE_MM)} plate markers)")


if __name__ == "__main__":
    main()

"""Find the markers in the rendered scene and map them to plate millimetres.

Detection is deliberately simple: threshold, contours, and square-versus-round
by blob area. The point of the experiment is what happens after the pixel, so
the detector is kept small and its assumptions are written down instead of
hidden in a model.

The four plate squares become the homography. Every round marker is then
mapped to the plate plane and compared with the truth the scene was built
from. That comparison is the depth problem in one number.
"""

from __future__ import annotations

import json
import pathlib
import sys

import cv2
import numpy as np

HERE = pathlib.Path(__file__).resolve().parent
ROOT = HERE.parents[1]
sys.path.insert(0, str(ROOT))

from targeting.marker_plate import fit_homography, to_plate  # noqa: E402

OUT = HERE / "out"
SQUARE_MIN_AREA = 30.0
ROW_BUCKET_PX = 25.0


def detect(image_path):
    """Return (square centres, round centres), each a list of (u, v)."""
    image = cv2.imread(str(image_path), cv2.IMREAD_GRAYSCALE)
    if image is None:
        raise SystemExit(f"cannot read {image_path}")
    _, binary = cv2.threshold(image, 140, 255, cv2.THRESH_BINARY)
    contours, _ = cv2.findContours(
        binary, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_SIMPLE)

    squares, circles = [], []
    for contour in contours:
        area = cv2.contourArea(contour)
        if area < 1.5:
            continue
        moments = cv2.moments(contour)
        if moments["m00"] == 0.0:
            continue
        centre = (moments["m10"] / moments["m00"],
                  moments["m01"] / moments["m00"])
        (squares if area >= SQUARE_MIN_AREA else circles).append(centre)
    return squares, circles


def plate_order(squares):
    """Top-left, top-right, bottom-left, bottom-right, by image position."""
    return sorted(squares,
                  key=lambda point: (int(point[1] // ROW_BUCKET_PX), point[0]))


def nearest_truth(pixel, truth, limit=3.0):
    best, best_distance = None, limit
    for entry in truth:
        u, v = entry["pixel"]
        distance = ((u - pixel[0]) ** 2 + (v - pixel[1]) ** 2) ** 0.5
        if distance < best_distance:
            best, best_distance = entry, distance
    return best


def main():
    scene_path = OUT / "scene.png"
    truth_path = OUT / "truth.json"
    for path in (scene_path, truth_path):
        if not path.exists():
            raise SystemExit(f"missing {path}; run make_scene.py first")

    truth = json.loads(truth_path.read_text(encoding="utf-8"))
    squares, circles = detect(scene_path)
    if len(squares) != 4:
        raise SystemExit(f"expected four plate squares, found {len(squares)}")
    if not circles:
        raise SystemExit("no round markers found")
    expected = len(truth["object"])
    if len(circles) != expected:
        print(f"warning: {expected} markers in the scene, {len(circles)} "
              f"detected (dots may have merged)")

    plate_pixels = plate_order(squares)
    plate_mm = [tuple(point) for point in truth["plate_mm"]]
    homography = fit_homography(plate_pixels, plate_mm)

    residuals = [
        float(np.hypot(*(np.asarray(to_plate(homography, u, v)) - np.asarray(mm))))
        for (u, v), mm in zip(plate_pixels, plate_mm)
    ]

    points, errors = [], []
    for pixel in circles:
        plate_xy = to_plate(homography, *pixel)
        match = nearest_truth(pixel, truth["object"])
        entry = {"pixel": [float(pixel[0]), float(pixel[1])],
                 "plate_xy": [float(plate_xy[0]), float(plate_xy[1])]}
        if match is not None:
            entry["true_xyz"] = [float(value) for value in match["xyz"]]
            entry["true_xyz"][2] = float(match["xyz"][2])
            errors.append(float(np.hypot(plate_xy[0] - match["xyz"][0],
                                         plate_xy[1] - match["xyz"][1])))
        points.append(entry)

    measured = {
        "plate_residual_mm": {
            "mean": float(np.mean(residuals)),
            "max": float(np.max(residuals)),
        },
        "points": points,
    }
    measured_path = OUT / "measured.json"
    measured_path.write_text(json.dumps(measured, indent=2), encoding="utf-8")

    if errors:
        matched = [entry for entry in points if "true_xyz" in entry]
        worst = int(np.argmax(errors))
        high = [error for entry, error in zip(matched, errors)
                if entry["true_xyz"][2] > 15.0]
        print(f"plate homography residual: mean {np.mean(residuals):.3f} mm, "
              f"max {np.max(residuals):.3f} mm")
        print(f"single-view lateral error: mean {np.mean(errors):.2f} mm, "
              f"max {np.max(errors):.2f} mm over {len(errors)} markers")
        print("  worst marker: z = %.1f mm, radius %.1f mm, error %.2f mm" % (
            matched[worst]["true_xyz"][2],
            float(np.hypot(*matched[worst]["true_xyz"][:2])),
            errors[worst]))
        if high:
            print(f"  markers above z = 15 mm: {np.mean(high):.2f} mm mean "
                  f"error over {len(high)} markers")
    print(f"measured: {measured_path}  ({len(points)} object markers)")


if __name__ == "__main__":
    main()

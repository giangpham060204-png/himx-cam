"""A mock liver, as a height field: two lobes, a notch and a fissure.

It is not anatomy. It is a shape with the two features that matter for the
experiment: a **concave** outline (the notch) and a **groove** across the top.
A convex dome would flatter the convex hull; a liver does not.

Everything is a pure function of ``(x, y)``, so the scene, the reconstruction
and the error samples all describe the same object. z = 0 is the table.
"""

from __future__ import annotations

import math

import numpy as np

RIGHT = {"centre": (12.0, 0.0), "axes": (38.0, 30.0),
         "angle": -12.0, "height": 34.0}
LEFT = {"centre": (-34.0, -6.0), "axes": (22.0, 17.0),
        "angle": 8.0, "height": 22.0}
NOTCH = {"centre": (30.0, -26.0), "axes": (13.0, 9.0), "angle": 0.0}
GROOVE = {"x": -6.0, "sigma": 5.0, "depth": 7.0}

# x0, x1, y0, y1 in millimetres.
BOUNDS = (-62.0, 56.0, -42.0, 38.0)


def _ellipse(x, y, spec):
    angle = math.radians(spec["angle"])
    dx = np.asarray(x, float) - spec["centre"][0]
    dy = np.asarray(y, float) - spec["centre"][1]
    u = dx * math.cos(angle) + dy * math.sin(angle)
    v = -dx * math.sin(angle) + dy * math.cos(angle)
    a, b = spec["axes"]
    return (u / a) ** 2 + (v / b) ** 2


def inside(x, y):
    """True where the liver covers the table."""
    right = _ellipse(x, y, RIGHT) <= 1.0
    left = _ellipse(x, y, LEFT) <= 1.0
    notch = _ellipse(x, y, NOTCH) < 1.0
    return (right | left) & ~notch


def height(x, y):
    """Top surface in millimetres, and 0 outside the footprint."""
    q_right = _ellipse(x, y, RIGHT)
    q_left = _ellipse(x, y, LEFT)
    right = RIGHT["height"] * np.sqrt(np.maximum(0.0, 1.0 - q_right))
    left = LEFT["height"] * np.sqrt(np.maximum(0.0, 1.0 - q_left))
    top = np.maximum(right, left)
    groove = GROOVE["depth"] * np.exp(
        -((np.asarray(x, float) - GROOVE["x"]) / GROOVE["sigma"]) ** 2)
    z = top - groove
    return np.where(inside(x, y), np.maximum(z, 0.0), 0.0)


def _thin(points, minimum):
    """Greedy: keep a point only if it is far enough from every kept one."""
    kept = []
    for point in points:
        if all((point[0] - other[0]) ** 2 + (point[1] - other[1]) ** 2
               >= minimum ** 2 for other in kept):
            kept.append(point)
    return kept


def markers(spacing=8.0, jitter=2.0, minimum=6.5, seed=5):
    """Markers on the visible top surface, on a jittered grid."""
    rng = np.random.default_rng(seed)
    x0, x1, y0, y1 = BOUNDS
    grid = []
    y = y0
    while y <= y1:
        x = x0
        while x <= x1:
            px = x + rng.uniform(-jitter, jitter)
            py = y + rng.uniform(-jitter, jitter)
            grid.append((px, py))
            x += spacing
        y += spacing
    grid = [(px, py) for px, py in grid if bool(inside(px, py))]
    grid = _thin(grid, minimum)
    grid.sort(key=lambda point: (round(point[1] / 5.0), point[0]))
    return np.asarray([(x, y, float(height(x, y))) for x, y in grid], float)


def surface_samples(count=400, seed=9):
    """Points spread over the true top surface, for the error check."""
    rng = np.random.default_rng(seed)
    x0, x1, y0, y1 = BOUNDS
    samples = []
    while len(samples) < count:
        x = rng.uniform(x0, x1)
        y = rng.uniform(y0, y1)
        if bool(inside(x, y)):
            samples.append((x, y, float(height(x, y))))
    return np.asarray(samples, float)

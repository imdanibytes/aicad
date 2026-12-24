"""A propeller blade's wing sections: their outline, and what the air does to them.

The outline is NACA's 44xx (4% camber at 40% of the chord), near what most small propellers are cut to, its trailing edge
left as thick as the blade can be made. Lift, drag and moment are read from `sections.json`, worked out once with XFOIL
(`tools/propeller_sections.py`) at the low Reynolds numbers small propellers run at, in rough air and in smooth. A trailing
edge's thickness is in the outline and not in the drag. Past 18 degrees a section has stalled, and Viterna's flat-plate
formula carries on from there.

Pure Python: never imports OCP or `aicad.kernel`."""
import json
import math
from functools import lru_cache
from pathlib import Path

import numpy as np

CAMBER, CAMBER_AT = 0.04, 0.4
AROUND = 24  # points along each surface of an outline
DRAG_BROADSIDE = 1.29  # Viterna's 1.11 + 0.018 x aspect ratio, a blade about 10 times as long as wide
AIR_ROUGH, AIR_SMOOTH = 0, 1  # the two states of the air the table is read in


@lru_cache
def _table():
    data = json.loads(Path(__file__).with_name("sections.json").read_text(encoding="utf-8"))
    values = np.array([data["lift"], data["drag"], data["moment"]])  # (what, air, thickness, Reynolds, angle)
    return np.array(data["thick"]) / 100, np.log(data["reynolds"]), np.array(data["angles"]), values


def _between(grid, x):
    """`(i, share)`: `x` between `grid[i]` and `grid[i + 1]`, held at the grid's ends."""
    x = np.clip(x, grid[0], grid[-1])
    i = np.clip(np.searchsorted(grid, x, side="right") - 1, 0, len(grid) - 2)
    return i, (x - grid[i]) / (grid[i + 1] - grid[i])


def coefficients(angle, reynolds, thick, air: int) -> np.ndarray:
    """Lift, drag and quarter-chord moment coefficients at `angle` (rad), all arrays that broadcast together."""
    thicks, logs, angles, values = _table()
    angle, reynolds, thick = np.broadcast_arrays(angle, reynolds, thick)
    (i, u), (j, v), (k, w) = (_between(thicks, thick), _between(logs, np.log(reynolds)),
                              _between(angles, np.degrees(angle)))
    out = 0.0
    for di, dj, dk in np.ndindex(2, 2, 2):
        share = (u if di else 1 - u) * (v if dj else 1 - v) * (w if dk else 1 - w)
        out = out + share * values[:, air, i + di, j + dj, k + dk]
    last = math.radians(angles[-1])
    past = angle > last
    if past.any():
        s, c = math.sin(last), math.cos(last)
        a = np.clip(angle[past], last, math.pi / 2)
        lift, drag = out[0][past], out[1][past]
        out[0][past] = (DRAG_BROADSIDE / 2 * np.sin(2 * a)
                        + (lift - DRAG_BROADSIDE * s * c) * s / c**2 * np.cos(a)**2 / np.sin(a))
        out[1][past] = DRAG_BROADSIDE * np.sin(a)**2 + (drag - DRAG_BROADSIDE * s**2) / c * np.cos(a)
    return out


ZERO_LIFT = math.radians(-4.15)  # NACA 44xx: the angle it lifts nothing at, by thin-aerofoil theory


def angle_for(lift: float, reynolds: float, thick: float) -> float:
    """The least angle (rad) a section lifts `lift` at, between rough and smooth air; its best lift's where it cannot."""
    _, _, angles, _ = _table()
    at = np.radians(angles)
    got = sum(coefficients(at, reynolds, thick, air)[0] for air in (AIR_ROUGH, AIR_SMOOTH)) / 2
    top = int(np.argmax(got))
    over = np.flatnonzero(got[:top + 1] >= lift)
    if not len(over) or over[0] == 0:
        return float(at[top if not len(over) else 0])
    i = over[0]
    return float(at[i - 1] + (lift - got[i - 1]) / (got[i] - got[i - 1]) * (at[i] - at[i - 1]))


def outline(thick: float, edge: float) -> np.ndarray:
    """`(2 * AROUND, 2)`: a section's outline on a chord of 1, x from the leading edge and y up, from the trailing edge along
    the top, round the nose and back beneath. `edge`: how thick the trailing edge is left, a share of the chord."""
    x = (1 - np.cos(np.pi * (1 - np.arange(AROUND) / AROUND))) / 2
    half = 5 * thick * (0.2969 * np.sqrt(x) - 0.1260 * x - 0.3516 * x**2 + 0.2843 * x**3 - 0.1036 * x**4) + x * edge / 2
    fore = x < CAMBER_AT
    span = np.where(fore, CAMBER_AT, 1 - CAMBER_AT)
    mean = np.where(fore, CAMBER / span**2 * (2 * CAMBER_AT * x - x**2),
                    CAMBER / span**2 * (1 - 2 * CAMBER_AT + 2 * CAMBER_AT * x - x**2))
    slope = np.arctan(2 * CAMBER / span**2 * (CAMBER_AT - x))
    aside = np.stack([-np.sin(slope), np.cos(slope)], axis=1) * half[:, None]
    middle = np.stack([x, mean], axis=1)
    return np.concatenate([middle + aside, (middle - aside)[::-1]])


def polygon(points) -> tuple:
    """`(area, centre, second)` of a closed outline: its area, its centroid and the integrals of x², xy and y² about it."""
    x, y = points.T
    x1, y1 = np.roll(x, -1), np.roll(y, -1)
    cross = x * y1 - x1 * y
    area = cross.sum() / 2
    cx, cy = ((x + x1) * cross).sum() / (6 * area), ((y + y1) * cross).sum() / (6 * area)
    xx = ((x * x + x * x1 + x1 * x1) * cross).sum() / 12 - area * cx * cx
    yy = ((y * y + y * y1 + y1 * y1) * cross).sum() / 12 - area * cy * cy
    xy = ((x * y1 + 2 * x * y + 2 * x1 * y1 + x1 * y) * cross).sum() / 24 - area * cx * cy
    sign = math.copysign(1.0, area)
    return abs(area), (cx, cy), (sign * xx, sign * xy, sign * yy)


def fourth(points) -> float:
    """The integral of (x² + y²)² over a closed outline, about the origin: exact, a triangle from there to each side."""
    a, b = points, np.roll(points, -1, axis=0)
    aa, ab, bb = (a * a).sum(axis=1), (a * b).sum(axis=1), (b * b).sum(axis=1)
    cross = a[:, 0] * b[:, 1] - b[:, 0] * a[:, 1]
    # |u a + v b|^4 over the triangle u, v >= 0, u + v <= 1
    whole = (aa * aa + bb * bb) / 30 + aa * ab / 30 + ab * bb / 30 + (4 * ab * ab + 2 * aa * bb) / 180
    return abs(float((cross * whole).sum()))


__all__ = ["AIR_ROUGH", "AIR_SMOOTH", "ZERO_LIFT", "angle_for", "coefficients", "fourth", "outline", "polygon"]

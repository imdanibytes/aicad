"""The forces in a linkage's pins and slides while it runs (`linkage_forces`): each moving link's weight times its
acceleration, balanced by its pins, its slides and what pushes on it from outside. The links are rigid and their joints
without friction or play, so the answer is that of the drawn mechanism running at a steady drive speed.

In the linkage's plane: mm, N, N·mm, s, and masses in tonnes (N = tonne·mm/s²). Pure Python and numpy."""
import math
from dataclasses import dataclass

import numpy as np

from aicad.kits.mech.linkage import LinkPin

TURN = 0.25  # deg or mm: the drive's step the accelerations are read over


@dataclass(frozen=True)
class LinkWeight:
    """A link's `mass` (tonne), its `centre` (u, v) in its own frame and its `inertia` about it, turning in the plane
    (tonne·mm²)."""

    mass: float
    centre: tuple
    inertia: float


@dataclass(frozen=True)
class LinkMotion:
    """A link at one instant: its frame's `origin` (u, v) and `turn` (rad), the origin's acceleration `a` (mm/s²), its
    turning `rate` (rad/s) and `spin_up` (rad/s²)."""

    origin: tuple
    turn: float
    a: tuple
    rate: float
    spin_up: float


@dataclass(frozen=True)
class LinkageForces:
    """`pins`: name -> the force (u, v) in N that the pin's link `a` puts on its link `b`; `slides`: name -> `(force
    along the slide's normal, moment)` its `b` puts on its `a`; `drive`: the torque (N·mm) or force (N) that keeps the
    drive at its speed; `motion`: id(link) -> `LinkMotion`."""

    pins: dict
    slides: dict
    drive: float
    motion: dict


def _turned(f, p) -> np.ndarray:
    c, s = math.cos(f), math.sin(f)
    return np.array([c * p[0] - s * p[1], s * p[0] + c * p[1]])


def _turning(p, f) -> float:
    return p[0] * f[1] - p[1] * f[0]


def motions(lk, at: float, speed: float) -> dict:
    """id(link) -> `LinkMotion` with the drive at `at` (its unit, deg or mm) moving steadily at `speed` (that unit a
    second)."""
    poses = [lk.closes(at + k * TURN) for k in (-2, -1, 0, 1, 2)]
    out = {}
    for link in lk.links:
        q = np.array([p[id(link)] for p in poses], float)
        q[:, 2] = np.unwrap(q[:, 2])
        rate = (q[0] - 8 * q[1] + 8 * q[3] - q[4]) / (12 * TURN) * speed
        up = (-q[0] + 16 * q[1] - 30 * q[2] + 16 * q[3] - q[4]) / (12 * TURN ** 2) * speed ** 2
        out[id(link)] = LinkMotion(tuple(q[2, :2]), q[2, 2], tuple(up[:2]), rate[2], up[2])
    return out


def linkage_forces(lk, at: float, speed: float, weights: dict, pushes=()) -> LinkageForces:
    """The forces in `lk` (a `mech.Linkage`) with its drive at `at` moving at `speed`; `weights` is id(link) ->
    `LinkWeight` of each moving link, `pushes` what acts from outside, each `(link, point (u, v) in the plane, force
    (u, v))`."""
    motion = motions(lk, at, speed)
    moving = [link for link in lk.links if link is not lk.ground]
    row = {id(link): 3 * i for i, link in enumerate(moving)}
    names = [("pin", p, k) for p in lk.pins for k in (0, 1)] + [("slide", s, k) for s in lk.slides for k in (0, 1)]
    names.append(("drive", lk.drive, 0))
    a, b = np.zeros((3 * len(moving), len(names))), np.zeros(3 * len(moving))
    centre = {}
    for link in moving:
        w, m = weights[id(link)], motion[id(link)]
        arm = _turned(m.turn, w.centre)
        centre[id(link)] = np.array(m.origin) + arm
        acc = np.array(m.a) + m.spin_up * np.array([-arm[1], arm[0]]) - m.rate ** 2 * arm
        r = row[id(link)]
        b[r:r + 2], b[r + 2] = w.mass * acc, w.inertia * m.spin_up

    def put(column, link, point, force=(0.0, 0.0), moment=0.0):
        if id(link) in row:
            r = row[id(link)]
            a[r:r + 2, column] += force
            a[r + 2, column] += moment + _turning(point - centre[id(link)], force)

    for i, (kind, j, k) in enumerate(names):
        on_a, on_b = motion[id(j.a)], motion[id(j.b)]
        point = np.array(on_a.origin) + _turned(on_a.turn, j.pa)
        unit = np.eye(2)[k]
        if kind == "pin":
            put(i, j.b, point, unit), put(i, j.a, point, -unit)
        elif kind == "slide" and k == 0:
            along = _turned(on_b.turn, j.along)
            normal = np.array([-along[1], along[0]])
            put(i, j.a, point, normal), put(i, j.b, point, -normal)
        elif kind == "slide" or isinstance(j, LinkPin):
            sign = 1.0 if kind == "slide" else -1.0  # a drive pin turns its b
            put(i, j.a, point, moment=sign), put(i, j.b, point, moment=-sign)
        else:
            along = _turned(on_b.turn, j.along)
            put(i, j.a, point, along), put(i, j.b, point, -along)
    for link, point, force in pushes:
        if id(link) in row:
            r = row[id(link)]
            b[r:r + 2] -= force
            b[r + 2] -= _turning(np.array(point) - centre[id(link)], force)
    x = np.linalg.solve(a, b)  # as many forces as balances: `Linkage` takes no other
    got = {(kind, j.name, k): float(v) for (kind, j, k), v in zip(names, x)}
    return LinkageForces({p.name: (got["pin", p.name, 0], got["pin", p.name, 1]) for p in lk.pins},
                         {s.name: (got["slide", s.name, 0], got["slide", s.name, 1]) for s in lk.slides},
                         float(x[-1]), motion)


__all__ = ["LinkMotion", "LinkWeight", "LinkageForces", "linkage_forces", "motions"]

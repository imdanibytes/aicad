"""Where the screws through a group of parts press them together (`pressed`), read from their holes: the screws need not
be drawn. A head's press widens by 30 degrees through what it clamps, a nut's from the other side (Shigley's
frusta, VDI 2230), and beyond it the parts only lie on each other: bolted sheet opens there under the least pull.

How far it widens is not well known: presses measured by ultrasound widen by 41 degrees between ground faces, 68 where one
is turned and 70 in Ito's tests (Marshall, Lewis and Dwyer-Joyce, Strain 42, 2006, table 2). So each ring has its
`ends`: no wider than the head, where the parts are pressed whatever else is so, and as wide as was ever measured."""
import math

import numpy as np

from aicad.catalog import Bolt
from aicad.core.graph import ModelError
from aicad.hole.kernel.hole_checks import Rays
from aicad.kernel.connections import graph
from aicad.kits.solid.bolted import REACH, PressRing

SPREADS = tuple(math.tan(math.radians(a)) for a in (30, 0, 70))  # as taken, the least and the most
FAR = 1e4  # mm: how far before a screw its rays start
RAYS, UNDER = 8, 0.9  # round each screw, this share of its head out: under its rim, clear of its hole


def _bears(s, where: str) -> tuple:
    """The radius screw `s`'s head bears on, and its nut's (0: it has none, its thread is in the part)."""
    if not isinstance(s.screw, Bolt):
        raise ModelError(f"{where}: its hole names a thread and no screw, so how wide a head presses there is not known; "
                         f"name the screw in the hole it passes, hole.clearance(M5)", code="bad-check-args")
    face = s.screw.form.dw if s.screw.form is not None else None
    head = face or (0.9 if s.screw.head == "hex" else 1.0) * s.screw.head_d.value
    nut = 0.95 * s.screw.nut_af.value if s.kind == "clearance" and s.screw.nut_af is not None else 0.0
    return head / 2, nut / 2


def _runs(rays, point, axis) -> list:
    """`(from, to)`: the material on the whole line through `point` along `axis`, by distance from it."""
    at = [t - FAR for t in rays.params(tuple(point - FAR * axis), tuple(axis))]
    return [(lo, hi) for lo, hi in zip(at, at[1:]) if rays.inside(tuple(point + (lo + hi) / 2 * axis))]


def _stack(rays: dict, point, axis) -> list:
    """The runs of material `(from, to, child)` that touch at `point` of the line along `axis`, one to the next, in order."""
    runs = sorted((*run, n) for n, r in rays.items() for run in _runs(r, point, axis))
    stacks = []
    for run in runs:
        if stacks and run[0] <= stacks[-1][-1][1] + REACH:
            stacks[-1].append(run)
        else:
            stacks.append([run])
    return next((s for s in stacks if s[0][0] - REACH <= 0 <= s[-1][1] + REACH), [])


def pressed(node, frame, parts) -> dict:
    """Two of `parts` (a frozenset of their ids), children of the evaluated `node`, -> the `PressRing`s, in the frame of the
    evaluated `frame`, in which the screws through both press them together."""
    g, out, every = graph(node), {}, {}
    ours = {n: id(k.part) for n, k in g.kids.items() if any(k.part is p for p in parts)}
    for s in g.all_screws:
        if s.a not in ours or s.b not in ours:
            continue
        where = f"the screw through {g.kids[s.a].part.path} into {g.kids[s.b].part.path}"
        head, nut = _bears(s, where)
        rays = {n: every.setdefault(n, Rays(g.kids[n].shape)) for n in (s.a, s.b, *(n for n, _ in s.clamped))}
        axis = np.asarray(s.axis)
        u, v = np.linalg.svd(axis[None])[2][1:]
        meets = {}
        for turn in np.arange(RAYS) * 2 * np.pi / RAYS:
            stack = _stack(rays, np.asarray(s.point) + UNDER * head * (np.cos(turn) * u + np.sin(turn) * v), axis)
            for (_, at, a), (_, _, b) in zip(stack, stack[1:]):
                if a in ours and b in ours and a != b:
                    wide = [min(head + spread * (at - stack[0][0]), nut + spread * (stack[-1][1] - at) if nut else math.inf)
                            for spread in SPREADS]
                    meets.setdefault((frozenset((ours[a], ours[b])), round(at, 2)), []).append(wide)
        for (two, at), wide in meets.items():
            middle = np.asarray(s.point) + at * axis
            local = np.asarray(frame.to_local(tuple(middle)))
            way = np.asarray(frame.to_local(tuple(middle + axis))) - local
            taken, *ends = map(float, np.median(wide, axis=0))
            out[two] = (*out.get(two, ()), PressRing(tuple(map(float, local)), tuple(map(float, way)), taken, tuple(ends)))
    return out


__all__ = ["pressed"]

"""A split housing's shared bore, read off the bodies (`aicad.kits.mech.split`): each part's half is its concave
cylinder faces on the boring bar's axis at the bar's radius, the turn they span about it and their stretch along it.

- `stretches(built, origin, direction, r, world=)`: one part's halves (`Half`), one per stretch along the axis it
  seats the bar over (a gearbox's front and back walls: two), in its placed (`world`) or own axes; `halves` sums them.
- `run`: the `mech.split_bores_ok` check: each part's half is half a turn in every stretch, so the two halves together
  go the whole way round (the split passes through the axis); else it fails, naming how far off the axis it passes.
- `split_rows`: the hole table's rows of a part's split bores (`aicad.hole.kernel.fab_holes.hole_rows`), one per
  stretch: its half, its fit, "bored with <other> bolted on", through where the part ends at both its ends."""
import math
from dataclasses import dataclass

import numpy as np
from OCP.BRepAdaptor import BRepAdaptor_Surface
from OCP.BRepTools import BRepTools
from OCP.GeomAbs import GeomAbs_Cylinder
from OCP.TopAbs import TopAbs_REVERSED

from aicad.kernel.faces import faces_of

PARALLEL = 1 - 1e-6  # |cos| of two directions this close: one axis
ON = 0.01  # mm: an axis this near the bar's, a radius this near its, is the bar's
HALF = math.radians(0.5)  # a half within this of half a turn is a half: the split passes through the axis


@dataclass(frozen=True)
class Half:
    """One part's share of a split bore: `turn`, the angle (rad) its faces span about the axis, `t0` and `t1` their
    stretch along it from the bar's start (mm), `faces` how many, `radial` the unit direction (x, y, z) from the
    axis to its middle (empty for halves summed over stretches)."""

    turn: float
    t0: float
    t1: float
    faces: int
    radial: tuple = ()


def _faces_on(shape, o, d, r: float) -> list:
    """`[(t0, t1, start, span, radial)]`: each concave cylinder face of `shape` on the axis through `o` along `d` at
    radius `r`: its stretch along the axis from `o` (mm), the angle (rad) its arc starts at about `d` (from a fixed
    perpendicular, counter-clockwise about `d`) and spans, and the unit radial at its middle."""
    e1 = np.cross(d, (1.0, 0.0, 0.0) if abs(d[0]) < 0.9 else (0.0, 1.0, 0.0))
    e1 /= np.linalg.norm(e1)
    e2 = np.cross(d, e1)
    out = []
    for f in faces_of(shape):
        s = BRepAdaptor_Surface(f)
        if s.GetType() != GeomAbs_Cylinder or f.Orientation() != TopAbs_REVERSED:  # a shaft or a boss is no bore
            continue
        c = s.Cylinder()
        a, loc = c.Axis().Direction(), c.Axis().Location()
        da, pa = np.array((a.X(), a.Y(), a.Z())), np.array((loc.X(), loc.Y(), loc.Z()))
        w = pa - o
        if abs(float(da @ d)) < PARALLEL or np.linalg.norm(w - float(w @ d) * d) > ON or abs(c.Radius() - r) > ON:
            continue
        u0, u1, v0, v1 = BRepTools.UVBounds_s(f)

        def at(u, v, s=s):
            q = s.Value(u, v)
            return np.array((q.X(), q.Y(), q.Z())) - o

        def angle(u, v=(v0 + v1) / 2):
            q = at(u, v)
            return math.atan2(float(q @ e2), float(q @ e1))

        span = u1 - u0
        ts = [float(at((u0 + u1) / 2, v) @ d) for v in (v0, v1)]
        mid = at((u0 + u1) / 2, (v0 + v1) / 2)
        radial = mid - float(mid @ d) * d
        ccw = math.remainder(angle(u0 + min(span, math.pi) / 2) - angle(u0), 2 * math.pi) > 0
        out.append((min(ts), max(ts), angle(u0) if ccw else angle(u1), span, radial / np.linalg.norm(radial)))
    return out


def _covered(arcs) -> float:
    """The angle (rad) the union of `arcs` (`(start, span)`, counter-clockwise) covers on the circle."""
    if any(span >= 2 * math.pi - 1e-9 for _, span in arcs):
        return 2 * math.pi
    spans = sorted((a % (2 * math.pi), a % (2 * math.pi) + span) for a, span in arcs)
    spans += [(a + 2 * math.pi, b + 2 * math.pi) for a, b in spans]  # once more round: an arc across the seam
    merged = []
    for a, b in spans:
        if merged and a <= merged[-1][1] + 1e-9:
            merged[-1][1] = max(merged[-1][1], b)
        else:
            merged.append([a, b])
    lo = spans[0][0]
    return min(2 * math.pi, sum(min(b, lo + 2 * math.pi) - a for a, b in merged if a < lo + 2 * math.pi))


def stretches(built, origin, direction, r: float, world: bool = True) -> list:
    """`built`'s halves of the bore of radius `r` on the axis through `origin` along `direction` (unit), one `Half`
    per stretch along the axis (its faces whose spans meet or overlap), in order along it: a bar through two walls
    of one part (a gearbox's front and back seats) is two stretches, each its own half. Its `body` as placed
    (`world`) or its `local_body` in its own axes."""
    shape = (built.body if world else built.local_body).shape
    o, d = np.asarray(origin, float), np.asarray(direction, float)
    groups, end = [], -math.inf
    for face in sorted(_faces_on(shape, o, d, r), key=lambda x: x[0]):
        if face[0] > end + ON:
            groups.append([])
        groups[-1].append(face)
        end = max(end, face[1])
    out = []
    for g in groups:
        t1 = max(x[1] for x in g)
        big = max(g, key=lambda x: x[3])
        out.append(Half(_covered([(x[2], x[3]) for x in g]), g[0][0], t1, len(g), tuple(float(c) for c in big[4])))
    return out


def halves(built, origin, direction, r: float, world: bool = True) -> Half:
    """`built`'s half of the bore of radius `r` on the axis through `origin` along `direction` (unit), its `body`
    as placed (`world`) or its `local_body` in its own axes: all its stretches (`stretches`) together, their turns
    summed and their span from the first's start to the last's end."""
    got = stretches(built, origin, direction, r, world)
    if not got:
        return Half(0.0, 0.0, 0.0, 0)
    return Half(sum(h.turn for h in got), got[0].t0, got[-1].t1, sum(h.faces for h in got))


def _open(shape, o, d, radial, t: float, r: float) -> bool:
    """Whether the bore's end at `t` along the axis opens out of `shape`: no material just past it, inside the
    bore's radius on the part's side (a blind half-bore's bottom is there)."""
    from OCP.BRepClass3d import BRepClass3d_SolidClassifier
    from OCP.gp import gp_Pnt
    from OCP.TopAbs import TopAbs_IN

    q = o + t * d + 0.5 * r * radial
    k = BRepClass3d_SolidClassifier(shape, gp_Pnt(*(float(c) for c in q)), 1e-7)
    return k.State() != TopAbs_IN


def _offset(r: float, turn: float) -> float:
    """How far off the axis a plane cuts a circle of radius `r` leaving an arc of `turn` (rad) on one side."""
    return abs(r * math.cos(min(turn, 2 * math.pi) / 2))


def _turns(got) -> str:
    """A part's stretches' turns, as said: "180.0deg", or "180.0deg and 180.0deg" for a bar through two walls."""
    return " and ".join(f"{math.degrees(h.turn):.1f}deg" for h in got)


def run(node, decl, call):
    from aicad.checks import FAIL, PASS
    from aicad.kernel.measure import _child, _result

    a, b = _child(node, decl.a, decl), _child(node, decl.b, decl)
    p, q = np.asarray(decl.start, float), np.asarray(decl.end, float)
    # the bar's ends in the world: the assembly is placed as its children are (`Built.to_world`)
    o = np.asarray(node.to_world(tuple(p)), float)
    e = np.asarray(node.to_world(tuple(q)), float)
    d = (e - o) / float(np.linalg.norm(e - o))
    r = decl.d / 2
    got = {x.part.name: stretches(x, o, d, r) for x in (a, b)}  # each part's halves, one per stretch it seats
    na, nb = decl.a.name, decl.b.name
    ha, hb = got[na], got[nb]
    shown = f"{_turns(ha)}; {_turns(hb)}" if len(ha) > 1 or len(hb) > 1 else f"{_turns(ha)} and {_turns(hb)}"
    words = f"Ø{decl.d:g}, {na}'s half spans {_turns(ha)} about the axis, {nb}'s {_turns(hb)}" + \
        (" (one per stretch it seats)" if len(ha) > 1 or len(hb) > 1 else "")
    missed = [n for n, h in got.items() if not h]
    if missed:
        return _result(node, decl, FAIL, f"{decl.label}: the bar misses {' and '.join(missed)}: no half-bore Ø{decl.d:g} "
                       f"on its axis; move the bar (start=, end=) onto the split, or bore each part on its own "
                       f"(hole.bore)", shown, "180deg each")
    off_by = [h for h in ha + hb if abs(h.turn - math.pi) > HALF]
    if off_by:
        # how far off: read on the longest stretch off half a turn (a sliver where the bar grazes a roof between
        # walls is no measure of the split)
        off = _offset(r, max(off_by, key=lambda h: h.t1 - h.t0).turn)
        # each stretch of the one part and what of the other's seats it: together the whole turn where they meet
        wholes = [x.turn + sum(y.turn for y in hb if y.t0 < x.t1 - ON and y.t1 > x.t0 + ON) for x in ha]
        gap = "" if all(abs(w - 2 * math.pi) < HALF for w in wholes) else \
            f"; together {' and '.join(f'{math.degrees(w):.1f}deg' for w in wholes)}, not the whole turn: the " \
            f"parts don't meet at the bore"
        return _result(node, decl, FAIL, f"{decl.label}: {words}: the split between them passes {off:.3g}mm off the "
                       f"bore's axis{gap}: split the housing through the axis (its joint face on the bar's line), or "
                       f"bore each part on its own (hole.bore)", shown, "180deg each")
    return _result(node, decl, PASS, f"{decl.label}: {words}, split through its axis, bored in one setup", shown,
                   "180deg each")


def split_rows(node, frame, profile, assembly) -> list:
    """`[(rows, axes)]`: for each split bore of `assembly` (the `Built` holding `node`) that cuts `node`'s part, its
    hole table rows (one `HoleRow`, no letter yet) and its axis `(mouth, direction)` in the part's own axes."""
    from aicad.fab.tables import HoleCall, HoleRow
    from aicad.hole.kernel.fab_holes import _cells_of, _face_name, _setup_of
    from aicad.kits.mech.split import bores_of

    if assembly is None:
        return []
    out = []
    for call, a, b, start, end, dia, fit in bores_of(assembly.part):
        name = node.part.name
        if name not in (a, b):
            continue
        other = b if name == a else a
        p0, p1 = assembly.to_world(start), assembly.to_world(end)
        o, e = np.asarray(node.to_local(p0), float), np.asarray(node.to_local(p1), float)
        d = (e - o) / float(np.linalg.norm(e - o))
        shape = node.local_body.shape
        for h in stretches(node, o, d, dia / 2, world=False):  # one row per stretch: a bar through two walls, two
            radial = np.asarray(h.radial, float)
            # open at an end: no material just past it (the part's own extent, not the bar's ends: a bar ending
            # flush with the part, or a stretch through one wall of two, is through)
            at0 = _open(shape, o, d, radial, h.t0 - 10 * ON, dia / 2)
            at1 = _open(shape, o, d, radial, h.t1 + 10 * ON, dia / 2)
            through = at0 and at1
            # the mouth: the end it opens at, facing out along the axis
            t, k = (h.t1, d) if at1 and not at0 else (h.t0, -d)
            mouth = tuple(float(c) for c in o + t * d)
            call_ = HoleCall("bore", "split bore", dia, None if through else h.t1 - h.t0, fit=fit,
                             feature=f"{assembly.part.path}.{call.name}", nominal=dia,
                             shared=f"bored with {other} bolted on")
            kind, size, depth, seat, fit_cell = _cells_of(call_)
            n = tuple(c + 0.0 for c in k)
            x, y, z = frame.apply(mouth)
            row = HoleRow("", f"{call.name} (split)", _face_name(frame, n), _setup_of(node, frame, profile, n, mouth), x, y,
                          z, kind, size, depth, seat, f"{fit_cell}, {call_.shared}" if fit_cell else call_.shared, "",
                          call_)
            out.append(([row], (mouth, tuple(float(-c) for c in k))))
    return out

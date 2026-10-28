"""A split housing's shared bore, read off the bodies (`aicad.kits.mech.split`): each part's half is its concave
cylinder faces on the boring bar's axis at the bar's radius, the turn they span about it and their stretch along it.

- `halves(built, origin, direction, r, world=)`: one part's half (`Half`), in its placed (`world`) or own axes.
- `run`: the `mech.split_bores` check: the two halves together go the whole way round, each half of it (the split
  passes through the axis); else it fails, naming how far off the axis the split passes.
- `split_rows`: the hole table's rows of a part's split bores (`aicad.kernel.fab_holes.hole_rows`): its half, its
  fit, "bored with <other> bolted on"."""
import math
from dataclasses import dataclass

import numpy as np
from OCP.BRepAdaptor import BRepAdaptor_Surface
from OCP.BRepTools import BRepTools
from OCP.GeomAbs import GeomAbs_Cylinder

from aicad.kernel.faces import faces_of

PARALLEL = 1 - 1e-6  # |cos| of two directions this close: one axis
ON = 0.01  # mm: an axis this near the bar's, a radius this near its, is the bar's
HALF = math.radians(0.5)  # a half within this of half a turn is a half: the split passes through the axis


@dataclass(frozen=True)
class Half:
    """One part's share of a split bore: `turn`, the angle (rad) its faces span about the axis, `t0` and `t1` their
    stretch along it from the bar's start (mm), `faces` how many."""

    turn: float
    t0: float
    t1: float
    faces: int


def halves(built, origin, direction, r: float, world: bool = True) -> Half:
    """`built`'s half of the bore of radius `r` on the axis through `origin` along `direction` (unit), its `body`
    as placed (`world`) or its `local_body` in its own axes."""
    shape = (built.body if world else built.local_body).shape
    o, d = np.asarray(origin, float), np.asarray(direction, float)
    turn, ts, n = 0.0, [], 0
    for f in faces_of(shape):
        s = BRepAdaptor_Surface(f)
        if s.GetType() != GeomAbs_Cylinder:
            continue
        c = s.Cylinder()
        a, loc = c.Axis().Direction(), c.Axis().Location()
        da, pa = np.array((a.X(), a.Y(), a.Z())), np.array((loc.X(), loc.Y(), loc.Z()))
        w = pa - o
        if abs(float(da @ d)) < PARALLEL or np.linalg.norm(w - float(w @ d) * d) > ON or abs(c.Radius() - r) > ON:
            continue
        u0, u1, v0, v1 = BRepTools.UVBounds_s(f)
        turn += u1 - u0
        n += 1
        for v in (v0, v1):
            p = s.Value((u0 + u1) / 2, v)
            ts.append(float((np.array((p.X(), p.Y(), p.Z())) - o) @ d))
    return Half(turn, min(ts) if ts else 0.0, max(ts) if ts else 0.0, n)


def _offset(r: float, turn: float) -> float:
    """How far off the axis a plane cuts a circle of radius `r` leaving an arc of `turn` (rad) on one side."""
    return abs(r * math.cos(min(turn, 2 * math.pi) / 2))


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
    got = {x.part.name: halves(x, o, d, r) for x in (a, b)}
    na, nb = decl.a.name, decl.b.name
    ha, hb = got[na], got[nb]
    shown = f"{math.degrees(ha.turn):.1f}deg and {math.degrees(hb.turn):.1f}deg"
    words = f"Ø{decl.d:g}, {na}'s half spans {math.degrees(ha.turn):.1f}deg about the axis, {nb}'s " \
            f"{math.degrees(hb.turn):.1f}deg"
    missed = [n for n, h in got.items() if h.faces == 0]
    if missed:
        return _result(node, decl, FAIL, f"{decl.label}: the bar misses {' and '.join(missed)}: no half-bore Ø{decl.d:g} "
                       f"on its axis; move the bar (start=, end=) onto the split, or bore each part on its own "
                       f"(hole.bore)", shown, "180deg each")
    if abs(ha.turn - math.pi) > HALF or abs(hb.turn - math.pi) > HALF:
        off = _offset(r, min(ha.turn, hb.turn))
        whole = ha.turn + hb.turn
        gap = "" if abs(whole - 2 * math.pi) < HALF else \
            f"; together {math.degrees(whole):.1f}deg, not the whole turn: the parts don't meet at the bore"
        return _result(node, decl, FAIL, f"{decl.label}: {words}: the split between them passes {off:.3g}mm off the "
                       f"bore's axis{gap}: split the housing through the axis (its joint face on the bar's line), or "
                       f"bore each part on its own (hole.bore)", shown, "180deg each")
    return _result(node, decl, PASS, f"{decl.label}: {words}, split through its axis, bored in one setup", shown,
                   "180deg each")


def split_rows(node, frame, assembly) -> list:
    """`[(rows, axes)]`: for each split bore of `assembly` (the `Built` holding `node`) that cuts `node`'s part, its
    hole table rows (one `HoleRow`, no letter yet) and its axis `(mouth, direction)` in the part's own axes."""
    from aicad.fab.tables import HoleCall, HoleRow
    from aicad.kernel.fab_holes import _cells_of, _face_name, _setup_of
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
        length = float(np.linalg.norm(e - o))
        d = (e - o) / length
        h = halves(node, o, d, dia / 2, world=False)
        if h.faces == 0:
            continue
        through = h.t0 > ON and h.t1 < length - ON  # the bar ran out of the part at both ends
        mouth = tuple(float(c) for c in o + h.t0 * d)
        call_ = HoleCall("bore", "split bore", dia, None if through else h.t1 - h.t0, fit=fit,
                         feature=f"{assembly.part.path}.{call.name}", nominal=dia,
                         shared=f"bored with {other} bolted on")
        kind, size, depth, seat, fit_cell = _cells_of(call_)
        n = tuple(-c + 0.0 for c in d)
        x, y, z = frame.apply(mouth)
        row = HoleRow("", f"{call.name} (split)", _face_name(frame, n), _setup_of(node, frame, n, mouth), x, y, z,
                      kind, size, depth, seat, f"{fit_cell}, {call_.shared}" if fit_cell else call_.shared, "", call_)
        out.append(([row], (mouth, tuple(float(c) for c in d))))
    return out

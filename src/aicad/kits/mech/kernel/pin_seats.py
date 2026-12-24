"""How a `mech.LinkPin`'s `bolt=` holds its two links, read from the bodies on the pin's axis: the pin's diameter in
each link's hole, and how much of that hole's length it fills. `mech.turns_ok` holds each pin of its linkages to it
(`held`), and `mech.stands_ok` rates each pin at the diameter read here (`seats`), so the `d=` a model types is never
trusted over the bolt it names.

- **The pin** is each body of `bolt=` that passes through both links on the axis: a bolt, a gudgeon pin, hollow or not,
  never a washer, a sleeve between the links, or a bush in one of them. Where none does, nothing joins the two. Where a
  link's own journal turns inside one of them (a crank in its bearing shells) that link is the pin, and there is nothing
  to read (None).
- **A link's hole** is its tightest round bore on the axis that a body of `bolt=` goes in, over all its parts (both
  walls of a tube, both ears of a fork; not the eye of a circlip that keeps the pin in). A link with none on the axis (a stud welded on, a splined hole) is reached where the pin comes within `SLIDE`
  of it, and the text says it has no hole there.
- **The rule**: the pin fills at least half of `min(the hole's length, the pin's diameter)` in each link (aicad's
  judgement: a pin bears over its whole hole, EN 1993-1-8 3.13, up to a diameter or so of a deep one; a chamfered end
  or one short of a blind hole's floor passes), and `d=`, where given, is its diameter in one of them."""
from dataclasses import dataclass

import numpy as np
from OCP.BRepAdaptor import BRepAdaptor_Surface
from OCP.BRepExtrema import BRepExtrema_DistShapeShape
from OCP.BRepGProp import BRepGProp_Face
from OCP.BRepTools import BRepTools
from OCP.GeomAbs import GeomAbs_Cylinder
from OCP.gp import gp_Pnt, gp_Vec

from aicad.checks import short_name
from aicad.kernel.common import xyz_array
from aicad.kernel.connections import SLIDE, TOUCH, placed_leaves
from aicad.kernel.faces import faces_of
from aicad.kernel.mass import MassReader

PARALLEL = 1 - 1e-6  # the pin's axis is the linkage's normal, exact but for float noise
OFF = 0.5  # mm: how far a hole's axis may lie from the pin's (`hole_edge.pin_plates`')
LEAST = 0.5  # of min(hole length, pin diameter): the least a pin fills (the module docstring's judgement)


@dataclass(frozen=True)
class PinSeat:
    """One link's hole on a pin's axis: the `link`, its length `t` (0: it has none there), how much of it the pin fills (`filled`) and the
    pin's diameter `d` there (None: no pin passes through both links), mm."""

    link: object
    t: float
    filled: float
    d: float | None


def _cylinders(node) -> list:
    """`(point, axis, radius, lo, hi, convex)` of each cylindrical face of `node`'s placed body, read once per node."""
    found = node.__dict__.get("_pin_cylinders")
    if found is None:
        found = node.__dict__["_pin_cylinders"] = []
        for face in faces_of(node.body.shape) if node.body is not None else ():
            surface = BRepAdaptor_Surface(face)
            if surface.GetType() != GeomAbs_Cylinder:
                continue
            axis = surface.Cylinder().Axis()
            o, d = xyz_array(axis.Location()), xyz_array(axis.Direction())
            u0, u1, v0, v1 = BRepTools.UVBounds_s(face)
            p, n = gp_Pnt(), gp_Vec()
            BRepGProp_Face(face).Normal((u0 + u1) / 2, (v0 + v1) / 2, p, n)
            v = xyz_array(p) - o
            convex = float((v - (v @ d) * d) @ xyz_array(n)) > 0
            found.append((o, d, surface.Cylinder().Radius(), v0, v1, convex))
    return found


def _on(node, point, normal, convex: bool) -> list:
    """`(radius, lo, hi)` of `node`'s convex (a shaft's) or concave (a bore's) faces about the line through `point`
    along `normal`, spans along it from `point`."""
    out = []
    for o, d, r, v0, v1, side in _cylinders(node):
        cos, v = float(d @ normal), o - point
        if side == convex and abs(cos) >= PARALLEL and np.linalg.norm(v - (v @ normal) * normal) <= OFF:
            s = float(v @ normal)
            out.append((r, *sorted((s + v0 * cos, s + v1 * cos))))
    return out


def _joined(spans) -> list:
    """`spans` (lo, hi) as disjoint runs."""
    out = []
    for lo, hi in sorted(spans):
        if out and lo <= out[-1][1] + 1e-6:
            out[-1][1] = max(out[-1][1], hi)
        else:
            out.append([lo, hi])
    return out


def _gap(a, b) -> float:
    """The distance between two nodes' placed bodies (mm)."""
    found = BRepExtrema_DistShapeShape(a.body.shape, b.body.shape)
    return found.Value() if found.IsDone() else 0.0


def _within(faces, runs) -> list:
    """The parts of `faces` (radius, lo, hi) inside `runs`."""
    return [(r, max(lo, a), min(hi, b)) for r, lo, hi in faces for a, b in runs if min(hi, b) - max(lo, a) > 1e-6]


def _meet(a, b) -> bool:
    return min(a[2], b[2]) - max(a[1], b[1]) > 1e-6


def seats(nodes, linkage, pin) -> tuple | None:
    """The `PinSeat` of each link of `pin` that has a hole on its axis (of both, where no pin joins them); None where no body of `bolt=` is the pin (none
    given, or a link's own journal turns inside them). `nodes(part)`: `part`'s placed nodes."""
    if not pin.bolts:
        return None
    point = np.array(linkage.world(*linkage.pin_point(pin)))
    normal = np.array(linkage.n, dtype=float)
    frame = nodes(linkage.frame)[0].placement if linkage.frame is not None else None
    if frame is not None:
        point = xyz_array(gp_Pnt(*point).Transformed(frame))
        normal = xyz_array(gp_Vec(*normal).Transformed(frame))

    def leaves(parts) -> dict:
        return {id(leaf): leaf for part in parts for top in nodes(part) for leaf in placed_leaves(top)}

    bolts = leaves(pin.bolts)
    held = {id(leaf) for p in linkage.pins for leaf in leaves(p.bolts).values()}
    links = [(link, [n for k, n in leaves(linkage.members(link)).items() if k not in held and n.body is not None])
             for link in (pin.a, pin.b)]
    rounds = {k: _on(n, point, normal, True) for k, n in bolts.items()}
    rounds = {k: faces for k, faces in rounds.items() if faces}
    journals = [f for _, parts in links for n in parts for f in _on(n, point, normal, True)]
    if not rounds or any(j[0] < min(f[0] for f in faces) - 1e-6 and any(_meet(j, f) for f in faces)
                         for j in journals for faces in rounds.values()):
        return None
    bores = []  # per link: its hole's runs along the axis
    slimmest = min(r for faces in rounds.values() for r, _, _ in faces) - TOUCH
    for _, parts in links:
        found = [f for n in parts for f in _on(n, point, normal, False)]
        least = min((r for r, _, _ in found if r >= slimmest), default=min((r for r, _, _ in found), default=0.0))
        bores.append(_joined((lo, hi) for r, lo, hi in found if abs(r - least) <= 1e-3))

    def reaches(k, runs, parts) -> bool:
        if runs:
            return bool(_within(rounds[k], runs))
        return not parts or min(_gap(bolts[k], n) for n in parts) <= SLIDE

    through = [k for k in rounds if all(reaches(k, runs, parts) for runs, (_, parts) in zip(bores, links))]
    out = []
    for runs, (link, _) in zip(bores, links):
        fills = _within([f for k in through for f in rounds[k]], runs)
        if fills or not through:
            out.append(PinSeat(link, sum(b - a for a, b in runs), sum(b - a for a, b in _joined(f[1:] for f in fills)),
                            2 * min(f[0] for f in fills) if fills else None))
    return tuple(out)


def fault(pin, found) -> str | None:
    """Why `pin`, with its `found` seats, does not hold its links, None when it does."""
    names = f"pin {pin.name} ({short_name(pin.a)} on {short_name(pin.b)})"
    bolt = " and ".join(short_name(b) for b in pin.bolts)
    if any(s.d is None for s in found):
        holes = " and ".join(f"{short_name(s.link)}'s {s.t:.3g}mm hole" if s.t else short_name(s.link) for s in found)
        return (f"{names}: nothing in its bolt= ({bolt}) passes through both {holes}, so nothing joins the two: a "
                f"longer pin, or one placed through both")
    for s in found:
        need = LEAST * min(s.t, s.d)
        if s.filled < need - 1e-6:
            return (f"{names}: its bolt= ({bolt}) fills {s.filled:.3g}mm of {short_name(s.link)}'s {s.t:.3g}mm hole, "
                    f"under {need:.3g}mm (half its Ø{s.d:.4g}mm or half the hole, the less; aicad's judgement): a "
                    f"longer pin, or one placed further in")
    if pin.d is not None and found and all(abs(pin.d - s.d) > 2 * TOUCH for s in found):
        return (f"{names}: d={pin.d:.4g}mm, but its bolt= ({bolt}) is Ø{found[0].d:.4g}mm there: leave d= out (it is "
                f"read from the bolt), or fit the pin you meant")
    return None


def held(node, linkage) -> tuple:
    """`(fault or None, text)`: whether each of `linkage`'s pins with a `bolt=` holds both its links on `node`'s
    evaluated tree, and what a pass says."""
    nodes, said = MassReader(node, None).nodes, []
    for pin in linkage.pins:
        found = seats(nodes, linkage, pin)
        if found is None:
            continue
        why = fault(pin, found)
        if why is not None:
            return why, ""
        short = [f"{s.filled:.3g} of {short_name(s.link)}'s {s.t:.3g}mm" for s in found if s.filled < s.t - 1e-2]
        unread = [short_name(x) for x in (pin.a, pin.b) if not any(s.link is x for s in found)]
        if short or unread:
            said.append(f"{pin.name} " + ", ".join([f"fills {' and '.join(short)}"] * bool(short)
                                                   + [f"meets no hole of {' or '.join(unread)}"] * bool(unread)))
    return None, f"pins: {'; '.join(said)}" if said else ""


__all__ = ["PinSeat", "fault", "held", "seats"]

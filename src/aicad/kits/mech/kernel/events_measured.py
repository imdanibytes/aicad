"""`mech.before_ok`'s measurer (W2 spec §2.5 "Events", #83): each event's point moved through the one motion state
(`Mech.moves` at the free coordinate's value, the point's unit's motion as a world transform: `measure.motion_trsf`),
read along its direction from the checking assembly's origin; the range sampled (`events.SAMPLES`) from its low end
up, the first interval whose end has reached the value bisected to `events.TOL` of the range, its middle read (within
half that of the crossing)."""
import math

from OCP.gp import gp_Dir, gp_Pnt

from aicad.checks import FAIL, PASS
from aicad.core.part import Port, port_origin
from aicad.core.units import deg, mm
from aicad.kernel.evaluate import placed_direction, port_frame
from aicad.kernel.measure import motion_trsf, check_result
from aicad.kits.mech.events import SAMPLES, TOL


def _unit_motion(moved, part):
    """The motion `moved` gives `part` (its own, or that of the unit above it that it moves with), else None."""
    by = {id(u): m for u, m in moved.moves}
    node = part
    while node is not None:
        if id(node) in by:
            return by[id(node)]
        node = node.owner
    return None


def _point(node, ev):
    """The event's point as built (world) and the part it is on (a forwarded port's: the part that declares it, which
    is what moves)."""
    if isinstance(ev.point, Port):
        return port_frame(node, ev.point).origin, port_origin(ev.point).owner
    return node.frame_of(ev.point.origin).origin, ev.point


def reading(node, ev):
    """`f(q)`: how far the event's point stands along its direction past its value at free value `q` (mm; 0 or
    more: reached), read from the checking assembly's origin in its axes; or (`ev.plane`) past the port's plane, the
    port and its normal moved with its own unit at `q` (a still part's: where it is built)."""
    mech = ev.mech
    p0, part = _point(node, ev)
    if ev.plane is not None:
        pf = port_frame(node, ev.plane)
        o0, n0 = pf.origin, (pf.n if ev.along is None else placed_direction(node, ev.along))
        owner = port_origin(ev.plane).owner
    else:
        o0 = node.frame_of(node.part.origin).origin if node.placement is not None else (0.0, 0.0, 0.0)
        n0, owner = placed_direction(node, ev.along), None

    def f(q: float) -> float:
        moved = mech.moves((q,))
        motion = _unit_motion(moved, part)
        p = gp_Pnt(*p0)
        if motion is not None:
            p = p.Transformed(motion_trsf(node, motion))
        o, n = o0, n0
        carried = None if owner is None else _unit_motion(moved, owner)
        if carried is not None:  # the plane moves too: read where the state puts it
            t = motion_trsf(node, carried)
            op = gp_Pnt(*o0).Transformed(t)
            nd = gp_Dir(*n0).Transformed(t)
            o, n = (op.X(), op.Y(), op.Z()), (nd.X(), nd.Y(), nd.Z())
        return sum((c - oc) * nc for c, oc, nc in zip((p.X(), p.Y(), p.Z()), o, n)) - ev.reaches

    return f


def find(node, ev) -> tuple[float | None, bool]:
    """`(value, at_start)`: the free coordinate's value where the event first happens (None: never over its range),
    and whether it had happened already at the range's low end."""
    c = ev.coordinate
    f = reading(node, ev)
    lo, hi = c.lo, c.hi
    qs = [lo + k * (hi - lo) / SAMPLES for k in range(SAMPLES + 1)]
    prev = None
    for q in qs:
        v = f(q)
        if v >= 0:
            if prev is None:
                return lo, True
            a, b = prev, q
            while b - a > TOL * (hi - lo):
                m = (a + b) / 2
                if f(m) >= 0:
                    b = m
                else:
                    a = m
            return (a + b) / 2, False  # within TOL / 2 of the crossing
        prev = q
    return None, False


def _q(c, v: float):
    return v * (deg if c.unit == "deg" else mm)


def bounds(v: float, start: bool, half: float) -> tuple:
    """`(lo, hi)` of where an event found at `v` truly happens: within `half` of it (the bisection's half-width), or
    (`start`: already at the range's low end) anywhere at or before it."""
    return (-math.inf if start else v - half), v + (0.0 if start else half)


def run_before(node, decl, call):
    """Event `decl.a` before event `decl.b` by `decl.margin`, beyond the bisection's error (`events` docstring)."""
    c = decl.a.coordinate
    (va, sa), (vb, sb) = (find(node, ev) for ev in (decl.a, decl.b))  # by identity: two events may share a name
    span = c.hi - c.lo
    places = max(0, math.floor(-math.log10(TOL * span)))  # the digits the bisection's width leaves sure
    shown = [None if v is None else round(v, places) for v in (va, vb)]
    expected = f"{decl.a.name} at least {_q(c, decl.margin)} before {decl.b.name}"

    def said(ev, v, start):
        if v is None:
            return f"{ev.name} never happens over {c.name} {c.lo:g} to {c.hi:g}{c.unit}"
        return f"{ev.name} at {c.name} {_q(c, v)}" + (" (already at the range's start)" if start else "")

    words = f"{said(decl.a, shown[0], sa)}; {said(decl.b, shown[1], sb)}"
    if va is None or vb is None:
        return check_result(node, decl, FAIL, words, None, expected)
    half = TOL * span / 2  # each value within this of its event (`find`)
    (alo, ahi), (blo, bhi) = bounds(va, sa, half), bounds(vb, sb, half)
    least, most = blo - ahi, bhi - alo  # the true gap lies between these
    gap = round(vb - va, places)
    if least > decl.margin or (decl.margin > 0 and least >= decl.margin):
        return check_result(node, decl, PASS, f"{words}: {_q(c, gap)} apart", _q(c, gap), expected)
    if most < decl.margin or (decl.margin == 0 and most <= 0):
        why = f", under the {_q(c, decl.margin)} margin" if gap > 0 else f": {decl.b.name} comes first"
        return check_result(node, decl, FAIL, f"{words}: {_q(c, gap)} apart{why}", _q(c, gap), expected)
    err = f"{_q(c, half)} an event" + (", and one already at the range's start only there or before" if sb else "")
    return check_result(node, decl, FAIL, f"{words}: {_q(c, gap)} apart, within the bisection's error ({err}) of the "
                   f"{_q(c, decl.margin)} margin: too close to tell (widen the gap, or give a margin it clears)",
                   _q(c, gap), expected)

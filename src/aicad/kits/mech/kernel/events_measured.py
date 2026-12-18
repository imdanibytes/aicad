"""`mech.before_ok`'s measurer (W2 spec §2.5 "Events", #83): each event's point moved through the one motion state
(`Mech.moves` at the free coordinate's value, the point's unit's motion as a world transform: `measure._motion_trsf`),
read along its direction from the checking assembly's origin; the range sampled (`events.SAMPLES`) from its low end
up, the first interval whose end has reached the value bisected to `events.TOL` of the range, its middle read (within
half that of the crossing)."""
import math

from OCP.gp import gp_Pnt

from aicad.checks import FAIL, PASS
from aicad.core.part import Port
from aicad.core.units import deg, mm
from aicad.kernel.evaluate import placed_direction, port_frame
from aicad.kernel.measure import _motion_trsf, _result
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
    """The event's point as built (world) and the part it is on."""
    if isinstance(ev.point, Port):
        return port_frame(node, ev.point).origin, ev.point.owner
    return node.frame_of(ev.point.origin).origin, ev.point


def reading(node, ev):
    """`f(q)`: how far the event's point stands along its direction past its value at free value `q` (mm; 0 or
    more: reached), read from the checking assembly's origin in its axes."""
    mech = ev.mech
    p0, part = _point(node, ev)
    n = placed_direction(node, ev.along)
    o = node.frame_of(node.part.origin).origin if node.placement is not None else (0.0, 0.0, 0.0)

    def f(q: float) -> float:
        motion = _unit_motion(mech.moves((q,)), part)
        p = gp_Pnt(*p0)
        if motion is not None:
            p = p.Transformed(_motion_trsf(node, motion))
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


def run_before(node, decl, call):
    """Event `decl.a` before event `decl.b` by `decl.margin`."""
    c = decl.a.coordinate
    got = {}
    for ev in (decl.a, decl.b):
        got[ev.name] = find(node, ev)
    (va, sa), (vb, sb) = got[decl.a.name], got[decl.b.name]
    places = max(0, math.floor(-math.log10(TOL * (c.hi - c.lo))))  # the digits the bisection's width leaves sure
    va, vb = (None if v is None else round(v, places) for v in (va, vb))
    expected = f"{decl.a.name} at least {_q(c, decl.margin)} before {decl.b.name}"

    def said(ev, v, start):
        if v is None:
            return f"{ev.name} never happens over {c.name} {c.lo:g} to {c.hi:g}{c.unit}"
        return f"{ev.name} at {c.name} {_q(c, v)}" + (" (already at the range's start)" if start else "")

    words = f"{said(decl.a, va, sa)}; {said(decl.b, vb, sb)}"
    if va is None or vb is None:
        return _result(node, decl, FAIL, words, None, expected)
    gap = round(vb - va, places)
    ok = gap > 0 and gap >= decl.margin - TOL * (c.hi - c.lo)
    return _result(node, decl, PASS if ok else FAIL, f"{words}: {_q(c, gap)} apart" + (
        "" if ok else f", under the {_q(c, decl.margin)} margin" if gap > 0 else f": {decl.b.name} comes first"),
                   _q(c, gap), expected)

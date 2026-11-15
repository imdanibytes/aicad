"""The blower's sketches, from lib.geom's numbers: the blade, the volute's air and its outside."""
import math

from aicad import Sketch, mm

from lib import geom as g


def _p(pt):
    return (pt[0] * mm, pt[1] * mm)


def blade(grow=0.0, r_in=None, r_out=None):
    """One backward-curved blade, its root on +x at R1: two arcs about one centre, closed by short end lines."""
    c, rad, lo, hi = g.blade_outline(grow, r_in, r_out)
    # lo: the arc nearer its centre (the blade's concave face); hi: the outer arc
    return (Sketch.path(start=_p(lo[0])).arc_to(_p(lo[1]), center=_p(c), ccw=False)
            .line_to(_p(hi[1])).arc_to(_p(hi[0]), center=_p(c), ccw=True).close())


def air(n=48):
    """The volute's air, anticlockwise: down the duct's inner wall, round the tongue's nose, the spiral round to +x,
    up the duct's outer wall, across past the flange."""
    a, s, c, d = g.nose()
    top = g.DUCT_LEN + 1.0
    pts = g.spiral_points(n)
    return (Sketch.path(start=_p((g.x_in(), top))).line_to(_p(a), key="duct_in")
            .arc_to(_p(s), center=_p(c), ccw=False, key="nose")
            .spline_through([_p(p) for p in pts[1:]], start_tangent=d, end_tangent=(0.0, 1.0), key="scroll")
            .line_to(_p((g.x_out(), top)), key="duct_out").close())


def outside(n=48):
    """The housing's outline: the volute's air grown by the wall."""
    start = g.outer_start()
    pts = g.spiral_points(n, offset=g.WALL, start_deg=start)
    top = g.DUCT_LEN
    return (Sketch.path(start=_p((g.x_in() - g.WALL, top))).line_to(_p(pts[0]))
            .spline_through([_p(p) for p in pts[1:]], end_tangent=(0.0, 1.0), key="scroll")
            .line_to(_p((g.x_out() + g.WALL, top))).close())

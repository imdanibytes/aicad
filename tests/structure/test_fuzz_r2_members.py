"""R2 Task 5's properties: a correct inward offset is always plausible (`_plausible` keeps OCCT's good results: a
rectangle with a round hole anywhere inside it, any wall up to a quarter of its narrowest gap), a wrong one never is
(R2 fix C, T5 I1: an eccentric round hole past its pinch, a small square hole anywhere: `_core` is None or within 2%
of the loops' core), a slotted outline never reads closed, and every member band's constants are ordered against
the member (stiff ≤ 1 ≤ soft)."""
import math

import numpy as np
from hypothesis import assume, example, given
from hypothesis import strategies as st
from OCP.BRepAlgoAPI import BRepAlgoAPI_Cut
from OCP.BRepBuilderAPI import (BRepBuilderAPI_MakeEdge, BRepBuilderAPI_MakeFace, BRepBuilderAPI_MakePolygon,
                                BRepBuilderAPI_MakeWire)
from OCP.TopAbs import TopAbs_FACE
from OCP.TopExp import TopExp_Explorer
from OCP.TopoDS import TopoDS
from OCP.gp import gp_Ax2, gp_Circ, gp_Dir, gp_Pln, gp_Pnt

from aicad.kernel.sections import _core, _loops_core, _plausible, region
from aicad.structure import member_bands as mb


@given(st.floats(20, 120), st.floats(20, 120), st.floats(2, 15), st.floats(-0.3, 0.3), st.floats(-0.3, 0.3),
       st.floats(0.02, 0.25))
def test_a_true_core_is_plausible(w, h, r, fx, fy, share):
    cx, cy = fx * w, fy * h
    gap = min(w / 2 - abs(cx) - r, h / 2 - abs(cy) - r)
    assume(gap > 2.0)
    t = share * gap
    p = BRepBuilderAPI_MakePolygon()
    for x, y in ((-w / 2, -h / 2), (w / 2, -h / 2), (w / 2, h / 2), (-w / 2, h / 2)):
        p.Add(gp_Pnt(x, y, 0))
    p.Close()
    hole = BRepBuilderAPI_MakeWire(BRepBuilderAPI_MakeEdge(gp_Circ(gp_Ax2(gp_Pnt(cx, cy, 0), gp_Dir(0, 0, -1)), r))
                                   .Edge()).Wire()
    made = BRepBuilderAPI_MakeFace(gp_Pln(), p.Wire())
    made.Add(hole)
    face = made.Face()
    core = _core(face, t)
    loops = _loops_core(face, t)
    if loops is not None:
        truth = sum(s * a for a, _, _, s in loops)
        assert core is None or abs(sum(s * a for a, _, _, s in core) - truth) < 0.02 * max(truth, 1.0)
    # a correct offset is never refused by the guard: the loops' own core is plausible, and it is exact
    if loops is not None:
        assert _plausible(face, t, loops)
        # the core is exactly the face less t·P plus its corners' t²·(4 - π) (the outline's four right angles, the
        # hole's circle grown): R2 fix C's exact corner term
        exact = (w * h - np.pi * r * r) - t * (2 * w + 2 * h + 2 * np.pi * r) + (4 - np.pi) * t * t
        assert abs(sum(s * a for a, _, _, s in loops) - exact) <= 1e-6 * w * h


def _net(loops):
    return sum(s * a for a, _, _, s in loops)


def _disc_wire(r, cx=0.0, cy=0.0, hole=False):
    circle = gp_Circ(gp_Ax2(gp_Pnt(cx, cy, 0), gp_Dir(0, 0, -1 if hole else 1)), r)
    return BRepBuilderAPI_MakeWire(BRepBuilderAPI_MakeEdge(circle).Edge()).Wire()


@example(20.0, 0.5, 0.25, 0.52)  # OCCT-053's second case: r20, an r10 hole 5 off centre, t 2.6 (OCCT's 376 for 453.5)
@example(20.0, 0.5, 0.25, 0.6)  # and t 3 (OCCT's loop 283 for 389.6)
@example(10.0, 0.25, 0.25, 0.75)  # r10, an r2.5 hole 2.5 off, t 4.375: OCCT's 181 for 10.6, past A − t·P's zero
@example(10.0, 0.5, 0.3203125, 0.5)  # the fuzz profile's: OCCT's 112.98 for the exact erosion's 115.31 (2.0%)
@example(10.0, 0.59765625, 0.2734375, 0.5)  # and 104.98 for 109.61 (4.2%), within the area band of A − t·P
@given(st.floats(10, 40), st.floats(0.2, 0.6), st.floats(0.05, 0.35), st.floats(0.5, 0.95))
def test_a_wrong_offset_past_an_eccentric_holes_pinch_is_refused(big, hole, off, past):
    """T5 I1: a disc with a round hole off its centre, offset past the pinch (t between half the narrowest gap and
    the gap): `_core` is None (read loop by loop) or within 2% of the loops' core; never OCCT's wrong loop (each one
    crosses itself; some read near A − t·P, so only the loop's validity refuses them: 112.98 and 104.98 for the
    exact erosion's 115.31 and 109.61)."""
    r, e = hole * big, off * big
    gap = big - r - e
    assume(gap > 1.0)
    t = gap / 2 + past * gap / 2
    made = BRepBuilderAPI_MakeFace(gp_Pln(), _disc_wire(big))
    made.Add(_disc_wire(r, e, 0.0, hole=True))
    face = made.Face()
    core, loops = _core(face, t), _loops_core(face, t)
    assume(loops is not None)
    truth = _net(loops)
    assert core is None or abs(_net(core) - truth) <= 0.02 * max(truth, 1.0), (_net(core), truth)


@example(20.0, 4.0, 3.0, 2.0, 0.5)  # OCCT-053's first case: one wire of 391.79mm² for a core of 1169.59
@given(st.floats(10, 40), st.floats(1, 8), st.floats(-0.5, 0.5), st.floats(-0.5, 0.5), st.floats(0.1, 2.0))
def test_a_disc_with_a_small_square_hole_never_takes_a_wrong_loop(big, side, fx, fy, t):
    """T5 I1: OCCT-053's first family, a disc with an all-line square hole anywhere inside it: `_core` is None or
    within 2% of the loops' core."""
    cx, cy = fx * big, fy * big
    assume(math.hypot(abs(cx) + side / 2, abs(cy) + side / 2) < big - 2 * t - 0.5)
    sq = BRepBuilderAPI_MakePolygon()
    for x, y in ((cx - side / 2, cy - side / 2), (cx - side / 2, cy + side / 2), (cx + side / 2, cy + side / 2),
                 (cx + side / 2, cy - side / 2)):  # clockwise: a hole
        sq.Add(gp_Pnt(x, y, 0))
    sq.Close()
    made = BRepBuilderAPI_MakeFace(gp_Pln(), _disc_wire(big))
    made.Add(sq.Wire())
    face = made.Face()
    core, loops = _core(face, t), _loops_core(face, t)
    assume(loops is not None)
    truth = _net(loops)
    assert core is None or abs(_net(core) - truth) <= 0.02 * max(truth, 1.0), (_net(core), truth)


def _rect(x0, x1, y0, y1):
    p = BRepBuilderAPI_MakePolygon()
    for x, y in ((x0, y0), (x1, y0), (x1, y1), (x0, y1)):
        p.Add(gp_Pnt(x, y, 0))
    p.Close()
    return BRepBuilderAPI_MakeFace(p.Wire(), True).Face()


@given(st.floats(32, 60), st.floats(0.15, 0.3), st.floats(0.08, 0.15), st.floats(0.3, 0.45), st.floats(0.0, 0.15))
def test_a_slotted_outline_never_reads_closed(size, mouth, lip, head, bore):
    """T5 m2 (the docstring's promised property): a drawn T-slot square of any proportions (mouth, lip, head widths;
    a centre bore or none) reads open, its J under the closed cell's Bredt value for its outline."""
    h, m, li, hd = size / 2, mouth * size / 2, lip * size, head * size / 2
    shape = _rect(-h, h, -h, h)
    for s in (1, -1):
        for x0, x1, y0, y1 in ((s * (h - li), s * h, -m, m), (s * (h - li - hd / 2), s * (h - li), -hd, hd),
                               (-m, m, s * (h - li), s * h), (-hd, hd, s * (h - li - hd / 2), s * (h - li))):
            shape = BRepAlgoAPI_Cut(shape, _rect(min(x0, x1), max(x0, x1), min(y0, y1), max(y0, y1))).Shape()
    if bore > 0.02:
        shape = BRepAlgoAPI_Cut(shape, BRepBuilderAPI_MakeFace(_disc_wire(bore * size), True).Face()).Shape()
    walk = TopExp_Explorer(shape, TopAbs_FACE)
    face = TopoDS.Face(walk.Current())
    sec = region(face, np.array([0.0, 0.0, 1.0]))
    assert sec.kind == "open", sec.kind
    median = 2 * h - li  # Bredt on the outline's square, its wall the lip: 4A²·t/P, A and P on its median line
    assert sec.j < 4 * median ** 4 * li / (4 * median)


@given(st.floats(10, 400), st.floats(1, 40), st.floats(10, 2000), st.floats(0.01, 10.0))
def test_every_member_band_is_ordered_against_the_member(width, depth, length, ratio):
    """T5 m2: not only lo ≤ centre ≤ hi, but stiff ≤ 1 ≤ soft against the member's own compliance (a swapped
    constant fails), and a typical It's band brackets the J it carries."""
    assert mb.STIFF <= 1.0 <= mb.SOFT_IN_PLANE <= mb.OUT_OF_PLANE_SOFT
    band = mb.plate(width, depth, length)
    if band is not None:
        for which in ("strong", "weak", "torsion"):
            lo, hi = getattr(band, which)
            assert lo <= 1.0 <= hi and lo <= band.factor(which, "centre") <= hi
    t = mb.torsion(0.1 * width ** 4 / 12, width ** 4 / 12, typical=True)  # the J carried: 0.1·I
    assert t.torsion[0] <= 1.0 <= t.torsion[1] * (1 + 1e-12)
    other = mb.torsion(ratio * width ** 4 / 12, width ** 4 / 12, typical=True)
    assert other.torsion[0] <= other.torsion[1]


@given(st.floats(20, 400), st.floats(1.0, 8.0), st.floats(1.0, 8.0))
def test_a_plate_across_its_short_span_only_softens_as_it_widens(length, r1, r2):
    """T5 I2: read across its short span, a plate's soft end never falls as the plate widens (the Ritz's corner
    factor rises with the aspect), and never under the plate band's own x2 and x3."""
    lo, hi = sorted((r1, r2))
    a, b = mb.plate(lo * length, length / 6, length), mb.plate(hi * length, length / 6, length)
    if a is None or b is None:
        return
    assert a.strong[1] <= b.strong[1] * (1 + 1e-12) and a.weak[1] <= b.weak[1] * (1 + 1e-12)
    assert b.strong[1] >= mb.SOFT_IN_PLANE and b.weak[1] >= mb.OUT_OF_PLANE_SOFT


def _pinch_face(outline, holes, t):
    """R2 fix C2: a disc r20 or a 60 x 30 plate with `holes` ((kind, r, cx, cy, turn): a circle r, a square of half-side
    r turned, an obround 12 long of radius r along x), and the true core under `t` of walls: the eroded outline less
    each grown hole, by booleans on analytic loops (independent of every offset)."""
    from tests.structure.test_r2_core import circle, face, polygon, slot, square, truth

    def loop(h, grow=0.0, hole=False):
        kind, r, cx, cy, turn = h
        return (circle(r + grow, cx, cy, hole) if kind == "circle" else
                square(cx, cy, r + grow, turn, hole) if kind == "square" else slot(cx, cy, 12, r + grow, hole))

    def rect(inset):
        return polygon([(-30 + inset, -15 + inset), (30 - inset, -15 + inset), (30 - inset, 15 - inset),
                        (-30 + inset, 15 - inset)])

    outer, eroded = (circle(20), circle(20 - t)) if outline == "disc" else (rect(0.0), rect(t))
    return face(outer, [loop(h, hole=True) for h in holes]), truth(eroded, [loop(h, grow=t) for h in holes])


def _reach(kind, r):
    return r * math.sqrt(2) if kind == "square" else r + 6 if kind == "slot" else r


@st.composite
def _pinches(draw):
    """The re-review's realistic walls (`corefuzz2.py`): t 0.4 to 2.4, one or two holes placed a wall of 0.2 to 2.2t
    from the outline, so most pinch."""
    outline, t = draw(st.sampled_from(["disc", "rect"])), draw(st.floats(0.4, 2.4))
    holes = []
    for _ in range(draw(st.integers(1, 2))):
        kind, r = draw(st.sampled_from(["circle", "square", "slot"])), draw(st.floats(1.0, 6.0))
        wall, turn = draw(st.floats(0.2, 2.2 * t)), draw(st.floats(0.0, math.pi / 2))
        reach = _reach(kind, r)
        if outline == "disc":
            th, d = draw(st.floats(0.0, 2 * math.pi)), 20 - wall - reach
            assume(d >= 0)
            cx, cy = d * math.cos(th), d * math.sin(th)
        else:
            assume(30 - reach - 1 > -30 + reach + 1)
            cx = draw(st.floats(-30 + reach + 1, 30 - reach - 1))
            cy = 15 - wall - (r if kind != "circle" else reach)
            turn = 0.0 if kind == "square" else turn
        holes.append((kind, r, cx, cy, turn))
    assume(all(math.hypot(a[2] - b[2], a[3] - b[3]) > _reach(a[0], a[1]) + _reach(b[0], b[1]) + 0.3
               for i, a in enumerate(holes) for b in holes[i + 1:]))
    return outline, tuple(holes), t


@example(("disc", (("slot", 5.1, -0.5, -5.2, 0.0),), 3.5))  # OCCT-057 (a): one valid loop, +4.8%
@example(("disc", (("circle", 5.0, 0.0, -13.5, 0.0), ("circle", 2.0, 13.5, 2.5, 0.0)), 2.0))  # (b): crossing, -2.7%
@example(("disc", (("square", 7.0, 6.0, 0.0, 1.5),), 5.7))  # OCCT-058 (c): done, no wires, -100%
@example(("disc", (("slot", 5.022, 7.221, 3.235, 0.861), ("circle", 5.947, -3.147, -12.841, 0.796)), 1.745))  # -7.2%
@example(("disc", (("slot", 1.0, 4.0, 12.0, 0.0), ("circle", 5.0, 10.0, -5.0, 0.0)), 1.0))  # OCCT-059's face
@given(_pinches())
def test_a_holed_faces_core_is_the_true_core_at_any_pinch(drawn):
    """R2 fix C2 (fix-C-rereview I1): against an independent truth, a holed region's core is right however its holes
    pinch (`corefuzz2.py` found 16 of 581 whole offsets `_core` accepted wrong, all soft, to -7.2%); and `_core`
    alone refuses or is right (one hole: OCCT-059 crashes on a two-hole face, so it is only asked of one)."""
    outline, holes, t = drawn
    from OCP.BRepCheck import BRepCheck_Analyzer

    face, true = _pinch_face(outline, holes, t)
    assume(BRepCheck_Analyzer(face).IsValid())
    tol = max(0.005 * true, 0.05)
    sec = region(face, np.array([0.0, 0.0, 1.0]), walls_t=t, phi=0.5)
    assert abs((sec.area - sec.area_eff) / 0.5 - true) <= tol, (sec.core, (sec.area - sec.area_eff) / 0.5, true)
    if len(holes) == 1:
        core = _core(face, t)
        assert core is None or abs(_net(core) - true) <= tol, (_net(core), true)

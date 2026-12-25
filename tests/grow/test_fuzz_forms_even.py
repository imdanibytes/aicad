"""Fuzz the forms from the evened outline and the plane-stress read (grown bodies spec §5c item 3, §5b item 4):

- `biarc.fit_closed` of a random smooth closed curve (a wobbly circle) is a closed chain of lines and arcs, each
  join tangent, within its tolerance of the curve all along;
- a random plate with a random stated hole (its ring kept, its bore avoided), drawn in a random form: its bore one
  loop of exact arcs on the hole's circle, read round (`check_plane.ROUND`) and its ring at least its wall;
- evening that grows (`even.evening(grow=True)`, as the forms run it) on random cap-like arches never moves the
  fixed geometry, returns one valid polygon in the space holding the keeps, never lets the peak stress on the free
  edges rise past the re-mesh's noise, and keeps a mirror-symmetric input symmetric.

`ci` profile in the suite (the plates a quarter of its examples: each grows a layout); `--hypothesis-profile=fuzz` for more."""
import math

import numpy as np
from hypothesis import event, given, settings
from hypothesis import strategies as st
from shapely.geometry import LineString, Point, Polygon
from shapely.ops import unary_union

from aicad.core.grow_types import GrowRules
from aicad.kits.grown.grown_types import Brief2D, GrowError
from aicad.kits.grown.kernel import biarc, check_plane, form
from aicad.kits.grown.kernel import plane_fe as fe
from aicad.kits.grown.kernel.draft_outline import _ends
from aicad.kits.grown.kernel.even import ON, WORSE, evening
from aicad.kits.grown.kernel.layout import layout
from tests.grow.test_even import mirror
from tests.grow.test_forms_even import circle, rect, ring
from tests.grow.test_fuzz_even import H, cases

FORMS = ("soft", "boxy", "smooth")


@st.composite
def wobbles(draw):
    """A closed curve r(t) = R (1 + sum a_k cos(k t + p_k)), sampled at 400 points."""
    big = draw(st.floats(10.0, 60.0))
    terms = draw(st.lists(st.tuples(st.integers(2, 6), st.floats(0.0, 0.06), st.floats(0.0, 2 * math.pi)),
                          min_size=0, max_size=3))
    t = np.linspace(0.0, 2 * math.pi, 400, endpoint=False)
    r = big * (1 + sum(a * np.cos(k * t + p) for k, a, p in terms))
    return np.column_stack([r * np.cos(t), r * np.sin(t)]) + draw(st.tuples(st.floats(-50, 50), st.floats(-50, 50)))


@given(wobbles())
def test_a_closed_biarc_fit_is_tangent_and_within_its_tolerance(pts):
    segs = biarc.fit_closed(pts, biarc.TOL)
    event(f"segments: {len(segs) // 10 * 10}+")
    assert segs and all(s[0] in ("line", "arc") for s in segs)
    for a, b in zip(segs, segs[1:] + segs[:1]):
        ea, eb = _ends(a), _ends(b)
        assert np.hypot(*(ea[1] - eb[0])) < 1e-9
        assert float(ea[3] @ eb[2]) > math.cos(math.radians(0.5))
    drawn = np.vstack([biarc._points(s) for s in segs])
    curve = LineString(np.vstack([pts, pts[:1]]))
    # the curve is the spline through the samples: its distance from their polyline is the chords' sagitta
    sag = max(np.hypot(*np.diff(pts, axis=0).T)) ** 2 / (8 * 10.0 * 0.8)
    assert max(curve.distance(Point(q)) for q in drawn[::7]) <= biarc.TOL + sag + 1e-6


STEEL = GrowRules(min_member=3.0, min_gap=3.0, inside_r=1.5, outside_r=1.0, tension=250.0, compression=250.0,
                  modulus=200_000.0)


@st.composite
def holed_plates(draw):
    """A 100 x 40 plate held at its left end, loaded at its right, with a hole on its middle stretch."""
    c = (draw(st.floats(35.0, 65.0)), draw(st.floats(-6.0, 6.0)))
    rb = draw(st.floats(2.0, 6.0))
    ro = rb + draw(st.floats(2.0, 5.0))
    load = (draw(st.floats(-800.0, 800.0)), draw(st.floats(-2000.0, -300.0)))
    brief = Brief2D(space=(rect(0, -20, 100, 20),), keep=(rect(0, -20, 10, 20), rect(88, -6, 100, 6), ring(c, rb, ro)),
                    avoid=(circle(c, rb),), cases=((((94.0, 0.0), load),),),
                    supports=(((5.0, -15.0), "uv"), ((5.0, 15.0), "uv")), thickness=10.0, margin=2.0,
                    holes=((c, rb, ro),))
    return brief, draw(st.sampled_from(FORMS))


@settings(max_examples=max(1, settings.default.max_examples // 4))  # a layout each: ~10s
@given(holed_plates())
def test_a_stated_hole_comes_out_round_through_any_form(case):
    brief, name = case
    try:
        lay = layout(brief, STEEL)
    except GrowError as err:
        event(f"no layout: {str(err)[:40]}")
        return
    region = form.draw(lay, brief, STEEL, name, even=False)
    (c, rb, ro) = brief.holes[0]
    bores = [loop for loop in region.holes
             if all(s[0] == "arc" and math.dist(s[3], c) < 1e-12 and abs(math.dist(s[1], c) - rb) < 1e-9
                    for s in loop.segments)]
    assert len(bores) == 1
    [hole] = check_plane.read(form.region_polygon(region, 0.02), brief, STEEL).holes
    assert hole.roundness <= check_plane.ROUND
    assert hole.measured >= ro - rb - check_plane.WALL_TOL


@given(cases())
def test_growing_evening_keeps_its_promises(case):
    body, brief, rules, mirrored = case
    if not isinstance(body, Polygon) or not body.is_valid:
        return
    out = evening(body, brief, rules, h=H, max_iter=4, grow=True)
    event(f"rounds kept: {out.kept}; mirrored: {mirrored}")
    p = out.polygon
    assert isinstance(p, Polygon) and p.is_valid
    fixed = unary_union([Polygon(k) for k in brief.keep] + [Polygon(a) for a in brief.avoid]).boundary.union(
        Polygon(brief.space[0]).boundary)
    on = [Point(q) for r in (body.exterior, *body.interiors) for q in r.coords if fixed.distance(Point(q)) <= ON / 2]
    assert max(p.boundary.distance(q) for q in on) < 1e-9
    for k in brief.keep:
        assert p.buffer(1e-6).contains(Polygon(k))
    assert Polygon(brief.space[0]).buffer(1e-6).contains(p)
    assert p.intersection(Polygon(brief.avoid[0])).area < 1e-9
    before = fe.solve(body, brief, rules, h=H).peak()
    after = fe.solve(p, brief, rules, h=H).peak()
    assert after <= WORSE * before * (1 + 1e-12)
    if mirrored:
        assert p.symmetric_difference(mirror(p)).area <= 0.003 * p.area

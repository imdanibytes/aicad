"""`fluid.diaphragm` (fluids round two): a clamped membrane on a rigid plate. Its effective area is pi r_e^2, r_e
where its loop is square to the axis ((D + d)/4 at mid-travel), moving with the travel; it draws taut past its
stroke (the flat formula then); its stress p rho / t; its checks; the part as fitted; the refusals."""
import math

import pytest

from aicad import mm
from aicad.kernel.evaluate import evaluate
from aicad.kernel.faces import solids_of
from aicad.kits import fluid

D = fluid.diaphragm(40 * mm, 26 * mm, 0.8 * mm, depth=3 * mm)


def test_at_mid_travel_the_effective_diameter_is_the_annulus_middle():
    assert D.effective_radius(0) == pytest.approx((20 + 13) / 2)
    assert D.effective_area(0 * mm).value == pytest.approx(math.pi * 16.5 ** 2)
    assert D.width == 7 and D.length > 7


def test_the_loop_is_an_arc_of_the_membranes_length_through_its_ends():
    for x in (-3.0, 0.0, 2.5):
        arc = D.arc(x)
        pts = arc.points(400)
        assert pts[0] == pytest.approx((20, 0), abs=1e-6) and pts[-1] == pytest.approx((13, x), abs=1e-6)
        length = sum(math.dist(a, b) for a, b in zip(pts, pts[1:]))
        assert length == pytest.approx(D.length, rel=1e-4)
        assert min(v for _, v in pts) < min(0, x)  # it hangs below both ends (bulge -z)


def test_the_effective_area_grows_as_the_plate_travels_against_the_bulge():
    xs = [x for x, _ in D.curve(-4 * mm, 4 * mm, 9)]
    areas = [a for _, a in D.curve(-4 * mm, 4 * mm, 9)]
    assert xs[0] == -4 and xs[-1] == 4
    assert all(b > a for a, b in zip(areas, areas[1:]))
    assert D.rate(2 * fluid.bar).value > 0
    up = fluid.diaphragm(40 * mm, 26 * mm, 0.8 * mm, depth=3 * mm, bulge="+z")  # mirrored
    assert up.effective_area(2).value == pytest.approx(D.effective_area(-2).value)


def test_past_its_stroke_it_is_taut_and_the_flat_formula_holds():
    assert D.arc(D.stroke.value + 0.1).taut
    assert D.effective_area(D.stroke.value + 0.1).value == pytest.approx(math.pi / 12 * (40 ** 2 + 40 * 26 + 26 ** 2))
    flat = fluid.diaphragm(40 * mm, 26 * mm, 0.8 * mm, depth=0 * mm)
    assert flat.stroke.value == 0 and flat.effective_radius(0) is None


def test_its_checks():
    ok = {c.name.split(": ")[1]: c for c in D.checks(5 * fluid.bar, (-2 * mm, 2 * mm))}
    assert all(c.ok for c in ok.values()), [(c.name, c.measured) for c in ok.values()]
    loud = {c.name.split(": ")[1]: c for c in D.checks(10 * fluid.bar, (-2 * mm, 9 * mm))}
    assert not loud["slack over its travel"].ok and not loud["membrane stress"].ok
    assert D.tension(10 * fluid.bar, 0) == pytest.approx(1.0 * D.arc(0).rho / 0.8)


@pytest.mark.parametrize("bulge, travel", [("-z", 0.0), ("-z", 2.0), ("+z", -1.5)])
def test_the_part_is_one_solid_of_its_section(bulge, travel):
    spec = fluid.diaphragm(40 * mm, 26 * mm, 0.8 * mm, depth=3 * mm, bulge=bulge)
    part = fluid.Diaphragm(spec, 10 * mm, travel=travel * mm, rim=48 * mm, hole=8 * mm)
    pts = part.section_points()
    assert max(u for u, _ in pts) == pytest.approx(24) and min(u for u, _ in pts) == pytest.approx(4)
    sign = -1 if bulge == "-z" else 1
    deepest = min(v * -sign for _, v in pts) * -sign
    assert (deepest - 10) * sign > 2  # the loop stands out the way it bulges
    assert len(solids_of(evaluate(part).local_body.shape)) == 1


@pytest.mark.parametrize("call, words", [
    (lambda: fluid.diaphragm(40 * mm, 42 * mm, 1 * mm, depth=2 * mm), "narrower than its clamp"),
    (lambda: fluid.diaphragm(40 * mm, 26 * mm, 4 * mm, depth=2 * mm), "a quarter of its annulus"),
    (lambda: fluid.diaphragm(40 * mm, 26 * mm, 1 * mm, depth=4 * mm), "a half-round loop"),
    (lambda: fluid.diaphragm(40 * mm, 26 * mm, 1 * mm, depth=2 * mm, bulge="x"), '"-z" or "\\+z"'),
    (lambda: fluid.Diaphragm(D, 0 * mm, rim=38 * mm), "reaches past its clamp"),
    (lambda: D.checks(1 * fluid.bar, 2 * mm), "lo, hi"),
])
def test_refusals(call, words):
    with pytest.raises(fluid.SealError, match=words):
        list(call()) if not isinstance(call(), fluid.Diaphragm) else call()

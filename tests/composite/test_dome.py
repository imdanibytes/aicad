"""Domes (the COPV): the isotensoid matches its closed form and ends just outside its opening; ellipses, hemispheres
and meridians through points; refusals at the line."""
import math

import pytest

from aicad import mm
from aicad.kits import composite
from aicad.kits.composite import CompositeError


def test_the_isotensoid_is_its_closed_form():
    R, r0 = 72.5, 16.0
    dome = composite.Dome.isotensoid(R * mm, r0 * mm)
    y0 = r0 / R
    for (r, _), g in zip(dome.points, dome.gamma):
        if r < r0 + 1:  # its last mm turns too fast for the differences to read
            continue
        y = r / R
        assert math.cos(g) == pytest.approx(y ** 3 * math.sqrt(1 - y0 * y0) / math.sqrt(y * y - y0 * y0), abs=2e-3)
    assert r0 < dome.end < r0 * 1.01  # its tangent axial again just outside the opening
    assert dome.depth == pytest.approx(45.06, abs=0.05)  # 0.62 of the radius for a 0.22 opening
    assert dome.gamma[0] == pytest.approx(0, abs=1e-3)  # it leaves the cylinder smoothly


def test_a_hemisphere_and_an_ellipse():
    h = composite.Dome.hemisphere(50 * mm, 10 * mm)
    assert h.depth == pytest.approx(math.sqrt(50 ** 2 - 10 ** 2))
    assert all(math.hypot(r, z) == pytest.approx(50) for r, z in h.points)
    cap = math.pi * (50 - h.depth) ** 2 * (100 + h.depth) / 3  # the cap the opening's disc cuts off a hemisphere
    assert h.volume == pytest.approx(2 / 3 * math.pi * 50 ** 3 - cap, rel=1e-4)
    e = composite.Dome.ellipse(50 * mm, 25 * mm, 10 * mm)
    assert all((r / 50) ** 2 + (z / 25) ** 2 == pytest.approx(1) for r, z in e.points)
    assert e.points[-1][0] == pytest.approx(10)


def test_a_dome_through_points_is_smooth_and_refuses_one_that_turns_back():
    d = composite.Dome.through([(50 * mm, 0 * mm), (40 * mm, 20 * mm), (20 * mm, 30 * mm), (10 * mm, 32 * mm)])
    assert d.points[0] == (50, 0) and d.points[-1] == (10, 32)
    with pytest.raises(CompositeError, match="turns back"):
        composite.Dome.through([(50 * mm, 0 * mm), (55 * mm, 20 * mm), (10 * mm, 32 * mm)])
    with pytest.raises(CompositeError, match="the equator, at z 0"):
        composite.Dome.through([(50 * mm, 1 * mm), (40 * mm, 20 * mm), (10 * mm, 32 * mm)])


def test_a_dome_through_its_own_points_has_its_own_curvature():
    """An isotensoid's points, given by hand, bend as it does between them (#355)."""
    whole = composite.Dome.isotensoid(72.5 * mm, 16 * mm)
    drawn = composite.Dome.through([(r * mm, z * mm) for r, z in whole.outline(20)])
    for (r, _), g, k in list(zip(drawn.points, drawn.gamma, drawn.curvature))[5:]:
        if r < 33:  # further in, the bend at the opening is tighter than the points are apart
            break
        i = min(range(len(whole.points)), key=lambda i: abs(whole.points[i][0] - r))
        assert g == pytest.approx(whole.gamma[i], abs=0.02)
        assert k == pytest.approx(whole.curvature[i], rel=0.15)


def test_refusals_name_the_fix():
    with pytest.raises(CompositeError, match="under 0.9 of its radius"):
        composite.Dome.isotensoid(50 * mm, 46 * mm)
    with pytest.raises(CompositeError, match="a length like 16 \\* mm"):
        composite.Dome.isotensoid(50, 16 * mm)
    with pytest.raises(CompositeError) as e:
        composite.Dome.isotensoid(50 * mm, 0 * mm)
    assert e.value.code == "bad-winding" and "test_dome.py" in e.value.source


def test_the_outline_keeps_its_ends_and_its_spacing():
    d = composite.Dome.isotensoid(72.5 * mm, 16 * mm)
    pts = d.outline(24)
    assert pts[0] == d.points[0] and pts[-1] == d.points[-1]
    assert all(math.dist(a, b) > 0.02 * 72.5 - 1e-9 for a, b in zip(pts, pts[1:]))
    assert 15 <= len(pts) <= 26

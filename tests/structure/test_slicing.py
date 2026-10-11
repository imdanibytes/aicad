"""Slicing a placed part (E1 Task 2, spec §3): exact integrals of a slice against the textbook values, the classes,
the walls and infill, stations at every step of a box-built part."""
import math

import pytest

from aicad import Box, Cylinder, Holes, Part, build, mm
from aicad.kernel.sections import breakpoints, slice_regions, stations


def _shape(part):
    result = build(part)
    assert result.ok, result
    return result.built.shape


class Bar(Part):
    process = "fdm"
    material = "petg"

    def build(self):
        self.body = Box(20 * mm, 10 * mm, 100 * mm)


class Tube(Part):
    def build(self):
        self.body = Box(20 * mm, 20 * mm, 50 * mm)
        self.bore = Holes(18 * mm).through(self.body.top)


class Rod(Part):
    def build(self):
        self.body = Cylinder(4 * mm, 50 * mm)


class Step(Part):
    """A 40 x 40 x 10 foot under a 10 x 10 x 60 post: a step."""

    def build(self):
        self.foot = Box(40 * mm, 40 * mm, 10 * mm)
        self.post = Box(10 * mm, 10 * mm, 60 * mm).at(0 * mm, 0 * mm, 10 * mm)


def test_a_bars_slice_is_exact():
    [s] = slice_regions(_shape(Bar()), (0, 0, 1), 50.0)
    assert s.area == pytest.approx(200) and s.centre == pytest.approx((0, 0, 50))
    assert s.i1 == pytest.approx(10 * 20 ** 3 / 12) and s.i2 == pytest.approx(20 * 10 ** 3 / 12)
    assert s.kind == "solid" and s.j == pytest.approx(20 * 1000 / 3 - 0.21e4 + 0.0175e8 / 20 ** 4)
    assert s.extent((1, 0, 0)) == pytest.approx(20) and s.extent((0, 1, 0)) == pytest.approx(10)
    assert s.area_eff == s.area and s.holes == 0


def test_walls_and_infill_reduce_the_section():
    [s] = slice_regions(_shape(Bar()), (0, 0, 1), 50.0, walls_t=1.2, phi=0.563)
    core = (20 - 2.4) * (10 - 2.4)
    assert s.area_eff == pytest.approx(200 - (1 - 0.563) * core, rel=1e-6)
    assert s.i1_eff == pytest.approx(10 * 20 ** 3 / 12 - (1 - 0.563) * 7.6 * 17.6 ** 3 / 12, rel=1e-6)
    [tube] = slice_regions(_shape(Tube()), (0, 0, 1), 25.0, walls_t=1.2, phi=0.563)
    assert tube.area - 15 < tube.area_eff < tube.area - 5  # its 1mm sides are all walls: a core only in its corners
    [thin] = slice_regions(_shape(Tube()), (0, 0, 1), 25.0, walls_t=6.0, phi=0.563)
    assert thin.area_eff == pytest.approx(thin.area)  # walls thicker than the section: no core


def test_a_tube_is_closed_and_a_rod_round():
    [t] = slice_regions(_shape(Tube()), (0, 0, 1), 25.0)
    assert t.kind == "closed" and t.holes == 1
    # Bredt's thin square tube, 20 x 20 outside, round 18 hole: about 4·A_m²·A/L_m²
    assert t.j < 22500 and t.j > 5000
    [r] = slice_regions(_shape(Rod()), (0, 0, 1), 25.0)
    assert r.kind == "round" and r.j == pytest.approx(math.pi * 8 ** 4 / 32, rel=1e-6)


def test_every_step_has_a_station():
    shape = _shape(Step())
    assert breakpoints(shape, (0, 0, 1)) == pytest.approx([0.0, 10.0, 70.0])
    found = stations(shape, (0, 0, 1), 10)
    assert any(0 < s < 10 for s, _ in found) and sum(w for _, w in found) == pytest.approx(70)
    assert max(w for _, w in found) <= 7.0 + 1e-9
    [foot] = slice_regions(shape, (0, 0, 1), 5.0)
    [post] = slice_regions(shape, (0, 0, 1), 40.0)
    assert foot.area == pytest.approx(1600) and post.area == pytest.approx(100)

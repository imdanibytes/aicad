"""Fuzz of the freeform mouse's invariants: `surfaces.curvature` reads a ball's and a bore's radius, convex and
concave; a rolling-ball fillet meets its faces G1, its curvature jumping by 1/r; the smooth shell's walls are its
thickness (its volume between 0.8 and 1.0 of the outer area times it) on random smooth domes; a lofted side's draft
is read no steeper than its lean. Expected values come from the shapes' own sizes. `ci` and `fuzz` profiles
(`tests/conftest.py`): `--hypothesis-profile=fuzz` for the long run."""
import math

import pytest
from hypothesis import given, settings
from hypothesis import strategies as st
from OCP.BRepPrimAPI import BRepPrimAPI_MakeSphere

from aicad import build
from aicad.kernel import surfaces
from aicad.kernel.evaluate import evaluate
from aicad.kernel.faces import faces_of, is_valid, volume
from aicad.profile import Profile
from tests.kernel.test_mould_lints import Leaning, moulded
from tests.kernel.test_shell_smooth import Dome, _area, _on_floor
from tests.kernel.test_surfaces import Rounded

SLOW = max(4, settings.default.max_examples // 4)  # each example builds a part


@given(st.floats(0.5, 200.0))
def test_a_ball_reads_its_radius_convex(r):
    (face,) = faces_of(BRepPrimAPI_MakeSphere(r).Shape())
    c = surfaces.curvature(face)
    assert c.convex[0] == pytest.approx(r, rel=1e-6) and c.concave is None


@settings(max_examples=SLOW)
@given(st.floats(2.0, 30.0))
def test_a_bore_reads_its_radius_concave(d):
    from aicad import Box, Holes, Part, mm

    class Bore(Part):
        def build(self):
            self.block = Box(40 * mm, 40 * mm, 10 * mm)
            self.bore = Holes(d * mm, at=[(0 * mm, 0 * mm)]).through(self.block.top)

    bore = Bore()
    (wall,) = [k.face for k in evaluate(bore).faces(bore.bore.wall)]
    c = surfaces.curvature(wall)
    assert c.concave[0] == pytest.approx(d / 2, rel=1e-6) and c.convex is None


@settings(max_examples=SLOW)
@given(st.floats(0.5, 9.0))
def test_a_fillet_is_g1_its_curvature_jumping_by_one_over_r(r):
    part = Rounded()
    part.r = r
    built = evaluate(part)
    (fillet,) = [k.face for k in built.faces(part.round.faces)]
    (top,) = [k.face for k in built.faces(part.block.top)]
    c = surfaces.continuity(top, fillet)
    assert c.gap[0] < 1e-6 and c.angle[0] < 0.1
    assert c.jump[0] == pytest.approx(1 / r, rel=1e-3)


@settings(max_examples=SLOW)
@given(st.floats(0.8, 1.25), st.floats(0.8, 1.25), st.floats(1.0, 3.0))
def test_the_smooth_shell_is_its_thickness_on_random_domes(width, height, wall):
    import tests.kernel.test_shell_smooth as dome

    stations = [(x, hw * width, h * height) for x, hw, h in dome.STATIONS]

    class Random(Dome):
        def build(self):
            saved = dome.STATIONS
            dome.STATIONS = stations
            try:
                super().build()
            finally:
                dome.STATIONS = saved

    solid = evaluate(_with(Random(), shelled=False)).body.shape
    outer = [f for f in faces_of(solid) if not _on_floor(f)]
    built = evaluate(_with(Random(), wall=wall))
    shape = built.body.shape
    assert is_valid(shape)
    area = _area(outer)
    assert 0.8 * area * wall < volume(shape) < area * wall


def _with(part, **kw):
    for k, v in kw.items():
        setattr(part, k, v)
    return part


@settings(max_examples=SLOW)
@given(st.floats(12.0, 30.0), st.floats(0.02, 0.15), st.floats(20.0, 40.0))
def test_a_lofted_sides_draft_is_no_steeper_than_its_lean(big, shrink, h):
    part = Leaning()
    part.big, part.small, part.h = big, big * (1 - shrink), h
    lean = math.degrees(math.atan((part.big - part.small) / part.h))
    found = [d for d in build(part, moulded(draft=29.0)).diagnostics if d.code == "mould-draft"]
    assert len(found) == 1
    measured = float(found[0].measured.removesuffix("deg"))
    assert 0 < measured <= lean + 0.05

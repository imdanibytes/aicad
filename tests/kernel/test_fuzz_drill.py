"""Fuzz of the drill housing's invariants: a G2 rim round meets both its faces curvature-continuous (the `smooth`
G2 check passes) on random slots and radii; a boss grown `until` a G2 round's inside meets it wherever it stands
under the round; a raised `until` pad stands its offset proud; a tapered smooth spline outline's ruled sides lean at
the taper. Expected values come from the shapes' own sizes. `ci` and `fuzz` profiles (`tests/conftest.py`):
`--hypothesis-profile=fuzz` for the long run."""
import pytest
from hypothesis import given, settings
from hypothesis import strategies as st

from aicad import Extrude, Part, build, deg, mm
from aicad.kernel.evaluate import evaluate
from aicad.kernel.faces import extent_along, is_valid
from aicad.profile import Profile
from tests.kernel.test_drill_features import Dome, Slot, _distance, _faces, oval
from tests.kernel.test_mould_lints import plastic

SLOW = max(4, settings.default.max_examples // 4)  # each example builds a part


@settings(max_examples=SLOW)
@given(st.floats(40.0, 90.0), st.floats(16.0, 36.0), st.floats(0.15, 0.45))
def test_a_g2_rim_is_curvature_continuous(length, width, k):
    class Random(Slot):
        def build(self):
            from aicad import Fillet, Sketch

            self.body = Extrude(Sketch.slot(length * mm, width * mm), 20 * mm)
            self.round = Fillet(self.r * mm, edges_between=(self.body.end, self.body.side), continuity="G2")

    part = Random()
    part.r = k * width  # under half the slot's width, so the round leaves a top
    result = build(part, Profile(process="none"))
    assert result.built is not None and is_valid(result.built.body.shape)
    assert all(c.status == "pass" for c in result.checks), [c.message for c in result.checks]


@settings(max_examples=SLOW)
@given(st.floats(16.0, 20.0), st.floats(0.2, 1.5))  # the boss wholly under the inner round (13 to 23mm out)
def test_until_meets_the_curved_wall_and_stands_its_offset_proud(at, rise):
    part = Dome()
    part.boss_at, part.rise = at, rise
    built = evaluate(part)
    assert is_valid(built.body.shape)
    inner = _faces(built, part.hollow.inner(part.round.faces))
    side = _faces(built, part.boss.side)
    assert side and min(_distance(s, f) for s in side for f in inner) < 1e-6
    assert extent_along(built.body.shape, (0, 0, 0), (0, 0, 1))[1] == pytest.approx(20 + rise, abs=1e-6)


@settings(max_examples=SLOW)
@given(st.floats(0.5, 5.0))
def test_ruled_sides_lean_at_the_taper(taper):
    class Plate(Part):
        def build(self):
            self.body = Extrude(oval(), 10 * mm, taper=taper * deg)

    over = [d for d in build(Plate(), plastic(draft=taper + 0.3)).diagnostics if d.code == "mould-draft"]
    assert len(over) == 1 and float(over[0].measured.removesuffix("deg")) == pytest.approx(taper, abs=0.05)
    assert not [d for d in build(Plate(), plastic(draft=max(0.1, taper - 0.3))).diagnostics
                if d.code == "mould-draft"]

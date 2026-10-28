"""Fuzz the sewn kit: a panel of any length, width and cloth sleeved round one or two rails of any size, at any gap
over the least, is clear of them (no `parts-overlap`) and modelled as its flat span and each sleeve's wrap and return
leg (its volume to the formula); its cut piece is the finished size plus each end's cloth and the side hems; the
roll it takes fits it whichever way it is laid. `ci` profile in the suite; `--hypothesis-profile=fuzz` for more."""
import math

from hypothesis import given, settings
from hypothesis import strategies as st

from aicad import Assembly, build, mm
from aicad.kernel.faces import volume
from aicad.kits import sewn, weld
from aicad.profile import Profile

STEEL = Profile(process="none", material="steel")


def _wrap(ri, t):
    return 1.5 * math.pi * (ri + t / 2) + ri - sewn.SLIT


@settings(deadline=None, max_examples=10)
@given(st.floats(150, 600), st.floats(100, 500), st.floats(0.3, 2.0), st.floats(12, 32), st.floats(0.25, 3),
       st.floats(0, 20), st.booleans())
def test_a_sleeved_panel_is_clear_of_its_rails_and_cut_to_the_formula(length, width, t, od, gap, hem, two):
    hem = min(hem, width / 4)
    r = od / 2
    ri = r + gap

    class Sling(Assembly):
        def build(self):
            y = width / 2 + 20
            self.a = weld.tube((0 * mm, -y * mm, 0 * mm), (0 * mm, y * mm, 0 * mm), od=od * mm, wall=1 * mm)
            self.b = weld.tube((length * mm, -y * mm, 0 * mm), (length * mm, y * mm, 0 * mm), od=od * mm, wall=1 * mm)
            self.cloth = sewn.panel(length * mm, width * mm, thickness=t * mm, hem=hem * mm).at(
                0 * mm, 0 * mm, ri * mm, axis=(0, -1, 0))
            sewn.sleeve(self.cloth, round=self.a)
            if two:
                sewn.sleeve(self.cloth, round=self.b)

    res = build(Sling(), STEEL)
    assert res.built is not None, [(d.code, d.message) for d in res.diagnostics]
    assert not [d for d in res.diagnostics if d.code == "parts-overlap"], [d.message for d in res.diagnostics]
    node = res.built.children["cloth"]
    sleeves = 2 if two else 1
    assert math.isclose(volume(node.local_body.shape), width * t * (length + sleeves * _wrap(ri, t)), rel_tol=1e-5)
    p = sewn.pattern(node.part)
    ends = sleeves * (12 + _wrap(ri, t)) + (2 - sleeves) * 2 * hem
    assert math.isclose(p["cut"][0], length + ends, rel_tol=1e-9) and math.isclose(p["cut"][1], width + 4 * hem)
    for roll in (300.0, 800.0, 1524.0):
        took = sewn.roll_length(p["cut"], roll)
        lo, hi = sorted(p["cut"])
        assert took is None if lo > roll else took in (lo, hi) and (took == lo) == (hi <= roll)

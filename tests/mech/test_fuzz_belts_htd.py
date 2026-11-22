"""Fuzzing the HTD 8M belts (the engine's cam belt, 2026-11-22).

- A sprocket's pitch diameter is teeth x 8 / pi and its tips 2 x 0.686mm under it, for any teeth from 18 and any
  width sold; its face holds the belt with Gates' allowance.
- A two-sprocket loop (z1 and z2 teeth, any of the closed lengths sold) solves to that length at the centre distance
  the closed form gives, its arcs sum to one turn, and its teeth in mesh are each arc's share of its teeth (floor);
  its tooth count is the length over 8mm, a whole number, and the ratio is z1 / z2 exactly.
- Built (a few examples), `belt_ok`'s length rule names that same stock loop."""
import math

import pytest
from hypothesis import given, settings
from hypothesis import strategies as st

from aicad import Assembly, build, mm
from aicad.kits import mech
from aicad.kits.mech import Pulley
from aicad.kits.mech.belt_path import Circle2, solve, teeth_in_mesh


def _length(r1: float, r2: float, c: float) -> float:
    d = r2 - r1
    return 2 * math.sqrt(c * c - d * d) + math.pi * (r1 + r2) + 2 * d * math.asin(d / c)


def centre_for(length: float, r1: float, r2: float) -> float:
    lo, hi = abs(r2 - r1) + 1e-6, length
    for _ in range(200):
        mid = (lo + hi) / 2
        lo, hi = (mid, hi) if _length(r1, r2, mid) < length else (lo, mid)
    return (lo + hi) / 2


def _budget(n: int) -> int:
    return n if settings.default.max_examples <= 25 else settings.default.max_examples


@given(st.integers(18, 120), st.sampled_from(mech.H8M_WIDTHS), st.booleans())
def test_a_sprockets_circles_are_the_profiles(teeth, width, flanged):
    spec = mech.htd8m_pulley(teeth, belt=width * mm, flange_d=(teeth * 8 / math.pi + 8) * mm if flanged else None)
    assert spec.pd.value == pytest.approx(teeth * 8 / math.pi, rel=1e-12)
    assert spec.pd.value - spec.od.value == pytest.approx(2 * 0.686, abs=1e-9)
    assert spec.face.value == pytest.approx(width + (1.0 if flanged else 3.0)) and spec.flanged is flanged
    assert spec.pitch.value == 8.0 and spec.profile == "HTD 8M"


@st.composite
def loops(draw):
    z1 = draw(st.integers(18, 40))
    z2 = draw(st.integers(z1, 3 * z1))
    r1, r2 = z1 * 4 / math.pi, z2 * 4 / math.pi
    least = 2 * (r1 + r2) + 10  # the sprockets well apart
    stock = [L for L in mech.H8M_LENGTHS if _length(r1, r2, least) < L]
    return z1, z2, draw(st.sampled_from(stock or [mech.H8M_LENGTHS[-1]]))


@given(loops(), st.floats(-math.pi, math.pi))
def test_a_two_sprocket_loop_is_its_stock_length(loop, turn):
    z1, z2, L = loop
    r1, r2 = z1 * 4 / math.pi, z2 * 4 / math.pi
    c = centre_for(L, r1, r2)
    far = (c * math.cos(turn), c * math.sin(turn))
    path = solve([Circle2((0.0, 0.0), r1, 1), Circle2(far, r2, 1)], None)
    assert path.length == pytest.approx(L, abs=1e-6)
    assert sum(a.sweep for a in path.arcs) == pytest.approx(2 * math.pi, abs=1e-9)
    assert (L / 8).is_integer()
    for arc, z in zip(path.arcs, (z1, z2)):
        assert teeth_in_mesh(arc.degrees, z) == math.floor(arc.degrees * z / 360 + 1e-9)
    # the small one's wrap is under 180deg and the large one's over: a 2:1 drive meshes fewer teeth on the small
    assert path.arcs[0].degrees <= 180 + 1e-9 <= path.arcs[1].degrees + 2e-9


@settings(max_examples=_budget(4))
@given(loops())
def test_belt_ok_names_the_stock_loop(loop):
    z1, z2, L = loop
    small, large = mech.htd8m_pulley(z1), mech.htd8m_pulley(z2)
    c = centre_for(L, small.pd.value / 2, large.pd.value / 2)

    class Drive(Assembly):
        def build(self):
            self.a = Pulley(spec=small)
            self.b = Pulley(spec=large).at(c * mm, 0 * mm, 0 * mm)
            self.belt = mech.Belt([(self.a, "ccw"), (self.b, "ccw")], closed=True, width=25 * mm, profile="HTD 8M")

        def checks(self):
            yield from mech.belt_ok(self.belt)

    result = build(Drive())
    [length] = [ch for ch in result.checks if ch.name.endswith(": length")]
    assert length.status == "pass" and f"a {L}mm stock loop" in length.message, length.message
    assert f"{L // 8:g} teeth" in length.message

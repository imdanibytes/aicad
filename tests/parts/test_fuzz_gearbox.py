"""Fuzzing the gearbox hardware's tables and rules (hardware spec §5) with the `ci` and `fuzz` profiles
(`--hypothesis-profile=fuzz`):

- a DIN 471 ring's groove is under its shaft, a DIN 472 ring's over its bore, each groove wider than its ring and
  shallower than its ring is wide, with a positive edge margin n;
- a lip seal's outside is over its shaft; pressed into an H8 bore at any size ISO 6194-1 covers it is an interference
  fit, and its outside's allowance never shrinks for a larger seal;
- a shim's outside is over its inside, its thicknesses rising; `shim_for` gives a ring of that outside clearing what
  passes through it, the largest such;
- a screw plug's ring fits its thread and lies under its collar;
- `circlip_groove` refuses a groove exactly when its collar to the end is under the table's n (a few builds)."""
import pytest
from hypothesis import assume, given, settings
from hypothesis import strategies as st

from aicad import Assembly, Cylinder, Part, build, mm
from aicad.drawing.tolerance import limits
from aicad.kits.mech import fits as F
from aicad.parts import (CIRCLIPS, LIP_SEALS, SCREW_PLUGS, SHIMS, PartError, circlip_groove, seal_od, sealing_ring,
                         shim_for)
from aicad.parts.gearbox_data import SEAL_OD_RUBBER
from aicad.profile import Profile

RINGS = sorted(CIRCLIPS)
SEALS = sorted(LIP_SEALS)


@given(st.sampled_from(RINGS))
def test_a_groove_is_on_the_right_side_and_holds_its_ring(name):
    c = CIRCLIPS[name]
    if c.external:
        assert c.d2.value < c.d1.value
    else:
        assert c.d2.value > c.d1.value
    assert c.m.value > c.s.value and c.n.value > 0
    assert 0 < c.depth < c.b.value


@given(st.sampled_from(SEALS))
def test_a_seal_is_over_its_shaft(name):
    s = LIP_SEALS[name]
    assert s.D.value > s.d1.value and s.b.value > 0
    upper, lower = s.od_limits()
    assert upper > lower > 0


@given(st.floats(min_value=3.01, max_value=500.0, allow_nan=False))
def test_a_seal_in_h8_is_pressed_at_any_size(d):
    assert F.pair(limits("H8", d), seal_od(d)).kind == "interference"


@given(st.floats(min_value=3.0, max_value=499.0, allow_nan=False), st.floats(min_value=0.0, max_value=200.0))
def test_a_larger_seal_is_never_pressed_less(d, more):
    a, b = seal_od(d), seal_od(min(d + more, SEAL_OD_RUBBER[-1][0]))
    assert b[0] >= a[0] and b[1] >= a[1]


@given(st.sampled_from(sorted(SHIMS)))
def test_a_shim_is_a_ring_in_rising_thicknesses(name):
    s = SHIMS[name]
    assert s.d2.value > s.d1.value
    assert list(s.thicknesses) == sorted(set(s.thicknesses)) and s.thicknesses[0] > 0


@given(st.sampled_from(sorted({s.d2.value for s in SHIMS.values()})), st.floats(min_value=0.0, max_value=80.0))
def test_shim_for_gives_the_largest_clearing_bore(d2, over):
    fits = [s for s in SHIMS.values() if s.d2.value == d2 and s.d1.value > over + 1e-9]
    if not fits:
        with pytest.raises(PartError):
            shim_for(d2, over)
        return
    got = shim_for(d2, over)
    assert got.d2.value == d2 and got.d1.value > over and got.d1.value == max(s.d1.value for s in fits)


@given(st.sampled_from(sorted(SCREW_PLUGS)))
def test_a_plug_ring_fits_its_thread_under_its_collar(name):
    p = SCREW_PLUGS[name]
    ring = sealing_ring(p.ring)
    assert ring.d1.value == p.d.value and ring.d2.value <= p.dk.value
    assert p.i.value < p.length.value and p.s.value < p.d.value - p.pitch.value


_SHAFT_RINGS = sorted(n for n in RINGS if CIRCLIPS[n].external and CIRCLIPS[n].d1.value >= 10)


@settings(max_examples=12, deadline=None)
@given(st.sampled_from(_SHAFT_RINGS), st.floats(min_value=0.0, max_value=8.0))
def test_a_groove_is_refused_exactly_under_n(name, margin):
    c = CIRCLIPS[name]
    assume(abs(margin - c.n.value) > 1e-3)
    length = 40.0
    z = length - c.m.value - margin

    class Shaft(Part):
        process = "turn"
        material = "steel"

        def build(self):
            self.body = Cylinder(c.d1 / 2, length * mm)
            circlip_groove(self, "groove", c, z=z * mm, end=length * mm)

    class Rig(Assembly):
        def build(self):
            self.shaft = Shaft()

    r = build(Rig(), Profile(process="turn"))
    refused = any("asks at least n" in d.message for d in r.diagnostics)
    assert refused == (margin < c.n.value)

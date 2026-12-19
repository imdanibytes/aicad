"""Property-based fuzz of `mech.event` (one motion state, W2 spec §4): an event found by bisection lies within the
coordinate's tolerance (`events.TOL` of its range) of the analytic crossing, on a slide (its carriage's origin at a
random place along a random direction) and on a swing (its bar's tip crossing a random half-plane through its pivot),
read on the rig of `tests.mech.test_w2s_events` built once.

`ci` runs a few examples; the `fuzz` profile runs `FUZZ_EXAMPLES` (`AICAD_FUZZ_W2S_EVENTS` overrides it):

    uv run pytest -q -p no:randomly tests/mech/test_fuzz_w2s_events.py --hypothesis-profile=fuzz
"""
import math
import os

import pytest
from hypothesis import Phase, assume, given, settings
from hypothesis import strategies as st

from aicad import build, mm
from aicad.kits import mech
from aicad.kits.mech.events import TOL
from aicad.kits.mech.kernel.events_measured import find
from tests.mech.test_w2s_events import Rig

FUZZ = settings.default.max_examples >= 1000
FUZZ_EXAMPLES = int(os.environ.get("AICAD_FUZZ_W2S_EVENTS", "500"))


def examples(ci: int) -> settings:
    return settings(max_examples=FUZZ_EXAMPLES if FUZZ else ci, deadline=None,
                    phases=[p for p in Phase if p is not Phase.explain])


@pytest.fixture(scope="module")
def built():
    return build(type("Rig", (Rig,), {})()).built


@given(x=st.floats(-20, 140), angle=st.floats(-80, 80))
@examples(40)
def test_a_slide_event_is_its_crossing(built, x, angle):
    """The carriage's origin stands at (s, 0, 0) at slide s (built at 20mm, where it was placed): along (cos a, sin a,
    0) it stands at s cos a, so it reaches x' at s = x' / cos a (when that lies in 0..100)."""
    rig = built.part
    a = math.radians(angle)
    e = mech.event("e", rig.slide, rig.carriage, along=(math.cos(a), math.sin(a), 0.0), reaches=x * mm)
    s = x / math.cos(a)
    got, start = find(built, e)
    if s <= 0:
        assert got == 0 and start
    elif s > 100:
        assert got is None
    else:
        assume(s > 100 * TOL)
        assert not start and abs(got - s) <= 100 * TOL


@given(phi=st.floats(1, 179))
@examples(40)
def test_a_swing_event_is_its_crossing(built, phi):
    """The bar's tip turns from (50, 100) about (0, 100): it crosses the half-plane through the pivot at phi when the
    turn reaches phi."""
    rig = built.part
    p = math.radians(phi)
    e = mech.event("e", rig.turn, rig.bar.tip, along=(-math.sin(p), math.cos(p), 0.0), reaches=100 * math.cos(p) * mm)
    got, start = find(built, e)
    assert not start and abs(got - phi) <= 180 * TOL

"""R3 Task 10 (spec §10.4: "every new refusal names what to add or change"): a property over R3's refusals'
constructors that need no build, `tip_ok(measured=)`'s `cnc.Dial` and `Bracket(stiffness=)`. Each refusal names the
field at fault and a value that works (as R2's discovery properties did for its refusals). `calibration-out-of-range`
needs a solved loop: tests/mech/test_r3_measured.py holds its words."""
import pytest
from hypothesis import given
from hypothesis import strategies as st

from aicad import N, deg, mm
from aicad.core.graph import ModelError
from aicad.core.units import UnitError
from aicad.errors import AicadError
from aicad.kits import cnc, mech
from aicad.kits.cnc import Bracket
from aicad.kits.mech import Carriage

FIX = ("moved=0.06*mm", "force=50*N", "resolution=0.01*mm", "cnc.Dial(along=\"x\"", "a finer dial (0.001*mm)",
       "one a direction", "self.x.travel.to(150*mm)")
QUANTITIES = st.sampled_from([0.06 * mm, 0.0 * mm, -0.02 * mm, 0.001 * mm, 50 * N, 0 * N, 30 * deg, 0.06, None])
BLOCK = Carriage("MGN12H")


@given(along=st.sampled_from(["x", "y", "z", "w", "along x", ""]), moved=QUANTITIES, force=QUANTITIES,
       resolution=QUANTITIES, at=st.sampled_from([None, [1, 2]]), twice=st.booleans())
def test_a_refused_dial_names_its_field_and_a_value_that_works(along, moved, force, resolution, at, twice):
    dial = cnc.Dial(along=along, moved=moved, force=force, resolution=resolution, at=at)
    try:
        cnc.tip_ok(BLOCK.rail, BLOCK, load=30 * N, within=0.1 * mm, measured=[dial, dial] if twice else dial)
    except (ModelError, UnitError) as e:  # a wrong unit is unit-mismatch, the rest bad-check-args
        assert e.code == ("unit-mismatch" if isinstance(e, UnitError) else "bad-check-args"), (e.code, str(e))
        m = getattr(e, "message", None) or str(e)
        assert m.startswith("tip_ok measured="), m
        named = any(f"{field}=" in m for field in ("along", "moved", "force", "resolution", "at")) or "two dials" in m
        assert named, m
        assert any(fix in m for fix in FIX) or " is over 0, got " in m, m


@given(stiffness=st.sampled_from([0 * N * mm, -350.0 * N * mm * 1000, 350 * mm, 0.5, 30 * deg]))
def test_a_refused_bracket_stiffness_says_how_to_find_it(stiffness):
    with pytest.raises(AicadError) as e:
        Bracket("HBLFSN5", stiffness=stiffness)
    m = str(e.value)
    assert "stiffness=" in m and ("stiffness=350*N*m" in m or "k = F·L²/δ (aicad help stiffness)" in m), m

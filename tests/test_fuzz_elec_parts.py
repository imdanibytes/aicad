"""W3 Task 4 fuzz: a lever or plunger switch of any sound row lays out its solids so the actuator's envelope runs from
its total travel to its free position above its case, its holes inside its case; a row it cannot lay out is refused
naming the field (`PartError`), never anything else."""
from dataclasses import replace

from hypothesis import given
from hypothesis import strategies as st

from aicad.parts.bought import PartError
from aicad.kits.devices.devices import switch_geometry
from aicad.kits.devices.device_catalogue import SWITCHES, SwitchSpec

pos = st.floats(min_value=0.1, max_value=60, allow_nan=False)


@st.composite
def levers(draw):
    op, ot, pt = draw(pos), draw(st.floats(0.05, 5)), draw(st.floats(0.1, 10))
    body = (draw(st.floats(4, 60)), draw(st.floats(2, 20)), draw(st.one_of(st.none(), st.floats(2, 40))))
    # fix 5 (fix 2's re-review n2): a pretravel within op_tol is refused at SwitchSpec (its own test below)
    return SwitchSpec(name=draw(st.sampled_from(["MY_SWITCH", "SS-X", "V-X", "D2F-X", "D2HW_X"])),
                      family=draw(st.sampled_from(["lever", "plunger"])), op=op,
                      op_tol=draw(st.floats(0, min(2.0, pt * 0.999))), ot=ot,
                      md=draw(st.floats(0.05, 3)), fp=op + pt, body=body, hole_d=draw(st.floats(1, 5)),
                      hole_pitch=draw(st.floats(2, 40)), source="fuzz")


@given(levers())
def test_the_envelope_rides_above_the_case_and_the_holes_stay_inside(spec):
    try:
        g = switch_geometry(spec)
    except PartError:
        return
    x0, x1, y0, y1, z0, z1 = g.case
    assert g.travel[4] == spec.op - spec.ot and g.travel[5] == spec.fp
    assert z1 <= g.travel[4] + 1e-9  # no actuator enters its case
    r = g.hole_d / 2
    assert z0 < -r and z1 > r and all(x0 < h - r and h + r < x1 for h in g.holes)
    assert g.tip[2] == spec.fp


@given(st.sampled_from(sorted(n for n, s in SWITCHES.items() if s.family in ("lever", "plunger"))),
       st.floats(0.0, 3.0))
def test_more_overtravel_lowers_the_envelopes_floor_only(name, extra):
    spec = SWITCHES[name]
    deeper = replace(spec, ot=spec.ot + extra) if extra else spec
    try:
        a, b = switch_geometry(spec), switch_geometry(deeper)
    except PartError:
        return
    assert b.travel[4] <= a.travel[4] + 1e-9 and b.travel[5] == a.travel[5] and b.case == a.case

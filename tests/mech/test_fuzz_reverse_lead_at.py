"""Fuzzing two carry-overs from cable-probe b (ci and fuzz profiles):

- `DragChain(..., reverse=True)` (stuck point 7): a chain laid end for end reads every position along its own -x, so
  its place, bend, runs and the boxes the kernel proves its mounts against are the plain chain's at the negated
  position (each igus series 08 chain, any stroke); and a sweep's step past the stroke names reverse=True (or
  dropping it) exactly when the other sign of its place would fit, else the stroke's fix alone, with the fix in its
  first 200 characters.
- `Nema(..., lead_at=)` (stuck point 6): for each frame size and body length, each of the four sides, the lead port
  is half the flange square and the connector's proud out along that side, 5.5mm up the body's rear end, n out of it,
  and the motor's body stays inside the flange square but on that side.
"""
import pytest
from hypothesis import given
from hypothesis import strategies as st

from aicad import evaluate, mm
from aicad.kits.cnc.kernel.chain_body import RANGE_TOL, bracket_box, bracket_boxes, outside
from aicad.kernel.faces import bounds
from aicad.kits.cnc import DragChain
from aicad.kits.mech import Nema
from aicad.kits.mech.catalogue.data import _LENGTHS
from aicad.kits.cnc.chain_data import IGUS_08_CHAINS
from aicad.kits.mech.catalogue.motors import LEAD_SIDES

CHAINS = sorted(IGUS_08_CHAINS)
STROKES = [100.0, 300.0, 600.0]


@given(name=st.sampled_from(CHAINS), stroke=st.sampled_from(STROKES), f=st.floats(-1, 1), g=st.floats(-1, 1),
       a=st.floats(-1, 1), b=st.floats(-1, 1))
def test_a_reversed_chain_is_the_plain_chain_at_every_negated_position(name, stroke, f, g, a, b):
    half = stroke / 2
    p, x = f * half, g * half
    q0, q1 = sorted((a * half, b * half))
    rev = DragChain(name, stroke=stroke * mm, position=p * mm, reverse=True)
    plain = DragChain(name, stroke=stroke * mm, position=-p * mm)
    assert rev.place.value == pytest.approx(-p, abs=1e-12) and plain.place.value == pytest.approx(-p, abs=1e-12)
    assert rev.bend(x * mm).value == pytest.approx(plain.bend(-x * mm).value, abs=1e-9)
    assert [r.value for r in rev.runs(x * mm)] == pytest.approx([r.value for r in plain.runs(-x * mm)], abs=1e-9)
    def flat(boxes):
        return [c for box in boxes for corner in box for c in corner]

    for end in ("fixed", "moving"):
        assert flat([bracket_box(rev, end)]) == pytest.approx(flat([bracket_box(plain, end)]), abs=1e-9)
        assert flat(bracket_boxes(rev, q0, q1, end)) == pytest.approx(flat(bracket_boxes(plain, q0, q1, end)),
                                                                      abs=1e-9)


@given(name=st.sampled_from(CHAINS), stroke=st.sampled_from(STROKES), reverse=st.booleans(), f=st.floats(-1, 1),
       t=st.floats(-1, 1))
def test_a_step_past_the_stroke_names_reverse_exactly_when_the_other_sign_fits(name, stroke, reverse, f, t):
    """A slide's travel `t` from where the chain is built (its place c): past the stroke at c + t, the refusal leads
    with reverse=True (or drop reverse=True) when -c + t is within it, the fix ending in its first 200 characters
    after the step's label; else the stroke's fix, naming no reverse."""
    half = stroke / 2
    chain = DragChain(name, stroke=stroke * mm, position=f * half * mm, reverse=reverse)
    c = chain.place.value
    q = c + 2 * t * half
    why = outside(chain, q, flips=True)
    if abs(q) <= half + RANGE_TOL:
        assert why is None
        return
    flipped = q - 2 * c
    if abs(flipped) <= half + RANGE_TOL and abs(flipped - q) > RANGE_TOL:
        fix = "drop reverse=True" if reverse else "DragChain(..., reverse=True)"
        assert fix in why and why.index(" or position=") < 200 - len("at carriage at -150mm, "), why
        assert f"or position={-f * half + 0.0:g}" in why.replace("mm", ""), why
    else:
        assert "reverse" not in why and "a longer stroke (DragChain(..., stroke=" in why, why


@st.composite
def motors(draw):
    size = draw(st.sampled_from(sorted(_LENGTHS)))
    length = draw(st.sampled_from(_LENGTHS[size]))
    return size, length, draw(st.sampled_from(sorted(LEAD_SIDES)))


@given(motors())
def test_a_nemas_lead_port_is_on_the_side_lead_at_names(motor):
    size, length, side = motor
    m = Nema(size, length, lead_at=side)
    s = m.spec
    f, L = s.flange.value, s.length.value
    w, h, proud = (c.value for c in s.connector)
    (u, v), _ = LEAD_SIDES[side]
    built = evaluate(m)
    frame = built.frame_of(m.ports["lead"].ref)
    out = f / 2 + proud
    assert tuple(frame.origin) == pytest.approx((u * out, v * out, -L + h / 2), abs=1e-9)
    assert tuple(frame.n) == pytest.approx((u, v, 0), abs=1e-12)
    x0, y0, _, x1, y1, _ = bounds(built.shape)
    want = (-out if u < 0 else -f / 2, -out if v < 0 else -f / 2, out if u > 0 else f / 2, out if v > 0 else f / 2)
    assert (x0, y0, x1, y1) == pytest.approx(want, abs=1e-6)

"""Fuzzing R2's discovery (spec §11.4, pure): every `tip_ok` refusal names what to give. Any mix of a target (within=,
k=, both or neither; any sign; a length, a stiffness or the wrong kind) and a torque either declares the check or is
refused with the argument to give and its form (within=0.1*mm, k=0.3*N/um, torque=0.5*N*m) or the
research's derived cases."""
from hypothesis import given
from hypothesis import strategies as st

from aicad import N, m, mm, um
from aicad.errors import AicadError
from aicad.kits import mech
from aicad.parts import Carriage

BLOCK = Carriage("MGN12H")
VALUE = st.one_of(st.none(), st.floats(-1.0, 1.0, allow_nan=False).map(lambda v: v * mm),
                  st.floats(-1.0, 1.0, allow_nan=False).map(lambda v: v * N / um),
                  st.floats(-1.0, 1.0, allow_nan=False).map(lambda v: v * N * m))
NAMES = ("within=", "k=", "torque=", "0.25 N/µm", "over 0")


@given(VALUE, VALUE, VALUE)
def test_every_refusal_names_what_to_give(within, k, torque):
    try:
        mech.tip_ok(BLOCK.rail, BLOCK, load=30 * N, within=within, k=k, torque=torque)
    except AicadError as e:
        assert any(w in e.message for w in NAMES), e.message

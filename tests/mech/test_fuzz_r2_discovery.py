"""Fuzzing R2's discovery (spec §11.4, pure): every `tip_ok` refusal names what to give. Any mix of a target (within=,
k=, both or neither; any sign; a length, a stiffness or the wrong kind) and a torque either declares the check or is
refused with the argument to give and its form (within=0.1*mm, k=0.3*N/um, torque=0.5*N*m) or the
research's derived cases."""
from hypothesis import given
from hypothesis import strategies as st

from aicad import N, m, mm, um
from aicad.errors import AicadError
from aicad.kits import cnc, mech
from aicad.kits.mech import Carriage

BLOCK = Carriage("MGN12H")
VALUE = st.one_of(st.none(), st.floats(-1.0, 1.0, allow_nan=False).map(lambda v: v * mm),
                  st.floats(-1.0, 1.0, allow_nan=False).map(lambda v: v * N / um),
                  st.floats(-1.0, 1.0, allow_nan=False).map(lambda v: v * N * m))
NAMES = ("within=", "k=", "torque=", "0.25 N/µm", "over 0")


def _positive(value, dim: str) -> bool:
    return value is not None and value.dim == dim and value.value > 0


@given(VALUE, VALUE, VALUE)
def test_every_refusal_names_what_to_give(within, k, torque):
    """Refused exactly when the arguments are wrong (R2 fix G2, T12 m8: the converse too, so a wrong mix that is
    accepted, both targets, neither or one under 0, fails the property), and every refusal says what to give."""
    refused = None
    try:
        cnc.tip_ok(BLOCK.rail, BLOCK, load=30 * N, within=within, k=k, torque=torque)
    except AicadError as e:
        refused = e
        assert any(w in e.message for w in NAMES), e.message
    sound = ((within is None) != (k is None) and (_positive(within, "length") or _positive(k, "stiffness"))
             and (torque is None or _positive(torque, "torque")))
    assert (refused is None) == sound, (within, k, torque, refused and refused.message)

"""Fuzz GitHub #73's settling: built at any cam angle, the cam's train is read where it was built while the camshaft
is in, and with it out stands exactly its travel higher (back on its seat), its retainer on the spring's end; nothing
else moves. `ci` profile in the suite; `--hypothesis-profile=fuzz` for more."""
from hypothesis import given
from hypothesis import strategies as st

from tests.kernel.test_build_order_settle import settling


@given(st.floats(0.0, 360.0))
def test_a_train_built_at_any_angle_settles_onto_its_seat(angle):
    travel, shifts, rests = settling(round(angle, 3))
    for key, shift in shifts.items():
        assert abs(shift - (travel if key.startswith("train.") else 0.0)) < 1e-6, (angle, key, shift, travel)
    assert rests, (angle, travel)

"""R3 Task 8 (spec §5): `tip_ok(measured=)`'s fit. Over a random true factor s in [0.3, 3] on the corner's joints, a
random direction and a random dial resolution (up to half the reading), the dial reads the kernel's own solve of the
scaled loop rounded to its resolution, and the fit's interval brackets the true s; where the rounded reading falls
outside what 0.3 to 3x can read (a true s at the bracket's edge), the refusal is `calibration-out-of-range` and the
true reading lies within a division of the edge. `ci` by default, `--hypothesis-profile=fuzz` for the long run."""
from hypothesis import given
from hypothesis import strategies as st

from aicad.kernel import tip_calibrate as tc
from tests.mech.test_r3_measured import (  # noqa: F401  (captured: the fixture)
    _normal,
    captured,
    dial,
    model,
)


@given(s=st.floats(0.3, 3.0), fraction=st.floats(1e-3, 0.5), axis=st.sampled_from("xyz"))
def test_the_fits_interval_brackets_the_true_s(captured, s, fraction, axis):  # noqa: F811
    node, loop, decl = captured
    true = model(captured, axis, s)
    res = fraction * true
    moved = round(true / res) * res  # the dial reads to its nearest division
    if res > moved / 2:  # a reading this coarse is bad-check-args at the declaration
        return
    try:
        got = tc.fit(node, loop, decl, _normal(dial(axis, moved, res)))
    except tc.CalibrationError as err:
        assert err.code == "calibration-out-of-range", err.message
        edge = [model(captured, axis, b) for b in tc.RANGE]
        assert min(abs(true - e) for e in edge) <= res, (s, res, err.message)
        return
    assert got.lo <= s <= got.hi, (s, res, got)
    assert tc.RANGE[0] <= got.s <= tc.RANGE[1], got

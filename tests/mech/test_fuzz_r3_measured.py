"""R3 Task 8 (spec §5): `tip_ok(measured=)`'s fit. Over a random true factor s in [0.3, 3] on a corner's joints, a
random direction and a random dial resolution, the dial reads the kernel's own solve of the scaled loop rounded to its
resolution, and the fit's interval brackets the true s, its factor inside 0.3 to 3 (a reading within a division of
the bracket's edge reads s there: never `calibration-out-of-range`, as the true s is inside). A dial too coarse to
read the joints at all (their whole swing across 0.3 to 3x under two divisions) is `bad-check-args`. Two loops: the
one-bracket corner, and the mixed corner along z (one bracket given stiff: the joints' swing across 0.3 to 3x about 3% of
the tip's motion, R3 Task 8's review). `ci` by default, `--hypothesis-profile=fuzz` for the long run."""
from hypothesis import given
from hypothesis import strategies as st

from aicad.kits.mech.kernel import tip_calibrate as tc
from tests.mech.test_r3_measured import (  # noqa: F401  (captured, mixed: the fixtures)
    _normal,
    captured,
    dial,
    mixed,
    model,
)


def _check(loop_of, axis, s, res):
    node, loop, decl = loop_of
    true = model(loop_of, axis, s)
    moved = round(true / res) * res  # the dial reads to its nearest division
    if res > moved / 2:  # a reading this coarse is bad-check-args at the declaration
        return
    swing = (model(loop_of, axis, tc.RANGE[0]) - model(loop_of, axis, tc.RANGE[1]))
    try:
        got = tc.fit(node, loop, decl, _normal(dial(axis, moved, res)))
    except tc.CalibrationError as err:
        assert err.code == "bad-check-args" and "this dial can't read the joints" in err.message, err.message
        assert swing < tc.SWING * res * (1 + 1e-6), (s, res, swing, err.message)
        return
    assert swing >= tc.SWING * res * (1 - 1e-6), (s, res, swing)
    assert got.lo <= s * (1 + 1e-6) and s <= got.hi * (1 + 1e-6), (s, res, got)
    assert tc.RANGE[0] <= got.s <= tc.RANGE[1], got


@given(s=st.floats(0.3, 3.0), fraction=st.floats(1e-3, 0.5), axis=st.sampled_from("xyz"))
def test_the_fits_interval_brackets_the_true_s(captured, s, fraction, axis):  # noqa: F811
    _check(captured, axis, s, fraction * model(captured, axis, s))


@given(s=st.floats(0.3, 3.0), fraction=st.floats(0.02, 1.5))
def test_a_small_joint_share_still_brackets_the_true_s(mixed, s, fraction):  # noqa: F811
    """The mixed corner along z: the resolution a fraction of half the joints' swing (over 1, the dial can't read
    them)."""
    swing = model(mixed, "z", tc.RANGE[0]) - model(mixed, "z", tc.RANGE[1])
    _check(mixed, "z", s, fraction * swing / tc.SWING)

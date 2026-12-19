"""Fuzzing the ISO 286 limits (M9 spec §16) over random sizes up to 500mm and every class of IT5 to IT11 with a
value there (the whole system's own invariants are `test_fuzz_iso286.py`):

- the standard tolerance grades are monotone (IT5 < IT6 < ... < IT11 at any size) and never shrink with size;
- each class's band is its grade's IT wide, upper above lower;
- H's lower deviation and h's upper are 0, JS and js are symmetric;
- a hole class mirrors its shaft (F/f, G/g, H/h) where ISO 286-1 makes it so;
- ISO 2768-1's linear deviations never shrink with size or from a finer class to a coarser one."""
import itertools

from hypothesis import assume, given
from hypothesis import strategies as st

from aicad.core import iso286_tables as tab
from aicad.core.iso286 import SHAFT_LETTERS, ToleranceError, deviations_um, general

sizes = st.floats(min_value=0.01, max_value=500.0, allow_nan=False)
classes = st.sampled_from([(c, g) for letter in SHAFT_LETTERS for c in (letter, letter.upper()) for g in range(5, 12)])


def _dev(fit, d):
    try:
        return deviations_um(fit, d)
    except ToleranceError:  # no value at d (t below 24mm, a up to 1mm ...)
        assume(False)


@given(sizes)
def test_it_grades_monotone_in_grade(d):
    widths = [deviations_um(f"H{g}", d)[0] for g in range(5, 12)]
    assert all(a < b for a, b in itertools.pairwise(widths)), widths


@given(sizes, sizes, st.integers(5, 11))
def test_it_grades_monotone_in_size(a, b, grade):
    lo, hi = sorted((a, b))
    assert deviations_um(f"h{grade}", lo)[1] >= deviations_um(f"h{grade}", hi)[1]


@given(sizes, classes)
def test_band_is_the_grade(d, cls):
    letter, grade = cls
    upper, lower = _dev(f"{letter}{grade}", d)
    i = next(k for k, (_, hi) in enumerate(tab.STEPS) if d <= hi + 1e-9)
    assert upper - lower == tab.IT[str(grade)][i]
    assert upper > lower


@given(sizes, st.integers(5, 11))
def test_h_zero_line_and_js_symmetric(d, grade):
    assert deviations_um(f"H{grade}", d)[1] == 0
    assert deviations_um(f"h{grade}", d)[0] == 0
    for js in ("JS", "js"):
        upper, lower = deviations_um(f"{js}{grade}", d)
        assert upper == -lower


@given(sizes, st.integers(5, 11), st.sampled_from("FGH"))
def test_holes_mirror_shafts(d, grade, letter):
    hole_upper, hole_lower = deviations_um(f"{letter}{grade}", d)
    shaft_upper, shaft_lower = deviations_um(f"{letter.lower()}{grade}", d)
    assert (hole_upper, hole_lower) == (-shaft_lower, -shaft_upper)


@given(st.floats(min_value=0.5, max_value=4000.0, allow_nan=False), st.floats(min_value=0.5, max_value=4000.0,
                                                                              allow_nan=False))
def test_iso_2768_monotone(a, b):
    lo, hi = sorted((a, b))
    values = [general(c, lo) for c in "fmcv"]
    present = [v for v in values if v is not None]
    assert present == sorted(present)
    for c in "fmcv":
        if general(c, lo) is not None and general(c, hi) is not None:
            assert general(c, lo) <= general(c, hi)


# M9c (spec §11): the drawn size and its limits, which the drawing-tolerance warning reads; fix batch 7: on the
# modelled size to 0.001mm, or the nominal given
@given(st.floats(min_value=0.1, max_value=499.0, allow_nan=False), classes,
       st.one_of(st.none(), st.floats(min_value=0.1, max_value=499.0, allow_nan=False)))
def test_a_fit_is_drawn_on_its_nominal_and_its_band_holds_its_limits(d, cls, given_nominal):
    from aicad.core.iso286 import bounds, drawn_nominal, limits, outside

    fit = f"{cls[0]}{cls[1]}"
    nominal = drawn_nominal(d, given_nominal)
    if nominal > 0:
        _dev(fit, nominal)
    assert abs(nominal - (d if given_nominal is None else given_nominal)) <= 5e-4 + 1e-9
    got = bounds(d, fit=fit, nominal=given_nominal)
    if nominal <= 0:
        return
    upper, lower = limits(fit, nominal)
    assert got == (nominal, round(nominal + lower, 9), round(nominal + upper, 9))
    mid = (got[1] + got[2]) / 2
    assert not outside(mid, got[1], got[2]) and outside(got[2] + 1e-3, got[1], got[2])


@given(st.floats(min_value=0.5, max_value=2000.0, allow_nan=False), st.floats(min_value=0.0, max_value=1.0),
       st.floats(min_value=-1.0, max_value=0.0))
def test_a_tolerance_containing_zero_never_warns_on_the_model_itself(v, upper, lower):
    from aicad.core.iso286 import bounds, outside

    nominal, low, high = bounds(v, tol=(upper, lower))
    assert abs(nominal - v) <= 5e-4 + 1e-9  # the printed size, to 0.001mm
    assert not outside(nominal, low, high)

"""Fuzzing the ISO 286 limits (M9 spec §16) over random sizes up to 500mm and every class in the tables:

- the standard tolerance grades are monotone (IT5 < IT6 < ... < IT11 at any size) and never shrink with size;
- each class's band is its grade's IT wide, upper above lower;
- H's lower deviation and h's upper are 0, JS and js are symmetric;
- a hole class mirrors its shaft (F/f, G/g, H/h) where ISO 286-1 makes it so;
- ISO 2768-1's linear deviations never shrink with size or from a finer class to a coarser one."""
import itertools

from hypothesis import given
from hypothesis import strategies as st

from aicad.catalog import tolerances as tab
from aicad.drawing.tolerance import deviations_um, general

sizes = st.floats(min_value=0.01, max_value=500.0, allow_nan=False)
classes = st.sampled_from(sorted((letter, g) for letter, grades in tab.GRADES.items() for g in grades))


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
    upper, lower = deviations_um(f"{letter}{grade}", d)
    i = next(k for k, (_, hi) in enumerate(tab.SIZE_RANGES) if d <= hi + 1e-9)
    assert upper - lower == tab.IT[grade][i]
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

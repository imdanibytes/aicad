"""Fuzzing ISO 286 generated whole (tolerance values spec §2.1) over any class and any size to 3150mm:

- the standard tolerances grow with the grade at any size, and never shrink with size;
- every class's band is its grade's IT wide, its lower limit below its upper;
- h's upper deviation and H's lower are 0, js and JS symmetric;
- a hole's limits mirror its shaft's where the general rule applies (A to H at any grade; J to ZC above the grades the
  special rule covers, N above IT8 apart), and add Δ = IT(n) - IT(n-1) where the special rule does (over 3 up to
  500mm);
- a class with no value names why, never a wrong number: the same class at a size inside the same step agrees."""
from hypothesis import assume, given
from hypothesis import strategies as st

from aicad.core.iso286 import GRADES, SHAFT_LETTERS, ToleranceError, deviations_um, grade_rank

sizes = st.floats(min_value=0.001, max_value=3150.0, allow_nan=False)
letters = st.sampled_from([s for s in SHAFT_LETTERS if s not in ("j", "js")])
grades = st.sampled_from(GRADES)
ABOVE = SHAFT_LETTERS[:SHAFT_LETTERS.index("h") + 1]


def _dev(fit, d):
    try:
        return deviations_um(fit, d)
    except ToleranceError as e:
        assert e.code == "fit-not-in-table" and ": " in str(e)  # names why
        assume(False)


def _it(g, d):
    upper, lower = _dev(f"h{g}", d)
    return upper - lower


@given(sizes)
def test_tolerances_grow_with_the_grade(d):
    widths = [_it(g, d) for g in GRADES if not (g in ("01", "0") and d > 500) and not (grade_rank(g) >= 14 and d <= 1)]
    assert all(a < b for a, b in zip(widths, widths[1:])), widths


@given(sizes, sizes, grades)
def test_tolerances_never_shrink_with_size(a, b, g):
    lo, hi = sorted((a, b))
    assert _it(g, lo) <= _it(g, hi)


@given(sizes, letters, grades, st.booleans())
def test_band_is_the_grade(d, letter, g, hole):
    fit = f"{letter.upper() if hole else letter}{g}"
    upper, lower = _dev(fit, d)
    assert lower < upper
    assert abs((upper - lower) - _it(g, d)) < 1e-9


@given(sizes, grades)
def test_zero_lines_and_js(d, g):
    assert _dev(f"h{g}", d)[0] == 0 and _dev(f"H{g}", d)[1] == 0
    for js in ("js", "JS"):
        upper, lower = _dev(f"{js}{g}", d)
        assert upper == -lower


@given(sizes, letters, grades)
def test_holes_mirror_or_add_delta(d, letter, g):
    hole_upper, hole_lower = _dev(f"{letter.upper()}{g}", d)
    shaft_upper, shaft_lower = _dev(f"{letter}{g}", d)
    n = grade_rank(g)
    special = letter in ("k", "m", "n") and n <= 8 or letter not in ABOVE + ("k", "m", "n") and n <= 7
    if letter in ABOVE:
        assert (hole_upper, hole_lower) == (-shaft_lower, -shaft_upper)
    elif special and 3 < d <= 500:
        if letter == "k" and not 4 <= n <= 7:
            return  # K reads k's IT4-to-IT7 column at every grade, k itself 0 here
        if letter == "m" and n == 6 and 250 < d <= 315:
            assert hole_upper == -9
            return
        delta = _it(g, d) - _it(GRADES[n], d)  # IT(n) - IT(n-1)
        assert hole_upper == -shaft_lower + delta
    elif not special and letter != "n":
        assert hole_upper == -shaft_lower


@given(sizes, st.floats(min_value=0.0, max_value=1.0), letters, grades, st.booleans())
def test_one_value_per_step(d, t, letter, g, hole):
    """Two sizes in one step give one class: the main step's ends bound the search (a later intermediate step may
    differ, so this only compares a size with itself nudged inside the step's interior)."""
    fit = f"{letter.upper() if hole else letter}{g}"
    first = _dev(fit, d)
    nudged = d * (1 - 1e-7 * t)
    assume(nudged > 0 and int(nudged) == int(d) and nudged != int(nudged) and d != int(d))
    assert _dev(fit, nudged) == first

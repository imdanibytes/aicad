"""Fuzzing W2's catalogue (spec §1, pure): a clip or tie of your own.

- Any well-formed row of your own is taken, each of its lengths labelled given (a typical Source titled with your
  text), each window kept (min ≤ max, min None where you leave it unpublished), and its `values()` lists every half.
- Any malformed window (min over max, a length of 0 or under, a number with no unit) is refused at your line as a
  `PartError` naming the field, never another exception.
- Every seeded row: each value names a source of a known kind, each window min ≤ max, a bore's axis over its face."""
import pytest
from hypothesis import given
from hypothesis import strategies as st

from aicad.core.units import mm
from aicad.parts import PartError
from aicad.kits.wiring import CLIPS, TIES, ClipSpec, TieSpec
from aicad.kits.wiring import clip_catalogue as cd

sizes = st.floats(0.1, 80, allow_nan=False)


@given(sizes, sizes, sizes, sizes, st.booleans())
def test_a_well_formed_base_of_your_own_is_taken_and_labelled(a, b, h, g, open_min):
    lo, hi = sorted((a, b))
    mine = ClipSpec(name="MINE", family="adhesive_base", footprint=(a * mm, b * mm), height=h * mm, tie_max=g * mm,
                    bundle=(None if open_min else lo * mm, hi * mm), source="my sheet")
    values = mine.values()
    assert {"footprint_along", "footprint_across", "height", "tie_max", "bundle_max", "width"} <= set(values)
    assert ("bundle_min" in values) is not open_min
    assert all(v.typical and v.source.title == "my sheet" for v in values.values())
    assert mine.width.value == pytest.approx(a) and mine.bundle[1].value == pytest.approx(hi)


bad = st.one_of(st.floats(-50, 0), st.just(float("nan")), st.just(float("inf")))


@given(st.sampled_from(["hole", "panel", "bundle", "edge"]), sizes, sizes,
       st.sampled_from(["swapped", "zero", "plain", "short"]))
def test_a_malformed_window_is_refused_naming_it(what, a, b, how):
    lo, hi = sorted((a, b))
    if how == "swapped" and lo == hi:
        hi += 1
    window = {"swapped": (hi * mm, lo * mm), "zero": (0 * mm, hi * mm), "plain": (lo, hi), "short": (hi * mm,)}[how]
    args = {"hole": (6 * mm, 7 * mm), "panel": (None, 3 * mm)}
    args[what] = window
    with pytest.raises(PartError, match=rf"ClipSpec X: {what} is \(min, max\)"):
        ClipSpec(name="X", family="push", **args)


@given(bad)
def test_a_bad_length_is_refused(value):
    with pytest.raises(PartError, match=r"TieSpec X: width is a length over 0"):
        TieSpec("X", value * mm, 1 * mm)
    with pytest.raises(PartError, match=r"ClipSpec X: footprint is \(along, across\), two lengths over 0"):
        ClipSpec(name="X", family="adhesive_base", footprint=(value * mm, 20 * mm), height=4 * mm, tie_max=4 * mm)


def test_every_seeded_row_names_its_sources_and_keeps_its_windows():
    for spec in (*CLIPS.values(), *TIES.values()):
        for name, value in spec.values().items():
            assert value.source.kind in ("maker", "public", "typical", "standard"), (spec.name, name)
        for what in cd._PAIRS:
            pair = getattr(spec, what, None)
            if pair is not None and what in cd._SIZES:  # two sizes in no order (a footprint, the envelope behind)
                assert all(v is not None and v.value > 0 for v in pair), (spec.name, what)
            elif pair is not None:  # a window: its min (None where unpublished) no more than its max
                assert pair[0] is None or pair[0].value <= pair[1].value, (spec.name, what)
        if isinstance(spec, ClipSpec) and spec.seat == "bore":
            assert spec.axis_fixed > 0, spec.name


FULL = {"hole": (6 * mm, 7 * mm), "panel": (1 * mm, 3 * mm), "footprint": (20 * mm, 20 * mm), "height": 25 * mm,
        "tie_max": 4.8 * mm, "fixing": 4.3 * mm, "bundle": (None, 8 * mm), "opening": 8 * mm, "width": 12 * mm,
        "edge": (1 * mm, 3 * mm), "slot": 6 * mm, "head": 18 * mm}


@given(st.sampled_from(sorted(f for f in cd.FAMILIES if cd.FAMILIES[f][0])), st.data())
def test_a_row_of_your_own_missing_what_its_family_needs_is_refused_naming_it(family, data):
    """W2 fix (T2 I4): whichever field its family needs is left out, the row is refused at its line naming that field,
    never taken with it None (a crash or a cable on the face later); with all of them it is taken, its drawing's
    other sizes given (a push mount's envelope behind, an edge's height, a P-clip's strap and tab)."""
    needs = cd.FAMILIES[family][0]
    args = {k: FULL[k] for k in needs}
    mine = ClipSpec(name="MINE", family=family, **args)
    assert mine.width is not None or family not in ("push", "edge", "t_slot", "p_clip")
    assert mine.height is not None or family in ("p_clip",)
    left = data.draw(st.sampled_from(needs))
    del args[left]
    with pytest.raises(PartError, match=rf"ClipSpec MINE: a {family} clip needs {left}="):
        ClipSpec(name="MINE", family=family, **args)


@given(st.floats(-100, 200, allow_nan=False), st.floats(-100, 200, allow_nan=False))
def test_a_temperature_window_is_taken_only_lowest_first(a, b):
    args = dict(name="MINE", family="adhesive_base", footprint=(20 * mm, 20 * mm), height=4 * mm, tie_max=4 * mm)
    if a <= b:
        assert [t.value for t in ClipSpec(**args, temp=(a, b)).temp] == [a, b]
    else:
        with pytest.raises(PartError, match=r"temp is \(lowest, highest\) in °C"):
            ClipSpec(**args, temp=(a, b))

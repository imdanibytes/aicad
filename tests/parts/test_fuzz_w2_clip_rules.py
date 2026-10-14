"""Fuzzing W2's clip rules' arithmetic (spec §13.2, pure).

- fits: a bundle fails exactly when it is outside its clip's window; it never fits again as it grows past the
  window's top; "near" only within 5% under the top, "loose" only in a P-clip under 85% of its opening.
- adhesive: 3M's capacity grows with the footprint's area, 57cm² a kilogram; every host material has a class.
- screws: the screw a clip's hole takes clears it (ISO 273 close)."""
import pytest
from hypothesis import given
from hypothesis import strategies as st

from aicad.parts import CLIPS
from aicad.parts import clip_rules as clr


@given(st.floats(0.5, 60), st.one_of(st.none(), st.floats(0.5, 30)), st.floats(1, 60), st.floats(0, 20),
       st.one_of(st.none(), st.floats(5, 60)))
def test_a_bundle_fails_exactly_outside_its_window(D, lo, hi, more, opening):
    if lo is not None and lo > hi:
        lo, hi = hi, lo
    verdict = clr.fit_verdict(D, lo, hi, opening)
    outside = D > hi + 1e-9 or (lo is not None and D < lo - 1e-9)
    assert (verdict in ("over", "under")) == outside
    if verdict == "over":
        assert clr.fit_verdict(D + more, lo, hi, opening) == "over"
    if verdict == "near":
        assert clr.FIT_NEAR.value * hi < D <= hi + 1e-9
    if verdict == "loose":
        assert opening is not None and D < clr.SNUG.value * opening


@given(st.floats(10, 5000), st.floats(0, 5000))
def test_adhesive_capacity_grows_with_area(area, more):
    assert clr.adhesive_capacity(area + more) >= clr.adhesive_capacity(area)
    assert clr.adhesive_capacity(area) == pytest.approx(area / 100 / 57 * 1000)


@given(st.text(max_size=12))
def test_every_material_has_a_surface_class(name):
    assert clr.surface_class(name) in ("fine", "inferred", "untested")


def test_each_rows_screw_clears_its_hole():
    from aicad.catalog.data import CLEARANCE

    for spec in CLIPS.values():
        name = clr.screw_for(spec)
        if name is not None and spec.screw is None:
            assert CLEARANCE[name]["close"].value <= spec.fixing.value + 1e-9, spec.name


@given(st.sampled_from(sorted(CLIPS)), st.sampled_from([None, "adhesive", "screw", "both"]),
       st.sampled_from(["fdm", "cnc", "sls"]), st.floats(0.0, 40.0), st.sampled_from([None, 6.0, 8.0, 10.0]),
       st.floats(0.0, 30.0))
def test_a_refusals_rows_each_pass_its_case_and_never_the_refused_row(name, fix, process, wall, slot, bundle):
    """W2 fix (T3 I3, T3 m1, T6 I2): every catalogue row a refused mount names (after its reason) passes that very case
    (the process, wall, slot and bundle) with some fixing, and the refused row is never offered."""
    import re

    from aicad.parts import TIES

    spec = CLIPS[name]
    plan = clr.mount_plan(spec, fix, TIES["HT_T50R"] if spec.family == "tie_slot" else None, process, wall, slot=slot,
                          allowance=0.2, bundle=bundle)
    if plan.refused is None:
        return
    fixes = plan.refused.rpartition(": ")[2]
    named = [n for n in CLIPS if re.search(rf"(?<![A-Z0-9_]){n}(?![A-Z0-9_])", fixes)]
    assert name not in named, plan.refused
    case = clr.Case(process=process, wall=wall, slot=slot, allowance=0.2, bundle=bundle)
    for row in named:
        fixes_ok = [clr.passes(CLIPS[row], case, fix=f) for f in (None, "adhesive", "screw", "both")]
        assert any(fixes_ok), (row, plan.refused)
    assert not re.search(r"\ban [0-79]|\ban (MISUMI|PANDUIT|RICHCO|TIE)", plan.refused), plan.refused

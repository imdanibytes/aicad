"""Fuzzing W2's clip rules' arithmetic (spec §13.2, pure).

- fits: a bundle fails exactly when it is outside its clip's window; it never fits again as it grows past the
  window's top; "near" only within 5% under the top, "loose" only in a P-clip under 85% of its opening.
- adhesive: 3M's capacity grows with the footprint's area, 57cm² a kilogram; every host material has a class.
- screws: the screw a clip's hole takes clears it (ISO 273 close)."""
import pytest
from hypothesis import example, given
from hypothesis import strategies as st

from aicad.kits.wiring import CLIPS
from aicad.kits.wiring import clip_rules as clr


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
    from aicad.fastener.thread_sizes import clearances

    for spec in CLIPS.values():
        name = clr.screw_for(spec)
        if name is not None and spec.screw is None:
            assert clearances(name.replace("_", "."))["close"] <= spec.fixing.value + 1e-9, spec.name


@given(st.sampled_from(sorted(CLIPS)), st.sampled_from([None, "adhesive", "screw", "both"]),
       st.sampled_from(["fdm", "cnc", "sls"]), st.floats(0.0, 40.0), st.sampled_from([None, 6.0, 8.0, 10.0]),
       st.floats(0.0, 30.0))
@example("TIE_SLOT", None, "cnc", 3.5, None, 0.0)  # fix A's re-review: was offered HT_MB2, tapped 3.5mm, under 1·d
@example("HT_6D15", None, "fdm", 4.0, None, 0.0)  # was offered RICHCO_N4, whose insert needs 9.1mm of a 4mm wall
def test_a_refusals_rows_each_pass_its_case_and_never_the_refused_row(name, fix, process, wall, slot, bundle):
    """W2 fix (T3 I3, T3 m1, T6 I2; fix D, fix A's re-review m4): every catalogue row a refused mount names (after its
    reason), with the fix= printed beside it (none: its family's default), mounts in that very case (the process, wall,
    slot and bundle), read independently of the helper that chose it: not refused, a tapped or inserted screw engaging
    at least 1·d, an insert no deeper than the wall, a T-slot clip in its own slot, no window the bundle overflows or
    undershoots;
    the refused row is never offered, and "a"/"an" read right."""
    import re

    from aicad import catalog
    from aicad.kits.wiring import TIES

    spec = CLIPS[name]
    plan = clr.mount_plan(spec, fix, TIES["HT_T50R"] if spec.family == "tie_slot" else None, process, wall, slot=slot,
                          allowance=0.2, bundle=bundle)
    if plan.refused is None:
        return
    fixes = plan.refused.rpartition(": ")[2]
    named = [(m[1], m[2]) for m in re.finditer(r'\(([A-Z][A-Z0-9_]+)(?:, fix="(\w+)")?\)', fixes) if m[1] in CLIPS]
    assert name not in [n for n, _ in named], plan.refused
    for row, printed in named:
        other = CLIPS[row]
        got = printed or clr.FIXED.get(other.family)
        tie = TIES["HT_T50R"] if other.family == "tie_slot" else clr.default_tie(other)
        mount = clr.mount_plan(other, got, tie, process, wall, slot=slot, allowance=0.2, bundle=bundle, suggest=False)
        assert mount.refused is None, (row, printed, plan.refused, mount.refused)
        if mount.engagement is not None:
            assert mount.engagement >= getattr(catalog, mount.screw).d.value - 1e-9, (row, printed, mount.words)
        if "insert" in mount.extra:
            assert mount.extra["insert_depth"] <= wall + 1e-9, (row, printed, mount.words)
        if other.family == "t_slot":
            assert slot is not None and other.slot.value == slot, (row, slot)
        if bundle > 0:
            for window in (other.bundle, tie.bundle if tie is not None else None):
                if window is not None:  # both bounds where published (fix D re-review m8: only the top was read)
                    low = -1.0 if window[0] is None else window[0].value
                    assert low - 1e-9 <= bundle <= window[1].value + 1e-9, (row, bundle, window, plan.refused)
    # "an" before a vowel sound only: "an 8mm", "an 11mm", "an 18mm", "an M3"; "a 3.4mm", "a 6mm", "a MISUMI_HFCN6"
    assert not re.search(r"\ban (?!8|11|18|M\d|adhesive|edge|HT_|insert)", plan.refused), plan.refused
    assert not re.search(r"\ba (8\d*|11|18)(\.\d+)?mm|\ba (adhesive|edge)\b", plan.refused), plan.refused

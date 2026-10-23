"""F1 Task 1 fuzz: OCCT_ERRORS catches any of its own classes, and occt_error_classes is canonical."""

from hypothesis import given, strategies as st

from aicad.kernel.occt_errors import _MODULES, OCCT_ERRORS, occt_error_classes


@given(st.sampled_from(OCCT_ERRORS))
def test_any_class_is_caught(cls):
    try:
        raise cls.__new__(cls)
    except OCCT_ERRORS:
        return
    raise AssertionError("unreachable")


@given(st.lists(st.sampled_from(_MODULES), unique=True), st.randoms(use_true_random=False))
def test_sublists_are_subsets_in_canonical_order(mods, rnd):
    rnd.shuffle(mods)
    got = occt_error_classes(tuple(mods))
    assert set(got) <= set(OCCT_ERRORS)
    assert list(got) == [c for c in OCCT_ERRORS if c in set(got)]

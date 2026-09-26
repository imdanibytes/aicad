import pytest

from aicad.refs.faceset import ReferenceCardinalityError, UnknownReferenceError, resolve
from aicad.refs.tags import Tag, TagTable

TOP = Tag("base", "top")


def test_resolve_one_returns_single_key():
    assert resolve(TagTable({"f1": frozenset({TOP})}), TOP).one() == "f1"


def test_resolve_unknown_raises():
    with pytest.raises(UnknownReferenceError) as err:
        resolve(TagTable(), TOP)
    assert err.value.code == "unknown-reference"


def test_one_on_split_names_cause():
    table = TagTable({"a": frozenset({TOP}), "b": frozenset({TOP})}, {TOP: "slot"})
    with pytest.raises(ReferenceCardinalityError) as err:
        resolve(table, TOP).one()
    assert err.value.code == "reference-cardinality"
    assert (err.value.expected, err.value.actual, err.value.cause) == (1, 2, "slot")
    assert str(err.value) == "base.top: expected 1 face, got 2 (split by 'slot')"


def test_one_on_consumed_names_cause():
    table = TagTable({}, {TOP: "slab"})
    with pytest.raises(ReferenceCardinalityError) as err:
        resolve(table, TOP).one()
    assert str(err.value) == "base.top: expected 1 face, got 0 (consumed by 'slab')"

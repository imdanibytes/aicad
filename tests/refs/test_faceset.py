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


def _split_twice():
    t = TagTable({"f": frozenset({TOP})})
    t = t.advance({"a": frozenset({TOP}), "b": frozenset({TOP})}, "a")
    return t.advance({k: frozenset({TOP}) for k in "abcd"}, "b")


def test_one_names_the_most_recent_cause_and_the_earlier_ones():
    with pytest.raises(ReferenceCardinalityError) as err:
        resolve(_split_twice(), TOP).one()
    assert str(err.value) == "base.top: expected 1 face, got 4 (split by 'b', earlier by 'a')"
    assert err.value.cause == "b"
    assert err.value.history == ("a", "b")


def test_earlier_causes_are_listed_newest_first():
    t = _split_twice().advance({}, "c")
    with pytest.raises(ReferenceCardinalityError) as err:
        resolve(t, TOP).one()
    assert str(err.value) == "base.top: expected 1 face, got 0 (consumed by 'c', earlier by 'b', 'a')"


def test_a_single_cause_has_no_earlier_part():
    t = TagTable({"f": frozenset({TOP})}).advance({}, "slab")
    with pytest.raises(ReferenceCardinalityError) as err:
        resolve(t, TOP).one()
    assert str(err.value) == "base.top: expected 1 face, got 0 (consumed by 'slab')"


def test_resolve_keeps_the_query_tag_as_ref():
    plus, minus = Tag("f", "side", key="+u"), Tag("f", "side", key="-u")
    table = TagTable({"a": frozenset({plus}), "b": frozenset({minus})})
    faces = resolve(table, Tag("f", "side"))
    assert faces.ref == Tag("f", "side") and sorted(faces.keys) == ["a", "b"]
    assert resolve(table, plus).keys == ("a",)


def test_a_query_tag_names_the_feature_that_consumed_its_faces():
    plus, minus = Tag("f", "side", key="+u"), Tag("f", "side", key="-u")
    table = TagTable({"a": frozenset({plus}), "b": frozenset({minus})}).advance({}, "slab")
    with pytest.raises(ReferenceCardinalityError, match=r"f.side: expected 1 face, got 0 \(consumed by 'slab'\)"):
        resolve(table, Tag("f", "side")).one()


def test_a_query_tag_names_the_newest_feature_as_cause():
    """Matched tags' histories are merged in feature order: `groove`
    changed `-u` before `slab` consumed both, so `slab` is the cause and
    `groove` an earlier one, whichever tag sorts first."""
    plus, minus = Tag("f", "side", key="+u"), Tag("f", "side", key="-u")
    table = TagTable({}, {plus: "slab", minus: "slab"}, {plus: ("slab",), minus: ("groove", "slab")})
    faces = resolve(table, Tag("f", "side"))
    assert faces.cause == "slab" and faces.history == ("groove", "slab")

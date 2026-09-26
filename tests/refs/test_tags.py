from aicad.refs.tags import Tag, TagTable, between

TOP = Tag("base", "top")
SIDE = Tag("base", "side")


def test_tag_str_is_dotted_path():
    assert str(TOP) == "base.top"


def test_advance_records_feature_when_count_changes():
    before = TagTable({"f1": frozenset({TOP}), "f2": frozenset({SIDE})})
    after = before.advance({"a": frozenset({TOP}), "b": frozenset({TOP}), "f2": frozenset({SIDE})}, "slot")
    assert after.count(TOP) == 2
    assert after.last_change == {TOP: "slot"}


def test_advance_keeps_previous_attribution_when_count_unchanged():
    before = TagTable({"f1": frozenset({TOP})}, {TOP: "old"})
    after = before.advance({"g1": frozenset({TOP})}, "fillet")
    assert after.last_change == {TOP: "old"}


def test_consumed_tag_stays_known():
    after = TagTable({"f1": frozenset({TOP})}).advance({}, "slab")
    assert after.is_known(TOP)
    assert after.last_change[TOP] == "slab"


def test_union_merges_faces_and_attribution():
    a = TagTable({"f1": frozenset({TOP})}, {TOP: "x"})
    b = TagTable({"f2": frozenset({SIDE})})
    u = a.union(b)
    assert set(u.faces) == {"f1", "f2"} and u.last_change == {TOP: "x"}


def test_tag_with_source_renders_in_brackets():
    inner = Tag("shell", "inner", Tag("base", "bottom"))
    assert str(inner) == "shell.inner[base.bottom]"


def test_tag_with_pair_source_renders_both():
    face = Tag("round", "face", (Tag("base", "front"), Tag("base", "top")))
    assert str(face) == "round.face[base.front, base.top]"


def test_between_is_order_independent():
    a, b = Tag("base", "top"), Tag("base", "front")
    assert between(a, b) == between(b, a) == (b, a)


def test_tags_with_different_sources_are_distinct():
    assert Tag("shell", "inner", TOP) != Tag("shell", "inner", SIDE)


def test_advance_reattributes_tag_that_reappears_after_consumption():
    consumed = TagTable({"f1": frozenset({TOP})}).advance({}, "slab")
    back = consumed.advance({"g1": frozenset({TOP})}, "patch")
    assert back.last_change[TOP] == "patch"

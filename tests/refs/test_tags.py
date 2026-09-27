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


# --- tie-breaking: equal strings still order deterministically ---------------------------


class Named:
    """A feature node whose str is its path, like the DSL's features."""

    def __init__(self, path):
        self.path = path

    def __str__(self):
        return self.path


def test_between_breaks_ties_between_tags_with_equal_strings():
    single = Tag("x", "inner", Tag("a", "b"))
    one_tuple = Tag("x", "inner", (Tag("a", "b"),))
    assert str(single) == str(one_tuple) and single != one_tuple
    assert between(single, one_tuple) == between(one_tuple, single)


def test_between_breaks_ties_on_the_feature_kind_not_its_identity():
    node, name = Tag(Named("p.base"), "top"), Tag("p.base", "top")
    assert str(node) == str(name)
    assert between(node, name) == between(name, node)
    # the order is by structure, never by id(): a fresh node sorts the same way
    again = Tag(Named("p.base"), "top")
    assert [type(t.feature) for t in between(again, name)] == [type(t.feature) for t in between(node, name)]


def test_between_ties_nest_into_sources():
    a = Tag("r", "face", (Tag("p.base", "top"), Tag("p.base", "front")))
    b = Tag("r", "face", (Tag(Named("p.base"), "top"), Tag("p.base", "front")))
    assert str(a) == str(b)
    assert between(a, b) == between(b, a)


def test_between_still_orders_by_string_first():
    a, b = Tag(Named("z.base"), "top"), Tag("a.base", "top")
    assert between(a, b) == (b, a)


# --- history: every feature that changed a tag's face count --------------------------------


def test_history_records_every_feature_that_changed_the_count():
    t = TagTable({"f1": frozenset({TOP})})
    t = t.advance({"a": frozenset({TOP}), "b": frozenset({TOP})}, "slot_a")
    t = t.advance({"a": frozenset({TOP}), "b": frozenset({TOP})}, "fillet")  # count unchanged
    t = t.advance({"a": frozenset({TOP}), "b": frozenset({TOP}), "c": frozenset({TOP})}, "slot_b")
    assert t.history == {TOP: ("slot_a", "slot_b")}
    assert t.last_change == {TOP: "slot_b"}


def test_history_does_not_repeat_a_feature_that_changes_the_count_twice_in_a_row():
    t = TagTable({"f1": frozenset({TOP})})
    t = t.advance({"a": frozenset({TOP}), "b": frozenset({TOP})}, "fuse")
    t = t.advance({"a": frozenset({TOP})}, "fuse")  # e.g. a fuse's union, then its coplanar merge
    assert t.history[TOP] == ("fuse",)


def test_history_starts_from_a_bare_last_change():
    t = TagTable({"f1": frozenset({TOP})}, {TOP: "old"}).advance({}, "slab")
    assert t.history[TOP] == ("old", "slab")
    assert t.history_of(TOP) == ("old", "slab")
    assert TagTable({}, {TOP: "old"}).history_of(TOP) == ("old",)
    assert TagTable().history_of(TOP) == ()


def test_union_merges_history():
    a = TagTable({"f1": frozenset({TOP})}, {TOP: "y"}, {TOP: ("x", "y")})
    u = a.union(TagTable({"f2": frozenset({SIDE})}))
    assert u.history == {TOP: ("x", "y")}

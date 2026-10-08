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


# --- M2a: sketch-edge keys and pattern indices ----------------------------------------------


def test_a_query_without_a_key_matches_every_keyed_side():
    assert Tag("f", "side").matches(Tag("f", "side", key="+u"))
    assert Tag("f", "side").matches(Tag("f", "side", key=3))
    assert Tag("f", "side").matches(Tag("f", "side"))


def test_a_keyed_query_matches_only_its_key():
    assert not Tag("f", "side", key="+u").matches(Tag("f", "side", key="-u"))
    assert not Tag("f", "side", key="+u").matches(Tag("f", "side"))
    assert Tag("f", "side", key="+u").matches(Tag("f", "side", key="+u"))


def test_a_query_without_an_index_matches_every_instance():
    assert Tag("f", "top").matches(Tag("f", "top", index=2))
    assert not Tag("f", "top", index=1).matches(Tag("f", "top", index=2))
    assert Tag("f", "side").matches(Tag("f", "side", key="+u", index=2))
    assert Tag("f", "side", key="+u").matches(Tag("f", "side", key="+u", index=0))
    assert not Tag("f", "side", index=0).matches(Tag("f", "side", key="+u", index=1))


def test_matches_never_crosses_feature_role_or_source():
    assert not Tag("f", "side").matches(Tag("g", "side", key="+u"))
    assert not Tag("f", "side").matches(Tag("f", "end"))
    assert not Tag("s", "inner").matches(Tag("s", "inner", TOP))


def test_keys_and_indices_are_part_of_the_identity():
    assert Tag("f", "side", key="+u") != Tag("f", "side")
    assert Tag("f", "top", index=0) != Tag("f", "top")
    assert Tag("f", "side", key=0) != Tag("f", "side", key="0")


def test_keyed_and_indexed_tags_print_as_paths():
    assert str(Tag("f", "side", key="+u")) == "f.side[+u]"
    assert str(Tag("f", "side", key=3)) == "f.side[3]"
    assert str(Tag("f", "top", index=2)) == "f[2].top"
    assert str(Tag("f", "side", TOP, key="+u", index=2)) == "f[2].side[+u][base.top]"
    assert Tag("f", "side", key="+u", index=2).canonical() == "f[2].side[+u]"


def test_between_stays_order_independent_with_keys():
    a, b = Tag("p", "side", key="+u"), Tag("p", "side", key="-u")
    assert between(a, b) == between(b, a)
    c, d = Tag("p", "side", key=0), Tag("p", "side", key="0")  # equal strings, told apart by structure
    assert str(c) == str(d)
    assert between(c, d) == between(d, c)
    e, f = Tag("p", "top", index=1), Tag("p", "top")
    assert between(e, f) == between(f, e)


def test_table_lookups_match_query_tags():
    plus, minus = Tag("f", "side", key="+u"), Tag("f", "side", key="-u")
    table = TagTable({"a": frozenset({plus}), "b": frozenset({minus}), "c": frozenset({TOP})})
    assert sorted(table.faces_with(Tag("f", "side"))) == ["a", "b"]
    assert table.faces_with(plus) == ["a"]
    assert table.count(Tag("f", "side")) == 2
    assert table.is_known(Tag("f", "side"))
    assert not table.is_known(Tag("f", "side", key="+v"))
    consumed = table.advance({"c": frozenset({TOP})}, "cut")
    assert consumed.is_known(Tag("f", "side")) and consumed.count(Tag("f", "side")) == 0


def test_key_structure_orders_integers_numerically_and_keeps_bools_apart():
    from aicad.refs.tags import _key_structure

    keys = [3, -2, -10, 0]
    assert sorted(keys, key=_key_structure) == [-10, -2, 0, 3]
    assert _key_structure(True) != _key_structure(1)
    assert _key_structure(False) != _key_structure(0)
    assert sorted([None, "a", 1, True], key=_key_structure)  # every kind sorts against every other


# --- M2b Task 5: a query's source matches as a query (split pieces, spec §3.4) --------------------


def test_a_query_source_matches_every_key_of_its_face():
    assert Tag("s", "below", source=Tag("f", "side")).matches(Tag("s", "below", source=Tag("f", "side", key="+u")))


def test_a_concrete_source_matches_only_itself():
    assert not Tag("s", "below", source=Tag("f", "side", key="+u")).matches(
        Tag("s", "below", source=Tag("f", "side", key="-u")))


def test_a_query_source_matches_every_instance():
    assert Tag("s", "below", source=Tag("f", "top")).matches(Tag("s", "below", source=Tag("f", "top", index=2)))


def test_the_plain_piece_tag_does_not_match_a_sourced_one():
    """`split.below` is its own tag on each piece, beside the sourced one."""
    assert not Tag("s", "below").matches(Tag("s", "below", source=Tag("f", "side", key="+u")))


def test_a_query_pair_matches_element_wise():
    a, b = Tag("f", "top"), Tag("g", "side")
    query = Tag("r", "face", between(a, b))
    assert query.matches(Tag("r", "face", between(Tag("f", "top", index=1), Tag("g", "side", key="+u"))))
    assert not query.matches(Tag("r", "face", between(Tag("f", "top", index=1), Tag("h", "side", key="+u"))))


def test_a_table_resolves_a_source_query_to_every_piece():
    table = TagTable({
        "a": frozenset({Tag("s", "below", source=Tag("f", "side", key="+u"))}),
        "b": frozenset({Tag("s", "below", source=Tag("f", "side", key="+v"))}),
        "c": frozenset({Tag("s", "above", source=Tag("f", "side", key="+u"))}),
    })
    assert sorted(table.faces_with(Tag("s", "below", source=Tag("f", "side")))) == ["a", "b"]
    assert table.is_known(Tag("s", "above", source=Tag("f", "side")))
    assert not table.is_known(Tag("s", "above", source=Tag("f", "end")))


def test_indexed_lookups_read_as_a_scan_of_every_face():
    """`faces_with`, `count` and `is_known` read an index by (feature, role)
    and key (`TagTable._index`): the same faces, in table order, as testing
    every face with `_carries`, for concrete and query tags alike."""
    import itertools

    from aicad.refs.tags import _carries, _is_query

    features, roles, keys, indices = ("f", "g"), ("side", "top"), (None, 0, 1, "a"), (None, 0, 2)
    every = [Tag(f, r, key=k, index=i) for f, r, k, i in itertools.product(features, roles, keys, indices)]
    every += [Tag("s", "below", Tag("f", "side")), Tag("s", "below", Tag("f", "side", key=1, index=0))]
    faces = {n: frozenset(every[j] for j in range(len(every)) if (n * 7 + j * 3) % 5 == 0) for n in range(40)}
    faces[40] = frozenset()
    table = TagTable(faces, {every[3]: "x", Tag("g", "top", key=9, index=0): "y"})
    for tag in every + [Tag("g", "top", key=9, index=0), Tag("h", "side")]:
        scan = [face for face, tags in faces.items() if _carries(tags, tag)]
        assert table.faces_with(tag) == scan, tag
        assert table.count(tag) == len(scan)
        known = (tag in table.last_change or bool(scan)
                 or (_is_query(tag) and any(tag.matches(t) for t in table.last_change)))
        assert table.is_known(tag) == known, tag

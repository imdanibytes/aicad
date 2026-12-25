"""Findings and allows round two (spec `2026-12-03-aicad-findings-allows-round-two-design.md` §1, §3): `allow(on=)`
takes a list of targets, `with_=` names the other side of a two-sided finding (the pair rule: every flag in `on` or
`with_`, something in each), an identical allow (the same targets in any order) replaces the earlier one, and a
diagnostic's `subject` names what it flags, in its JSON and through the verdict cache."""
from pathlib import Path

import pytest

from aicad import Assembly, Box, Datum, Part, Pose, build, mm
from aicad.allows import apply_allows, covered
from aicad.core.graph import AicadError
from aicad.core.part_class import FlagSets, ScopedAllow
from aicad.diagnostics import WARNING, Diagnostic
from aicad.refs.tags import Tag
from aicad import verdicts

HERE = str(Path(__file__).resolve())


def line_of(marker: str) -> int:
    for i, line in enumerate(Path(HERE).read_text().splitlines(), start=1):
        if marker in line and "line_of(" not in line:
            return i
    raise AssertionError(marker)


def of(diags, code):
    return [d for d in diags if d.code == code]


class Fins(Part):
    """Two 0.5mm fins on a plate (fdm's min_wall is 0.8mm: each a thin wall) and a pattern of three posts;
    `make_allows` (set by `fins()`) is called in build() with the part, to make the allows under test."""

    process = "fdm"
    make_allows = staticmethod(lambda part: None)

    def build(self):
        self.base = Box(60 * mm, 20 * mm, 5 * mm)
        self.deck = Datum.offset(self.base.top, 0 * mm)
        self.fin_a = Box(0.5 * mm, 20 * mm, 10 * mm).on(self.deck, offset=(-20 * mm, 0 * mm))
        self.fin_b = Box(0.5 * mm, 20 * mm, 10 * mm).on(self.deck, offset=(20 * mm, 0 * mm))
        self.posts = Box(4 * mm, 4 * mm, 4 * mm).on(self.base.bottom).at_each(
            [Pose(-10 * mm, 0 * mm), Pose(0 * mm, 0 * mm), Pose(10 * mm, 0 * mm)])
        type(self).make_allows(self)


def fins(allows=lambda part: None) -> Part:
    part = type("Fins", (Fins,), {"make_allows": staticmethod(allows)})()
    part.record()
    return part


def diag(part, *flags, code="thin-wall") -> Diagnostic:
    return Diagnostic(WARNING, code, part.path, "a finding", flags=frozenset(flags))


def reasons(part, *diagnostics):
    out = apply_allows(part, list(diagnostics))
    return [d.suppressed_reason for d in out if d.code != "unused-allow"], of(out, "unused-allow")


# --- on= a list ------------------------------------------------------------------------------------------------------


def test_on_a_list_covers_a_finding_spread_over_its_targets():
    part = fins(lambda s: s.allow("thin-wall", reason="vents", on=[s.fin_a, s.fin_b]))
    got, unused = reasons(part, diag(part, part.fin_a, part.fin_b), diag(part, part.fin_a),
                          diag(part, part.fin_a, part.base))
    assert got == ["vents", "vents", None] and unused == []


def test_one_target_does_not_cover_a_finding_that_flags_another_too():
    part = fins(lambda s: s.allow("thin-wall", reason="vents", on=s.fin_a))
    got, _ = reasons(part, diag(part, part.fin_a, part.fin_b))
    assert got == [None]


def test_on_a_tuple_of_instances_covers_those_instances_only():
    part = fins(lambda s: s.allow("thin-wall", reason="two posts", on=(s.posts[0], s.posts[2])))
    p = part.posts
    got, _ = reasons(part, diag(part, Tag(p, "top", index=0)), diag(part, Tag(p, "top", index=1)),
                     diag(part, Tag(p, "top", index=0), Tag(p, "side", index=2)))
    assert got == ["two posts", None, "two posts"]


def test_on_a_list_in_a_real_build_covers_both_fins():
    part = type("Fins", (Fins,), {"make_allows": staticmethod(
        lambda s: s.allow("thin-wall", reason="vents", on=[s.fin_a, s.fin_b]))})()
    first = build(part)
    walls = of(first.diagnostics, "thin-wall")
    assert len(walls) == 2 and all(d.suppressed_reason == "vents" for d in walls)
    assert of(first.diagnostics, "unused-allow") == []
    again = build(type(part)())  # its verdicts from the cache: the allow's indices, the subjects stored
    assert [(d.subject, d.suppressed_reason) for d in of(again.diagnostics, "thin-wall")] == \
        [(d.subject, d.suppressed_reason) for d in walls]
    assert sorted(d.subject for d in walls) == [("fin_a",), ("fin_b",)]


def test_a_flagsets_flag_is_covered_by_a_list_holding_one_of_its_sets_spread_over_targets():
    part = fins()
    flag = FlagSets(own=frozenset({part.fin_a, part.fin_b}), cuts=frozenset({part.base}))
    allow = ScopedAllow("thin-wall", "r", (part.fin_a, part.fin_b))
    assert covered(allow, frozenset({flag}), "thin-wall")
    assert covered(ScopedAllow("thin-wall", "r", (part.base,)), frozenset({flag}), "thin-wall")
    assert not covered(ScopedAllow("thin-wall", "r", (part.fin_a,)), frozenset({flag}), "thin-wall")


# --- with_= ---------------------------------------------------------------------------------------------------------


def test_a_pair_covers_a_finding_flagging_something_in_each_and_nothing_else():
    part = fins(lambda s: s.allow("thin-wall", reason="the corner", on=s.fin_a, with_=s.base))
    a, b, base = part.fin_a, part.fin_b, part.base
    got, unused = reasons(part, diag(part, a, base), diag(part, a), diag(part, base), diag(part, a, base, b),
                          diag(part, Tag(a, "side"), Tag(base, "top")))
    assert got == ["the corner", None, None, None, "the corner"] and unused == []


def test_a_pair_takes_lists_on_each_side():
    part = fins(lambda s: s.allow("thin-wall", reason="posts on the fins", on=[s.posts[0], s.posts[1]],
                                  with_=[s.fin_a, s.fin_b]))
    p = part.posts
    got, _ = reasons(part, diag(part, Tag(p, "top", index=1), part.fin_b),
                     diag(part, Tag(p, "top", index=0), Tag(p, "top", index=1)),
                     diag(part, Tag(p, "top", index=2), part.fin_a))
    assert got == ["posts on the fins", None, None]


class Plate(Part):
    def build(self):
        self.base = Box(20 * mm, 20 * mm, 5 * mm)


class Three(Assembly):
    pair = False

    def build(self):
        self.plug = Plate()
        self.host = Plate().at(0 * mm, 0 * mm, 2 * mm)
        self.third = Plate().at(0 * mm, 0 * mm, -2 * mm)
        if self.pair:
            self.allow("parts-overlap", reason="pressed in", on=self.plug, with_=self.host)
        else:
            self.allow("parts-overlap", reason="pressed in", on=self.plug)


def test_parts_overlap_by_a_pair_covers_that_pair_only():
    single, pair = Three(), type("Three", (Three,), {"pair": True})()
    for root in (single, pair):
        root.record()
    plug, host, third = pair.plug, pair.host, pair.third
    got, unused = reasons(pair, diag(pair, plug, host, code="parts-overlap"),
                          diag(pair, plug, third, code="parts-overlap"))
    assert got == ["pressed in", None] and unused == []
    # on= alone keeps its special case: either part of an overlap
    got, _ = reasons(single, diag(single, single.plug, single.third, code="parts-overlap"))
    assert got == ["pressed in"]


def test_a_pair_reads_a_flagsets_flag_through_either_set():
    part = fins()
    a, b, base = part.fin_a, part.fin_b, part.base
    pair = ScopedAllow("thin-wall", "r", (a,), (base,))
    # one flag whose own set lies in both sides: covered by itself
    assert covered(pair, frozenset({FlagSets(frozenset({a, base}), frozenset({b}))}), "thin-wall")
    # its own set is outside, its cuts set in on; another flag in with_
    assert covered(pair, frozenset({FlagSets(frozenset({b}), frozenset({a})), base}), "thin-wall")
    # every reading leaves with_ empty
    assert not covered(pair, frozenset({FlagSets(frozenset({a}), frozenset({b}))}), "thin-wall")
    # no reading lies in on or with_
    assert not covered(pair, frozenset({FlagSets(frozenset({b}), frozenset()), a, base}), "thin-wall")


def test_a_pair_needs_distinct_flags_for_its_two_sides():
    """A flag inside both sides meets one only: `on=[a, b], with_=[a, base]` covers a finding of a and base, and of a
    and b, but not one of a alone (which `on=` alone would): `with_` repeating `on` is no wider than its pairs."""
    part = fins()
    a, b, base = part.fin_a, part.fin_b, part.base
    pair = ScopedAllow("thin-wall", "r", (a, b), (a, base))
    assert covered(pair, frozenset({a, base}), "thin-wall")
    assert covered(pair, frozenset({a, b}), "thin-wall")  # a in with_, b in on: two flags
    assert not covered(pair, frozenset({a}), "thin-wall")
    assert not covered(ScopedAllow("thin-wall", "r", (a,), (a,)), frozenset({a}), "thin-wall")
    # a FlagSets flag whose one set holds a twice over is still one flag
    assert not covered(pair, frozenset({FlagSets(frozenset({a}), frozenset())}), "thin-wall")


# --- bad-allow ------------------------------------------------------------------------------------------------------


def _error(allows) -> AicadError:
    with pytest.raises(AicadError) as info:
        fins(allows)
    return info.value


def test_with_needs_on():
    err = _error(lambda s: s.allow("thin-wall", reason="r", with_=s.fin_a))
    assert err.code == "bad-allow" and "with_=" in err.message and "on=" in err.message


def test_a_foreign_target_in_with_is_bad_allow():
    other = Plate()
    other.record()
    err = _error(lambda s: s.allow("thin-wall", reason="r", on=s.fin_a, with_=[s.base, other.base]))
    assert err.code == "bad-allow" and "plate.base" in err.message and "not of fins" in err.message


def test_a_foreign_target_in_an_on_list_is_bad_allow():
    other = Plate()
    other.record()
    err = _error(lambda s: s.allow("thin-wall", reason="r", on=[s.fin_a, other.base]))
    assert err.code == "bad-allow" and "plate.base" in err.message


def test_an_empty_list_is_bad_allow():
    err = _error(lambda s: s.allow("thin-wall", reason="r", on=[]))
    assert err.code == "bad-allow" and "on=[]" in err.message


def test_with_is_refused_for_a_code_that_flags_nothing():
    err = _error(lambda s: s.allow("exceeds-build-volume", reason="r", on=s.fin_a, with_=s.base))
    assert err.code == "bad-allow" and "whole part" in err.message


# --- unused-allow and identical allows --------------------------------------------------------------------------------


def test_unused_allow_names_the_allow_as_written():
    def allows(s):
        s.allow("thin-wall", reason="r", on=[s.fin_a, s.base])  # marker: unused list
        s.allow("thin-wall", reason="r", on=s.fin_a, with_=[s.fin_b, s.base])  # marker: unused pair

    part = fins(allows)
    _, unused = reasons(part)
    assert [d.message for d in unused] == [
        "fins: allow('thin-wall', on=[fins.fin_a, fins.base]) suppressed nothing: no thin-wall diagnostic flagged "
        "only [fins.fin_a, fins.base]; remove it",
        "fins: allow('thin-wall', on=fins.fin_a, with_=[fins.fin_b, fins.base]) suppressed nothing: no thin-wall "
        "diagnostic flagged both fins.fin_a and [fins.fin_b, fins.base] and nothing else; remove it"]
    assert [d.source for d in unused] == [f"{HERE}:{line_of('# marker: unused list')}",
                                          f"{HERE}:{line_of('# marker: unused pair')}"]


def test_an_identical_allow_in_any_order_replaces_the_earlier():
    def allows(s):
        s.allow("thin-wall", reason="first", on=[s.fin_a, s.fin_b])
        s.allow("thin-wall", reason="second", on=(s.fin_b, s.fin_a.side, s.fin_a))  # another target: kept
        s.allow("thin-wall", reason="third", on=[s.fin_b, s.fin_a])  # the first again
        s.allow("thin-wall", reason="pair", on=s.fin_a, with_=s.base)
        s.allow("thin-wall", reason="pair again", on=[s.fin_a, s.fin_a], with_=[s.base])  # the pair again
        s.allow("thin-wall", reason="swapped", on=s.base, with_=s.fin_a)  # the sides swapped: another allow

    part = fins(allows)
    assert [a.reason for a in part.scoped_allows] == ["second", "third", "pair again", "swapped"]
    assert part.scoped_allows[1].on == (part.fin_b, part.fin_a)
    assert part.scoped_allows[1].text == "[fins.fin_b, fins.fin_a]"
    assert part.scoped_allows[2].text == "[fins.fin_a, fins.fin_a], with_=fins.base"


# --- subject --------------------------------------------------------------------------------------------------------


def test_subject_names_what_a_finding_flags():
    part = fins()
    p = part.posts
    d = diag(part, Tag(p, "top", index=2), Tag(p, "side", index=0), Tag(part.fin_a, "side"), part.posts[1],
             part.base, FlagSets(frozenset({Tag(part.fin_b, "top")}), frozenset({Tag(part.base, "top")})))
    assert d.subject == ("base", "fin_a", "fin_b", "posts[0]", "posts[1]", "posts[2]")
    assert d.to_dict()["subject"] == list(d.subject)
    assert diag(part).subject == () and diag(part).to_dict()["subject"] == []


def test_subject_names_parts_and_ports_by_their_path_and_a_feature_not_below_the_part_whole():
    root = Three()
    root.record()
    d = Diagnostic(WARNING, "parts-overlap", root.path, "m", flags=frozenset({root.plug, root.host}))
    assert d.subject == ("three.host", "three.plug")
    d = Diagnostic(WARNING, "thin-wall", "three.plug", "m", flags=frozenset({Tag(root.host.base, "top")}))
    assert d.subject == ("three.host.base",)
    assert Diagnostic(WARNING, "thin-wall", "three.host", "m",
                      flags=frozenset({Tag(root.host.base, "top")})).subject == ("base",)


def test_subject_given_is_kept_and_survives_replace_and_the_verdict_cache():
    from dataclasses import replace

    part = fins()
    d = diag(part, part.fin_a, Tag(part.posts, "top", index=1))
    assert replace(d, suppressed_reason="r").subject == ("fin_a", "posts[1]")
    assert Diagnostic(WARNING, "thin-wall", "fins", "m", subject=["b", "a"]).subject == ("b", "a")
    data = verdicts.dump([d], [], True, [[0]], [])
    [back], _, _, _ = verdicts.load(data)
    assert back.subject == ("fin_a", "posts[1]") and back.flags == verdicts.Covered({0})
    assert back.to_dict() == d.to_dict()
    assert verdicts.FORMAT == 10


class Plugged(Assembly):
    """An allow on a child part (`on=self.plug`) by the assembly above it."""

    def build(self):
        self.plug = Plate()
        self.host = Plate().at(0 * mm, 0 * mm, 2 * mm)
        self.allow("thin-wall", reason="the plug's, meant", on=self.plug)


def test_a_cached_verdict_is_suppressed_as_a_cold_build_suppresses_it():
    """A diagnostic at the plug's path flagging the host's face (which `on=self.plug` does not hold) is not covered,
    cold or loaded from the verdict cache (a loaded one whose flags no allow covered still flagged something: not
    read as flagging nothing, which an allow on its part covers by path); one flagging nothing is covered by path,
    both ways."""
    from aicad._build import _store_verdicts

    class Cache(dict):
        def put(self, key, data):
            self[key] = data

    root = Plugged()
    root.record()
    elsewhere = Diagnostic(WARNING, "thin-wall", "plugged.plug", "m", flags=frozenset({Tag(root.host.base, "top")}))
    nothing = Diagnostic(WARNING, "thin-wall", "plugged.plug", "m")
    cold = [d.suppressed_reason for d in apply_allows(root, [elsewhere, nothing], report_unused=False)]
    cache = Cache()
    _store_verdicts(cache, "k", root, [elsewhere, nothing], [], True, [])
    loaded, _, _, _ = verdicts.load(cache["k"])
    warm = [d.suppressed_reason for d in apply_allows(root, loaded, report_unused=False)]
    assert cold == warm == [None, "the plug's, meant"]

"""M2d Task 1, the cut cache (spec §5.3 as amended): a cut result is its own
entry, keyed by the target's key, the tools' keys, each tool's placement
relative to the target, the clearance and the cut's name; a target or tool
key is extended by the cuts already applied to it. The entry holds the
target's cut body in its own frame (serialize FORMAT 8)."""
import pytest

from aicad import Assembly, Box, Length, Part, build, mm
from aicad.cache import BuildCache, cut_key
from aicad.core.boolean import Cut
from aicad.kernel import serialize
from aicad.core.graph import Ref
from aicad.kernel.faces import bounds, volume_props


class Board(Part):
    length: Length = 100 * mm

    def build(self):
        self.base = Box(self.length, 50 * mm, 20 * mm)


class Block(Part):
    size: Length = 30 * mm

    def build(self):
        self.base = Box(self.size, self.size, self.size)


class Corner(Assembly):
    length: Length = 100 * mm
    size: Length = 30 * mm
    dx: Length = 55 * mm
    trim: Length = 0 * mm  # > 0: the block is itself cut first

    def build(self):
        self.side = Board(length=self.length)
        self.block = Block(size=self.size).at(self.dx, 30 * mm, -5 * mm)
        self.c1 = Cut(self.side, by=self.block)
        if self.trim.value > 0:
            self.trimmer = Block(size=self.trim).at(self.dx + 15 * mm, 30 * mm, -5 * mm)
            self.c2 = Cut(self.block, by=self.trimmer)


class Moved(Assembly):
    x: Length = 0 * mm

    def build(self):
        self.corner = Corner().at(self.x, 7 * mm, 0 * mm)


def _cut(result, path="corner.c1") -> str:
    if path in result.cache["hits"]:
        return "hit"
    assert path in result.cache["misses"], result.cache
    return "miss"


def test_a_second_build_is_a_cut_hit():
    cache = BuildCache(None)
    first = build(Corner(), cache=cache)
    assert first.ok, str(first)
    assert _cut(first) == "miss"
    second = build(Corner(), cache=cache)
    assert _cut(second) == "hit"
    side = second.built.children["side"]
    assert volume_props(side.body.shape).Mass() == volume_props(first.built.children["side"].body.shape).Mass()
    assert len(second.built.faces(Ref(second.built.part.c1, "cut_by", key="block"))) == 2  # the tags survive


def test_each_input_change_misses():
    for change in ({"size": 32 * mm}, {"length": 110 * mm}, {"dx": 54 * mm}, {"trim": 10 * mm}):
        cache = BuildCache(None)
        assert _cut(build(Corner(), cache=cache)) == "miss"
        again = build(Corner(**change), cache=cache)
        assert again.ok, str(again)
        assert _cut(again) == "miss", change


def test_a_cut_applied_to_the_tool_changes_the_key_of_the_cut_by_it():
    cache = BuildCache(None)
    first = build(Corner(trim=10 * mm), cache=cache)
    assert _cut(first) == "miss" and _cut(first, "corner.c2") == "miss"
    # c2 trims the block before c1 uses it
    assert first.cache["misses"].index("corner.c2") < first.cache["misses"].index("corner.c1")
    second = build(Corner(trim=10 * mm), cache=cache)
    assert _cut(second) == "hit" and _cut(second, "corner.c2") == "hit"


def test_moving_the_whole_assembly_hits():
    cache = BuildCache(None)
    assert _cut(build(Moved(), cache=cache), "moved.corner.c1") == "miss"
    again = build(Moved(x=40 * mm), cache=cache)
    assert _cut(again, "moved.corner.c1") == "hit"
    side = again.built.children["corner"].children["side"]
    assert bounds(side.body.shape)[0] == pytest.approx(40 - 50, abs=1e-6)  # the body moved with its assembly


def test_the_cut_entry_is_format_11():
    """Format 8 brought cut entries; format 9 (M6a frames fix) added each entry's drilled frames; format 10 (L1 Task 4)
    resolved part-frame points; format 11 a note's flags (findings and allows round two): an entry is 11."""
    assert serialize.FORMAT == 11
    cache = BuildCache(None)
    build(Corner(), cache=cache)
    # the body entries (the build's verdicts and each part's findings are JSON, `aicad.verdicts`, `kernel.kept_findings`)
    headers = [serialize._unpack(data)[0] for data in cache._memory.values() if not data.startswith(b"{")]
    assert {h["format"] for h in headers} == {11}
    assert len(headers) == 4  # the assembly, the board, the block and the cut
    # the cut entry: the board's body with its cut_by tags
    assert sum(1 for h in headers if any(t.get("r") == "cut_by" for _, tags in h["faces"] for t in tags)) == 1


def test_cut_key_is_none_when_any_input_is():
    relative = [[[1.0, 0, 0, 0], [0, 1.0, 0, 0], [0, 0, 1.0, 0], [0, 0, 0, 1.0]]]
    assert cut_key(None, ["a"], relative, 0.0) is None
    assert cut_key("t", [None], relative, 0.0) is None
    assert cut_key("t", ["a"], relative, 0.0) == cut_key("t", ["a"], relative, 0.0)
    assert cut_key("t", ["a"], relative, 0.0) != cut_key("t", ["b"], relative, 0.0)


class Odd(Assembly):
    def build(self):
        self.side = Board()
        self.side.helper = object()  # external state that is not plain data: the board is uncacheable
        self.block = Block().at(55 * mm, 30 * mm, -5 * mm)
        self.c1 = Cut(self.side, by=self.block)


def test_a_cut_whose_target_is_uncacheable_is_not_cached():
    cache = BuildCache(None)
    first = build(Odd(), cache=cache)
    assert first.ok or all(d.code == "uncacheable-part" for d in first.diagnostics), str(first)
    assert _cut(first, "odd.c1") == "miss"
    second = build(Odd(), cache=cache)
    assert _cut(second, "odd.c1") == "miss"


# --- fix round 1: the names in the key, and an old-format entry ----------------------------------------


class RenamedTool(Assembly):
    """`Corner` with the block named `cutter`: the faces' `cut_by` keys change."""

    def build(self):
        self.side = Board()
        self.cutter = Block().at(55 * mm, 30 * mm, -5 * mm)
        self.c1 = Cut(self.side, by=self.cutter)


class RenamedCut(Assembly):
    """`Corner` with the cut named `c9`: the entry's tags name it."""

    def build(self):
        self.side = Board()
        self.block = Block().at(55 * mm, 30 * mm, -5 * mm)
        self.c9 = Cut(self.side, by=self.block)


class Twin(Assembly):
    """`Corner` exactly, in another assembly class."""

    def build(self):
        self.side = Board()
        self.block = Block().at(55 * mm, 30 * mm, -5 * mm)
        self.c1 = Cut(self.side, by=self.block)


def _cut_tags(result) -> set:
    """The `cut_by` tags on the cut board's faces."""
    table = result.built.children["side"].local_body.table
    return {t for t in table.all_tags() if t.role == "cut_by"}


def test_renaming_the_tool_misses():
    cache = BuildCache(None)
    assert _cut(build(Corner(), cache=cache)) == "miss"
    again = build(RenamedTool(), cache=cache)
    assert again.ok, str(again)
    assert _cut(again, "renamed_tool.c1") == "miss"
    assert {t.key for t in _cut_tags(again)} == {"cutter"}


def test_renaming_the_cut_misses():
    cache = BuildCache(None)
    assert _cut(build(Corner(), cache=cache)) == "miss"
    again = build(RenamedCut(), cache=cache)
    assert again.ok, str(again)
    assert _cut(again, "renamed_cut.c9") == "miss"
    assert {t.feature for t in _cut_tags(again)} == {again.built.part.c9}


def test_an_identical_cut_in_another_assembly_hits_with_its_own_tags():
    cache = BuildCache(None)
    first = build(Corner(), cache=cache)
    assert _cut(first) == "miss"
    again = build(Twin(), cache=cache)
    assert again.ok, str(again)
    assert _cut(again, "twin.c1") == "hit"
    twin = again.built.part
    tags = _cut_tags(again)
    assert {t.feature for t in tags} == {twin.c1} and {t.key for t in tags} == {"block"}
    assert len(again.built.faces(Ref(twin.c1, "cut_by", key="block"))) == 2
    assert volume_props(again.built.children["side"].body.shape).Mass() == pytest.approx(100 * 50 * 20 - 2000,
                                                                                        rel=1e-7)


def test_an_old_format_cut_entry_is_a_miss():
    cache = BuildCache(None)
    assert _cut(build(Corner(), cache=cache)) == "miss"
    cut_entries = []
    for key, data in list(cache._memory.items()):
        if data.startswith(b"{"):
            continue  # the build's verdicts or a part's findings, not a body
        header, brep = serialize._unpack(data)
        if any(t.get("r") == "cut_by" for _, tags in header["faces"] for t in tags):
            cut_entries.append(key)
            cache.put(key, serialize._pack({**header, "format": 7}, brep))
    assert len(cut_entries) == 1
    again = build(Corner(), cache=cache)
    assert again.ok, str(again)
    assert _cut(again) == "miss"
    assert "corner.side" in again.cache["hits"]  # the target's own entry is untouched
    assert volume_props(again.built.children["side"].body.shape).Mass() == pytest.approx(100 * 50 * 20 - 2000,
                                                                                        rel=1e-7)

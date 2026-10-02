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


def test_the_cut_entry_is_format_8():
    assert serialize.FORMAT == 8
    cache = BuildCache(None)
    build(Corner(), cache=cache)
    headers = [serialize._unpack(data)[0] for data in cache._memory.values()]
    assert {h["format"] for h in headers} == {8}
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

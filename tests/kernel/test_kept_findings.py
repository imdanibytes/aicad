"""Each part's body findings are kept in the build cache and replayed until the part changes
(`aicad.kernel.kept_findings`).

- A warm build replays them without reading the body again, identical to a cold one and to a build with no cache:
  every field, its source, and its flags (compared by what each names: a fresh build has fresh features), for a part
  of every process;
- an `allow(code, on=)` covers a replayed finding as it does a new one; a part cut by its assembly and a pattern's
  instances replay theirs; the entries are on disk;
- **what matters misses**: an edit to a part, to what cuts it, to a profile field the lints read or to what it inherits
  makes its findings again, and they are those of a build with no cache;
- what does not matter replays: a comment, or another part of the same file, with the source lines as they are now;
- findings during which the user's code ran, and those of a body its owner solves, are never kept;
- fuzz: random hole layouts on a machined plate, cold, warm and uncached all alike. `ci` profile in the suite;
  `--hypothesis-profile=fuzz` for the long run."""
import tempfile
from dataclasses import fields
from pathlib import Path
from unittest.mock import Mock

import pytest
from hypothesis import given
from hypothesis import strategies as st

from aicad.materials import dense
from aicad import source_lines
from aicad import M3, M4, Assembly, Box, Cut, Cylinder, Extrude, Holes, Part, Sketch, Tool, build, hole, mm
from aicad.core.part_class import FlagSets
from aicad.core.units import Quantity
from aicad.core.part import Port
from aicad.diagnostics import Diagnostic, Place
from aicad.kernel import lint
from aicad.kit import every_kit
from aicad.process import processes
from aicad.profile import Profile
from aicad.project import build_file
from aicad.kits.machining.kernel.cnc_lints import FEATURE_CODES
from tests.helpers import FindingsOnly

CNC = Profile(process="cnc", material="aluminium_6061")


class Plate(Part):
    """A 6061 plate with a small hole, a deep blind hole, M3 taps drilled to their thread's end and a sharp pocket:
    `cnc-small-hole`, `cnc-hole-depth`, `cnc-tap-depth`, `cnc-thread`, `cnc-inside-corner` and `cnc-stock`."""

    process = "cnc"
    material = "aluminium_6061"

    def build(self):
        self.body = Box(80 * mm, 50 * mm, 30 * mm)
        self.small = Holes(2 * mm, at=[(-30 * mm, -15 * mm)]).through(self.body.top)
        self.deep = Holes(3 * mm, 27 * mm, at=[(-30 * mm, 15 * mm)]).through(self.body.top)
        self.taps = Holes(hole.tapped(M3), 6 * mm, at=[(25 * mm, -15 * mm), (25 * mm, 15 * mm)]).through(self.body.top)
        self.pocket = Extrude(Sketch.rect(20 * mm, 12 * mm).on(self.body.top), 6 * mm, cut=True)


class Allowed(Plate):
    def build(self):
        super().build()
        self.allow("cnc-small-hole", on=self.small, reason="a pilot, drilled by hand")


class Drill(Tool):
    approach = "+z"

    def build(self):
        self.base = Cylinder(1 * mm, 40 * mm)


class CutInto(Assembly):
    """The plate with a Ø2 drilled into it by its assembly: the plate's body is the cut's (`Built.key` a cut key)."""

    def build(self):
        self.plate = Plate()
        self.drill = Drill().at(0 * mm, 18 * mm, 10 * mm)
        self.bore = Cut(self.plate, by=self.drill)


class Two(Assembly):
    """Two plates: one part key, two paths (each message names its own)."""

    def build(self):
        self.a = Plate()
        self.b = Plate().at(100 * mm, 0 * mm, 0 * mm)


def _holder(shop):
    """An assembly named `Holder` around a plate, its `shop` `shop` (None: none declared): the plate's path and part
    key are the same either way, its effective shop is not."""

    def build(self):
        self.plate = Plate()

    return type("Holder", (Assembly,), {"build": build, **({"shop": shop} if shop else {})})


def _flag(flag) -> object:
    """A flag by what it names: a tag's feature path, role, key and index; a `FlagSets` by both its sets, a `Place` by
    its own."""
    if isinstance(flag, Place):
        return ("place", frozenset(map(_flag, flag.flags)))
    if isinstance(flag, Port):
        return str(flag)
    if isinstance(flag, FlagSets):
        return ("sets", frozenset(map(_flag, flag.own)), frozenset(map(_flag, flag.cuts)))
    return (getattr(flag.feature, "path", flag.feature), flag.role, flag.key, flag.index)


def _seen(diagnostics) -> list:
    """The diagnostics, every field and the flags by what they name, in order."""
    return [(*(getattr(d, f.name) for f in fields(Diagnostic) if f.name != "flags"), frozenset(map(_flag, d.flags)))
            for d in diagnostics]


class _Paths(list):
    """The parts whose findings were made, in order: read off a mock's calls, as a counting function of this file is
    the user's code, and findings made while any runs are not kept."""

    def __init__(self, mock):
        self.mock = mock

    def _read(self) -> list:
        return [c.args[0].part.path for c in self.mock.call_args_list]

    def __iter__(self):
        return iter(self._read())

    def __len__(self):
        return len(self._read())

    def __eq__(self, other):
        return self._read() == other

    def __repr__(self):
        return repr(self._read())

    def clear(self):
        self.mock.reset_mock()


@pytest.fixture
def counted(monkeypatch):
    """The parts whose findings were made from their bodies (a replay makes none)."""
    mock = Mock(wraps=lint._made)
    monkeypatch.setattr(lint, "_made", mock)
    return _Paths(mock)


def _three(part_class, profile=CNC):
    """`(uncached, cold, warm)` builds of fresh instances, the last two through one cache."""
    cache = FindingsOnly()
    return (build(part_class(), profile, checks=False), build(part_class(), profile, cache=cache, checks=False),
            build(part_class(), profile, cache=cache, checks=False))


def test_a_warm_build_replays_the_findings_identical_to_a_cold_one(counted):
    plain, cold, warm = _three(Plate)
    codes = {d.code for d in cold.diagnostics}
    assert {"cnc-small-hole", "cnc-hole-depth", "cnc-tap-depth", "cnc-thread", "cnc-inside-corner",
            "cnc-stock"} <= codes, codes
    assert warm.cache["hits"] == ["plate"] and counted == ["plate", "plate"], counted  # the warm one replayed
    assert _seen(warm.diagnostics) == _seen(cold.diagnostics) == _seen(plain.diagnostics)
    assert all(d.flags for d in warm.diagnostics if d.code in FEATURE_CODES)


def test_the_same_instance_rebuilt_replays_flags_equal_by_identity(counted):
    cache, part = FindingsOnly(), Plate()
    cold = build(part, CNC, cache=cache, checks=False)
    warm = build(part, CNC, cache=cache, checks=False)
    assert counted == ["plate"]
    pairs = [(a, b) for a, b in zip(cold.diagnostics, warm.diagnostics, strict=True) if a.code.startswith("cnc-")]
    assert pairs and all(a == b and a.flags == b.flags for a, b in pairs)


def test_an_allow_covers_a_replayed_finding(counted):
    plain, cold, warm = _three(Allowed)
    [small] = [d for d in warm.diagnostics if d.code == "cnc-small-hole"]
    assert small.suppressed_reason == "a pilot, drilled by hand" and len(counted) == 2
    assert _seen(warm.diagnostics) == _seen(cold.diagnostics) == _seen(plain.diagnostics)


def test_a_cut_part_and_a_patterns_instances_replay_theirs(counted):
    for kind, paths in ((CutInto, ["cut_into.plate"]), (Two, ["two.a", "two.b"])):
        counted.clear()
        plain, cold, warm = _three(kind)
        assert sorted(counted) == sorted(paths * 2), counted  # the uncached build and the cold one; the warm replays
        assert _seen(warm.diagnostics) == _seen(cold.diagnostics) == _seen(plain.diagnostics)
        assert sorted({d.path for d in warm.diagnostics if d.code.startswith("cnc-")}) == paths


@pytest.mark.parametrize("changed", [
    Profile(process="cnc", material="aluminium_6061", sections={"cnc": {"shop": "self"}}),
    Profile(process="cnc", material="aluminium_6061", sections={"cnc": {"cutter": 6 * mm}})])
def test_a_change_to_a_field_the_lints_read_misses(counted, changed):
    cache = FindingsOnly()
    build(Plate(), CNC, cache=cache, checks=False)
    again = build(Plate(), changed, cache=cache, checks=False)
    assert len(counted) == 2, counted
    assert _seen(again.diagnostics) == _seen(build(Plate(), changed, checks=False).diagnostics)
    assert _seen(again.diagnostics) != _seen(build(Plate(), CNC, checks=False).diagnostics)
    assert len(counted) == 4  # the two uncached builds above made theirs too
    build(Plate(), CNC, cache=cache, checks=False)  # each kept apart: both replay
    build(Plate(), changed, cache=cache, checks=False)
    assert len(counted) == 4


def test_the_findings_are_kept_on_disk(counted, tmp_path):
    cold = build(Plate(), CNC, cache=FindingsOnly(tmp_path), checks=False)
    warm = build(Plate(), CNC, cache=FindingsOnly(tmp_path), checks=False)  # a fresh cache: nothing in memory
    assert warm.cache["hits"] == ["plate"] and counted == ["plate"], counted
    assert _seen(warm.diagnostics) == _seen(cold.diagnostics)


class Anonymous(Plate):
    material = None  # the project's: with no `[project] material`, its anonymous one at `[material] density`


@pytest.mark.parametrize("kind, before, after", [
    (Plate, CNC, Profile(process="cnc", material="aluminium_6061",
                         materials={"aluminium_6061": dense("aluminium_6061", "project", 2.8)})),
    (Anonymous, Profile(process="cnc"), Profile(process="cnc", density=Quantity(1.5, "density"))),
])
def test_a_material_or_density_change_misses(counted, kind, before, after):
    cache = FindingsOnly()
    first = build(kind(), before, cache=cache, checks=False)
    again = build(kind(), after, cache=cache, checks=False)
    assert len(counted) == 2, counted
    build(kind(), before, cache=cache, checks=False)  # each kept apart: both replay
    build(kind(), after, cache=cache, checks=False)
    assert len(counted) == 2, counted
    assert _seen(again.diagnostics) == _seen(build(kind(), after, checks=False).diagnostics)
    if kind is Plate:  # its stock's mass is in grams of 6061 at the project's density
        assert _seen(again.diagnostics) != _seen(first.diagnostics)


def test_a_body_its_owner_solves_is_never_kept(counted, monkeypatch):
    monkeypatch.setattr(Plate, "solved_by_owner", True, raising=False)
    _three(Plate)
    assert counted == ["plate"] * 3


def test_an_ancestors_shop_misses(counted):
    cache = FindingsOnly()
    send_out = build(_holder(None)(), CNC, cache=cache, checks=False)
    shop = build(_holder("self")(), CNC, cache=cache, checks=False)
    assert shop.cache["hits"] == ["holder.plate"] and counted == ["holder.plate"] * 2, counted
    [before] = [d for d in send_out.diagnostics if d.code == "cnc-small-hole"]
    [after] = [d for d in shop.diagnostics if d.code == "cnc-small-hole"]
    assert (before.level, after.level) == ("warning", "error")  # shop "self" errs at the recommended line


def test_a_corrupt_entry_is_a_miss_and_is_made_again(counted, monkeypatch):
    cache, kept = FindingsOnly(), {}
    put = cache.put
    monkeypatch.setattr(cache, "put", lambda key, data: (kept.update({key: data}), put(key, data)))
    cold = build(Plate(), CNC, cache=cache, checks=False)
    entries = [k for k, data in kept.items() if data.startswith((b'{"findings"', b'{"reads"'))]
    assert len(entries) == 2
    for n, key in enumerate(entries, 2):
        put(key, b'{"findings": [{"flags": [["tag", {"f": "gone", "r": "side"}]]}]}')
        warm = build(Plate(), CNC, cache=cache, checks=False)
        assert len(counted) == n and _seen(warm.diagnostics) == _seen(cold.diagnostics)


def test_a_castings_machining_step_replays_and_a_face_more_is_a_miss(counted):
    global Casting, Faced  # a part class made in a function has no identity to keep anything by

    class Casting(Part):
        material = "grey_iron"
        process = "cast"

        def build(self):
            self.body = Box(60 * mm, 60 * mm, 40 * mm)
            self.slot = Extrude(Sketch.rect(8 * mm, 20 * mm).on(self.body.top), 38 * mm, cut=True)
            self.machined(self.slot, *self.more())

        def more(self):
            return ()

    class Faced(Casting):
        def more(self):
            return (self.body.top,)

    cache = FindingsOnly()
    cold, warm = (build(Casting(), CNC, cache=cache, checks=False) for _ in range(2))
    assert len(counted) == 1 and _seen(warm.diagnostics) == _seen(cold.diagnostics)
    assert any(d.code == "cnc-inside-corner" for d in warm.diagnostics)
    build(Faced(), CNC, cache=cache, checks=False)
    assert len(counted) == 2


# --- a part of every process ---------------------------------------------------------------------------------------

SHOP = """\
{pad}from aicad import Assembly, Box, Cut, Cylinder, Holes, Part, Tool, mm


class Block(Part):
    process = "{process}"

    def build(self):
        self.body = Box({size} * mm, 30 * mm, 20 * mm)
        self.hole = Holes(6 * mm, at=[(0 * mm, 12.5 * mm)]).through(self.body.top)
        self.slot = Holes(4 * mm, at=[(10 * mm, 0 * mm), ({apart} * mm, 0 * mm)]).through(self.body.top){join}
        self.late = Holes(4 * mm, at=[(10 * mm, -12.6 * mm)]).through(self.body.top)


class Other(Part):
    process = "{process}"

    def build(self):
        self.body = Box({other} * mm, 0.4 * mm, 20 * mm)


class Bit(Tool):
    def build(self):
        self.body = Cylinder({bit} * mm, 60 * mm)


class Bench(Assembly):
    def build(self):
        self.block = Block()
        self.other = Other().at(0 * mm, 60 * mm, 0 * mm)
        self.bit = Bit().at(-12 * mm, 0 * mm, 0 * mm)
        self.bore = Cut(self.block, by=self.bit)


__main_part__ = Bench
"""
START = {"join": "  # apart", "apart": 14.3, "pad": "", "process": "cnc", "size": 40, "other": 30, "bit": 2}
BLOCK, OTHER = "bench.block", "bench.other"


def _bench(folder, cache, state, before_kept=lambda: None) -> None:
    """The bench's file written and built with `cache`, held to a build with none."""
    file = folder / "bench.py"
    text = SHOP.format(**state)  # `join`: the features of two lines made on one
    file.write_text(text.replace(";\n        ", "; "))
    fresh = build_file(str(file), checks=False)
    assert fresh.built is not None, str(fresh)
    before_kept()
    kept = build_file(str(file), cache=cache, checks=False)
    assert _seen(kept.diagnostics) == _seen(fresh.diagnostics), state


@pytest.fixture
def bench(tmp_path, counted):
    """`edit(**changes)`: the bench edited and built with one cache, held to a build with none; the paths of the
    parts whose findings were made."""
    cache, state = FindingsOnly(tmp_path / "cache"), dict(START)

    def edit(**changes) -> list:
        state.update(changes)
        _bench(tmp_path, cache, state, counted.clear)
        return [p for p in counted if p in (BLOCK, OTHER)]

    return edit


EDITS = st.one_of(st.tuples(st.just("pad"), st.sampled_from(["", "# a\n", "# a\n# b\n\n"])),
                  st.tuples(st.just("join"), st.sampled_from(["  # apart", ";"])),
                  st.tuples(st.just("process"), st.sampled_from(["cnc", "turn", "fdm", "cast", "none"])),
                  st.tuples(st.just("size"), st.sampled_from([40, 41, 300])),
                  st.tuples(st.just("other"), st.sampled_from([30, 31])),
                  st.tuples(st.just("apart"), st.sampled_from([14.3, 14.05, 18])),
                  st.tuples(st.just("bit"), st.sampled_from([0.5, 2, 3])))


@given(st.lists(st.lists(EDITS, min_size=1, max_size=3), min_size=2, max_size=5))
def test_fuzz_random_edits_never_replay_a_stale_finding(edits):
    """Edits that move lines, put two features on one line, and change a part, its process, or what cuts it, built one
    after another with one cache: always what a build with none finds, field by field."""
    with tempfile.TemporaryDirectory() as folder:
        cache, state = FindingsOnly(None), dict(START)
        _bench(Path(folder), cache, state)
        for step in edits:
            state.update(dict(step))
            _bench(Path(folder), cache, state)


PROCESSES = ("board", "cast", "cnc", "cut", "fdm", "forge", "gear", "mould", "none", "sewn", "sheet", "sla", "sls", "timber",
             "tube", "turn", "wire", "wood", "wound")


def test_every_process_with_body_lints_is_tried():
    every_kit()
    assert set(PROCESSES) == {k for k, p in processes().items() if p.lints}


@pytest.mark.parametrize("process", PROCESSES)
def test_every_process_keeps_its_findings_and_makes_those_of_the_part_an_edit_changed(bench, process):
    assert bench(process=process) == [BLOCK, OTHER]
    assert bench() == []
    assert bench(pad="# a comment\n\n\n") == []  # and `edit` held the lines told to those of the file now
    assert bench(other=31) == [OTHER]
    assert bench(size=41) == [BLOCK]
    assert bench(bit=3) == [BLOCK]  # what its assembly cuts in it


def test_which_lines_are_one_is_keyed_and_not_which_they_are(bench):
    """Findings are grouped by the line their features were made on: which features share one is keyed."""
    assert [bench(), bench(join=";"), bench(pad="# down one\n")] == [[BLOCK, OTHER], [BLOCK], []]
    assert source_lines.pattern(["a.py:1", "a.py:1"]) != source_lines.pattern(["a.py:1", "a.py:2"])
    assert source_lines.pattern(["a.py:1", "a.py:2"]) == source_lines.pattern(["a.py:7", "b.py:7"])


class Asked(Plate):
    """A part whose own code a lint runs: its turning axis, by a property of its class."""

    process = "turn"

    @property
    def turn_axis(self):
        return "+z"


def test_findings_made_by_the_users_code_are_not_kept(counted):
    _three(Asked)
    assert counted == ["asked"] * 3


def test_a_field_a_lint_starts_to_read_is_a_miss_when_it_changes(counted, monkeypatch):
    """No list says what the lints read: it is seen as they run."""
    made = lint._made

    def reading(node, profile, lints):
        profile.settings("fdm").nozzle
        return made(node, profile, lints)

    # in an aicad file, as a kit's lint is, not in this one (the user's)
    reading.__code__ = reading.__code__.replace(co_filename=lint.__file__)
    monkeypatch.setattr(lint, "_made", reading)
    cache = FindingsOnly()
    wide = Profile(process="cnc", material="aluminium_6061", sections={"fdm": {"nozzle": 0.6 * mm}})
    for profile, n in ((CNC, 1), (CNC, 1), (wide, 2), (CNC, 2), (wide, 2)):
        build(Plate(), profile, cache=cache, checks=False)
        assert len(counted) == n


# --- fuzz: hole layouts on a machined plate --------------------------------------------------------------------------

HOLE = st.tuples(st.integers(-3, 3), st.integers(-1, 1),  # a grid cell: 10mm apart in x, 12mm in y
                 st.sampled_from([("plain", 2.0), ("plain", 3.0), ("plain", 6.0), ("tapped", M3), ("tapped", M4)]),
                 st.one_of(st.none(), st.sampled_from([4.0, 9.0, 18.0, 24.0])))  # None: through


def _plate(layout):
    holes = list(dict.fromkeys((x, y) for x, y, _, _ in layout))
    chosen = [next(h for h in layout if (h[0], h[1]) == cell) for cell in holes]

    class Fuzzed(Part):
        process = "cnc"
        material = "aluminium_6061"

        def build(self):
            self.body = Box(80 * mm, 40 * mm, 25 * mm)
            for i, (x, y, (kind, size), depth) in enumerate(chosen):
                spec = size * mm if kind == "plain" else hole.tapped(size)
                args = (spec,) if depth is None else (spec, depth * mm)
                setattr(self, f"h{i}", Holes(*args, at=[(x * 10 * mm, y * 12 * mm)]).through(self.body.top))

    Fuzzed.__qualname__ = "Fuzzed"  # not one made in a function, which has no identity to keep anything by
    return Fuzzed


@given(st.lists(HOLE, min_size=1, max_size=5))
def test_fuzz_hole_layouts_replay_as_they_were_made(layout):
    kind = _plate(layout)
    cache = FindingsOnly()
    plain = build(kind(), CNC, checks=False)
    cold = build(kind(), CNC, cache=cache, checks=False)
    with pytest.MonkeyPatch.context() as patch:
        patch.setattr(lint, "_made", None)  # nothing is made again: calling it would fail the build
        warm = build(kind(), CNC, cache=cache, checks=False)
    assert _seen(warm.diagnostics) == _seen(cold.diagnostics) == _seen(plain.diagnostics)

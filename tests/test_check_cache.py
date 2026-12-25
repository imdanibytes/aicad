"""The check cache (`aicad.check_cache`): a rebuild re-runs only the checks whose inputs changed.

A small machine on disk (two modules: the parts in `parts/lib.py`, two slide axes and a base in `parts/machine.py`)
is built, edited and built again with the same cache. Each kind of input a check reads (the shapes and placements
of the parts in its tree, its arguments, the motions it sweeps, catalogue data, the profile, the aicad version)
re-runs the checks that read it and replays the rest; every replayed result equals the one a build without a cache
measures. The property at the end makes random edits and holds every cached build to an uncached one."""
import dataclasses
import functools
import json
import tempfile
import textwrap
from pathlib import Path

import pytest
from hypothesis import given, settings
from hypothesis import strategies as st

import aicad.check_cache as check_cache
import aicad.kernel.measure as measure
from aicad.kernel.measure import at_pose
from aicad import M3, M4, mm
from aicad.cache import BuildCache
from aicad.check_cache import CheckStore, _Context, _canon
from aicad.checks import MinWall, ThreadsMate
from aicad.hole.screw_fits import ScrewFits
from aicad.profile import Profile
from aicad.project import build_file
from aicad.verdicts import dump_check, load_check

LIB = """\
{pad}from aicad import M3, M4, Box, Holes, Part, hole, min_wall, mm, xyz


class Rail(Part):
    def build(self):
        self.beam = Box({rail} * mm, 8 * mm, 4 * mm).at({rail} / 2 * mm, 0 * mm, -4 * mm)
        self.port("top", self.beam.top)


class Car(Part):
    process = "fdm"

    def build(self):
        self.block = Box({car} * mm, {car} * mm, 6 * mm)
        self.fin = Box(1 * mm, 4 * mm, 4 * mm).at(({car} / 2 - 1) * mm, 0 * mm, 6 * mm)
        self.holes = Holes(hole.pilot({screw}, "forming"), at=[xyz(x=0 * mm, y=0 * mm)]).through(self.block.top)
        self.port("top", self.block.top)

    def checks(self):
        yield min_wall({wall} * mm)
        {narrowed}


class Stop(Part):
    def build(self):
        self.block = Box(6 * mm, 10 * mm, 10 * mm).at(({rail} - 3) * mm, 0 * mm, 0 * mm)


class Plate(Part):
    process = "fdm"

    def build(self):
        self.body = Box(90 * mm, 90 * mm, {plate} * mm).at(0 * mm, 0 * mm, -12 * mm)
        self.port("top", self.body.top)

    def checks(self):
        yield min_wall()  # the profile's
"""

MACHINE = """\
from aicad import Assembly, gap, mm, no_interference, reach
from aicad.kits import mech

from parts.lib import Car, Plate, Rail, Stop


class Axis(Assembly):
    def build(self):
        self.rail = Rail()
        self.stop = Stop()
        self.car = Car()
        self.slide = mech.Slide(self.car, along="+x", range=(0 * mm, {travel} * mm), rides=[self.rail])
        self.port("car", self.car)
        self.port("travel", self.slide)

    def checks(self):
        yield mech.turns_ok(self, self.slide)


class Machine(Assembly):
    def build(self):
        self.base = Plate()
        self.x = Axis().at(0 * mm, 0 * mm, {lift} * mm)
        self.y = Axis().at(0 * mm, {y_at} * mm, 0 * mm)

    def checks(self):
        yield no_interference(self.x.car, self.base)
        yield gap(self.x.car.top, self.base.top, at_least={gap} * mm)
        yield mech.turns_ok(self, self.x.travel)
        yield reach(self.x.car.holes, at=self.x.travel.to({reach} * mm))


__main_part__ = Machine
"""

START = {"pad": 0, "rail": 60, "car": 10, "screw": "M3", "wall": 0.8, "narrow": False, "plate": 4, "travel": 30,
         "lift": 0, "y_at": 30, "gap": 2, "reach": 10, "min_wall": 1.2}
NARROWED = "yield min_wall(0.8 * mm, on=self.fin)"  # the fin's walls left to it: the plain min_wall reads this


def _write(root: Path, state: dict) -> None:
    (root / "parts").mkdir(parents=True, exist_ok=True)
    (root / "parts" / "lib.py").write_text(LIB.format(**{**state, "pad": "# padding\n" * state["pad"],
                                                         "narrowed": NARROWED if state["narrow"] else "pass"}))
    (root / "parts" / "machine.py").write_text(MACHINE.format(**state))
    (root / "project.toml").write_text(f'[project]\nprocess = "fdm"\n\n[fdm]\nmin_wall = "{state["min_wall"]}mm"\n')


def _build(root: Path, cache=None, only=None):
    """Every build from this one line: the line that calls `build_file` is where the root part was made, which a
    result may name, and results are compared by every field."""
    return build_file("parts/machine.py", root=root, cache=cache, only=only)


def _results(result) -> list:
    """Every field of every check result, as a reply compares them."""
    return [[c.name, c.path, c.status, c.message, repr(c.measured), repr(c.expected), c.source, c.code, c.location,
             list(c.marks), c.local_location, c.warns, [str(p) for p in c.ports],
             [[i.name, repr(i.value), i.provenance, i.source] for i in c.inputs]] for c in result.checks]


def _ran(result) -> tuple[set, set]:
    """`(replayed, measured)`: the checks the build's check cache replayed and stored, by `"<part>: <label>"`."""
    stats = result.check_cache
    return set(stats["hits"]), set(stats["misses"])


@pytest.fixture
def machine(tmp_path):
    """`(root, cache, edit)`: the machine built once (every check measured and stored); `edit(**changes)` rewrites
    it and builds it again with the cache, holding the result to an uncached build of the same files."""
    root, cache = tmp_path / "machine", BuildCache(None)
    _write(root, START)
    first = _build(root, cache)
    assert first.ok, str(first)
    state = dict(START)

    def edit(**changes):
        state.update(changes)
        _write(root, state)
        cached, fresh = _build(root, cache), _build(root)
        assert _results(cached) == _results(fresh)
        return cached

    return root, cache, edit


ALL = {"machine: no_interference(x.car, base)", "machine: gap(x.car.top, base.top)", "machine: turns(x.car)",
       "machine: reach(x.car.holes) at x.car at 10mm"}
X = {"machine.x: turns(car)"}
Y = {"machine.y: turns(car)"}
WALLS = {"machine.x.car: min_wall", "machine.y.car: min_wall"}
PILOTS = {"machine.x.car: holes: pilot wall", "machine.y.car: holes: pilot wall"}  # the spec-made hole's own check
CARS = WALLS | PILOTS
BASE = {"machine.base: min_wall"}
EVERY = ALL | X | Y | CARS | BASE


def test_the_machine_has_every_check_keyed(machine):
    _, _, edit = machine
    result = edit(gap=1)  # the whole build's verdicts miss: each check is looked up on its own
    replayed, measured = _ran(result)
    assert result.check_cache["uncached"] == []
    assert replayed | measured == EVERY


def test_an_unchanged_build_replays_the_whole_verdicts(machine):
    root, cache, _ = machine
    result = _build(root, cache)
    assert result.check_cache is None  # the whole build's verdicts hit: no check was looked up
    assert result.ok


# --- each kind of input: the checks that read it re-run, the rest replay -------------------------------------------


def test_a_declarations_argument_reruns_only_that_check(machine):
    _, _, edit = machine
    replayed, measured = _ran(edit(gap=3))
    assert measured == {"machine: gap(x.car.top, base.top)"}
    assert replayed == EVERY - measured


def test_another_argument_of_one_check_reruns_only_it(machine):
    _, _, edit = machine
    result = edit(reach=12)
    replayed, measured = _ran(result)
    assert measured == {"machine: reach(x.car.holes) at x.car at 12mm"}
    assert replayed == EVERY - {"machine: reach(x.car.holes) at x.car at 10mm"}


def test_a_parts_shape_reruns_the_checks_over_it(machine):
    """The base plate's thickness: the machine's checks read it; each axis' and each car's do not."""
    _, _, edit = machine
    replayed, measured = _ran(edit(plate=5))
    assert measured == ALL | BASE
    assert replayed == X | Y | CARS


def test_a_shape_in_both_axes_reruns_everything_over_them(machine):
    """The car's size: both cars change, so every check over them re-runs (both axes', each car's, the
    machine's); the base's replays."""
    _, _, edit = machine
    replayed, measured = _ran(edit(car=12))
    assert measured == EVERY - BASE
    assert replayed == BASE


def test_a_placement_reruns_the_checks_over_it(machine):
    """The x axis lifted: every check that reads where it stands re-runs (the machine's; the x car's pilot wall, named
    in the world's axes). What the x axis and its car read of themselves replays (#262), as the y axis' does."""
    _, _, edit = machine
    replayed, measured = _ran(edit(lift=1))
    assert measured == ALL | {"machine.x.car: holes: pilot wall"}
    assert replayed == X | Y | {"machine.x.car: min_wall", "machine.y.car: min_wall",
                                "machine.y.car: holes: pilot wall"} | BASE


def test_a_motion_reruns_the_sweeps_over_it(machine):
    """The slides' travel (both axes are one class): every turns, and the machine's checks (the slide is in its
    tree), re-run; each car's own checks replay."""
    _, _, edit = machine
    replayed, measured = _ran(edit(travel=32))
    assert measured == ALL | X | Y
    assert replayed == CARS | BASE


def test_catalogue_data_reruns_the_checks_over_it(machine):
    """The car's pilot hole for an M4 instead of an M3: the cars' bodies and holes change."""
    _, _, edit = machine
    replayed, measured = _ran(edit(screw="M4"))
    assert measured == EVERY - BASE


def test_a_profile_field_reruns_every_check(machine):
    _, _, edit = machine
    replayed, measured = _ran(edit(min_wall=1.0))
    assert measured == EVERY
    assert replayed == set()


def test_a_drawing_only_profile_field_replays_every_check(machine):
    """M9 fix batch 7: `[drawing]` and `[cnc] tolerance` are read only by drawings and the fab pack, so a new
    projection, sheet, formats or general tolerance keeps the whole build's verdicts (`profile.not_checked()`)."""
    root, cache, _ = machine
    toml = root / "project.toml"
    toml.write_text(toml.read_text() + '\n[cnc]\ntolerance = "ISO 2768-f"\n\n[drawing]\nprojection = "third"\n'
                    'sheet = "A3"\nformats = ["svg"]\n')
    result = _build(root, cache)
    assert result.ok and result.check_cache is None  # the whole build's verdicts hit: no check re-ran
    assert result.profile.drawing_projection == "third" and result.profile.settings("cnc").tolerance == "ISO 2768-f"


def test_the_aicad_version_reruns_every_check(machine, monkeypatch):
    root, cache, edit = machine
    versions = check_cache._versions()
    monkeypatch.setattr(check_cache, "_versions", lambda: {**versions, "aicad": "99.0"})
    replayed, measured = _ran(edit(gap=2.5))
    assert measured == EVERY and replayed == set()


def test_a_checks_edit_in_one_module_keeps_the_parts_it_did_not_change(machine):
    """An edit to `Car.checks()` (the wall it asks): the parts' module changed, so each part made there is
    re-evaluated, to the same bytes; only the two min_walls re-run."""
    _, _, edit = machine
    replayed, measured = _ran(edit(wall=0.9))
    assert measured == WALLS
    assert replayed == ALL | X | Y | PILOTS | BASE


def test_a_sibling_a_check_reads_reruns_it(machine):
    """A narrowed min_wall added to the car's checks(): it is measured, and the plain min_wall beside it, which
    leaves the fin's walls to it, re-runs too; nothing else does."""
    _, _, edit = machine
    replayed, measured = _ran(edit(narrow=True))
    assert measured == WALLS | {"machine.x.car: min_wall on machine.x.car.fin", "machine.y.car: min_wall on machine.y.car.fin"}
    assert replayed == EVERY - WALLS


def test_a_line_shift_replays_every_check_with_the_lines_as_they_are_now(machine):
    """A line added at the top of `parts/lib.py` moves every feature's source line in it, and changes no part:
    `edit` holds each replayed result to a fresh build's, its source line among it."""
    _, _, edit = machine
    replayed, measured = _ran(edit(pad=1))
    assert measured == set() and replayed == EVERY


def test_an_edit_and_its_undo_replay(machine):
    _, _, edit = machine
    edit(gap=3)
    replayed, measured = _ran(edit(gap=2, reach=11))  # gap back: its first result replays
    assert "machine: gap(x.car.top, base.top)" in replayed
    assert measured == {"machine: reach(x.car.holes) at x.car at 11mm"}


def test_a_partial_build_stores_and_replays_its_checks_but_never_passes_the_whole(machine):
    """`--only`: the checks it keeps are keyed as in a full build (every check is still declared), so it replays
    and stores them; it is never `ok` and stores no whole verdicts, and a full build after it replays its checks
    one by one and measures what it skipped."""
    root, cache, _ = machine
    _write(root, {**START, "gap": 3, "reach": 12})
    partial = _build(root, cache, only="gap")
    replayed, measured = _ran(partial)
    assert measured == {"machine: gap(x.car.top, base.top)"} and replayed == set()
    assert partial.partial is not None and not partial.ok
    again = _build(root, cache, only="gap")
    assert _ran(again) == ({"machine: gap(x.car.top, base.top)"}, set())  # replayed, still partial
    assert again.partial is not None and not again.ok
    full = _build(root, cache)
    replayed, measured = _ran(full)  # no whole verdicts were stored: each check looked up
    assert measured == {"machine: reach(x.car.holes) at x.car at 12mm"}
    assert "machine: gap(x.car.top, base.top)" in replayed
    assert full.partial is None and _results(full) == _results(_build(root))


def test_the_check_entries_are_kept_on_disk(tmp_path):
    root = tmp_path / "machine"
    _write(root, START)
    _build(root, BuildCache.for_root(root))
    _write(root, {**START, "gap": 3})
    result = _build(root, BuildCache.for_root(root))  # another process's cache: read back from disk
    replayed, measured = _ran(result)
    assert measured == {"machine: gap(x.car.top, base.top)"}
    assert replayed == EVERY - measured
    assert _results(result) == _results(_build(root))


# --- never stored ------------------------------------------------------------------------------------------------


def test_a_check_during_which_user_code_ran_is_never_stored(machine, monkeypatch):
    """A kit calling the user's code while it measures (here this test's own function wraps gap's measurement):
    nothing the key holds says what that code does, so the result is measured every time."""
    root, cache, _ = machine
    real = measure._gap
    monkeypatch.setattr(at_pose, "_gap", lambda node, decl: real(node, decl))  # a function of this file: user code
    _write(root, {**START, "gap": 3})
    first = _build(root, cache)
    assert ("machine: gap(x.car.top, base.top)", "user code ran while it measured") in first.check_cache["uncached"]
    _write(root, {**START, "gap": 3, "reach": 12})
    replayed, measured = _ran(_build(root, cache))
    assert "machine: gap(x.car.top, base.top)" not in replayed


def _user_hook():
    return 1


def test_the_watch_tells_user_code_from_the_rest():
    """This file is user code (a project file, not aicad's or a library's): a block that runs a function of it
    is marked, one that runs only the standard library is not, and a marked block inside another (a build inside
    a check) marks the outer one too."""
    watch = check_cache._WATCH
    assert watch.watch(functools.partial(json.dumps, [1])) == ("[1]", True)
    assert watch.watch(_user_hook) == (1, False)
    assert watch.watch(functools.partial(watch.watch, _user_hook)) == ((1, False), False)
    assert watch.watch(functools.partial(watch.watch, functools.partial(json.dumps, [2]))) == (("[2]", True), True)
    assert watch.watch(functools.partial(json.dumps, [3])) == ("[3]", True)  # the user code's events stay on


def test_check_and_a_refusal_are_not_keyed():
    from aicad.checks import Check, Refused

    store = CheckStore(BuildCache(None), Profile())
    assert store.key(None, Check(ok=True, name="c"), []) is None
    assert store.key(None, Refused(what="x"), []) is None


def test_a_check_of_a_belt_or_below_one_is_not_keyed():
    class Belt:
        solved_by_owner = True
        path = "m.belt"

    class Pulley:
        path = "m.belt.pulley"

        def __init__(self, owner):
            self._owner = owner

    assert check_cache._belted(Belt()) == "m.belt's band is solved by its assembly"
    assert check_cache._belted(Pulley(Belt())) == "m.belt's band is solved by its assembly"
    assert check_cache._belted(Pulley(None)) is None


def test_a_part_above_the_checking_part_keys_the_tree_that_holds_both(machine):
    """A declaration naming a part above the checking part: keyed on their common owner's subtree, so an edit to what
    it names misses; with no tree to look the owner up in, not keyed."""
    root, cache, _ = machine
    result = _build(root, cache)
    x = result.built.children["x"]
    decl = MinWall(on=result.built.part.base)  # the machine's base, named from inside x
    key = CheckStore(cache, result.profile, result.built).key(x, decl, [decl])
    assert key is not None and key == CheckStore(cache, result.profile, result.built).key(x, decl, [decl])
    inside = MinWall(on=x.part)
    own = CheckStore(cache, result.profile, result.built).key(x, inside, [inside])
    machine[2](plate=5)
    edited = _build(root, cache)
    x = edited.built.children["x"]
    store = CheckStore(cache, edited.profile, edited.built)
    decl, inside = MinWall(on=edited.built.part.base), MinWall(on=x.part)
    assert store.key(x, decl, [decl]) not in (None, key) and store.key(x, inside, [inside]) == own
    alone = CheckStore(cache, edited.profile)
    assert alone.key(x, decl, [decl]) is None
    assert alone.uncached == [("machine.x: min_wall on machine.base", "it names a part outside the tree being checked")]


NAMED_ABOVE = """\
from aicad import Assembly, Box, Part, mm, no_interference
from aicad.kits import mech


class Block(Part):
    side = 10

    def build(self):
        self.body = Box(self.side * mm, 10 * mm, 10 * mm)


class Pulley(Block):
    side = {side}


class Pump(Assembly):
    def build(self):
        self.foot = Block()
        self.lid = Block().at(0 * mm, 0 * mm, 20 * mm)
        self.stroke = mech.Slide(self.lid, along="+z", range=(0 * mm, 5 * mm))

    def checks(self):
        yield no_interference(self.foot, self.lid)


class Bay(Assembly):
    def build(self):
        self.pump = Pump()


class Engine(Assembly):
    def build(self):
        self.bay = Bay().at(60 * mm, 0 * mm, 0 * mm)
        self.pulley = Pulley().at(0 * mm, 60 * mm, 0 * mm)
        self.cycle = mech.Slide(self.pulley, along="+x", range=(0 * mm, 5 * mm))
        mech.tie(self.bay.pump.stroke, to=self.cycle, ratio=1)


__main_part__ = Engine
"""


def test_an_assembly_naming_a_part_two_owners_up_replays_until_that_part_changes(tmp_path):
    """#19: the engine's cooling circuit has a pump tied to the engine's cycle, and an export's build order was
    measured again by every later `--only build_order`."""
    (tmp_path / "parts").mkdir()
    (tmp_path / "project.toml").write_text("[project]\n")

    def stats(side, only):  # a cache of its own each time, as a process has: what replays is on disk
        (tmp_path / "parts" / "engine.py").write_text(NAMED_ABOVE.format(side=side))
        result = build_file("parts/engine.py", root=tmp_path, cache=BuildCache(tmp_path / "cache"), only=only)
        assert result.checks and all(c.passed for c in result.checks), str(result)
        return result.check_cache

    check = "engine.bay.pump: no_interference(foot, lid)"
    assert check in stats(10, None)["misses"]
    assert stats(10, ("no_interference",))["hits"] == [check]
    assert stats(12, ("no_interference",))["misses"] == [check]


def test_no_check_reads_an_assemblys_meetings():
    """The subtree digest leaves `Built.meetings` out (a meeting's rule is the user's code, run while evaluating):
    sound only while no check reads them. A check module that starts to must key them in `check_cache`."""
    import aicad

    src = Path(aicad.__file__).parent
    readers = ("meetings", "meeting_result", "meeting_shape", "meeting_region", "meeting_records")
    allowed = {"kernel/boolean.py", "kernel/evaluate.py", "kernel/lint.py", "kernel/measure_expr.py", "_build.py",
               "tree.py", "replies.py", "check_cache.py", "core/boolean.py", "core/part.py", "core/graph.py",
               # wood.checks reads its own kit joints' meetings: a kit's rule is aicad's code, and what it reads (the
               # two children's bodies and placements) is keyed in the subtree's digest
               "kits/wood/kernel/wood_checks.py"}
    found = [f"{path.relative_to(src)}: {word}" for path in sorted(src.rglob("*.py"))
             if path.relative_to(src).as_posix() not in allowed
             for word in readers if f".{word}" in path.read_text() or f"{word}(" in path.read_text()]
    assert found == []


def test_a_shape_has_no_canonical_form():
    from OCP.gp import gp_Pnt

    with pytest.raises(check_cache.CheckUnkeyable):
        _canon(gp_Pnt(0, 0, 0), _Context(None))


# --- the key's parts ----------------------------------------------------------------------------------------------


def test_catalogue_items_are_keyed_by_value():
    ctx = _Context(None)
    a = ScrewFits(screw=M3, length=10 * mm, source="x.py:1")
    assert _canon(a, ctx) == _canon(ScrewFits(screw=M3, length=10 * mm, source="x.py:1"), _Context(None))
    assert _canon(a, _Context(None)) != _canon(ScrewFits(screw=M4, length=10 * mm, source="x.py:1"), _Context(None))
    nudged = dataclasses.replace(M3, d=M3.d + 0.01 * mm)
    assert _canon(a, _Context(None)) != _canon(ScrewFits(screw=nudged, length=10 * mm, source="x.py:1"),
                                               _Context(None))


def test_a_source_line_is_left_out_of_the_key_and_listed():
    a, b = _Context(None), _Context(None)
    assert _canon(MinWall(source="x.py:1"), a) == _canon(MinWall(source="x.py:2"), b) != \
        _canon(MinWall(source=None), _Context(None))
    assert (a.lines, b.lines) == (["x.py:1"], ["x.py:2"])


def test_the_siblings_a_check_reads_are_keyed():
    narrow, wide, plain = MinWall(on="a"), MinWall(on="b"), MinWall()
    assert plain.depends_on([plain, narrow, wide]) == [narrow, wide]
    mate = ThreadsMate(screw="s", nut="n")
    from aicad.checks import NoInterference

    assert NoInterference().depends_on([mate, plain]) == [mate]


def test_shared_and_cyclic_values_are_keyed():
    loop: list = []
    loop.append(loop)
    one = _canon([loop, loop], _Context(None))
    assert one == ["list", [["list", [["seen", 1]]], ["seen", 1]]]


def test_an_entry_whose_project_file_changed_is_a_miss(tmp_path):
    import hashlib

    from aicad.checks import PASS, CheckResult

    data = tmp_path.resolve() / "data.txt"
    data.write_text("1")
    reads = [[str(tmp_path.resolve()), str(data), hashlib.sha256(b"1").hexdigest()]]
    entry = dump_check(CheckResult("c", "p", PASS, "ok", measured=3 * mm), reads)
    assert load_check(entry)[0].measured == 3 * mm
    data.write_text("2")
    assert load_check(entry) is None
    assert load_check(b"not json") is None
    assert load_check(json.dumps({"check_format": 0}).encode()) is None


# --- the property -------------------------------------------------------------------------------------------------


def _budget(n: int) -> int:
    """`n` examples under the `ci` profile (each builds the machine several times); the profile's own under `fuzz`."""
    return n if settings.default.max_examples <= 25 else settings.default.max_examples


EDITS = st.one_of(
    st.tuples(st.just("pad"), st.integers(0, 2)),
    st.tuples(st.just("rail"), st.sampled_from([50, 60, 70])),
    st.tuples(st.just("car"), st.sampled_from([8, 10, 12])),
    st.tuples(st.just("screw"), st.sampled_from(["M3", "M4"])),
    st.tuples(st.just("wall"), st.sampled_from([0.8, 1.2, 3.5])),
    st.tuples(st.just("narrow"), st.booleans()),
    st.tuples(st.just("plate"), st.sampled_from([3, 4, 13])),
    st.tuples(st.just("travel"), st.sampled_from([20, 30, 45])),
    st.tuples(st.just("lift"), st.sampled_from([-3, 0, 1])),
    st.tuples(st.just("y_at"), st.sampled_from([8, 30])),
    st.tuples(st.just("gap"), st.sampled_from([1, 2, 7])),
    st.tuples(st.just("reach"), st.sampled_from([0, 10, 15])),
    st.tuples(st.just("min_wall"), st.sampled_from([1.0, 1.2, 4.5])),
)


@settings(max_examples=_budget(12), deadline=None)
@given(edits=st.lists(st.lists(EDITS, min_size=1, max_size=2), min_size=1, max_size=3))
def test_a_random_edit_never_replays_a_stale_result(edits):
    """Edits (one to two changes at a time: a shape, a placement, a motion, a hole's screw, a check's argument, a
    sibling check a check reads, a profile field, lines shifted) to a machine built with one cache, each build held
    to a build of the same files with no cache: the same results, field by field, whichever checks replayed. Values
    chosen so some checks fail (a wall thinner than asked, a plate up into the car, the two axes crossing)."""
    with tempfile.TemporaryDirectory() as tmp:
        root = Path(tmp) / "machine"
        state = dict(START)
        _write(root, state)
        _build(root, BuildCache.for_root(root))
        for step in edits:
            state.update(dict(step))
            _write(root, state)
            cached = _build(root, BuildCache.for_root(root))  # a new process's: the entries read back from disk
            assert _results(cached) == _results(_build(root)), (step, textwrap.shorten(str(cached), 400))


def test_a_part_patterns_key_does_not_grow_with_its_instances():
    """#303: each instance's path was written out, in every key that held the pattern: 4,000 pegs took 41s to check."""
    from aicad import Assembly, Box, Part, build

    class Peg(Part):
        def build(self):
            self.body = Box(2 * mm, 2 * mm, 2 * mm)

    class Pegs(Assembly):
        count = 3

        def build(self):
            self.pegs = Peg().at_each([(5 * k * mm, 0 * mm, 0 * mm) for k in range(self.count)])

    def key(cls):
        top = build(cls(), checks=False).built.part
        return json.dumps(_canon(top.pegs, _Context(top)))

    three, ten = key(Pegs), key(type("Pegs", (Pegs,), {"count": 10}))
    assert three != ten and len(ten) <= len(three) + 1  # how many there are, and no more

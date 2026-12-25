"""M6c's narrower check keys (spec 2026-10-24-aicad-m6c-scale-design.md §5, `aicad.check_cache`'s **Narrowed**):
`no_interference`, `fits` and `gap` are keyed on their operands' subtrees, not their checking part's whole subtree.

On a copy of the 300-part fixture (`tests/fixtures/machine_scale`), an edit to one part class re-measures only the
interference checks over a part it changed, and the rest replay; moving an operand, or an edit inside an
operand's subtree (a carriage's block), re-measures the checks over it. The property at the end edits random
leaves of a small pattern assembly (an exported part, a jointed part fitted inside another, a gap between ports) and
holds every cached build to an uncached one. `ci` profile in the suite; `--hypothesis-profile=fuzz` for more."""
import shutil
import tempfile
from collections import OrderedDict
from pathlib import Path

import pytest
from hypothesis import strategies as st

from aicad.cache import BuildCache
from aicad.check_cache import _class_attrs, _Context
from aicad.project import build_file

FIXTURE = Path(__file__).resolve().parent / "fixtures" / "machine_scale"
SOURCE = (FIXTURE / "parts" / "machine_scale.py").read_text()

ROOT = "machine_scale: "
SCREWS = ROOT + "no_interference(base_screws, base_screws)"
WASHERS = ROOT + "no_interference(base_screws, base_washers)"
CARRIAGES = ROOT + "no_interference(carriages, carriages)"
NUTS = ROOT + "no_interference(brackets, bracket_nuts)"
SPACERS = ROOT + "no_interference(spacers, brackets)"
RAILS = ROOT + "no_interference(rail_a, rail_b)"
INTERFERENCE = {SCREWS, WASHERS, CARRIAGES, NUTS, SPACERS, RAILS}


def _results(result) -> list:
    """Every field of every check result, as a reply compares them."""
    return [[c.name, c.path, c.status, c.message, repr(c.measured), repr(c.expected), c.source, c.code, c.location,
             list(c.marks), c.local_location, c.warns, [str(p) for p in c.ports],
             [[i.name, repr(i.value), i.provenance, i.source] for i in c.inputs]] for c in result.checks]


def _ran(result) -> tuple[set, set]:
    """`(replayed, measured)`: the checks the build's check cache replayed and stored, by `"<part>: <label>"`."""
    stats = result.check_cache
    return set(stats["hits"]), set(stats["misses"])


def _scale(root: Path, cache=None):
    """Every build from this one line: the line that calls `build_file` is where the root part was made, which a
    result may name, so it is keyed (`CheckStore._key`'s `made`)."""
    return build_file("parts/machine_scale.py", root=root, cache=cache)


@pytest.fixture(scope="module")
def scale(tmp_path_factory):
    """`edit(old, new)`: the fixture's copy (one path, so its keys hold) rewritten with `old` replaced by `new` and
    built with a copy of the cache its unedited build filled; the result is held to an uncached build of the same
    files."""
    root = tmp_path_factory.mktemp("m6c_keys") / "machine_scale"
    shutil.copytree(FIXTURE, root)
    target = root / "parts" / "machine_scale.py"
    seed = BuildCache(None)
    first = _scale(root, seed)
    assert first.ok, str(first)

    def edit(old: str, new: str):
        assert SOURCE.count(old) == 1, old
        target.write_text(SOURCE.replace(old, new))
        cache = BuildCache(None)
        cache._memory, cache._memory_bytes = OrderedDict(seed._memory), seed._memory_bytes
        try:
            cached, fresh = _scale(root, cache), _scale(root)
        finally:
            target.write_text(SOURCE)
        assert _results(cached) == _results(fresh)
        assert not [u for u in cached.check_cache["uncached"] if u[0] in INTERFERENCE], cached.check_cache
        return cached

    return edit


def test_reading_a_class_s_annotations_leaves_its_key_as_it_was():
    """Python writes an empty `__annotations__` into a class with none when it is first read, in one process and not
    in another: a check worker that read them would find another tree than the build it works for."""
    class Plain:
        width = 3

    class Noted:
        width: int = 3

    before = _class_attrs(Plain, _Context(None))
    assert Plain.__annotations__ == {} and "__annotations__" in vars(Plain)
    assert _class_attrs(Plain, _Context(None)) == before
    assert "__annotations__" in [name for name, _ in _class_attrs(Noted, _Context(None))]


def test_a_panel_edit_replays_every_interference_check(scale):
    """The side panels are in no interference check: before M6c each re-measured, keyed on the root's subtree."""
    replayed, measured = _ran(scale("Box(300 * mm, 3 * mm, 200 * mm)", "Box(300 * mm, 3 * mm, 210 * mm)"))
    assert INTERFERENCE <= replayed
    assert not measured & INTERFERENCE


def test_a_bracket_edit_remeasures_only_the_checks_over_brackets(scale):
    replayed, measured = _ran(scale("self.foot = Box(40 * mm, 40 * mm, 5 * mm)",
                                    "self.foot = Box(40 * mm, 40 * mm, 6 * mm)"))
    assert measured & INTERFERENCE == {NUTS, SPACERS}
    assert INTERFERENCE - {NUTS, SPACERS} <= replayed


def test_moving_an_operand_remeasures_the_check_over_it(scale):
    replayed, measured = _ran(scale("Rail().at(0 * mm, 180 * mm, 100 * mm)", "Rail().at(0 * mm, 181 * mm, 100 * mm)"))
    assert measured & INTERFERENCE == {RAILS}
    assert INTERFERENCE - {RAILS} <= replayed


def test_an_edit_inside_an_operands_subtree_remeasures_the_check_over_it(scale):
    """A carriage's block (each carriage is a sub-assembly of a block and four screws): only the carriages' check."""
    replayed, measured = _ran(scale("self.body = Box(60 * mm, 44 * mm, 24 * mm)",
                                    "self.body = Box(62 * mm, 44 * mm, 24 * mm)"))
    assert measured & INTERFERENCE == {CARRIAGES}
    assert INTERFERENCE - {CARRIAGES} <= replayed


# --- the property: a replayed narrowed result is a fresh measurement ------------------------------------------------

MODEL = """\
from aicad import Assembly, Box, Cut, Datum, Part, fits, gap, joint, mm, no_interference


class Peg(Part):
    def build(self):
        self.body = Box({peg} * mm, {peg} * mm, 6 * mm)
        self.port("bottom", self.body.bottom)
        self.port("top", self.body.top)


class Tray(Part):
    def build(self):
        self.body = Box({tray} * mm, 30 * mm, {tray_h} * mm)
        self.port("top", self.body.top)


class Cap(Part):
    def build(self):
        self.body = Box(10 * mm, 10 * mm, {cap_h} * mm)
        self.port("bottom", self.body.bottom)


class Block(Part):
    def build(self):
        self.body = Box(20 * mm, 20 * mm, {block_h} * mm)


class Pin(Part):
    def build(self):
        self.body = Box(8 * mm, 8 * mm, 30 * mm)


class Row(Assembly):
    def build(self):
        self.peg = Peg().at({row_x} * mm, 0 * mm, 0 * mm)
        self.spare = Peg().at(-30 * mm, 0 * mm, 0 * mm)
        self.port("peg", self.peg)


class Bench(Assembly):
    def build(self):
        self.tray = Tray()
        self.pegs = Peg().at_each([({p0} * mm, 0 * mm, 4 * mm), ({p1} * mm, 0 * mm, 4 * mm), ({p2} * mm, 0 * mm, 4 * mm)])
        self.lone = Peg().at({lone_x} * mm, {lone_y} * mm, {lone_z} * mm)
        self.row = Row().at(0 * mm, {row_y} * mm, 4 * mm)
        self.cap = Cap()
        joint(self.tray.top, self.cap.bottom, offset=({cap_u} * mm, 0 * mm, 0 * mm))
        self.block = Block().at(-70 * mm, 40 * mm, 0 * mm)
        self.pin = Pin().at({pin_x} * mm, 40 * mm, 0 * mm)
        self.pocket = Cut(self.block, by=self.pin)
        self.roof = Cap().at(-70 * mm, 40 * mm, 30 * mm)
        self.port("tray_top", self.tray.top)  # the bench's own port, forwarding the tray's face
        self.level = Datum.offset(self.tray.top, {level} * mm)  # the bench's own datum, off the tray's face
        self.port("lvl", self.level)

    def checks(self):
        yield no_interference(self.pegs, self.pegs)
        yield no_interference(self.pegs, self.lone)
        yield no_interference(self.row.peg, self.lone)
        yield no_interference(self.cap, self.lone, allow={allow} * mm**3)
        yield fits(self.cap, inside=self.tray)
        yield gap(self.lone.bottom, self.tray.top, at_least=0.5 * mm)
        yield gap(self.lone.top, self.cap.bottom, at_most=40 * mm)
        yield gap(self.tray_top, self.lone.bottom, at_least=0.5 * mm)
        yield gap(self.pocket.faces, self.roof.bottom, at_least=10 * mm)
        yield gap(self.level, self.lone.bottom, at_least=0.5 * mm)
        yield gap(self.lvl, self.cap.bottom, at_most=1 * mm)


__main_part__ = Bench
"""

START = {"peg": 6, "tray": 80, "cap_h": 5, "row_x": 0, "p0": -20, "p1": 0, "p2": 20, "lone_x": 30, "lone_y": 10,
         "lone_z": 4, "row_y": 20, "cap_u": 0, "allow": 0, "block_h": 10, "pin_x": -70, "level": 1, "tray_h": 4}
EDITS = st.one_of(
    st.tuples(st.just("peg"), st.sampled_from([4, 6, 9])),
    st.tuples(st.just("tray"), st.sampled_from([60, 80, 100])),
    st.tuples(st.just("cap_h"), st.sampled_from([3, 5, 8])),
    st.tuples(st.just("row_x"), st.sampled_from([0, 25, 30])),
    st.tuples(st.sampled_from(["p0", "p1", "p2"]), st.sampled_from([-25, -20, -3, 0, 3, 20, 25])),
    st.tuples(st.sampled_from(["lone_x", "lone_y"]), st.sampled_from([0, 10, 20, 30])),
    st.tuples(st.just("lone_z"), st.sampled_from([4, 5, 12])),
    st.tuples(st.just("row_y"), st.sampled_from([10, 20])),
    st.tuples(st.just("cap_u"), st.sampled_from([-40, 0, 25])),
    st.tuples(st.just("allow"), st.sampled_from([0, 50])),
    st.tuples(st.just("block_h"), st.sampled_from([6, 10, 25])),
    st.tuples(st.just("pin_x"), st.sampled_from([-74, -70, -62])),
    st.tuples(st.just("level"), st.sampled_from([0, 1, 3])),
    st.tuples(st.just("tray_h"), st.sampled_from([3, 4, 6])),
)


def _write(root: Path, state: dict) -> None:
    (root / "parts").mkdir(parents=True, exist_ok=True)
    (root / "parts" / "bench.py").write_text(MODEL.format(**state))
    (root / "project.toml").write_text('[project]\nprocess = "fdm"\n')


def _bench(root: Path, cache=None):
    """Every build from this one line (`_scale`)."""
    return build_file("parts/bench.py", root=root, cache=cache)


def test_the_bench_keys_every_check_narrowed():
    """The bench's checks are all stored (none falls back to measured-every-build), and the exported peg's move
    re-measures only the checks over it, and the two gaps from the bench's own datum (its frame is read off the
    tray, so they keep the wide key: the review's case_datum and case_datumport)."""
    with tempfile.TemporaryDirectory() as tmp:
        root, cache = Path(tmp) / "bench", BuildCache(None)
        _write(root, START)
        first = _bench(root, cache)
        assert first.check_cache is None or first.check_cache["uncached"] == []
        _write(root, {**START, "row_x": 25})
        cached = _bench(root, cache)
        assert _results(cached) == _results(_bench(root))
        replayed, measured = _ran(cached)
        assert cached.check_cache["uncached"] == []
        assert measured == {"bench: no_interference(row.peg, lone)", "bench: gap(level, lone.bottom)",
                            "bench: gap(bench.lvl, cap.bottom)"}
        assert len(replayed) == 8


# --- gap ends of the checking part's own that resolve into a child (Task 5 review) -------------------------------

ENDS = """\
from aicad import Assembly, Box, Cut, Datum, Part, gap, mm


class Plate(Part):
    def build(self):
        self.body = Box(20 * mm, 20 * mm, {h} * mm)
        self.port("top", self.body.top)


class Pin(Part):
    def build(self):
        self.body = Box(10 * mm, 10 * mm, 30 * mm)


class Lid(Part):
    def build(self):
        self.body = Box(20 * mm, 20 * mm, 2 * mm)
        self.port("bottom", self.body.bottom)


class Spare(Part):
    def build(self):
        self.body = Box({spare} * mm, 5 * mm, 5 * mm)


class Holder(Assembly):
    def build(self):
        self.plate = Plate()
        self.pin = Pin().at({px} * mm, 0 * mm, 0 * mm)
        self.lid = Lid().at(0 * mm, 0 * mm, 30 * mm)
        self.spare = Spare().at(100 * mm, 0 * mm, 0 * mm)
        self.pocket = Cut(self.plate, by=self.pin)
        self.port("plate_top", self.plate.top)
        self.level = Datum.offset(self.plate.top, 1 * mm)
        self.port("lvl", self.level)

    def checks(self):
        yield {check}


__main_part__ = Holder
"""
END_START = {"h": 5, "px": 0, "spare": 5}


def _holder(root: Path, cache=None):
    """Every build from this one line (`_scale`)."""
    return build_file("parts/holder.py", root=root, cache=cache)


@pytest.mark.parametrize("check, narrowed", [
    ("gap(self.plate_top, self.lid.bottom, at_least=10 * mm)", True),  # a port forwarding the plate's face
    ("gap(self.pocket.faces, self.lid.bottom, at_least=10 * mm)", True),  # its own Cut's faces, on the plate
    ("gap(self.level, self.lid.bottom, at_least=10 * mm)", False),  # its own datum, off the plate's face
    ("gap(self.lvl, self.lid.bottom, at_least=10 * mm)", False),  # the same datum, as its own datum port
], ids=["forwarded-port", "cut-faces", "datum", "datum-port"])
def test_a_gap_end_of_the_checking_parts_own_reads_the_child_it_resolves_into(check, narrowed):
    """Each end is the holder's own yet measured on the plate: editing the plate (or the pin that cuts it)
    re-measures the gap, and the result is a fresh measurement. A spare part's edit replays the face ends; the datum
    ends, whose frame is evaluated from the holder's tree, keep the wide key and re-measure."""
    label = "holder: " + check.split(", at_least")[0].replace("self.", "").replace("plate_top", "holder.plate_top") \
        .replace("lvl", "holder.lvl") + ")"
    with tempfile.TemporaryDirectory() as tmp:
        root, cache = Path(tmp) / "holder", BuildCache(None)
        state = dict(END_START)

        def write(**changes):
            state.update(changes)
            (root / "parts").mkdir(parents=True, exist_ok=True)
            (root / "parts" / "holder.py").write_text(ENDS.format(check=check, **state))
            (root / "project.toml").write_text('[project]\nprocess = "fdm"\n')

        write()
        first = _holder(root, cache)
        assert first.check_cache is None or first.check_cache["uncached"] == []
        for changes, remeasured in (({"h": 25}, True), ({"px": 5}, True), ({"spare": 7}, not narrowed)):
            write(**changes)
            cached = _holder(root, cache)
            assert _results(cached) == _results(_holder(root)), changes
            replayed, measured = _ran(cached)
            assert (measured, replayed) == (({label}, set()) if remeasured else (set(), {label})), changes


# --- #262: a machine posed another way replays its sub-assemblies' checks -------------------------------------------

POSED = """\
from aicad import Assembly, Box, Datum, Part, deg, gap, max_overhang, mm, mm3, no_interference


class Bar(Part):
    def build(self):
        self.body = Box(30 * mm, 10 * mm, 10 * mm)


class Head(Assembly):
    def build(self):
        self.a = Bar()
        self.b = Bar().at(28 * mm, 1 * mm, 2 * mm, turn=7 * deg)
        self.c = Bar().at(0 * mm, 15 * mm, 0 * mm)

    def checks(self):
        yield no_interference(self.a, self.b, allow=500 * mm3)
        yield no_interference(self.a, self.b, name="clash")
        yield no_interference(self.a, self.c)
        yield gap(self.a.body.back, self.c.body.front, at_least=1 * mm)
        yield max_overhang(45 * deg)


class Machine(Assembly):
    def build(self):
        self.base = Bar()
        self.pivot = Datum.frame(at=(5 * mm, 0 * mm, 60 * mm), normal=(0.6, 0.0, 0.8))
        self.head = Head().on(self.pivot, turn=TURN * deg)

    def checks(self):
        yield no_interference(self.base, self.head)


__main_part__ = Machine
"""


def test_a_pose_replays_what_its_sub_assemblies_checks_read_of_themselves(tmp_path):
    """Two poses of the standing fan measured its guards against its rotor again, 1,026s of checks (#262): each part's
    world placement was in the key. The head's own checks replay as it turns, their points carried with it, and equal
    fresh ones; the machine's check over the head, and one that reads the world, are measured."""
    root = tmp_path / "posed"
    (root / "parts").mkdir(parents=True)
    (root / "project.toml").write_text('[project]\nprocess = "fdm"\n')

    def build(turn, cache=None):
        (root / "parts" / "machine.py").write_text(POSED.replace("TURN", str(turn)))
        return build_file("parts/machine.py", root=root, cache=cache)

    cache = BuildCache(None)
    first = build(0, cache)
    turned, fresh = build(35, cache), build(35)
    replayed, measured = _ran(turned)
    head = "machine.head: "
    assert {head + c for c in ("no_interference(a, b)", "clash", "no_interference(a, c)")} <= replayed, turned.check_cache
    assert any("gap(" in c for c in replayed) and any("max_overhang" in c for c in measured), turned.check_cache
    assert "machine: no_interference(base, head)" in measured
    clash, = (c for c in first.checks if c.name == "clash")
    for got, want in zip(turned.checks, fresh.checks, strict=True):
        assert (got.name, got.status, got.message) == (want.name, want.status, want.message)
        for a, b in zip([got.location, *got.marks], [want.location, *want.marks], strict=True):
            assert a == b if b is None else a == pytest.approx(b, abs=1e-9), got.name
        if got.name == "clash":
            assert got.marks and got.location != pytest.approx(clash.location, abs=1.0)  # it moved with the head

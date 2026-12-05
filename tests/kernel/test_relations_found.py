"""Relations resolved and found on a built tree (W1, relations spec §4, `aicad.kernel.related`): a threaded end
(an `aicad.fastener` `Screw`, modelled or not, a part's `Thread`) coaxial in a tapped hole or a nut of its own thread
is a found `thread` relation, with its engaged span and the hole instance; a wrong thread or an axis 0.3mm off is
none; a declared relation (`relate()`, `threads_mate`) wins over a found one; the mech kit's finder relates a round in
a `BearingShell`'s bore (`turns`, `fit="bearing"`); a declared press resolves its shared rounds. Fuzzed: the found
relations are invariant under a rigid move of the whole tree and the order its parts are declared in."""
import math

from hypothesis import given
from hypothesis import strategies as st
from OCP.gp import gp_Ax1, gp_Dir, gp_Pnt, gp_Trsf, gp_Vec

from aicad import Assembly, Box, Cylinder, Holes, Part, Thread, hole, mm, relate, thread, threads_mate, xyz
from aicad.cache import BuildCache
from aicad.check_run import CheckRun, running
from aicad.core.graph import FeatureInstance
from aicad.kernel.evaluate import evaluate
from aicad.kernel.measure import _declare
from aicad.kernel.measure.base import aicad_errors_only
from aicad.kernel.related import between, of_kind, relations
from aicad.kits import mech
from aicad.parts.fastener_parts import Nut, Screw

M6 = thread.metric("M6")
M6_FINE = thread.metric("M6x0.75")
XS = (-15, -5, 5, 15)


class Block(Part):
    """A 12mm block, four M6 holes tapped 10mm deep in its top (z = 12) at x = -15, -5, 5, 15."""

    process = "cnc"
    material = "steel"
    tap = M6

    def build(self):
        self.body = Box(40 * mm, 20 * mm, 12 * mm)
        self.taps = Holes(hole.tapped(self.tap), 10 * mm, at=[xyz(x=x * mm, y=0 * mm) for x in XS]).through(
            self.body.top)


class FineBlock(Block):
    tap = M6_FINE


class Plug(Part):
    """A screw plug: a head and an M6 `Thread` 8mm long along its +z."""

    process = "cnc"
    material = "steel"

    def build(self):
        self.head = Cylinder(5 * mm, 3 * mm).at(0 * mm, 0 * mm, -3 * mm)
        self.thread = Thread(M6, 8 * mm)


def _screw(x: float, modelled: bool = False) -> Screw:
    """An M6x16 socket screw, its head on the block's top, its shank down into the hole at `x`."""
    return Screw("ISO 4762 M6", 16 * mm, thread=modelled).at(x * mm, 0 * mm, 12 * mm, axis="-z")


def _assembly(build, checks=None):
    attrs = {"build": build}
    if checks is not None:
        attrs["checks"] = checks
    return evaluate(type("Subject", (Assembly,), attrs)())


def _threads(built) -> list:
    return of_kind(built, "thread")


def test_a_screw_in_tapped_holes_found_modelled_or_not_with_its_hole_and_span():
    def build(self):
        self.block = Block()
        self.plain = _screw(-5)
        self.made = _screw(15, modelled=True)

    built = _assembly(build)
    plain, made = _threads(built)
    for r, screw, number in ((plain, built.part.plain, 1), (made, built.part.made, 3)):
        e = r.thread
        assert r.found and r.relation.a is screw and r.relation.b is built.part.block.taps
        assert r.a is screw and r.b is built.part.block
        assert e.hole == (built.part.block.taps, None, number) and e.threaded is screw
        assert abs(abs(e.axis[2]) - 1) < 1e-9 and abs(e.point[2] - 12) < 1e-6
        lo, hi = screw.thread_span()
        assert abs(e.start - lo) < 1e-6 and abs(e.end - min(hi, 10.0)) < 1e-6  # clipped to the 10mm tapped
        assert e.tapped == 10.0 and e.spec.pitch.value == 1.0
    assert not plain.thread.modelled and made.thread.modelled


def test_a_wrong_pitch_or_an_axis_0_3mm_off_is_none():
    def wrong(self):
        self.block = FineBlock()
        self.screw = _screw(-5)

    def off(self):
        self.block = Block()
        self.screw = _screw(-5.3)

    assert _threads(_assembly(wrong)) == [] and _threads(_assembly(off)) == []


def test_a_plug_with_a_thread_feature_found():
    def build(self):
        self.block = Block()
        self.plug = Plug().at(5 * mm, 0 * mm, 12 * mm, axis="-z")

    [r] = _threads(_assembly(build))
    assert r.relation.a is r.a.thread and r.thread.modelled and r.thread.hole[2] == 2
    assert abs(r.thread.length - 8.0) < 1e-6


def test_a_nut_on_a_screw_found_over_its_thread():
    def build(self):
        self.screw = Screw("ISO 4762 M6", 30 * mm).at(0 * mm, 0 * mm, 0 * mm)
        self.nut = Nut("ISO 4032 M6").at(0 * mm, 0 * mm, 20 * mm)

    built = _assembly(build)
    [r] = _threads(built)
    nut = built.part.nut
    assert r.relation.a is built.part.screw and r.relation.b is nut and r.thread.hole is None
    assert abs(r.thread.length - nut.spec.m.value) < 1e-6 and between(built, nut, built.part.screw) == [r]


def test_four_tapped_holes_with_screws_in_two():
    def build(self):
        self.block = Block()
        self.a = _screw(-15)
        self.b = _screw(5)

    built = _assembly(build)
    assert sorted(r.thread.hole[2] for r in _threads(built)) == [0, 2]
    assert [r.thread.hole[2] for r in between(built, built.part.b, built.part.block)] == [2]


def test_a_declared_relation_wins_over_a_found_one():
    def build(self):
        self.block = Block()
        self.screw = _screw(-5)
        self.other = _screw(5)
        relate(self.screw, self.block.taps, "thread")

    built = _assembly(build)
    mine = between(built, built.part.screw, built.part.block)
    assert len(mine) == 1 and not mine[0].found and mine[0].relation._how == "relate()"
    assert mine[0].thread is not None and mine[0].thread.hole[2] == 1  # resolved as a found one would be
    assert [r.found for r in between(built, built.part.other, built.part.block)] == [True]


def test_threads_mate_declares_its_pair_in_a_run():
    """Inside a check run, once the assembly's checks() is declared, its threads_mate is the pair's relation, the
    found one left out; outside a run (no checks() read again: user code) the pair is found."""
    def build(self):
        self.block = Block()
        self.plug = Plug().at(-15 * mm, 0 * mm, 12 * mm, axis="-z")

    def checks(self):
        yield threads_mate(self.plug.thread, self.block.taps)

    built = _assembly(build, checks)
    [found] = _threads(built)
    assert found.found
    with running(CheckRun()):
        assert _threads(built) == [found]  # not declared yet in this run
        _declare(built, aicad_errors_only)
        [r] = _threads(built)
        assert not r.found and r.relation._how == "threads_mate()" and r.thread.hole[2] == 0
        assert _threads(built) == [r]  # made once
    assert _threads(built) == [found]


def test_a_pattern_instance_end():
    def build(self):
        self.block = Block()
        self.screw = _screw(-15)
        relate(self.screw, self.block.taps, "thread")

    [r] = _threads(_assembly(build))
    assert not isinstance(r.relation.b, FeatureInstance)  # four `at` holes: one Holes, its instance by number


def test_a_journal_in_a_bearing_shell_turns_in_it():
    spec = mech.BearingShellSpec(30 * mm, 12 * mm, 2 * mm)

    def build(self):
        self.shell = mech.BearingShell(spec)
        self.journal = Journal().at(0 * mm, 0 * mm, -5 * mm)
        self.allow("parts-overlap", reason="a journal in its shell")

    built = _assembly(build)
    [r] = of_kind(built, "turns")
    assert r.found and r.relation.fit == "bearing" and r.relation.b is built.part.shell.ports["bore"]
    assert r.a is built.part.journal and r.rounds and abs(r.rounds[0].ra - 14.98) < 1e-6
    assert abs(r.rounds[0].rb - 15.0) < 1e-6


class Journal(Part):
    process = "cnc"
    material = "steel"

    def build(self):
        self.body = Cylinder(14.98 * mm, 25 * mm)


class Bush(Part):
    process = "cnc"
    material = "steel"

    def build(self):
        self.body = Cylinder(10 * mm, 10 * mm)
        self.bore = Holes(6 * mm).through(self.body.top)


class Pin(Part):
    process = "cnc"
    material = "steel"

    def build(self):
        self.body = Cylinder(3 * mm, 20 * mm).at(0 * mm, 0 * mm, -5 * mm)


def test_a_declared_press_carries_its_shared_round():
    def build(self):
        self.bush = Bush()
        self.pin = Pin()
        relate(self.pin, self.bush, "press")

    [r] = of_kind(_assembly(build), "press")
    [round_] = r.rounds
    assert abs(round_.ra - 3) < 1e-6 and abs(round_.rb - 3) < 1e-6 and abs((round_.hi - round_.lo) - 10) < 1e-6


# --- fuzz: a rigid move of the whole tree, the order its parts are declared in --------------------------------------

_CACHE = BuildCache()
PARTS = ("block", "a", "b", "plug")


def _ordered(order):
    def build(self):
        for name in order:
            if name == "block":
                self.block = Block()
            elif name == "plug":
                self.plug = Plug().at(15 * mm, 0 * mm, 12 * mm, axis="-z")
            else:
                setattr(self, name, _screw(-15 if name == "a" else -5, modelled=name == "b"))

    return evaluate(type("Ordered", (Assembly,), {"build": build})(), _CACHE)


def _signature(built) -> list:
    out = []
    for r in relations(built):
        e = r.thread
        out.append((r.kind, r.a.name, r.b.name, e.hole[2], round(e.start, 6), round(e.end, 6)))
    return sorted(out)


@given(order=st.permutations(PARTS), move=st.tuples(*[st.floats(-500, 500)] * 3),
       axis=st.tuples(*[st.floats(-1, 1)] * 3).filter(lambda v: sum(c * c for c in v) > 0.01),
       angle=st.floats(-math.pi, math.pi))
def test_fuzz_found_threads_invariant_under_a_rigid_move_and_declaration_order(order, move, axis, angle):
    built = _ordered(order)
    expected = [("thread", "a", "block", 0, 0.0, 10.0), ("thread", "b", "block", 1, 2.5, 10.0),
                ("thread", "plug", "block", 3, 0.0, 8.0)]
    assert _signature(built) == expected
    trsf = gp_Trsf()
    trsf.SetRotation(gp_Ax1(gp_Pnt(0, 0, 0), gp_Dir(*axis)), angle)
    shift = gp_Trsf()
    shift.SetTranslation(gp_Vec(*move))
    moved = built.moved(shift.Multiplied(trsf))
    assert _signature(moved) == expected
    for r in relations(moved):
        e = r.thread
        mouth = r.node_b.to_world(r.node_b.to_local(e.point))
        assert all(abs(p - q) < 1e-6 for p, q in zip(mouth, e.point))


class ThroughNut(Part):
    """A 20mm block tapped M6 through, from its top (z = 20)."""

    process = "cnc"
    material = "steel"

    def build(self):
        self.body = Box(20 * mm, 20 * mm, 20 * mm)
        self.tapped = Holes(hole.tapped(M6)).through(self.body.top)


def test_a_through_tapped_hole_is_as_long_as_its_material():
    def build(self):
        self.nut = ThroughNut()
        self.screw = Screw("ISO 4762 M6", 30 * mm).at(0 * mm, 0 * mm, 20 * mm, axis="-z")

    [r] = _threads(_assembly(build))
    assert abs(r.thread.tapped - 20.0) < 1e-6 and abs(r.thread.end - 20.0) < 1e-6


class TwoSizes(Part):
    """A 12mm block, an M6 hole at x = -10 and an M5 at x = 10, each tapped 10mm deep in its top."""

    process = "cnc"
    material = "steel"

    def build(self):
        self.body = Box(40 * mm, 20 * mm, 12 * mm)
        self.m6 = Holes(hole.tapped(M6), 10 * mm, at=[xyz(x=-10 * mm, y=0 * mm)]).through(self.body.top)
        self.m5 = Holes(hole.tapped(thread.metric("M5")), 10 * mm, at=[xyz(x=10 * mm, y=0 * mm)]).through(
            self.body.top)


def test_a_declared_thread_read_first_keeps_the_found_ones_of_other_sizes():
    """Resolving a declared M6 relation reads the M6 tapped ends only: the M5 screw's found relation still is."""
    def build(self):
        self.block = TwoSizes()
        self.a = Screw("ISO 4762 M6", 10 * mm).at(-10 * mm, 0 * mm, 14 * mm, axis="-z")
        self.b = Screw("ISO 4762 M5", 10 * mm).at(10 * mm, 0 * mm, 14 * mm, axis="-z")
        relate(self.a, self.block, "thread")

    built = _assembly(build)
    got = {(r.a.name, r.found, r.thread is not None) for r in _threads(built)}
    assert got == {("a", False, True), ("b", True, True)}


def _flipped(z: float, axis: str | None, style: str = "ISO 4032 M6"):
    def build(self):
        self.screw = Screw("ISO 4762 M6", 30 * mm).at(0 * mm, 0 * mm, 0 * mm)  # its tip at z = 30, along +z
        self.nut = Nut(style).at(0 * mm, 0 * mm, z * mm, **({} if axis is None else {"axis": axis}))

    return _threads(_assembly(build))


def test_a_nut_turned_over_is_entered_from_the_screws_side():
    """A hex nut either way up: its mouth the face the screw comes in by, its far face the other (the same nut 25..30.2
    up or turned over reads the same); a cap nut only by its open end."""
    for z, axis in ((25.0, None), (30.2, "-z")):
        [r] = _flipped(z, axis)
        e = r.thread
        assert abs(e.point[2] - 25.0) < 1e-6 and e.axis[2] > 0.999, (z, axis, e.point, e.axis)
        assert abs(e.tapped - 5.2) < 1e-6 and abs(e.reach - 5.0) < 1e-6 and abs(e.length - 5.0) < 1e-6
    assert len(_flipped(20.0, None, "DIN 1587 M6")) == 1  # a cap nut open to the screw (its bearing face at 20)
    assert _flipped(36.0, "-z", "DIN 1587 M6") == []  # its dome toward the screw: no thread entered


def test_a_screw_a_fraction_of_a_pitch_into_a_nut_is_found_one_touching_it_is_not():
    def make(z):
        def build(self):
            self.screw = Screw("ISO 4762 M6", 30 * mm).at(0 * mm, 0 * mm, 0 * mm)
            self.nut = Nut("ISO 4032 M6").at(0 * mm, 0 * mm, z * mm)
        return _threads(_assembly(build))

    [r] = make(29.5)  # its tip 0.5mm into the nut: under a pitch
    assert abs(r.thread.length - 0.5) < 1e-6
    assert make(30.0) == []  # its tip on the nut's face: nothing engaged


class Counterbored(Part):
    """A 20mm block tapped M6 through from its top (z = 20), a 12mm counterbore 6mm deep over its mouth, and an 8mm
    cross hole along x at z = 10 through the thread."""

    process = "cnc"
    material = "steel"

    def build(self):
        self.body = Box(20 * mm, 20 * mm, 20 * mm)
        self.tapped = Holes(hole.tapped(M6)).through(self.body.top)
        self.cb = Holes(12 * mm, 6 * mm).through(self.body.top)
        self.cross = Holes(3 * mm, at=[xyz(y=0 * mm, z=10 * mm)]).through(self.body.face("+x"))


def test_a_through_tapped_length_from_a_counterbore_across_a_cross_hole():
    """The tapped length runs from the counterbore's floor to the far face, a cross hole through the thread bridged."""
    def build(self):
        self.block = Counterbored()
        self.screw = Screw("ISO 4762 M6", 30 * mm).at(0 * mm, 0 * mm, 22 * mm, axis="-z")

    [r] = _threads(_assembly(build))
    e = r.thread
    assert abs(e.point[2] - 14.0) < 1e-6 and abs(e.tapped - 14.0) < 1e-6, (e.point, e.tapped)


def test_a_sub_assemblys_relations_are_its_roots_below_it():
    """A sub-assembly's node reads the root's relations, those between two parts below it, found once."""
    class Inner(Assembly):
        def build(self):
            self.block = Block()
            self.screw = _screw(-5)

    def build(self):
        self.inner = Inner()
        self.other = Block().at(0 * mm, 50 * mm, 0 * mm)
        self.loose = Screw("ISO 4762 M6", 16 * mm).at(5 * mm, 50 * mm, 12 * mm, axis="-z")

    built = _assembly(build)
    root = relations(built)
    inner = built.children["inner"]
    mine = relations(inner)
    assert len(root) == 2 and len(mine) == 1 and mine[0] in root
    assert "_relation_finder" not in vars(inner)  # never found again

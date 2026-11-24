"""A span against another stop's part (W1 fix batch 6, fix batch 5's concern 1): `turns` left the parts any of a
cable's stops sit on out of that whole cable's sweep, and cables_ok's clear reads them only against the spans whose
own stops sit on them (or as built, where they never move apart from the span). So a span against another stop's part
that moves apart from it was read by neither: a carriage holding a cable's junction ran its skirt through the same
cable's still span along the base, and every check passed. Now `turns` leaves a stop's parts out per span, exactly as
clear reads them: a span skips the parts its own two stops sit on (`parts.cable_checks.sits_on`), and another stop's
part only where it never moves apart from the span (clear reads that as built: a cable lying along it passes).

The rig: a CF9_4X05 (5.5mm) from a junction on a carriage, down to a clip on the base and along the base to a
ferrule's terminal; the carriage slides along x over the base, its skirt reaching down to 1mm over the base, across
the cable's way along it."""
import pytest

from aicad import Assembly, Box, Datum, Part, build, joint, mm
from aicad.kits import mech
from aicad.parts import FERRULE_05, JST_VH, Cable, cables_ok
from tests.helpers import swept_in_full

build = swept_in_full(build)  # check levels: these tests mean the certified sweep

R = 2.75  # the CF9_4X05's radius


class Base(Part):
    """600 x 200 x 10, its top at z 0; a clip `c` at x 200 (n -x) and a ferrule's terminal `t` at x -250 (n +x), each
    d/2 over the top: the cable lies along it from one to the other."""

    process = "none"
    material = "aluminium_6061"

    def build(self):
        self.body = Box(600 * mm, 200 * mm, 10 * mm).at(0 * mm, 0 * mm, -10 * mm)
        self.c_frame = Datum.frame(at=(200 * mm, 0 * mm, R * mm), normal="-x")
        self.port("c", self.c_frame)
        self.t_frame = Datum.frame(at=(-250 * mm, 0 * mm, R * mm), normal="+x")
        self.port("t", self.t_frame, hardware=FERRULE_05)


class Carriage(Part):
    """A plate 100mm up (60 x 120 x 10), a junction `j` 5mm over its +x edge (n +x); with `skirt`, a 10mm skirt across
    y from the plate down to 1mm over the base (through the cable's way along it)."""

    process = "none"
    material = "aluminium_6061"
    skirt = True

    def build(self):
        self.plate = Box(60 * mm, 120 * mm, 10 * mm).at(0 * mm, 0 * mm, 100 * mm)
        if self.skirt:
            self.skirt_body = Box(10 * mm, 120 * mm, 99 * mm).at(0 * mm, 0 * mm, 1 * mm)
        self.j_frame = Datum.frame(at=(30 * mm, 0 * mm, 115 * mm), normal="+x")
        self.port("j", self.j_frame, hardware=JST_VH)
        self.s_frame = Datum.frame(at=(0 * mm, 0 * mm, 100 * mm), normal="-z")
        self.port("s", self.s_frame)


class Plain(Carriage):
    skirt = False


class Skirt(Part):
    """The skirt as a part of its own, jointed under the carriage's plate (`top` to the carriage's `s`)."""

    process = "none"
    material = "aluminium_6061"

    def build(self):
        self.body = Box(10 * mm, 120 * mm, 99 * mm).at(0 * mm, 0 * mm, -99 * mm)
        self.top_frame = Datum.frame(at=(0 * mm, 0 * mm, 0 * mm), normal="+z")
        self.port("top", self.top_frame)


class Rig(Assembly):
    """The carriage at x 100 (+ its slide's position), sliding over -250 to 50mm."""

    carriage_kind = Carriage

    def build(self):
        self.base = Base()
        self.carriage = self.carriage_kind().at(100 * mm, 0 * mm, 0 * mm)
        self.slide = mech.Slide(self.carriage, along="+x", range=(-250 * mm, 50 * mm), at=0 * mm)
        # W2 Task 8: its 450mm span along the base is this rig's test of seats, not of spacing: its limit stated
        self.cable = Cable("CF9_4X05", ends=(self.carriage.j, self.base.t), via=[self.base.c], span=500 * mm)

    def checks(self):
        yield mech.turns_ok(self, self.slide)
        yield from cables_ok(self, by=[self.slide])


class JointedRig(Assembly):
    """The skirt a part of its own, jointed under the carriage and carried by its slide: the junction sits on it too
    (fix batch 5's `sits_on`: the parts jointed to a stop's part that the same motions move)."""

    def build(self):
        self.base = Base()
        self.carriage = Plain().at(100 * mm, 0 * mm, 0 * mm)
        self.skirt = Skirt()
        joint(self.carriage.s, self.skirt.top)
        self.slide = mech.Slide(self.carriage, along="+x", range=(-250 * mm, 50 * mm), at=0 * mm,
                                carried=[self.skirt])
        # W2 Task 8: its 450mm span along the base is this rig's test of seats, not of spacing: its limit stated
        self.cable = Cable("CF9_4X05", ends=(self.carriage.j, self.base.t), via=[self.base.c], span=500 * mm)

    def checks(self):
        yield mech.turns_ok(self, self.slide)
        yield from cables_ok(self, by=[self.slide])


class Tower(Part):
    """A block 1mm over the base at x -260 holding the terminal `t` 5mm off its +x face (n +x)."""

    process = "none"
    material = "aluminium_6061"

    def build(self):
        self.body = Box(10 * mm, 40 * mm, 20 * mm).at(-260 * mm, 0 * mm, 1 * mm)
        self.t_frame = Datum.frame(at=(-250 * mm, 0 * mm, R * mm), normal="+x")
        self.port("t", self.t_frame, hardware=FERRULE_05)


class BoxRig(Assembly):
    """Two slides: the carriage along x, the tower holding the terminal along y. Both bend the cable, so its pair with
    the carriage is proved over the whole box of the two (`kernel.measure._cable_box`), not on lines."""

    carriage_kind = Carriage

    def build(self):
        self.base = Base()
        self.carriage = self.carriage_kind().at(100 * mm, 0 * mm, 0 * mm)
        self.tower = Tower()
        self.sx = mech.Slide(self.carriage, along="+x", range=(-250 * mm, 50 * mm), at=0 * mm)
        self.sy = mech.Slide(self.tower, along="+y", range=(-20 * mm, 20 * mm), at=0 * mm)
        # W2 Task 8: its 450mm span along the base is this rig's test of seats, not of spacing: its limit stated
        self.cable = Cable("CF9_4X05", ends=(self.carriage.j, self.tower.t), via=[self.base.c], span=500 * mm)

    def checks(self):
        yield mech.turns_ok(self, [self.sx, self.sy])
        yield from cables_ok(self, by=[self.sx, self.sy])


def _checks(rig):
    found = {c.name: c for c in build(rig).checks}
    return next(c for n, c in found.items() if n.startswith("turns")), found


@pytest.mark.parametrize("rig", [Rig, JointedRig], ids=["own-part", "jointed-part"])
def test_a_stops_part_running_through_another_span_of_the_cable_fails_turns(rig):
    """Fix batch 5's concern 1 (`w1-fix5-probes/gap_other_stop.py`): the carriage holds the junction, and its skirt
    (its own body, or a part jointed to it that its slide carries) runs through the cable's still span along the base.
    The skirt is a part the junction sits on, but not one the base span's stops (the clip and the terminal) sit on:
    clear never reads that span against it, so turns sweeps them, and fails where they meet."""
    turns, checks = _checks(rig())
    assert not turns.passed, turns.message
    hit = "rig.carriage" if rig is Rig else "jointed_rig.skirt"
    assert "cable" in turns.message and hit in turns.message and "touch or overlap" in turns.message, turns.message
    assert "route its span 1 (base.c to base.t)" in turns.message, turns.message  # the base span, not the junction's
    # the cable is re-solved at every step: no passenger left out of carried= (the rides hint is a still part's)
    assert "does not move" not in turns.message, turns.message
    assert checks["cables_ok(cable): seated"].passed, checks["cables_ok(cable): seated"].message


def test_a_stops_part_running_through_another_span_fails_turns_over_a_box_of_two_slides():
    """The same pair proved over the box of two slides that both bend the cable (`_cable_box`, which reads the cable
    span by span): the base span, from the clip to the tower's terminal, against the carriage's skirt."""
    turns, _ = _checks(BoxRig())
    assert not turns.passed, turns.message
    assert "box_rig.cable" in turns.message and "box_rig.carriage" in turns.message, turns.message


@pytest.mark.parametrize("rig", [Rig, BoxRig], ids=["one-slide", "box"])
def test_a_span_is_still_never_swept_against_the_parts_its_own_stops_sit_on(rig):
    """The control: without the skirt, nothing reaches the base span, and the junction's span, leaving the carriage's
    edge, is not swept against the carriage (its stop sits on it: clear reads it, less its first d/2 there), nor the
    base span against the base it lies on: turns and every cables_ok rule pass."""
    class Clear(rig):
        carriage_kind = Plain

    turns, checks = _checks(Clear())
    assert turns.passed, turns.message
    failed = [f"{n}: {c.message}" for n, c in checks.items() if not c.passed]
    assert not failed, failed


class Wall(Part):
    """A 10mm wall standing on the base, its inner face at x -200 (y -80 to 80, 200 tall); a clip `w` on that face
    150mm up, d/2 off it (n -z: the cable drops down the face)."""

    process = "none"
    material = "aluminium_6061"

    def build(self):
        self.body = Box(10 * mm, 160 * mm, 200 * mm).at(-205 * mm, 0 * mm, 0 * mm)
        self.w_frame = Datum.frame(at=(-200 * mm + R * mm, 40 * mm, 150 * mm), normal="-z")
        self.port("w", self.w_frame)


class Floor(Part):
    """The base: 600 x 400 x 10, its top at z 0; a clip `b` at the wall's foot (n -y: the cable turns along the base)
    and a ferrule's terminal `t` 150mm on (n +y), each d/2 off the wall's face and over the top."""

    process = "none"
    material = "aluminium_6061"

    def build(self):
        self.body = Box(600 * mm, 400 * mm, 10 * mm).at(0 * mm, 0 * mm, -10 * mm)
        self.b_frame = Datum.frame(at=(-200 * mm + R * mm, 0 * mm, R * mm), normal="-y")
        self.port("b", self.b_frame)
        self.t_frame = Datum.frame(at=(-200 * mm + R * mm, -150 * mm, R * mm), normal="+y")
        self.port("t", self.t_frame, hardware=FERRULE_05)


class Gantry(Part):
    """A plate 230mm up, over the wall, its junction `j` 5mm over its -x edge (n -x: the cable goes on toward the
    wall)."""

    process = "none"
    material = "aluminium_6061"

    def build(self):
        self.plate = Box(60 * mm, 60 * mm, 10 * mm).at(0 * mm, 40 * mm, 230 * mm)
        self.j_frame = Datum.frame(at=(-30 * mm, 40 * mm, 245 * mm), normal="-x")
        self.port("j", self.j_frame, hardware=JST_VH)


class WallRig(Assembly):
    """The router's spindle cable in small: from a junction on a gantry that slides along x, over to a clip on the
    wall, down the wall's face to a clip on the base at its foot, and along the base beside the wall to a terminal.
    The last span lies along the wall's face, d/2 off it, from the clip at its foot on: the wall is the clip `w`'s
    part, but none of that span's stops sits on it."""

    def build(self):
        self.floor = Floor()
        self.wall = Wall()
        self.gantry = Gantry().at(-50 * mm, 0 * mm, 0 * mm)
        self.slide = mech.Slide(self.gantry, along="+x", range=(-60 * mm, 60 * mm), at=0 * mm)
        self.cable = Cable("CF9_4X05", ends=(self.gantry.j, self.floor.t), via=[self.wall.w, self.floor.b])

    def checks(self):
        yield mech.turns_ok(self, self.slide)
        yield from cables_ok(self, by=[self.slide])


def test_a_span_lying_along_another_stops_part_that_never_moves_apart_from_it_is_clears():
    """The router's spindle cable runs from its clip on the base along the left upright's inner face, d/2 off it: the
    upright is its clip's part up the face (left.sp_top), not a stop's part of that span. Both are still, so clear reads
    them as built, and a cable lying on a face passes; turns leaves them to clear (it reads a touch as a clash), as it
    leaves out the parts the span's own stops sit on. The gantry's span, which moves apart from the wall and the base,
    is still swept against them."""
    turns, checks = _checks(WallRig())
    assert turns.passed, turns.message
    failed = [f"{n}: {c.message}" for n, c in checks.items() if not c.passed]
    assert not failed, failed


def test_the_spans_clear_reads_are_the_ones_turns_leaves_out():
    """`_Bands.cleared` on the wall rig, span by span (0: j to w, 1: w to b, 2: b to t): the wall is w's part (spans 0
    and 1) and never moves apart from span 2 (both still); the base is b's and t's (spans 1 and 2), and moves apart
    from span 0 (its junction rides the gantry); the gantry is j's (span 0) and moves apart from the others."""
    from aicad import evaluate
    from aicad.kernel.measure import _Bands, _step_moves
    from aicad.kits.mech.checks import _sits_on

    rig = WallRig()
    node = evaluate(rig)
    sweep = mech.turns_ok(rig, rig.slide)
    bands = _Bands(node, sweep)
    moves = _step_moves(node, sweep, sweep.steps[0][1])
    name = "cable"
    assert {p.name for p in _sits_on(rig.cable, rig)} == set()  # no part every span has a stop on, and no chain
    assert bands.cleared(name, rig.wall, moves, ("step", 0)) == {0, 1, 2}
    assert bands.cleared(name, rig.floor, moves, ("step", 0)) == {1, 2}
    assert bands.cleared(name, rig.gantry, moves, ("step", 0)) == {0}

"""reach in G2b (spec §4): at= several positions together; a screw driven into a pilot, an insert or a nut trap is
reached (a tapped hole as a pilot is); a Holes with no screw is refused naming the fix."""
import pytest

from aicad import M3, M3_HEATSET, Assembly, Box, Holes, Part, build, hole, mm, reach, xyz
from aicad.checks import Moved, Shift, combine
from aicad.core.graph import ModelError
from aicad.kits import mech
from tests.mech.test_belt_motion import Axis, R
from tests.helpers import swept_in_full

build = swept_in_full(build)  # check levels: these tests mean the whole approach


def test_two_positions_combine():
    class Unit:
        name = path = "car"

    car = Unit()
    a = Moved("car at 80mm", ((car, Shift((80.0, 0.0, 0.0))),))
    b = Moved("gantry at 50mm", ((car, Shift((0.0, 50.0, 0.0))),))
    both = combine([a, b])
    assert both.label == "car at 80mm and gantry at 50mm" and both.moves == ((car, Shift((80.0, 50.0, 0.0))),)


class Block(Part):
    """A 30 x 30 x 20 block, a hole of `spec` drilled down from its top at its middle."""

    process = "fdm"
    kind_ = "pilot"

    def build(self):
        self.body = Box(30 * mm, 30 * mm, 20 * mm)
        spec = {"pilot": hole.pilot(M3, "forming"), "insert": hole.insert(M3_HEATSET), "trap": hole.nut_trap(M3),
                "bore": hole.bore(8 * mm, fit="slide")}[self.kind_]
        self.holes = Holes(spec, at=[xyz(x=0 * mm, y=0 * mm)]).through(self.body.top)


class Roof(Part):
    def build(self):
        self.plate = Box(40 * mm, 40 * mm, 3 * mm).at(0 * mm, 0 * mm, 30 * mm)


class Floor(Part):
    def build(self):
        self.plate = Box(40 * mm, 40 * mm, 3 * mm).at(0 * mm, 0 * mm, -13 * mm)


class Stand(Assembly):
    kind_ = "pilot"
    roof = False
    floor = False

    def build(self):
        self.block = type("B", (Block,), {"kind_": self.kind_})()
        if self.roof:
            self.over = Roof()
        if self.floor:
            self.under = Floor()

    def checks(self):
        yield reach(self.block.holes)


@pytest.mark.parametrize("kind_", ["pilot", "insert"])
def test_a_screw_into_a_hole_is_reached_at_its_mouth(kind_):
    [ok] = [c for c in build(type("S", (Stand,), {"kind_": kind_})()).checks if c.name.startswith("reach")]
    assert ok.status == "pass", ok.message
    [blocked] = [c for c in build(type("S", (Stand,), {"kind_": kind_, "roof": True})()).checks
                 if c.name.startswith("reach")]
    assert blocked.status == "fail" and "over" in blocked.message, blocked.message


def test_a_nut_trap_is_reached_from_its_bores_far_end():
    [ok] = [c for c in build(type("S", (Stand,), {"kind_": "trap", "roof": True})()).checks
            if c.name.startswith("reach")]
    assert ok.status == "pass", ok.message  # the roof is over the nut's side: the screw comes from below
    [blocked] = [c for c in build(type("S", (Stand,), {"kind_": "trap", "floor": True})()).checks
                 if c.name.startswith("reach")]
    assert blocked.status == "fail" and "under" in blocked.message, blocked.message


def test_a_holes_with_no_screw_is_refused_naming_the_fix():
    [c] = [c for c in build(type("S", (Stand,), {"kind_": "bore"})()).checks if c.status == "fail"]
    assert "holds no screw" in c.message and "hole.pilot" in c.message, c.message


# --- a belt's band is re-solved at the position (spec §4): blocks or clears a key only where the clamps have gone ---

class Mount(Part):
    """A 10 x 10 x 3mm plate under the belt's top run (z -3 to 0), an M3 clearance hole facing up."""

    x = 140

    def build(self):
        self.plate = Box(10 * mm, 10 * mm, 3 * mm).at(self.x * mm, (R - 1) * mm, -3 * mm)
        self.screw = Holes(hole.clearance(M3), at=[xyz(x=self.x * mm, y=(R - 1) * mm)]).through(self.plate.top)


class Reached(Axis):
    """The belt axis of test_belt_motion (clamps at x 135 and 165, the top run open between them), a mount at `x`."""

    x = 140
    poses = ("built",)

    def build(self):
        super().build()
        self.mount = type("M", (Mount,), {"x": self.x})()

    def checks(self):
        slide = self.slide()
        for pose in self.poses:
            yield reach(self.mount.screw, at=None if pose == "built" else slide.to(100 * mm), name=pose)


def _reached(**attrs):
    result = build(type("R", (Reached,), attrs)())
    return {c.name: c for c in result.checks}


def test_a_belts_band_is_re_solved_at_the_position():
    """x 140 is in the top run's gap as built, under the carriage's clamps; with the carriage 100mm along it is under
    the run. Both ways round, the band blocks only where the clamps have gone."""
    got = _reached(x=140, poses=("built", "moved"))
    assert got["built"].status == "pass", got["built"].message
    assert got["moved"].status == "fail" and "by belt" in got["moved"].message, got["moved"].message
    # a band is not a passenger, and not drilled: no carried= hint, the fix moves the screw or the run
    assert "carried=" not in got["moved"].message and "moved off belt's run" in got["moved"].message
    got = _reached(x=250, poses=("built", "moved"))
    assert got["built"].status == "fail" and "by belt" in got["built"].message, got["built"].message
    assert got["moved"].status == "pass", got["moved"].message


def test_a_list_of_positions_re_solves_the_band_at_their_sum():
    class Both(Reached):
        def checks(self):
            slide = self.slide()
            nudge = mech.Slide(self.mount, along="+x", range=(0 * mm, 5 * mm))
            yield reach(self.mount.screw, at=[slide.to(100 * mm), nudge.to(5 * mm)], name="both")

    [c] = build(type("B", (Both,), {"x": 140})()).checks
    assert c.status == "fail" and "by belt" in c.message and "and" in c.message.split("blocked")[1], c.message


def test_a_tapped_hole_is_reached_as_a_pilot_is():
    class Tapped(Block):
        process = "cnc"

        def build(self):
            self.body = Box(30 * mm, 30 * mm, 20 * mm)
            self.holes = Holes(hole.tapped(M3), at=[xyz(x=0 * mm, y=0 * mm)]).through(self.body.top)

    class Stage(Assembly):
        def build(self):
            self.block = Tapped()
            self.over = Roof()

        def checks(self):
            yield reach(self.block.holes)

    [c] = [c for c in build(Stage()).checks if c.name.startswith("reach")]
    assert c.status == "fail" and "over" in c.message, c.message


def test_a_tapped_hole_of_a_bare_thread_holds_no_screw():
    from aicad import thread

    with pytest.raises(ModelError) as exc:
        reach(Holes(hole.tapped(thread.metric("M10"))))
    assert exc.value.code == "bad-check-args" and "holds no screw" in exc.value.message, exc.value.message


# --- the head seats on the part it clamps (review Important 1): a plate with its own clearance hole is not in the way

class Plate(Part):
    """A 40 x 40 x 3 plate on the block's top (z 20 to 23), a clearance hole over the block's hole unless `solid`."""

    solid = False

    def build(self):
        self.slab = Box(40 * mm, 40 * mm, 3 * mm).at(0 * mm, 0 * mm, 20 * mm)
        if not self.solid:
            self.holes = Holes(hole.clearance(M3), at=[xyz(x=0 * mm, y=0 * mm)]).through(self.slab.top)


class Clamped(Stand):
    plate = Plate

    def build(self):
        super().build()
        self.cover = self.plate()
        if self.top:
            self.roof_ = Roof()

    top = False


@pytest.mark.parametrize("kind_", ["pilot", "insert"])
def test_a_screw_through_a_plate_with_its_clearance_hole_is_reached(kind_):
    [c] = [c for c in build(type("S", (Clamped,), {"kind_": kind_})()).checks if c.name.startswith("reach")]
    assert c.status == "pass" and "head on cover" in c.message, c.message


def test_a_stack_of_two_plates_seats_the_head_on_the_last():
    class Top(Plate):
        def build(self):
            self.slab = Box(40 * mm, 40 * mm, 3 * mm).at(0 * mm, 0 * mm, 23 * mm)
            self.holes = Holes(hole.clearance(M3), at=[xyz(x=0 * mm, y=0 * mm)]).through(self.slab.top)

    class Two(Clamped):
        def build(self):
            super().build()
            self.cap = Top()

    [c] = [c for c in build(Two()).checks if c.name.startswith("reach")]
    assert c.status == "pass" and "head on cap" in c.message, c.message


def test_a_solid_plate_over_the_hole_still_blocks_the_key():
    [c] = [c for c in build(type("S", (Clamped,), {"plate": type("P", (Plate,), {"solid": True})})()).checks
           if c.name.startswith("reach")]
    assert c.status == "fail" and "cover" in c.message, c.message


def test_a_plate_that_stays_when_the_block_moves_is_not_the_seat():
    """At a position that carries the block away from the plate, the head is at the mouth again."""
    class Moving(Clamped):
        def checks(self):
            slide = mech.Slide(self.block, along="+x", range=(0 * mm, 60 * mm))
            yield reach(self.block.holes, at=slide.to(60 * mm), name="away")

    [c] = [c for c in build(Moving()).checks if c.name == "away"]
    assert c.status == "pass" and "head on" not in c.message, c.message


def test_a_blind_nut_trap_is_refused_where_it_is_declared():
    class Blind(Block):
        kind_ = "trap"

        def build(self):
            self.body = Box(30 * mm, 30 * mm, 20 * mm)
            self.holes = Holes(hole.nut_trap(M3), 12 * mm, at=[xyz(x=0 * mm, y=0 * mm)]).through(self.body.top)

    with pytest.raises(ModelError) as exc:
        reach(Blind().record().holes)
    assert exc.value.code == "bad-check-args" and "blind nut trap" in exc.value.message, exc.value.message


def test_a_belt_that_cannot_run_at_the_position_fails_the_reach_in_pose_words():
    """A position that takes a wrap where the belt cannot be routed fails the reach, in the position's words (not the
    stroke's)."""
    class Far(Reached):
        def checks(self):
            slide = mech.Slide(self.idler, along="+x", range=(-300 * mm, 0 * mm), at=0 * mm)
            yield reach(self.mount.screw, at=slide.to(-300 * mm), name="far")

    [c] = [c for c in build(type("F", (Far,), {"x": 140})()).checks if c.name == "far"]
    assert c.status == "fail" and "the stroke" not in c.message and "at idler at -300mm" in c.message, c.message


class Bought(Assembly):
    """A servo and a board on their own, reached by their hole-pattern ports (their docstrings say reach takes them)."""

    def build(self):
        from aicad.kits.cnc import Board
        from aicad.kits.mech import Servo

        self.servo = Servo("SG90")
        self.board = Board("eibotboard").at(100 * mm, 0 * mm, 0 * mm)

    def checks(self):
        yield reach(self.servo.tabs)
        yield reach([self.board.mounting])


def test_a_hole_pattern_port_of_screw_holes_is_reached_as_its_holes():
    """G2b final fixes (review T11): `reach(self.servo.tabs)` and `reach(self.board.mounting)` were refused though the
    parts' docstrings offer them; a pattern port whose Holes hold a screw is reached as those Holes."""
    result = build(Bought())
    reached = [c for c in result.checks if c.name.startswith("reach")]
    assert len(reached) == 2 and all(c.status == "pass" for c in reached), [(c.name, c.message) for c in
                                                                             result.checks]
    assert "tab_holes" in reached[0].name and "mounting_holes" in reached[1].name, [c.name for c in reached]

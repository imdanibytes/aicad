"""reach in G2b (spec §4): at= several positions together; a screw driven into a pilot, an insert or a nut trap is
reached (a tapped hole as a pilot is); a Holes with no screw is refused naming the fix."""
import pytest

from aicad import M3, M3_HEATSET, Assembly, Box, Holes, Part, build, hole, mm, reach, xyz
from aicad.checks import Moved, Shift, combine
from aicad.core.graph import ModelError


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

from tests.mech.test_belt_motion import Axis, R  # noqa: E402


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
    got = _reached(x=250, poses=("built", "moved"))
    assert got["built"].status == "fail" and "by belt" in got["built"].message, got["built"].message
    assert got["moved"].status == "pass", got["moved"].message


def test_a_list_of_positions_re_solves_the_band_at_their_sum():
    class Both(Reached):
        def checks(self):
            slide = self.slide()
            nudge = mech.Slide(self.mount, along="+x", range=(0 * mm, 5 * mm))
            yield reach(self.mount.screw, at=[slide.to(100 * mm), nudge.to(5 * mm)], name="both")

    from aicad.kits import mech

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

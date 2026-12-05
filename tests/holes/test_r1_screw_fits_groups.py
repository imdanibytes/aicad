"""screw_fits into several parts' holes (R1 batch 9, router after-probes a, b and c: "screw_fits cannot pair a hole
group with T-nuts"): a plate's four M5 down into four T-nuts in an extrusion's top slots, `into=` the T-nuts' part
pattern, a list of their Holes, or their `screws` ports, each screw paired with the hole on its axis. Before, every
one was refused (`into= takes a Holes ..., got <PartPattern ...>`, `got [<...Holes object at 0x...>, ...]`, `got port
...screws (a pattern port ...)`), and the probes split their patterns into one Holes per screw (a: 42 of them)."""
import pytest

from aicad import (M5, N, Assembly, Box, Holes, Part, Pose, build, deg, hole, mm, screw_fits, xyz)
from aicad.kits.cnc import Extrusion, TNut

HOLES = [(sx * 20, sy * 10) for sx in (-1, 1) for sy in (-1, 1)]  # over a 4040's two top slots (y ±10)


class Plate(Part):
    """A 60 x 40 x 6 6061 plate, four M5 counterbored through it at `HOLES`."""

    process = "cnc"
    material = "aluminium_6061"

    def build(self):
        self.slab = Box(60 * mm, 40 * mm, 6 * mm)
        self.screws = Holes(hole.clearance(M5), at=[xyz(x=x * mm, y=y * mm) for x, y in HOLES]).through(self.slab.top)


class Rack(Plate):
    """A plate with no hole a screw goes into."""


def frame(into: str, shift: float = 0.0, nut: str = "HNTT5-5", **kw):
    """A 4040 along x, its top at z 0, a T-nut under each of the plate's holes (the last `shift` mm along the slot),
    the plate on top; one screw_fits of four M5x12 into the nuts as `into` says."""

    class Frame(Assembly):
        def build(self):
            self.beam = Extrusion("HFS5-4040", length=200 * mm).at(-100 * mm, 0 * mm, -20 * mm, axis="+x")
            poses = [Pose(x * mm + (shift * mm if i == 3 else 0 * mm), y * mm, 0 * mm, 90 * deg)
                     for i, (x, y) in enumerate(HOLES)]
            self.nuts = TNut(nut).at_each(poses)
            self.plate = Plate().at(0 * mm, 0 * mm, 0 * mm)

        def checks(self):
            target = {"pattern": lambda: self.nuts,
                      "list": lambda: [n.thread for n in self.nuts],
                      "ports": lambda: [n.screws for n in self.nuts],
                      "three": lambda: [n.thread for n in self.nuts[:3]],
                      "rack": lambda: self.racks}[into]
            yield screw_fits(M5, 12 * mm, through=self.plate.screws, into=target(), **kw)

    return Frame()


def only(assembly):
    [c] = build(assembly).checks
    return c


@pytest.mark.parametrize("into", ["pattern", "list", "ports"])
def test_four_screws_pair_with_the_four_t_nuts_under_them(into):
    c = only(frame(into))
    assert c.passed and c.name == "screw_fits(M5x12)", c.message
    assert c.message.startswith("M5x12 engages 5.8mm of its 5.8mm thread"), c.message


def test_a_t_nut_off_its_screw_is_named():
    c = only(frame("list", shift=1.0))
    assert not c.passed, c.message
    # the nut that is off is the one to move: moving the plate would take the other three off their nuts
    assert c.message == ("frame.plate.screws hole 3 at xyz(x=20mm, y=10mm) is 1.00mm off-axis from frame.nuts[3].thread "
                         "(at most 0.2mm); move frame.nuts[3] by (-1, 0, 0)mm to line them up"), c.message


def test_a_screw_with_no_t_nut_is_named():
    # #64.5: the three nuts pair with the three holes over them; the fourth hole, with none, fails by name
    c = only(frame("three"))
    assert not c.passed
    assert c.message.startswith("frame.plate.screws hole 3 at xyz(x=20mm, y=10mm) has no into hole on its axis among the 3 "
                                "into holes of frame.nuts[0].thread to frame.nuts[2].thread, 3 Holes"), c.message


def test_a_metal_group_under_a_load_is_capacity_unknown():
    c = only(frame("pattern", load=200 * N))
    assert c.passed and c.warns == "capacity-unknown" and "each of 4 screws carries 50N" in c.message, c.message


def test_holes_of_two_kinds_are_refused_naming_both():
    class Mixed(Assembly):
        def build(self):
            self.beam = Extrusion("HFS5-4040", length=200 * mm).at(-100 * mm, 0 * mm, -20 * mm, axis="+x")
            self.a = TNut("HNTT5-5").at(-20 * mm, -10 * mm, 0 * mm, turn=90 * deg)
            self.b = TNut("HNTT6-5").at(-20 * mm, 10 * mm, 0 * mm, turn=90 * deg)
            self.plate = Plate()

        def checks(self):
            yield screw_fits(M5, 10 * mm, through=self.plate.screws, into=[self.a.thread, self.b.thread])

    c = only(Mixed())
    assert c.code == "bad-check-args" and "into= takes holes of one kind" in c.message, c.message
    assert "mixed.a.thread (hole.tapped(M5)), 6mm deep" in c.message and "mixed.b.thread" in c.message, c.message
    assert "one screw_fits per kind of hole" in c.message and "object at 0x" not in c.message, c.message


def test_a_pattern_of_parts_with_no_hole_for_a_screw_is_refused_naming_the_fix():
    class Racks(Assembly):
        def build(self):
            self.racks = Rack().at_each([Pose(0 * mm, 0 * mm, 0 * mm), Pose(0 * mm, 0 * mm, 10 * mm)])
            self.plate = Plate().at(0 * mm, 0 * mm, 20 * mm)

        def checks(self):
            yield screw_fits(M5, 10 * mm, through=self.plate.screws, into=self.racks)

    c = only(Racks())
    assert c.code == "bad-check-args", c.message
    assert c.message == ("screw_fits into=racks.racks: its parts have no Holes made from hole.insert or hole.pilot or "
                         "hole.tapped or hole.nut_trap or hole.clinch_thread: give the holes the screws go into, a Holes or a "
                         "list of them"), \
        c.message


def test_a_list_that_is_no_holes_is_refused_without_a_raw_repr():
    """Router after-probe b: `got [<aicad.core.features.Holes object at 0x...>, ...]`."""

    class Wrong(Assembly):
        def build(self):
            self.plate = Plate()
            self.other = Plate().at(0 * mm, 0 * mm, 6 * mm)

        def checks(self):
            yield screw_fits(M5, 10 * mm, through=self.plate.screws, into=[self.other.screws])

    c = only(Wrong())
    assert c.code == "bad-check-args" and "object at 0x" not in c.message, c.message
    assert "into= takes a Holes made from hole.insert or hole.pilot or hole.tapped or hole.nut_trap or hole.clinch_thread, a list of them, " \
           "or a pattern of parts each with one, got wrong.other.screws (hole.clearance(M5))" in c.message, c.message


def test_a_screw_too_long_for_a_t_nut_is_told_to_lift_its_head_not_deepen_the_hole():
    """Batch 10 (a batch 9 leftover): with no stock length fitting, the hint said to deepen the tapped hole, which in
    a T-nut runs to the slot's floor. An 8mm plate: M5x12 engages 4.0mm, M5x16 bottoms out 2mm."""

    class Thick(Part):
        process = "cnc"
        material = "aluminium_6061"

        def build(self):
            self.slab = Box(60 * mm, 40 * mm, 8 * mm)
            self.screws = Holes(hole.clearance(M5), at=[xyz(x=x * mm, y=y * mm) for x, y in HOLES]).through(
                self.slab.top)

    class Frame(Assembly):
        def build(self):
            self.beam = Extrusion("HFS5-4040", length=200 * mm).at(-100 * mm, 0 * mm, -20 * mm, axis="+x")
            self.nuts = TNut("HNTT5-5").at_each([Pose(x * mm, y * mm, 0 * mm, 90 * deg) for x, y in HOLES])
            self.plate = Thick()

        def checks(self):
            yield screw_fits(M5, 16 * mm, through=self.plate.screws, into=self.nuts)

    c = only(Frame())
    assert not c.passed, c.message
    assert ("M5x16 bottoms out 2mm in frame.nuts[0].thread, whose hole goes no deeper (a T-nut's ends at the slot's "
            "floor) — lift its head 2mm or more (a washer or spacer under it, or a thicker plate)") in c.message, \
        c.message
    assert "deepen" not in c.message, c.message

"""A pillow-block housing for a 608 bearing (8 x 22 x 7mm), milled from 6061.

A base plate with two slotted mounting holes, long in x so the block can be
squared to the shaft, and a boss rising out of it. The bearing sits in a
press-fit seat cut from the front of the boss; behind it a shoulder (a through
hole smaller than the outer ring but larger than the inner ring) locates it
and leaves the shaft and the inner race free."""
from aicad import BEARING_608, M5, Bearing, Bolt, Datum, Extrude, Length, Part, Pose, Sketch, build, check, clearance, deg, fit, mm


class PillowBlock(Part):
    bearing: Bearing = BEARING_608
    base_length: Length = 70 * mm  # x
    base_depth: Length = 30 * mm  # y, the boss's length and more
    base_thickness: Length = 8 * mm
    axis_height: Length = 22 * mm  # the shaft's axis above the base's underside
    boss_d: Length = 34 * mm
    block: Length = 14 * mm  # the boss's length along the shaft: the seat plus its shoulder
    shoulder_d: Length = 16 * mm  # through hole behind the seat
    screw: Bolt = M5
    slot_length: Length = 10 * mm
    slot_pitch: Length = 50 * mm  # between the slots' centres

    def build(self):
        self.base = Extrude(Sketch.rect(self.base_length, self.base_depth), self.base_thickness)
        # the boss is a U: its flat bottom inside the base, its top a semicircle about the shaft's axis
        r, h = self.boss_d / 2, self.axis_height
        self.boss_plane = Datum.frame(at=(0 * mm, -self.block / 2, self.base_thickness / 2), normal="+y")  # u -x, v +z
        profile = (Sketch.path((-r, 0 * mm)).line_to((r, 0 * mm)).line_to((r, h - self.base_thickness / 2))
                   .arc_to((-r, h - self.base_thickness / 2), through=(0 * mm, h - self.base_thickness / 2 + r))
                   .close())
        self.boss = Extrude(profile.on(self.boss_plane), self.block)
        # the bearing seat and its shoulder, cut from the boss's front face (y = -block / 2)
        self.axis = Datum.frame(at=(0 * mm, -self.block / 2, self.axis_height), normal="-y")
        seat_depth = self.bearing.width
        self.seat = Extrude(Sketch.circle(fit(self.bearing, "press") / 2).on(self.axis), seat_depth, cut=True)
        self.shoulder = Extrude(Sketch.circle(self.shoulder_d / 2).on(self.axis), self.block + 2 * mm, cut=True)
        # slotted mounting holes, long in x, either side of the boss
        slots = Sketch.slot(self.slot_length, clearance(self.screw)).on(self.base.end)
        pitch = self.slot_pitch / 2
        self.mount = Extrude(slots.at_each([Pose(-pitch, 0 * mm), Pose(pitch, 0 * mm)]),
                             self.base_thickness + 2 * mm, cut=True)
        self.port("foot", self.base.start)

    def checks(self):
        shoulder = self.block - self.bearing.width
        yield check("shoulder locates the bearing: smaller than its outer ring", self.shoulder_d < self.bearing.od)
        yield check("shoulder clears the inner ring", self.shoulder_d > self.bearing.bore + 4 * mm)
        yield check("shoulder at least 3mm of metal behind the seat", shoulder >= 3 * mm)
        yield check("wall around the seat at least 5mm", (self.boss_d - self.bearing.od) / 2 >= 5 * mm)
        yield check("slots clear the boss",
                    (self.slot_pitch - self.slot_length) / 2 > self.boss_d / 2)


if __name__ == "__main__":
    print(build(PillowBlock()))

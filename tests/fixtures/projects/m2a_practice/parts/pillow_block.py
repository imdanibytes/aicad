"""A pillow-block housing for a 608 bearing, CNC aluminium: a base with two
slotted mounting holes, and a boss with the bearing bore at a press fit
over a through hole for the shaft (Tier 2 practice, redone in M2a: the
mounting slots are one `Sketch.slot` cut, a pattern of two placed `.at_each()`)."""
from aicad import (
    BEARING_608, M4, Bearing, Bolt, Box, Cylinder, Extrude, Holes, Length, Part, Sketch, check, clearance, deg, fit,
    min_wall, mm,
)


class PillowBlock(Part):
    process = "cnc"
    material = "aluminium_6061"
    bearing: Bearing = BEARING_608
    base_width: Length = 60 * mm
    base_depth: Length = 34 * mm
    base_thickness: Length = 8 * mm
    boss_od: Length = 32 * mm
    shoulder: Length = 3 * mm
    shaft_clearance: Length = 10 * mm
    mount_bolt: Bolt = M4
    travel: Length = 6 * mm

    def build(self):
        self.base = Box(self.base_width, self.base_depth, self.base_thickness)
        self.boss = Cylinder(self.boss_od / 2, self.bearing.width + self.shoulder).on(self.base.top)
        self.bore = Holes(fit(self.bearing, "press"), self.bearing.width).through(self.boss.top)
        self.shaft_hole = Holes(self.shaft_clearance).through(self.base.bottom)
        d = clearance(self.mount_bolt)
        x = self.base_width / 2 - 7 * mm
        # the slots run across the base (y), so the block can be squared up on its bolts
        self.slots = Extrude(
            Sketch.slot(d + self.travel, d).on(self.base.top, turn=90 * deg).at_each([(-x, 0 * mm), (x, 0 * mm)]),
            cut=True,
        )

    # the two slots by the names the Task 3 practice test reads
    @property
    def left_slot(self):
        return self.slots[0]

    @property
    def right_slot(self):
        return self.slots[1]

    def checks(self):
        yield min_wall()
        yield check("boss is bigger than the bearing OD", self.boss_od > self.bearing.od)

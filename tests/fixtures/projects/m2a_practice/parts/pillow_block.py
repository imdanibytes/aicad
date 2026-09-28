"""A pillow-block housing for a 608 bearing, CNC aluminium: a base with two
slotted mounting holes, and a boss with the bearing bore at a press fit
over a through hole for the shaft (Tier 2 practice, redone in M2a: each
mounting slot is one `Sketch.slot` cut)."""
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
        self.left_slot = Extrude(
            Sketch.slot(d + self.travel, d).on(self.base.top, offset=(-x, 0 * mm), turn=90 * deg), cut=True,
        )
        self.right_slot = Extrude(
            Sketch.slot(d + self.travel, d).on(self.base.top, offset=(x, 0 * mm), turn=90 * deg), cut=True,
        )

    def checks(self):
        yield min_wall()
        yield check("boss is bigger than the bearing OD", self.boss_od > self.bearing.od)

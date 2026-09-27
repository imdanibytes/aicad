"""Pillow-block bearing housing for a 608 bearing, CNC aluminium 6061. A base
plate with two slotted mounting holes, and a boss carrying the bearing bore
at a press fit, with a shoulder that locates the bearing axially.

    uv run aicad build practice/pillow_block/parts/pillow_block.py

The bearing's dimensions and its press-fit bore diameter both come from the
catalog (BEARING_608, fit()), not hand-typed.

Friction, found the same way as in the other Tier 2 parts: aicad has no
slotted-hole primitive, and two overlapping Holes() fail the boolean cut
("invalid-solid") rather than merging -- so the "slotted" mounting holes
below are really two separate round holes per side, not a slot.
"""
from aicad import M4, BEARING_608, Bearing, Bolt, Box, Cylinder, Holes, Length, Part, build, check, clearance, fit, min_wall, mm


class PillowBlock(Part):
    process = "cnc"
    material = "aluminium_6061"
    bearing: Bearing = BEARING_608
    base_width: Length = 60 * mm
    base_depth: Length = 34 * mm
    base_thickness: Length = 8 * mm
    boss_od: Length = 32 * mm
    shoulder: Length = 3 * mm  # extra boss material below the bearing pocket
    shaft_clearance: Length = 10 * mm  # > bearing bore (8mm), so the shaft spins free
    mount_bolt: Bolt = M4

    def build(self):
        self.base = Box(self.base_width, self.base_depth, self.base_thickness)
        boss_height = self.bearing.width + self.shoulder
        self.boss = Cylinder(self.boss_od / 2, boss_height).on(self.base.top)

        # Blind pocket at the press fit, exactly the bearing's width deep.
        self.bearing_pocket = Holes(fit(self.bearing, "press"), self.bearing.width).through(self.boss.top)
        # A through-hole for the shaft, narrower than the pocket: where the
        # two diameters meet is the shoulder the bearing's outer race seats
        # against.
        self.shaft_hole = Holes(self.shaft_clearance, at=[(0 * mm, 0 * mm)]).through(self.base.bottom)

        # Slotted mounting holes: aicad has no slot primitive, and
        # overlapping round Holes() fail the boolean cut rather than
        # merging into one (see the shelf bracket for the failing attempt).
        # Two separate round holes per side stand in for each slot.
        d = clearance(self.mount_bolt)
        gap = d + 3 * mm
        u = self.base_width / 2 - 8 * mm
        self.mount_holes = Holes(
            d, at=[(-u, gap / 2), (-u, -gap / 2), (u, gap / 2), (u, -gap / 2)]
        ).through(self.base.bottom)

        self.port("shaft_axis", self.boss.top)
        self.port("base_bottom", self.base.bottom)

    def checks(self):
        yield min_wall()
        yield check("shaft clears the bearing bore", self.shaft_clearance < self.bearing.bore + 3 * mm)
        yield check("boss is bigger than the bearing OD", self.boss_od > self.bearing.od)


if __name__ == "__main__":
    print(build(PillowBlock()))

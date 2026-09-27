"""A wall hook: a back plate with two screw holes, and an arm ending in a
lip that catches whatever hangs on it. Printed on its side (back plate
against the bed edge-on) so the arm-to-plate joint is not layer-parallel.

Honest approximation: aicad's public API has no countersink/counterbore
feature and no sweep/loft, so the screw holes are plain cylindrical
through-holes (not countersunk) and the "curved" arm is modelled as two
straight box segments with a fillet at the bend, not a true curve."""
from aicad import Box, Fillet, Holes, Length, Part, build, check, min_wall, mm


class WallHook(Part):
    plate_width: Length = 30 * mm
    plate_height: Length = 60 * mm
    plate_thickness: Length = 5 * mm
    screw_hole_d: Length = 4.5 * mm  # #6 / M3.5 wood screw clearance
    screw_spacing: Length = 40 * mm  # centre to centre, vertical

    arm_thickness: Length = 6 * mm
    arm_width: Length = 16 * mm
    arm_reach: Length = 35 * mm  # how far the arm projects from the plate
    arm_rise: Length = 25 * mm  # height of the upright part of the arm above its base

    lip_length: Length = 12 * mm  # the upturned tip that catches the hung item

    def build(self):
        self.plate = Box(self.plate_width, self.plate_thickness, self.plate_height)
        self.holes = Holes(
            self.screw_hole_d,
            at=[(0 * mm, self.screw_spacing / 2), (0 * mm, -self.screw_spacing / 2)],
        ).through(self.plate.back)

        # The arm: a horizontal box projecting off the plate front, near the
        # top, then an upright box at its far end, then a short lip folded
        # back over the top (the part a hook actually catches on).
        self.arm_base = Box(self.arm_width, self.arm_reach, self.arm_thickness).on(
            self.plate.front, offset=(0 * mm, self.plate_height / 2 - self.arm_reach / 2 - 8 * mm)
        )
        self.arm_up = Box(self.arm_width, self.arm_thickness, self.arm_rise).on(
            self.arm_base.top, offset=(0 * mm, self.arm_reach / 2 - self.arm_thickness / 2)
        )
        self.bend = Fillet(3 * mm, edges_between=(self.arm_base.top, self.arm_up.front))
        self.lip = Box(self.arm_width, self.lip_length, self.arm_thickness).on(
            self.arm_up.top, offset=(0 * mm, -self.lip_length / 2 + self.arm_thickness / 2)
        )
        self.tip = Fillet(2 * mm, edges_between=(self.arm_up.front, self.lip.bottom))

    def checks(self):
        yield min_wall()
        yield check("arm clears the plate footprint sensibly", self.arm_reach > self.arm_thickness)


if __name__ == "__main__":
    print(build(WallHook()))

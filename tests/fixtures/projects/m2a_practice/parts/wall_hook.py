"""A wall hook, PETG: a plate screwed flat to the wall through two
countersunk holes, an arm standing out from it, and a lip at the arm's end
that catches what hangs on it (Tier 1 practice, redone in M2a: the
countersinks are a chamfer between the plate's face and the holes' wall)."""
from aicad import Box, Chamfer, Holes, Length, Part, check, min_wall, mm


class WallHook(Part):
    process = "fdm"
    material = "petg"
    plate_width: Length = 30 * mm
    plate_height: Length = 60 * mm
    plate_thickness: Length = 5 * mm
    screw_d: Length = 4.5 * mm
    sink: Length = 1.5 * mm  # the countersink, each side of the rim
    reach: Length = 30 * mm

    def build(self):
        # plate.bottom is against the wall; plate.top faces out, +y is up the wall
        self.plate = Box(self.plate_width, self.plate_height, self.plate_thickness)
        self.holes = Holes(self.screw_d, at=[(0 * mm, 18 * mm), (0 * mm, -20 * mm)]).through(self.plate.top)
        self.countersink = Chamfer(self.sink, edges_between=(self.plate.top, self.holes.wall))
        self.arm = Box(16 * mm, 6 * mm, self.reach).on(self.plate.top, offset=(0 * mm, -5 * mm))
        self.lip = Box(16 * mm, 12 * mm, 6 * mm).on(self.arm.top, offset=(0 * mm, 3 * mm))

    def checks(self):
        yield min_wall()
        yield check("the arm reaches past the screw heads", self.reach > 10 * mm)

"""The addressing page's snippets, each in a part that builds clean (D1 Task 8, spec §5)."""
from aicad import M3, M3_HEATSET, Assembly, Box, Cylinder, Datum, Holes, Part, Pose, hole, mm, screw_fits, xyz


class Base(Part):
    """A 40 x 20 x 10mm base; a pedestal across its top splits that face in two, so its nut traps are drilled from
    a datum frame on the face's plane."""

    process = "fdm"

    def build(self):
        self.block = Box(40 * mm, 20 * mm, 10 * mm)
        self.pedestal = Box(6 * mm, 20 * mm, 6 * mm).on(self.block.top)
        self.top_plane = Datum.frame(at=(0 * mm, 0 * mm, 10 * mm), normal="+z")
        self.left_trap = Holes(hole.nut_trap(M3), at=[xyz(x=-12 * mm, y=0 * mm)]).through(self.top_plane)
        self.right_trap = Holes(hole.nut_trap(M3), at=[xyz(x=12 * mm, y=0 * mm)]).through(self.top_plane)
        self.mark = Holes(1 * mm, 1 * mm).through(self.pedestal.face("+x"))
        self.port("seat", self.top_plane)


class Pad(Part):
    """A 12 x 20 x 3mm pad, an M3 clearance hole at its centre."""

    process = "fdm"

    def build(self):
        self.slab = Box(12 * mm, 20 * mm, 3 * mm)
        self.screw = Holes(hole.clearance(M3)).through(self.slab.top)


class Joined(Assembly):
    def build(self):
        self.base = Base()
        self.pads = Pad().at_each([Pose(-12 * mm, 0 * mm, 10 * mm), Pose(12 * mm, 0 * mm, 10 * mm)])

    def checks(self):
        yield screw_fits(M3, 10 * mm, through=self.pads[0].screw, into=self.base.left_trap)
        yield screw_fits(M3, 10 * mm, through=self.pads[1].screw, into=self.base.right_trap)


class Plate(Part):
    """Two bosses placed on a face by xyz poses (no z), an insert in each: a pattern's faces each take (u, v)."""

    process = "fdm"

    def build(self):
        self.plate = Box(50 * mm, 30 * mm, 4 * mm)
        self.bosses = Cylinder(4 * mm, 6 * mm).on(self.plate.top).at_each([xyz(x=-15 * mm, y=0 * mm), xyz(x=15 * mm, y=0 * mm)])
        self.inserts = Holes(hole.insert(M3_HEATSET)).through(self.bosses.top)

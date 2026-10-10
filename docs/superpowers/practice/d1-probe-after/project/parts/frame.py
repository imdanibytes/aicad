"""The stage's frame (PETG, printed upright on its foot): a 130 x 120 x 8mm foot holding the rods' lower ends (the
left rod pressed, the right one sliding: one fixed, one floating) and the lead screw's free end in a loose guide, four
M3 holes down to the base plate's nut traps (the front pair 72mm in front of the axis, clear of the carriage's clamp;
the back pair 12mm short of the spine's face), and a 100 x 10 x 175mm spine at the back carrying the motor plate on
two heat-set inserts; on its back face four 3mm stubs (the control board's standoffs, pilots for M3x8) and two
heat-set inserts for the cover's screws."""
from aicad import M3, M3_HEATSET, Box, Chamfer, Cylinder, Datum, Holes, Part, hole, min_wall, mm, xyz

ROD_X = 26 * mm
SPINE_Y = 35 * mm  # the spine's centre line: its front face at y = 30, its back face at y = 40
FOOT_X = 58 * mm
PLATE_Z = 175 * mm  # the motor plate's underside, the spine's top
BOARD_Z = 100 * mm  # the control board's centre up the spine's back
BOARD_HOLES = [(sx * 17 * mm, sz * 12 * mm) for sx in (-1, 1) for sz in (-1, 1)]  # the board's M3 holes (assumed)
FOOT = [xyz(x=sx * FOOT_X, y=y * mm) for sx in (-1, 1) for y in (-72, 18)]


class Frame(Part):
    
    def build(self):
        self.foot = Box(130 * mm, 120 * mm, 8 * mm).at(0 * mm, -20 * mm, 0 * mm)
        self.bed_edge = Chamfer(0.4 * mm, edges_of=self.foot.bottom)
        self.spine = Box(100 * mm, 10 * mm, PLATE_Z).at(0 * mm, SPINE_Y, 0 * mm)
        self.fixed_seat = Holes(hole.bore(8 * mm, fit="press"), 6 * mm, at=[xyz(x=-ROD_X, y=0 * mm)]).through(
            self.foot.top)
        self.floating_seat = Holes(hole.bore(8 * mm, fit="slide"), 6 * mm, at=[xyz(x=ROD_X, y=0 * mm)]).through(
            self.foot.top)
        self.guide = Holes(hole.bore(8 * mm, fit="slide"), 5 * mm, at=[xyz(x=0 * mm, y=0 * mm)]).through(self.foot.top)
        self.foot_screws = Holes(hole.clearance(M3), at=FOOT).through(self.foot.top)
        self.plate_inserts = Holes(hole.insert(M3_HEATSET), at=[xyz(x=sx * 30 * mm, y=SPINE_Y) for sx in (-1, 1)]
                                   ).through(self.spine.top)

        self.standoffs = Cylinder(3 * mm, 3 * mm).on(self.spine.back).at_each(
            [xyz(x=u, z=BOARD_Z + v) for u, v in BOARD_HOLES])
        self.allow("potential-overhang", on=self.standoffs, reason="3mm stubs of a 6mm boss off the vertical spine: a short bridge")
        self.board_pilots = Holes(hole.pilot(M3, kind="forming"), 7 * mm).through(self.standoffs.top)
        self.cover_inserts = Holes(hole.insert(M3_HEATSET), at=[xyz(x=sx * 26 * mm, z=BOARD_Z) for sx in (-1, 1)]
                                   ).through(self.spine.back)
        self.plane = Datum.frame(at=(0 * mm, SPINE_Y + 5 * mm, BOARD_Z), normal="+y")
        self.port("board", self.board_pilots, hardware=M3)
        self.port("cover_seat", self.plane)

    def checks(self):
        yield min_wall()


__main_part__ = Frame

"""The frame: a foot with two wings that screw down to the base plate, a pedestal that holds the guide rods' lower ends
and the lead screw's free end, and a spine that carries the motor plate and, on its back, the control board and its
cover. One printed piece, upright: the foot's underside on the bed."""
from aicad import (M3, M3_HEATSET, Box, Chamfer, Datum, Extrude, Fillet, Holes, Length, Part, Sketch, check, hole, min_wall, mm,
                   xyz)
from parts.dims import (BOARD_HOLES, FRAME_W, LEAD_D, PEDESTAL_H, PEDESTAL_Y0, PLATE_BOTTOM, ROD_D, ROD_X, SPINE_T,
                        SPINE_Y0)

WING_X = 52 * mm  # the foot's half width
WING_T = 6 * mm
FOOT_SCREWS = [(sx * 44 * mm, y) for sx in (-1, 1) for y in (-4 * mm, 22 * mm)]  # M3 holes in the wings
BOARD_Z = 95 * mm  # the control board's centre height on the spine's back
COVER_X = 30 * mm  # the cover's two screws, either side of the board, into inserts in the spine's back
BOSS_D = 8 * mm  # round an M3 insert's printed hole: 1.9mm of wall


def teardrop(d, s=None):
    """A circle of diameter d with a 45deg point at -v: prints as a boss standing out of an upright wall."""
    from math import sqrt
    r = d / 2
    k = r / sqrt(2)
    return (Sketch.path(start=(0 * mm, -r * sqrt(2))).line_to((k, -k)).arc_to((-k, -k), through=(0 * mm, r))
            .close())


class Frame(Part):
    pedestal_h: Length = PEDESTAL_H
    spine_h: Length = PLATE_BOTTOM  # up to the motor plate's underside
    depth_front: Length = PEDESTAL_Y0
    standoff: Length = 5 * mm

    def build(self):
        depth = SPINE_Y0 + SPINE_T - self.depth_front
        yc = (SPINE_Y0 + SPINE_T + self.depth_front) / 2
        self.foot = Box(2 * WING_X, depth, WING_T).at(0 * mm, yc, 0 * mm)
        self.pedestal = Box(FRAME_W, depth, self.pedestal_h).at(0 * mm, yc, 0 * mm)
        self.spine = Box(FRAME_W, SPINE_T, self.spine_h).at(0 * mm, SPINE_Y0 + SPINE_T / 2, 0 * mm)
        # the board's four standoffs on the spine's back (teardrop bosses: an upright print has no flat undersides)
        du, dv = BOARD_HOLES
        at = [xyz(x=sx * du / 2, z=BOARD_Z + sz * dv / 2) for sx in (-1, 1) for sz in (-1, 1)]
        self.standoffs = Extrude(teardrop(BOSS_D).on(self.spine.back).at_each(at), self.standoff)
        # the inside corner where the spine meets the pedestal carries the motor's and the microscope's moment
        self.root = Fillet(3 * mm, edges_between=(self.spine.front, self.pedestal.top))
        # the bed face's edge, against the first layer's flare
        self.bed_edge = Chamfer(0.4 * mm, edges_of=self.foot.bottom)
        # holes
        self.rod_seats = Holes(hole.bore(ROD_D, fit="press"), depth=self.pedestal_h - 10 * mm,
                               at=[xyz(x=sx * ROD_X, y=0 * mm) for sx in (-1, 1)]).through(self.pedestal.top)
        self.screw_guide = Holes(hole.bore(LEAD_D, fit="slide"),
                                 at=[xyz(x=0 * mm, y=0 * mm)]).through(self.pedestal.top)
        self.foot_screws = Holes(hole.clearance(M3), at=[xyz(x=x, y=y) for x, y in FOOT_SCREWS]).through(self.foot.bottom)  # drilled up from the bed face: foot.top is split in two by the pedestal
        self.plate_inserts = Holes(hole.insert(M3_HEATSET),
                                   at=[xyz(x=sx * 24 * mm, y=SPINE_Y0 + SPINE_T / 2) for sx in (-1, 1)]
                                   ).through(self.spine.top)
        self.board_inserts = Holes(hole.insert(M3_HEATSET), teardrop=False).through(self.standoffs.end)  # 4.2mm: a round top is fine to 5mm
        self.cover_insert_left = Holes(hole.insert(M3_HEATSET), at=[xyz(x=-COVER_X, z=BOARD_Z)],
                                       teardrop=False).through(self.spine.back)
        self.cover_insert_right = Holes(hole.insert(M3_HEATSET), at=[xyz(x=COVER_X, z=BOARD_Z)],
                                        teardrop=False).through(self.spine.back)
        # where the board and the cover are jointed
        self.port("board", self.board_inserts, hardware=M3_HEATSET)
        self.cover_plane = Datum.frame(at=(0 * mm, SPINE_Y0 + SPINE_T, BOARD_Z), normal="+y")
        self.port("cover", self.cover_plane)
        self.port("pedestal_top", self.pedestal.top)  # the lowest the carriage's stops reach

    def checks(self):
        yield min_wall()


__main_part__ = Frame

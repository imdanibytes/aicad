"""The control board's cover: a shallow open box that stands on the frame's back over the 40 x 30mm board, two tabs
screwing it to the spine with M3 screws into heat-set inserts, and a notch in its lower wall for the cables.

Modelled and printed floor down, open side up (its own +z); the stage turns it over onto the spine by its `seat` port.
The tabs lie in the rim's plane."""
from aicad import M3, Box, Datum, Extrude, Holes, Length, Part, Shell, Sketch, check, hole, min_wall, mm, xyz
from parts.dims import BOARD_H, BOARD_PARTS_H, BOARD_T, BOARD_W
from parts.frame import COVER_X

WALL = 2 * mm
INNER_PLAY = 3 * mm  # the board's edge to the inner wall, each side: 0.5mm or more (typical)
STANDOFF = 5 * mm


class Cover(Part):
    inner_depth: Length = STANDOFF + BOARD_T + BOARD_PARTS_H + 1.5 * mm  # to the rim: the board's parts + 1.5mm

    def build(self):
        w = BOARD_W + 2 * INNER_PLAY + 2 * WALL  # 48
        h = BOARD_H + 2 * INNER_PLAY + 2 * WALL  # 38
        depth = self.inner_depth + WALL
        self.body = Box(w, h, depth)
        self.cavity = Shell(self.body.top, WALL)
        # a full-height tab each side (no overhang in the print), a screw hole through it at x = +-COVER_X (the frame's
        # inserts); the screw's head sits on the tab's floor-side face
        tab_w = 36 * mm - w / 2  # to the spine's edge
        self.tab_left = Box(tab_w, 10 * mm, depth).at(-(w / 2 + tab_w / 2), 0 * mm, 0 * mm)
        self.tab_right = Box(tab_w, 10 * mm, depth).at(w / 2 + tab_w / 2, 0 * mm, 0 * mm)
        self.screw_left = Holes(hole.clearance(M3), at=[xyz(x=-COVER_X, y=0 * mm)]).through(self.tab_left.bottom)
        self.screw_right = Holes(hole.clearance(M3), at=[xyz(x=COVER_X, y=0 * mm)]).through(self.tab_right.bottom)
        # the cable notch: from the rim down the lower wall (in use), 10mm wide, 8mm deep, a U open at the top
        self.notch = Extrude(Sketch.rect(10 * mm, 2 * WALL).on(self.cavity.rim, offset=xyz(x=0 * mm, y=-h / 2)),
                             8 * mm, cut=True)
        # vents: three 2mm slots on 3mm centres in the floor (the board's driver warms up), clear of the board's edge
        vents = [(0 * mm, dv) for dv in (-5 * mm, 0 * mm, 5 * mm)]
        self.vents = Extrude(Sketch.slot(length=20 * mm, width=2 * mm).on(self.body.bottom).at_each(vents), WALL,
                             cut=True)
        self.rim_plane = Datum.frame(at=(0 * mm, 0 * mm, depth), normal="+z")
        self.port("seat", self.rim_plane)

    def checks(self):
        yield min_wall()
        yield check("the board's edge is 0.5mm or more from the inner wall", INNER_PLAY >= 0.5 * mm)
        yield check("the inner depth clears the standoffs, the board and its parts",
                    self.inner_depth >= STANDOFF + BOARD_T + BOARD_PARTS_H)


__main_part__ = Cover

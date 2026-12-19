"""The carriage: it rides the two 8mm guide rods on two LM8UU bearings each, hangs from the Tr8x2 lead screw's brass
flange nut, and clamps the microscope's 32mm tube in a split ring with an M4 thumb screw against a captive nut.

Printed upside down (print_direction = (0, 0, -1)): the web's top face is the bed face, so the housings, the ring and
the ears rise as plain vertical walls and the bearing, nut-body and tube bores are all upright.

Load path: the carriage's weight (and the microscope's) bears DOWN on the nut flange's top face through the web's
underside: the flange is under the web and its body rises into the web, so the weight is carried in compression, not
by the four M3 screws, which only locate the flange (they take the screw drive's thrust)."""
from aicad import (M3, M4, Box, Chamfer, Cylinder, Datum, Extrude, Holes, Length, Part, Sketch, check, hole, min_wall,
                   mm, polar, xyz)
from parts.dims import (LM8UU, NUT_BODY_D, NUT_FLANGE_T, ROD_X, TUBE_D, TUBE_Y)

HOUSING_R = 10 * mm  # round an LM8UU's 15.1mm bore: 2.45mm of wall
HEIGHT = 52 * mm  # two bearings of 24.4mm and a 3.2mm shoulder between them
POCKET = 24.4 * mm  # an LM8UU is 24mm long
WEB_T = 16 * mm  # the nut body (11.5mm) stands inside it
RING_WALL = 4.5 * mm
EAR_X = 22 * mm  # the two ears' overall width
SCREW_Z = 36 * mm  # the thumb screw's height on the ring
SLIT = 1.5 * mm


class Carriage(Part):
    print_direction = (0, 0, -1)

    def build(self):
        ring_r = TUBE_D / 2 + 0.125 * mm + RING_WALL  # the bore is hole.bore(TUBE_D, fit="snug"): +0.25mm
        self.web = Box(2 * (ROD_X + HOUSING_R), 42 * mm, WEB_T).at(0 * mm, -11 * mm, HEIGHT - WEB_T)  # y -32..10
        self.housings = Cylinder(HOUSING_R, HEIGHT).at_each([xyz(x=sx * ROD_X, y=0 * mm, z=0 * mm) for sx in (-1, 1)])
        self.ring = Cylinder(ring_r, HEIGHT).at(0 * mm, TUBE_Y, 0 * mm)
        self.ears = Box(EAR_X, 16 * mm, HEIGHT).at(0 * mm, TUBE_Y - 24 * mm, 0 * mm)  # y -74..-58, past the ring
        self.rib = Box(4 * mm, 16 * mm, HEIGHT - WEB_T).at(0 * mm, -22 * mm, 0 * mm)  # ring to web, below the web
        self.bed_edge = Chamfer(0.4 * mm, edges_of=self.web.top)
        # the tube's bore and the clamp's slit
        self.tube_bore = Holes(hole.bore(TUBE_D, fit="snug"), at=[xyz(x=0 * mm, y=TUBE_Y)]).through(self.ring.top)
        self.slit = Extrude(Sketch.rect(SLIT, 20 * mm).on(self.ears.top, offset=xyz(x=0 * mm, y=TUBE_Y - 22 * mm)),
                            HEIGHT, cut=True)  # y -74..-54: through both ears to the bore
        # the thumb screw across the ears, and the captive nut's slot, dropped in from the top
        self.thumb = Holes(hole.clearance(M4), depth=EAR_X, at=[xyz(y=TUBE_Y - 26 * mm, z=SCREW_Z)]
                           ).through(self.ears.left)
        nut_w = M4.nut_af + 0.4 * mm  # across flats, the nut's flats up and down the screw's axis? no: across y
        slot_depth = HEIGHT - (SCREW_Z - (M4.nut_af / 3 ** 0.5 + 0.2 * mm) - 0.4 * mm)  # below the nut's lower corner
        self.nut_slot = Extrude(Sketch.rect(M4.nut_h + 0.3 * mm, nut_w).on(
            self.ears.top, offset=xyz(x=5.25 * mm, y=TUBE_Y - 26 * mm)), slot_depth, cut=True)
        # the rods' bearings: two pockets each, from both ends, and a rod hole through the shoulder between them
        self.rod_holes = Holes(hole.bore(10 * mm, fit="slide")).through(self.housings.bottom)  # each at its centre
        self.pockets_bottom = Holes(hole.bore(LM8UU, fit="press"), POCKET).through(self.housings.bottom)
        self.pockets_top = Holes(hole.bore(LM8UU, fit="press"), POCKET, at=[xyz(x=sx * ROD_X, y=0 * mm)
                                                                            for sx in (-1, 1)]).through(self.web.top)
        # the nut: its body bore from the top, and its four screws' pilots from the web's underside
        self.nut_bore = Holes(hole.bore(NUT_BODY_D, fit="slide"), at=[xyz(x=0 * mm, y=0 * mm)]).through(self.web.top)
        self.nut_pilots = Holes(hole.pilot(M3, kind="forming"), 10 * mm,
                                at=[xyz(x=5.657 * mm * sx, y=5.657 * mm * sy) for sx in (-1, 1) for sy in (-1, 1)]
                                ).through(self.web.bottom)
        self.allow("potential-overhang", on=self.nut_slot,
                   reason="the slot's ceiling in the print is a 3.5mm bridge, under the 10mm a printer bridges")
        self.allow("potential-overhang", on=self.pockets_top,
                   reason="the shoulder between the two bearings is a 2.4mm-wide ring beside the 10.4mm rod hole, "
                          "bridged from the pocket's wall")
        self.underside = Datum.frame(at=(0 * mm, 0 * mm, HEIGHT - WEB_T), normal="-z")
        self.port("nut", self.underside, load="up")

    def checks(self):
        yield min_wall()


__main_part__ = Carriage

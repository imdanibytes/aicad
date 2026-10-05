"""Option 1 for the Arca-Swiss plate, rejected: a slotted plate with a 3mm lip along one long edge,
for the camera's side edge to stand against. It builds, but a lip on the plate's edge stands under a camera
base wider than the plate's 30mm seat: the base would sit on the lip, not on the seat. Kept outside parts/."""
from aicad import Bolt, Chamfer, Datum, Extrude, Length, Part, Sketch, check, clearance, min_wall, mm

# 1/4in-20 UNC cap screw: head sizes typical for ASME B18.3, clearance holes 1/4in close, medium, loose
UNC_QUARTER = Bolt(name="1/4-20 UNC", d=6.35 * mm, head_d=9.5 * mm, head_h=6.35 * mm, nut_af=11.1 * mm,
                   nut_h=5.6 * mm, clearances={"close": 6.4 * mm, "normal": 6.6 * mm, "loose": 7.0 * mm})

STOCK_W = 38 * mm  # the flat bar's width
STOCK_T = 15 * mm  # the flat bar's thickness: a stock size, not machined
STOCK_L = 94 * mm  # cut long, faced to length
CUTTER = 5 * mm  # the end mill for the slots


class ArcaPlateLip(Part):
    length: Length = 90 * mm  # the camera's base (given)
    width: Length = 38 * mm  # the Arca-Swiss dovetail, at its widest (typical)
    height: Length = 11 * mm  # the underside to the seat, the plate proper
    bevel: Length = 4 * mm  # the dovetail's 45deg bevel: its width and its height are equal
    lip_h: Length = 4 * mm  # the lip above the seat
    lip_t: Length = 3 * mm
    slot_len: Length = 24 * mm  # end to end; the screw travels this less the slot's width
    cbore_w: Length = 10.5 * mm  # the head's counterbore, 9.5mm head plus 1mm
    screw: Bolt = UNC_QUARTER

    def build(self):
        w, h, b = self.width / 2, self.height, self.bevel
        top_w = w - b  # half the seat's width, where the bevel ends
        # the section drawn on a plane square to x at the plate's left end (u +y, v +z), extruded along +x
        self.profile_plane = Datum.frame(at=(-self.length / 2, 0 * mm, 0 * mm), normal="+x")
        self.body = Extrude(
            Sketch.path(start=(-w, 0 * mm))
            .line_to((w, 0 * mm), key="bottom")
            .line_to((w, h - b), key="flank_r")
            .line_to((top_w, h), key="bevel_r")
            .line_to((top_w, h + self.lip_h), key="lip_out")
            .line_to((top_w - self.lip_t, h + self.lip_h), key="lip_top")
            .line_to((top_w - self.lip_t, h), key="lip_in")
            .line_to((-top_w, h), key="seat")
            .line_to((-w, h - b), key="bevel_l")
            .close(key="flank_l")
            .on(self.profile_plane),
            self.length)
        hole = clearance(self.screw)
        # the slot through, cut from the underside; the counterbore slot for the head, from the underside too
        self.slot = Extrude(Sketch.slot(self.slot_len, hole).on(self.body.side["bottom"]), h + 1 * mm, cut=True)
        self.cbore = Extrude(Sketch.slot(self.slot_len + self.cbore_w - hole, self.cbore_w)
                             .on(self.body.side["bottom"]), self.screw.head_h + 0.4 * mm, cut=True)
        # edge breaks: every convex long edge of the section (the one inside corner, lip_in to seat, is left),
        # the two ends' outlines, and the slots' mouths
        sides = self.body.side
        convex = [("bottom", "flank_r"), ("flank_r", "bevel_r"), ("bevel_r", "lip_out"), ("lip_out", "lip_top"),
                  ("lip_top", "lip_in"), ("seat", "bevel_l"), ("bevel_l", "flank_l"), ("flank_l", "bottom")]
        for i, (a, b_) in enumerate(convex):
            self.add(f"long_break_{i}", Chamfer(0.3 * mm, edges_between=(sides[a], sides[b_])))
        self.end_break_1 = Chamfer(0.3 * mm, edges_of=self.body.start)
        self.end_break_2 = Chamfer(0.3 * mm, edges_of=self.body.end)
        self.slot_break = Chamfer(0.3 * mm, edges_between=(sides["seat"], self.slot.side))
        self.cbore_break = Chamfer(0.3 * mm, edges_between=(sides["bottom"], self.cbore.side))
        self.port("camera", sides["seat"], load="down")  # the camera rests on the seat
        self.port("clamp", sides["bottom"], load="up")  # the head holds the plate up through its dovetail
        self.port("lip", sides["lip_in"], load="+y")  # the camera's side edge pushes the lip as the lens tilts

    def checks(self):
        hole = clearance(self.screw)
        yield min_wall(0.8 * mm)
        yield check("stock: the plate fits the 38 x 15mm bar, 94mm long, with 2mm an end to face",
                    self.width <= STOCK_W and self.height + self.lip_h <= STOCK_T and self.length + 4 * mm <= STOCK_L)
        yield check("stock: the lip's top is the bar's own 15mm top face, a stock size, so it is not machined (typical)",
                    self.height + self.lip_h == STOCK_T and STOCK_T in [t * mm for t in (6, 8, 10, 12, 15, 20)])
        yield check("anti-twist: the lip stands 3mm or more proud of the seat and is 3mm or more thick",
                    self.lip_h >= 3 * mm and self.lip_t >= 3 * mm)
        yield check("anti-twist: the lip is two thirds or more of the camera's 90mm base, the lever against twist",
                    self.length >= 60 * mm)
        yield check("dovetail: 38mm across at its widest and 45deg sloped, the Arca-Swiss clamp's (typical)",
                    self.width == 38 * mm and self.bevel >= 3 * mm and self.height - self.bevel >= 4 * mm)
        yield check("the slot is the 1/4in screw's clearance hole, 6.6mm, and the screw slides 15mm or more",
                    hole >= self.screw.d and self.slot_len - hole >= 15 * mm)
        yield check("inside corners: the slots' end radii are at least 1.3 times the 5mm cutter's radius "
                    "and a third of their depth (typical)",
                    hole / 2 >= 1.3 * CUTTER / 2 and hole / 2 >= (self.height - self.screw.head_h - 0.4 * mm) / 3
                    and self.cbore_w / 2 >= 1.3 * CUTTER / 2
                    and self.cbore_w / 2 >= (self.screw.head_h + 0.4 * mm) / 3)
        yield check("pocket depth: the counterbore is 4 times its width deep at most, the slot likewise (typical)",
                    self.screw.head_h + 0.4 * mm <= 4 * self.cbore_w
                    and self.height - self.screw.head_h - 0.4 * mm <= 4 * hole)
        yield check("the counterbore takes the 9.5mm head with room, 0.4mm deeper than it, over 3mm or more of plate",
                    self.cbore_w > self.screw.head_d
                    and self.height - (self.screw.head_h + 0.4 * mm) >= 3 * mm)
        yield check("the cutter fits the narrowest slot (a 5mm end mill in a 6.6mm slot)", CUTTER < hole)

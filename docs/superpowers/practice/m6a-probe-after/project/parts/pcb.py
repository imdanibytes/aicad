"""The circuit board: 50 x 70 x 1.6mm, an M2.5 hole (2.7mm) 3.5mm in from each corner, a potentiometer 15mm
from its centre along the long axis (assumed: the brief gives the distance, not the direction), and a
panel-mount DC barrel jack at one short end. Bought in: `process = "none"`, material fr4.

Assumed, not given: the pot's body (10 x 10 x 7mm) and its D-shaft length above the body (20mm); the jack's body
(11 x 14 x 10mm, barrel axis 5mm above the board), its M8 barrel and a 13mm-across-flats, 2mm nut."""
from aicad import D_SHAFT_6, M2_5, PANEL_M8, Bolt, Box, Datum, Extrude, Holes, Length, Part, Sketch, hole, mm


def corners(dx, dy, x=0 * mm, y=0 * mm):
    """Four (u, v) offsets on a dx by dy rectangle, centred on (x, y)."""
    return [(x + u, y + v) for u in (-dx / 2, dx / 2) for v in (-dy / 2, dy / 2)]


class Pcb(Part):
    process = "none"
    material = "fr4"
    width: Length = 50 * mm
    depth: Length = 70 * mm
    thickness: Length = 1.6 * mm
    hole_inset: Length = 3.5 * mm
    hole_d: Length = 2.7 * mm
    bolt: Bolt = M2_5
    pot_y: Length = 15 * mm  # the pot's centre along the board's long axis, from its centre (assumed direction)
    pot_h: Length = 7 * mm  # assumed
    shaft_l: Length = 20 * mm  # assumed
    jack_w: Length = 11 * mm  # assumed
    jack_l: Length = 14 * mm
    jack_h: Length = 10 * mm
    jack_axis: Length = 5 * mm  # the barrel's axis above the board (assumed)
    jack_overhang: Length = 5.5 * mm  # the body's front past the board's -y edge
    barrel_l: Length = 6 * mm
    nut_at: Length = 2.5 * mm  # the nut's inner face from the body's front: the wall plus a 0.5mm gap
    nut_t: Length = 2 * mm
    nut_af: Length = 13 * mm

    @property
    def hole_dx(self):
        return self.width - 2 * self.hole_inset

    @property
    def hole_dy(self):
        return self.depth - 2 * self.hole_inset

    def build(self):
        self.board = Box(self.width, self.depth, self.thickness)
        self.mounting = Holes(hole.clearance(self.bolt, "fine"), at=corners(self.hole_dx, self.hole_dy)).through(self.board.top)
        # the pot on top (u +x, v +y) and its D-shaft
        self.pot = Box(10 * mm, 10 * mm, self.pot_h).on(self.board.top, offset=(0 * mm, self.pot_y))
        self.shaft = Extrude(Sketch.d_shape(D_SHAFT_6.d, D_SHAFT_6.flat).on(self.pot.top), self.shaft_l)
        # the jack at the -y end: body on the board, its front face (-y) toward the wall
        self.jack = Box(self.jack_w, self.jack_l, self.jack_h).on(
            self.board.top, offset=(0 * mm, -self.depth / 2 - self.jack_overhang + self.jack_l / 2))
        # front face: n -y, u +x, v +z, centred on the body's height
        self.barrel = Extrude(
            Sketch.d_shape(8 * mm, PANEL_M8.flat).on(
                self.jack.front, offset=(0 * mm, self.jack_axis - self.jack_h / 2)), self.barrel_l)
        self.nut_plane = Datum.frame(
            at=(0 * mm, -self.depth / 2 - self.jack_overhang - self.nut_at, self.thickness + self.jack_axis),
            normal="-y")
        self.nut = Extrude(Sketch.polygon(6, across_flats=self.nut_af).on(self.nut_plane), self.nut_t)
        self.port("underside", self.board.bottom, load="up")
        self.port("mount", self.mounting, face=self.board.bottom, hardware=self.bolt)
        self.tip = Datum.frame(at=(0 * mm, self.pot_y, self.thickness + self.pot_h + self.shaft_l), normal="+z")
        self.port("shaft_tip", self.tip)

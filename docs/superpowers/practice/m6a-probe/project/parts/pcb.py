"""The circuit board, bought in: 50 x 70mm x 1.6mm, four 2.7mm holes 3.5mm in from each corner (given), with a
panel potentiometer on it (assumed).

Assumed (the user gave only the board and the 6mm D-shaft):
- the pot stands on the board at 15mm from the board's centre along its long side, on the centreline;
  body 10 x 10 x 6.5mm, a 7mm bushing 5mm tall, a 6mm D-shaft with a 4.5mm flat standing 15mm above the bushing;
- 8mm of other components under the lid, within a 44 x 40mm envelope."""
from aicad import M2_5, Box, Cylinder, Datum, Extrude, Holes, Length, Part, Sketch, mm


def corners(dx, dy, y=0 * mm):
    return [(u, y + v) for u in (-dx / 2, dx / 2) for v in (-dy / 2, dy / 2)]


class Pcb(Part):
    process = "none"  # bought in
    material = "fr4"
    width: Length = 50 * mm  # given
    depth: Length = 70 * mm  # given
    thickness: Length = 1.6 * mm  # given
    hole_d: Length = 2.7 * mm  # given
    hole_inset: Length = 3.5 * mm  # given
    parts_h: Length = 8 * mm  # assumed: the tallest ordinary component
    pot_y: Length = 15 * mm  # assumed: the pot's shaft from the board centre, along y
    pot_body_h: Length = 6.5 * mm  # assumed
    bushing_h: Length = 5 * mm  # assumed
    shaft_d: Length = 6 * mm  # given
    shaft_flat: Length = 4.5 * mm  # assumed: across the flat (common for 6mm D-shafts)
    shaft_len: Length = 15 * mm  # assumed: above the bushing

    def build(self):
        self.board = Box(self.width, self.depth, self.thickness)
        self.hole_dx = self.width - 2 * self.hole_inset
        self.hole_dy = self.depth - 2 * self.hole_inset
        self.holes = Holes(self.hole_d, at=corners(self.hole_dx, self.hole_dy)).through(self.board.top)
        self.components = Box(self.width - 6 * mm, 40 * mm, self.parts_h).on(self.board.top, offset=(0 * mm, -10 * mm))
        at = (0 * mm, self.pot_y)
        self.pot_body = Box(10 * mm, 10 * mm, self.pot_body_h).on(self.board.top, offset=at)
        self.bushing = Cylinder(3.5 * mm, self.bushing_h).on(self.pot_body.top)
        self.shaft = Extrude(Sketch.d_shape(self.shaft_d, self.shaft_flat).on(self.bushing.top), self.shaft_len)
        self.port("mount", self.holes, face=self.board.bottom, hardware=M2_5)
        self.port("underside", self.board.bottom, load="up")
        self.port("shaft_tip", self.shaft.end)
        self.port("bushing_top", self.bushing.top)

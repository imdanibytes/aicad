from aicad import Box, Cylinder, Datum, Extrude, Holes, Part, Sketch, hole, mm

from model.dims import HOBBY_SERVO, J5_FROM_J3
from model.forearm.dims import J4_BEARING, SERVO_X

ROLL_X = 112 * mm  # the roll housing's block starts 1mm past the bearing
ROLL_END = J5_FROM_J3 + 22 * mm  # the roll housing's block ends 22mm past the J5 axis


class RollHousing(Part):
    """The printed (PETG) roll housing: a 15mm hub that runs through the J4 bearing's inner ring and takes the
    servo's spline in a bore at its inner end, then a 44 x 60mm block that carries the wrist (lib/endeffector.py)
    with the J5 servo in a pocket on its +y face.  Frame: origin the J3 axis."""

    process = "fdm"
    material = "petg"
    print_direction = (-1, 0, 0)

    def build(self):
        self.hub = Cylinder(J4_BEARING.bore / 2, ROLL_X + 2 * mm - (SERVO_X + HOBBY_SERVO.case_h)).at(
            SERVO_X + HOBBY_SERVO.case_h, 0 * mm, 0 * mm, axis="+x"
        )
        self.block = Box(ROLL_END - ROLL_X, 44 * mm, 60 * mm).at((ROLL_X + ROLL_END) / 2, 0 * mm, -30 * mm)
        self.spline_bore = Holes(hole.bore(HOBBY_SERVO.spline_d, fit="press"), depth=6 * mm).through(self.hub.start)
        # the J5 servo's pocket, cut from the +y face: its 40 x 20mm body (0.5mm clear), shaft at J5, body behind it
        self.pocket_frame = Datum.frame(at=(J5_FROM_J3 - 10 * mm, 22 * mm, 0 * mm), normal="+y")
        self.pocket = Extrude(
            Sketch.rect(HOBBY_SERVO.body_l + 1 * mm, HOBBY_SERVO.body_w + 1 * mm).on(self.pocket_frame),
            HOBBY_SERVO.tab_under + 1 * mm,
            cut=True,
        )
        self.allow(
            "potential-overhang",
            on=self.pocket,
            reason="the servo pocket's inner end wall stands over the pocket as printed (x-up): a 21mm lintel, bridged",
        )
        self.port("front", self.block.right)

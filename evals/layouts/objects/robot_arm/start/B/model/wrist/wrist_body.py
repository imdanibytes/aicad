from aicad import Box, Datum, Extrude, Holes, Part, Sketch, hole, mm, xyz

from model.dims import HOBBY_SERVO
from model.wrist.dims import BODY_END, J6_BASE

PLATE_Y = 33 * mm  # the wrist plate's inner face: 0.5mm over the J5 servo's case top (32.5mm)
PLATE_T = 6 * mm  # the wrist plate's thickness (its bore takes the spline's last 3.5mm)


class WristBody(Part):
    """The printed (PETG) wrist body: a plate on the J5 servo's output (a bore for its spline) and a block that holds
    the J6 servo in a pocket opened toward +x (the tab slot cut across it), the two joined along y so that J6's axis
    stands on the roll axis.  Frame: origin the J5 axis, x forward."""

    process = "fdm"
    material = "petg"
    print_direction = (0, 0, 1)

    def build(self):
        self.plate = Box(70 * mm, PLATE_T, 44 * mm).at(15 * mm, PLATE_Y + PLATE_T / 2, -22 * mm)
        self.block = Box(BODY_END - 50 * mm, PLATE_Y + PLATE_T + 14 * mm, 64 * mm).at(
            (50 * mm + BODY_END) / 2, (PLATE_Y + PLATE_T - 14 * mm) / 2, -22 * mm
        )
        self.spline_bore = Holes(
            hole.bore(HOBBY_SERVO.spline_d, fit="press"), at=[xyz(x=0 * mm, z=0 * mm)], depth=4 * mm
        ).through(self.plate.front)
        self.pocket_frame = Datum.frame(at=(BODY_END, 0 * mm, 10 * mm), normal="+x")
        self.pocket = Extrude(
            Sketch.rect(HOBBY_SERVO.body_w + 1 * mm, HOBBY_SERVO.body_l + 2 * mm).on(self.pocket_frame),
            HOBBY_SERVO.case_h + 0.5 * mm,
            cut=True,
        )
        self.slot_frame = Datum.frame(
            at=(J6_BASE + HOBBY_SERVO.tab_under + HOBBY_SERVO.tab_t + 0.5 * mm, 0 * mm, 10 * mm), normal="+x"
        )
        self.slot = Extrude(
            Sketch.rect(HOBBY_SERVO.body_w + 1 * mm, HOBBY_SERVO.tabs_l + 2 * mm).on(self.slot_frame),
            HOBBY_SERVO.tab_t + 1 * mm,
            cut=True,
        )
        self.allow(
            "potential-overhang",
            on=self.pocket,
            reason="the J6 servo's pocket roof (21mm wide) is bridged as printed (z-up)",
        )
        self.allow(
            "potential-overhang",
            on=self.slot,
            reason="the tab slot's roof (21mm wide) is bridged as printed (z-up)",
        )

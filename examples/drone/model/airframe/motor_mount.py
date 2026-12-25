"""What holds a motor on the end of its arm: a sleeve pinched on the tube, and the plate the motor stands on beyond it."""
import math

from aicad import M3, Datum, Extrude, Fillet, Holes, Part, Sketch, hole, mm
from model.dims import SEAT, SLEEVE_IN, SLEEVE_OUT, TUBE_OD

SLEEVE_R = 14.5
PAD_T = 5.0              # 3mm bends enough to bring the arm's first mode down by a tenth
PAD_R = 13.0
PAD_ROOT = 9.0           # half its width at the sleeve, whose top is squared up to meet it
SCREWS_R = 8.0           # MAD's 2216 V1.0 has four M3 on a 16mm circle; T-Motor's page for the AIR2216II doesn't say (assumed)
EAR = 5.0                # each ear's thickness, either side of the slit
SLIT = 1.5
PINCH_Z = -18.0


class MotorMount(Part):
    """6061-T6, for a motor whose case its maker measured at 80°C: nylon would creep there, and the aluminium takes heat down
    the arm. Its own frame has the motor's axis at the origin, the tube's centre line along x at z 0, the arm's outer end at -x."""

    process, material = "cnc", "aluminium_6061"

    def build(self):
        length = SLEEVE_OUT - SLEEVE_IN
        self.back = Datum.frame(at=(SLEEVE_IN * mm, 0 * mm, 0 * mm), normal="+x")
        half, low = EAR + SLIT / 2, PINCH_Z - 4
        meets = -math.sqrt(SLEEVE_R**2 - half**2)
        middle, shoulder = (0 * mm, 0 * mm), math.sqrt(SLEEVE_R**2 - PAD_ROOT**2)
        outline = (Sketch.path((half * mm, meets * mm)).arc_to((PAD_ROOT * mm, shoulder * mm), center=middle, ccw=True)
                   .line_to((PAD_ROOT * mm, SEAT * mm)).line_to((-PAD_ROOT * mm, SEAT * mm))
                   .line_to((-PAD_ROOT * mm, shoulder * mm)).arc_to((-half * mm, meets * mm), center=middle, ccw=True)
                   .line_to((-half * mm, low * mm)).line_to((half * mm, low * mm)).close())
        self.front = Datum.offset(self.back, length * mm)
        self.sleeve = Extrude(outline.on(self.back), length * mm)
        self.level = Datum.frame(at=(0 * mm, 0 * mm, (SEAT - PAD_T) * mm))
        flare = SLEEVE_OUT + 3  # straight as far as the corner under it is rounded
        pad = (Sketch.path((SLEEVE_OUT * mm, -PAD_ROOT * mm)).line_to((flare * mm, -PAD_ROOT * mm)).line_to((0 * mm, -PAD_R * mm))
               .arc_to((0 * mm, PAD_R * mm), center=(0 * mm, 0 * mm), ccw=True)
               .line_to((flare * mm, PAD_ROOT * mm)).line_to((SLEEVE_OUT * mm, PAD_ROOT * mm)).close())
        self.pad = Extrude(pad.on(self.level), PAD_T * mm)
        self.corner = Fillet(2 * mm, edges_between=(self.pad.start, self.sleeve.end))
        self.mouth = Datum.offset(self.front, 2 * mm)  # past the fillet
        self.bore = Extrude(Sketch.circle(TUBE_OD / 2 * mm).on(self.mouth), (length + 2) * mm, cut=True)
        self.slit = Extrude(Sketch.rect(SLIT * mm, 14 * mm).on(self.mouth, offset=(0 * mm, (PINCH_Z + 2.5) * mm)), (length + 2) * mm, cut=True)
        self.middle = Holes(7 * mm).through(self.pad.end)  # over the end of the motor's shaft
        r = SCREWS_R / math.sqrt(2)
        self.motor_screws = Holes(hole.clearance(M3), at=[(u * r * mm, v * r * mm) for u in (-1, 1) for v in (-1, 1)]).through(
            self.pad.start)
        self.ear = Datum.frame(at=((SLEEVE_IN + length / 2) * mm, half * mm, PINCH_Z * mm), normal="+y")
        self.pinch = Holes(hole.clearance(M3), until="all").through(self.ear)
        self.allow("cnc-pocket-depth", on=self.bore, reason="the slit is sawn with a 1.5mm slitting saw, not milled")
        self.port("seat", self.pad.end, load="down")
        self.lead_tie = Datum.frame(at=((SLEEVE_IN + 0.5) * mm, 0 * mm, (SEAT + 2.5) * mm), normal="+x")
        self.port("tie", self.lead_tie)

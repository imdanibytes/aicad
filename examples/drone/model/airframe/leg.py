"""A landing leg, pinched on an arm's tube."""
import math

from aicad import M3, Datum, Extrude, Fillet, Holes, Loft, Part, Sketch, hole, min_wall, mm
from model.dims import GROUND, TUBE_OD

RING_R = 15.5
WIDE = 12.0              # along the tube
SLIT = 1.5
EAR = 5.0
PINCH_Y = 18.5


class Leg(Part):
    """One sintered piece: a ring round the tube, slit on one side and pinched by a screw there, and a tapered post to the
    ground. The motor's lead lies over the ring. Its frame is the arm's, its middle at x 0."""

    def build(self):
        self.side = Datum.frame(at=(-WIDE / 2 * mm, 0 * mm, 0 * mm), normal="+x")
        half = EAR + SLIT / 2
        meets = math.sqrt(RING_R**2 - half**2)
        outline = (Sketch.path((meets * mm, half * mm)).arc_to((meets * mm, -half * mm), center=(0 * mm, 0 * mm), ccw=True, key="round")
                   .line_to(((PINCH_Y + 4) * mm, -half * mm)).line_to(((PINCH_Y + 4) * mm, half * mm)).close())
        self.far_side = Datum.offset(self.side, WIDE * mm)
        self.ring = Extrude(outline.on(self.side), WIDE * mm)
        self.levels = Datum.offsets(self.origin, [GROUND * mm, (GROUND + 6) * mm, -13.5 * mm])
        self.post = Loft([Sketch.rect(WIDE * mm, 7 * mm).on(self.levels[1]), Sketch.rect(WIDE * mm, 9 * mm).on(self.levels[2])],
                         ruled=True)
        self.foot = Extrude(Sketch.circle(9 * mm).on(self.levels[0]), 6 * mm)
        self.root = Fillet(3 * mm, edges_between=(self.ring.side["round"], self.post.side))
        self.bore = Extrude(Sketch.circle(TUBE_OD / 2 * mm).on(self.far_side), WIDE * mm, cut=True)
        self.slit = Extrude(Sketch.rect(14 * mm, SLIT * mm).on(self.far_side, offset=((PINCH_Y - 2) * mm, 0 * mm)), WIDE * mm, cut=True)
        self.ear = Datum.frame(at=(0 * mm, PINCH_Y * mm, half * mm))
        self.pinch = Holes(hole.clearance(M3), until="all").through(self.ear)
        self.lead_tie = Datum.frame(at=((0.5 - WIDE / 2) * mm, 0 * mm, (RING_R + 2.5) * mm), normal="+x")
        self.port("tie", self.lead_tie)
        self.port("sole", self.foot.start, load="up")

    def checks(self):
        yield min_wall(1 * mm)

"""The two plates that hold the arms, laser cut from 1.5mm sheet."""
import math

from aicad import M2, M3, Datum, Extrude, Holes, Part, Sketch, hole, mm, xyz
from model.dims import CLAMP_SCREWS, GAP, PLATE_END, PLATE_HALF, PLATE_T, PLATE_TOP, STACK, VIDEO

STRAP_AT = (11.0, 25.0)  # the battery straps' slots: along the drone and across it, from its middle
STRAP_SLOT = (17.0, 2.5)
CAMERA_SCREWS = ((45.0, 12.0), (45.0, -12.0))
CANOPY_SCREWS = ((38.0, 0.0), (-38.0, 0.0))
NOTCH = (9.0, 36.6)           # the notches' inner corners: their sides run along the clamps', 1.5mm outside them
TIE_X = -48.0                 # where the battery's lead is tied down
VIDEO_LEAD = (25.8, 10.8)     # the hole the video unit's lead comes down through


def on_arms(points) -> list:
    """`points`, `(along an arm, across it)`, on all four arms, in the drone's axes."""
    c = math.sqrt(0.5)
    turned = [((x - y) * c, (x + y) * c) for x, y in points]
    return [p for x, y in turned for p in ((x, y), (-y, x), (-x, -y), (y, -x))]


def tie_slots(face) -> Sketch:
    """Two slots for a cable tie round the battery's lead, through the canopy's back tab and the top plate under it."""
    return Sketch.rect(3.5 * mm, 1.8 * mm).on(face).at_each([(TIE_X * mm, side * 5 * mm) for side in (-1, 1)])


class Plate(Part):
    """A plate with a flat side across the end of each arm, notched between the arms on the drone's left and right, where it
    holds nothing. What both plates have: the clamps' sixteen screws."""

    process, material = "cut", "aluminium_6061"
    emissivity = 0.85  # black anodised: it sheds the boards' heat, and bare metal hardly radiates

    def outline(self, z: float):
        ends = on_arms([(PLATE_END, PLATE_HALF), (PLATE_END, -PLATE_HALF)])
        notches = [(u * NOTCH[0], v * NOTCH[1]) for u in (-1, 1) for v in (-1, 1)]
        corners = sorted([*ends, *notches], key=lambda p: math.atan2(p[1], p[0]))
        self.level = Datum.offset(self.origin, z * mm)
        self.plate = Extrude(Sketch.polygon(points=[(x * mm, y * mm) for x, y in corners]).on(self.level), PLATE_T * mm)

    def drilled(self, spec, points, face=None):
        return Holes(spec, at=[xyz(x=x * mm, y=y * mm) for x, y in points]).through(face or self.plate.end)


class BottomPlate(Plate):
    """The arms' lower plate: the battery hangs under it in two straps, and the camera's bracket stands on its front."""

    def build(self):
        self.outline(-GAP / 2 - PLATE_T)
        self.arm_screws = self.drilled(hole.clearance(M3), on_arms(CLAMP_SCREWS), self.plate.start)  # from below
        x, y = STRAP_AT
        self.straps = Extrude(Sketch.rect(*(v * mm for v in STRAP_SLOT)).on(self.plate.end).at_each(
            [(u * x * mm, v * y * mm) for u in (-1, 1) for v in (-1, 1)]), PLATE_T * mm, cut=True)
        self.window = Extrude(Sketch.rect(38 * mm, 34 * mm).on(self.plate.end), PLATE_T * mm, cut=True)
        self.camera_screws = self.drilled(hole.clearance(M3), CAMERA_SCREWS, self.plate.start)
        self.port("battery", self.plate.start, load="up")


class TopPlate(Plate):
    """The arms' upper plate: the two control boards stand on it, and the video transmitter hangs under it, which cools it."""

    def build(self):
        self.outline(PLATE_TOP - PLATE_T)
        self.arm_screws = self.drilled(hole.clearance(M3), on_arms(CLAMP_SCREWS))
        self.stack_screws = self.drilled(hole.clearance(M3), [(u * STACK, v * STACK) for u in (-1, 1) for v in (-1, 1)])
        r = VIDEO * math.sqrt(2)
        self.video_screws = self.drilled(hole.clearance(M2), [(r, 0), (-r, 0), (0, r), (0, -r)])
        self.canopy_screws = self.drilled(hole.clearance(M3), CANOPY_SCREWS)
        self.lead_hole = self.drilled(8 * mm, [VIDEO_LEAD])
        self.tie_slots = Extrude(tie_slots(self.plate.end), PLATE_T * mm, cut=True)
        self.lead_edge_at = Datum.frame(at=((VIDEO_LEAD[0] + 2.5) * mm, VIDEO_LEAD[1] * mm, (PLATE_TOP - PLATE_T / 2) * mm), normal="-z")
        self.port("lead_edge", self.lead_edge_at)  # where that lead bends over the hole's edge
        self.port("video", self.plate.start)
        self.port("deck", self.plate.end, load="down")

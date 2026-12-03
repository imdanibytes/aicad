"""The timing covers: two flat 1.5mm steel plates in front of the belt (the upper over the cam pulleys, the lower over
the crank's sprocket, the rollers and the pump's pulley), each held off the head's, the block's and the oil pump
housing's front faces on spacer posts by M6 bolts. Built in the engine's axes."""
from aicad import M6, Datum, Extrude, Holes, Part, Sketch, hole, mm
from model.frames import auto, pattern
from model.timing.dims import COVER_BACK, COVER_SPLIT, COVER_T, CRANK_HOLE

UPPER = ((-118.0, COVER_SPLIT), (118.0, COVER_SPLIT), (118.0, 345.0), (80.0, 385.0), (-80.0, 385.0),
         (-118.0, 345.0))
LOWER = ((-66.0, -46.0), (88.0, -46.0), (88.0, 190.0), (60.0, COVER_SPLIT), (-108.0, COVER_SPLIT), (-108.0, 40.0),
         (-72.0, 40.0), (-72.0, -24.0), (-74.0, -31.0), (-77.0, -38.0), (-77.0, -44.0))  # its lower left cut back
# round the oil filter (2mm clear of its can) and out under it round the low left post
UPPER_POSTS = ((0.0, 250.0), (0.0, 280.0))
LOWER_POSTS = ((0.0, 175.0), (78.0, -33.0), (-72.0, -35.0), (-80.0, 80.0))  # the low two clear of the crank
# pulley's Ø140 rim behind their bolts' heads (by 4mm or more), and of the oil pump housing's M8s (11mm or more);
# the -y one's tube 1mm over the housing's ledge (z -42) under it


class TimingCover(Part):
    process = "sheet"
    material = "steel"
    upper: bool = True

    def build(self):
        front = COVER_BACK - COVER_T
        self.plane = Datum.frame(at=(front * mm, 0 * mm, 0 * mm), normal="+x")
        outline = UPPER if self.upper else LOWER
        self.plate = Extrude(Sketch.polygon(points=[(y * mm, z * mm) for y, z in outline]).on(self.plane),
                             COVER_T * mm)
        posts = UPPER_POSTS if self.upper else LOWER_POSTS
        bolt_holes_at_f, bolt_holes_at_o = pattern(self, "bolt_holes_at", (front, 0, 0), '-x',
            [(front, y, z) for y, z in posts])
        self.bolt_holes = Holes(hole.clearance(M6), at=bolt_holes_at_o).through(bolt_holes_at_f)
        if not self.upper:
            self.crank_hole = Holes(CRANK_HOLE * mm).through(auto(self, front, 0, 0, '-x'))

    @property
    def designation(self) -> str:
        return f"{'upper' if self.upper else 'lower'} timing cover, 1.5mm DC01 steel"


class UpperCover(TimingCover):
    upper = True


class LowerCover(TimingCover):
    upper = False

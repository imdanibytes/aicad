"""A cast aluminium 3-arm spider (hub) grown from its brief: a 20mm bore on a 34mm boss at the centre, held fixed (a
shaft keyed in it); three 6mm bolt holes (14mm bosses) on a 50mm radius at 0, 120 and 240deg, each loaded 400N
tangentially, all the same way round (a torque, 3 x 400N x 50mm = 60Nm). Inside a 120mm circle, 10mm thick, margin 3.
A brief closed under turns of 120deg (but with one torque direction, so not under mirrors): its body should come out
3-fold symmetric (C3), not mirror symmetric."""
import math

from aicad import Datum, Length, N, Part, Sketch, mm
from aicad.kits.grown import Grow

R_BOLT = 50.0
ANGLES = (0.0, 120.0, 240.0)


class Spider(Part):
    process = "cast"
    material = "aluminium_a356"
    thickness: Length = 10 * mm
    load: float = 400.0  # N, tangential at each bolt

    def build(self):
        self.plane = Datum.frame(at=(0 * mm, 0 * mm, 0 * mm), normal="+z")  # u along x, v along y
        bolts = [(R_BOLT * math.cos(math.radians(a)), R_BOLT * math.sin(math.radians(a))) for a in ANGLES]
        # the hub held at three points on its ring, 120deg apart (Grow.pin holds at four, 90deg apart: not C3)
        hub_held = [(12.0 * math.cos(math.radians(a + 60)), 12.0 * math.sin(math.radians(a + 60))) for a in ANGLES]
        self.body = Grow(
            self.plane, thickness=self.thickness,
            space=Sketch.circle(60 * mm),
            keep=[Grow.hole((0 * mm, 0 * mm), 20 * mm, wall=7 * mm),
                  *(Grow.hole((x * mm, y * mm), 6 * mm, wall=4 * mm) for x, y in bolts)],
            loads=[Grow.bearing((x * mm, y * mm), 3 * mm, self.load * N,
                                toward=(-math.sin(math.radians(a)), math.cos(math.radians(a))))
                   for (x, y), a in zip(bolts, ANGLES)],
            supports=[Grow.fixed((x * mm, y * mm)) for x, y in hub_held],
            margin=3)


__main_part__ = Spider

"""Bought parts the catalogue has no entry for, as envelopes (process none): the hot end, its part-cooling fan, the
heated bed; and the 5mm-bore idlers (a GT2 20T idler on two 625s, vendor listings)."""
import dataclasses
import math

from aicad import M3, M5, Box, Cylinder, Datum, Holes, Length, Part, hole, mm, xyz
from aicad.parts import IDLER_20T, Idler

IDLER_20T_B5 = dataclasses.replace(IDLER_20T, name="GT2_IDLER_20T_6_B5", bore=5 * mm,
                                   source="a GT2 20T toothed idler on two 625s, 5mm bore (vendor listings; typical)")


def idler20() -> Idler:
    return Idler(spec=IDLER_20T_B5)


class HotEnd(Part):
    """A V6-class hot end with its heatsink fan, as an envelope (assumed, typical: E3D V6 62mm tip to top, a 28mm
    shroud): its back face against the toolhead plate, two M3 clearance holes through it 24mm apart (the screws go on
    into the plate's inserts). Origin: the nozzle's tip, under the heatsink's centre; the body is 28 wide, 30 deep,
    behind the origin by 15."""

    process = "none"
    material = "aluminium_6061"

    def build(self):
        self.nozzle = Cylinder(2 * mm, 4 * mm).at(0 * mm, 0 * mm, 0 * mm)
        self.block = Box(16 * mm, 20 * mm, 12 * mm).at(0 * mm, 0 * mm, 4 * mm)
        self.sink = Box(28 * mm, 30 * mm, 46 * mm).at(0 * mm, 0 * mm, 16 * mm)
        self.tip_frame = Datum.frame(at=(0 * mm, 0 * mm, 0 * mm), normal="-z")
        self.port("tip", self.tip_frame)
        self.mount = Holes(hole.clearance(M3), 30 * mm, at=[xyz(x=-12 * mm, z=50 * mm), xyz(x=12 * mm, z=50 * mm)]
                           ).through(self.sink.front)


class PartFan(Part):
    """A 4010 blower as an envelope (40 x 10 x 40, assumed): its origin the middle of its back face's lower edge."""

    process = "none"
    material = "abs"

    def build(self):
        self.body = Box(10 * mm, 40 * mm, 40 * mm).at(0 * mm, 0 * mm, 0 * mm)


class HeatedBed(Part):
    """A 235 x 235mm heated bed (a 4mm aluminium MIC-6 plate with a 24V silicone heater, assumed 6mm in all; it is
    bought): origin at the middle of its underside."""

    process = "none"
    material = "aluminium_6061"

    def build(self):
        self.plate = Box(235 * mm, 235 * mm, 6 * mm).at(0 * mm, 0 * mm, 0 * mm)


class Axle(Part):
    """A 5mm steel idler axle on a Ø12 x 6mm foot (a turned stud, assumed: M5 shoulder-screw-class steel): two M3 tapped holes
    in the foot 8mm apart, the plate's countersunk screws from under it. Origin: the foot's underside; port `base` faces down."""

    process = "cnc"
    material = "steel"
    length: Length = 30 * mm

    def build(self):
        self.foot = Cylinder(6 * mm, 6 * mm)
        self.shank = Cylinder(2.5 * mm, self.length - 6 * mm).at(0 * mm, 0 * mm, 6 * mm)
        self.taps = Holes(hole.tapped(M3), 5 * mm, at=[xyz(x=0 * mm, y=-4 * mm), xyz(x=0 * mm, y=4 * mm)]
                          ).through(self.foot.bottom)
        self.base_frame = Datum.frame(at=(0 * mm, 0 * mm, 0 * mm), normal="-z")
        self.port("base", self.base_frame)


SEAT3 = [(4.75 * math.cos(math.radians(a)), 4.75 * math.sin(math.radians(a))) for a in (90, 210, 330)]  # an idler post's three screws (mm)


class IdlerPost(Part):
    """A front-corner idler post (a turned steel stud, assumed: free-cutting steel): a Ø13 shoulder
    `shoulder` tall, for the high idler a Ø7 neck `neck` tall above it (through the low idler's height, whose flange is
    9mm out from its axis, the posts 13.25mm apart), and a 5mm pin to `length` for the idler stack. Three tapped M3 in its
    underside on a Ø9.5 circle (a spread pattern, so the joint is no hinge), the corner stand's countersunk M3 up from
    beneath. Origin: the shoulder's underside; port `base` faces down."""

    process = "cnc"
    material = "steel"
    length: Length = 40 * mm
    shoulder: Length = 21.5 * mm
    neck: Length = 0 * mm

    def build(self):
        self.foot = Cylinder(6.5 * mm, self.shoulder)
        top = self.shoulder
        if self.neck.value > 0:
            self.neck_body = Cylinder(3.5 * mm, self.neck).at(0 * mm, 0 * mm, self.shoulder)
            top = self.shoulder + self.neck
        self.pin = Cylinder(2.5 * mm, self.length - top).at(0 * mm, 0 * mm, top)
        self.taps = Holes(hole.tapped(M3), 5 * mm, at=[xyz(x=u * mm, y=v * mm) for u, v in SEAT3]).through(self.foot.bottom)
        self.base_frame = Datum.frame(at=(0 * mm, 0 * mm, 0 * mm), normal="-z")
        self.port("base", self.base_frame)

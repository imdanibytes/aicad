"""A cast aluminium bell crank grown from its brief: the pivot (a 12mm bore on a 22mm boss) at the origin, the input
pin (8mm on a 16mm boss) at (60, 0), the output pin (8mm on 16mm) at (0, 45). 900N at the input pin, -y; the pivot
fixed; the output link pushes back along x (its line), so the output pin is a one-sided contact: moment balance about
the pivot, 60 x 900 = 45 x 1200, the link pushing the body -x with 1200N. Inside a 90 x 70mm envelope round the
bosses, 10mm thick, margin 3."""
from aicad import Datum, Grow, Holes, Length, N, Part, Sketch, hole, mm

PIVOT = (0.0, 0.0)
INPUT = (60.0, 0.0)
OUTPUT = (0.0, 45.0)


def _p(p):
    return (p[0] * mm, p[1] * mm)


class BellCrank(Part):
    process = "cast"
    material = "aluminium_a356"
    thickness: Length = 10 * mm
    load: float = 900.0  # N at the input pin

    def build(self):
        # the bosses span x -11 to 68, y -11 to 53: the 90 x 70 envelope centred on that box
        cx, cy = (-11 + 68) / 2, (-11 + 53) / 2
        self.plane = Datum.frame(at=(0 * mm, 0 * mm, 0 * mm), normal="+z")  # u along x, v along y
        self.body = Grow(
            self.plane, thickness=self.thickness,
            space=Sketch.rect(90 * mm, 70 * mm).at(cx * mm, cy * mm),
            keep=[Grow.hole(_p(PIVOT), 11 * mm, wall=5.5 * mm),  # cast 1mm under, bored to 12 below
                  Grow.hole(_p(INPUT), 8 * mm, wall=4 * mm),
                  Grow.hole(_p(OUTPUT), 8 * mm, wall=4 * mm)],
            loads=[Grow.bearing(_p(INPUT), 4 * mm, self.load * N, toward="-v")],
            # a pin in a bore cannot be held at its centre (the bore is avoided): held at four points on the ring
            supports=[*(Grow.fixed((x * mm, y * mm)) for x, y in ((7, 0), (-7, 0), (0, 7), (0, -7))),
                      Grow.contact(((OUTPUT[0] - 5) * mm, OUTPUT[1] * mm), "-u")],
            margin=3)
        # the pivot bored to its fit. Grow.hole already cuts its bore at d, so a Holes at the same 12mm is refused
        # (no-effect): the brief states it 1mm under, as cast, and this bores it. machined(self.body.keep[0]) on a
        # Grow.hole keep fails the Grow itself (GC_MakeArcOfCircle, the probe's findings), so only the bore is marked
        self.pivot_at = Datum.frame(at=(PIVOT[0] * mm, PIVOT[1] * mm, self.thickness + 1 * mm), normal="+z")
        self.pivot_bore = Holes(hole.bore(12 * mm, fit="slide"), depth=self.thickness + 1 * mm).through(self.pivot_at)
        self.machined(self.pivot_bore)


__main_part__ = BellCrank

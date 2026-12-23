"""A centrifugal pump's volute casing: one grey-iron casting, machined, in a family of sizes.

The water leaves the impeller all round and is gathered by a passage that grows as it goes, then slows down in the
discharge neck. That passage is designed first, as a body of its own (`water`): the casing is what stands a wall
outside it, less the water. The two meet at the tongue, where the passage divides from the impeller's chamber."""
import math

from aicad import (
    Choice, Combine, Constrained, Count, Cylinder, Datum, Extrude, Fillet, Flag, Holes, Length, Part, Sketch, Skin, deg, mm,
    polar,
)


LAST = 10  # rings in the first run, 30deg apart from 30deg on


def _ring(centre, out, r, n=16):
    """A circle of radius `r` about `centre`, in the plane of `out` (a unit direction square to z) and z."""
    turns = [2 * math.pi * k / n for k in range(n)]
    return [((centre[0] + r * math.cos(a) * out[0]) * mm, (centre[1] + r * math.cos(a) * out[1]) * mm,
             r * math.sin(a) * mm) for a in turns]


class Casing(Part):
    process = "cast"
    material = "grey_iron"

    impeller: Length = 180 * mm  # the wheel's diameter
    inlet: Length = 100 * mm
    outlet: Length = 80 * mm
    width: Length = 24 * mm  # the chamber's, along the shaft
    wall: Length = 9 * mm
    lift: Length = 210 * mm  # the shaft to the discharge flange's face
    height: Length = 180 * mm  # the shaft over the floor
    bolts: Count = 8  # each flange's
    vent: Flag = True
    feet: Choice("none", "pair") = "pair"

    VARIANTS = {
        "80-180": {},
        "65-160": {"impeller": 160 * mm, "inlet": 80 * mm, "outlet": 65 * mm, "width": 20 * mm, "lift": 190 * mm,
                   "height": 160 * mm, "bolts": 4},
        "125-260": {"impeller": 260 * mm, "inlet": 150 * mm, "outlet": 125 * mm, "width": 38 * mm, "wall": 11 * mm,
                    "lift": 290 * mm, "height": 250 * mm},
        "80-180 hung": {"feet": "none", "vent": False},
    }

    def spiral(self, more):
        """The passage's rings, `more` (mm) outside the water, round the wheel and on up the neck. It passes
        its own start at the tongue, so it is built as two runs that meet at a ring."""
        base = self.impeller / mm / 2 * 1.06
        end = self.outlet / mm / 2
        throat = 0.8 * end
        rings = []
        for k in range(12):
            turn = math.radians(30 + 30 * k)
            r = throat * math.sqrt((k + 4.5) / 15.5)  # its area grows evenly, from nearly a third at the tongue
            at, out = base + 0.75 * r, (math.cos(turn), math.sin(turn))
            rings.append(_ring((at * out[0], at * out[1]), out, r + more))
        across = base + 0.75 * throat
        for f in (0.35, 0.7, 1.0):
            r = throat + (end - throat) * f
            rings.append(_ring((across, f * self.lift / mm), (1.0, 0.0), r + more))
        self.throat_r = throat * mm
        if not more:  # the core runs on through the flange
            rings.append(_ring((across, (self.lift + 2 * self.wall) / mm + 5), (1.0, 0.0), end))
        return rings

    def build(self):
        base, t = self.impeller / 2 * 1.06, self.wall
        middle = Datum.offset(self.origin, -self.width / 2)
        self.low = middle
        # the water
        rings = self.spiral(0)
        self.water = Extrude(Sketch.circle(base).on(self.low), self.width).apart()
        self.passage = Skin(rings, run=(0, LAST)).within(self.water)
        self.throat = Skin(rings, run=(LAST, len(rings) - 1)).within(self.water)
        self.inflow = Extrude(Sketch.circle(self.inlet / 2).on(self.water.end), 3 * self.wall + 0.45 * self.inlet + 5 * mm)
        self.tongue = Fillet(3 * mm, edges_between=(self.passage.side, self.throat.side))

        # the casting round it
        rings = self.spiral(t / mm)
        self.under = Datum.offset(self.origin, -self.width / 2 - t)
        self.case = Extrude(Sketch.circle(base + t).on(self.under), self.width + 2 * t)
        self.volute = Skin(rings, run=(0, LAST))
        self.neck = Skin(rings, run=(LAST, len(rings) - 1))
        # its studs stay clear of the passage behind it
        self.back = Extrude(Sketch.circle(base + 2.6 * t).on(self.case.start), self.throat_r - self.width / 2 + 1.5 * t)
        self.nozzle = Extrude(Sketch.circle(self.inlet / 2 + t).on(self.case.end), 0.45 * self.inlet)
        self.suction = Extrude(Sketch.circle(self.inlet / 2 + 45 * mm).on(self.nozzle.end), 2 * t)
        self.discharge = Extrude(Sketch.circle(self.outlet / 2 + 45 * mm).on(self.neck.end), 2 * t)
        if self.feet == "pair":
            self.foot = Extrude(self.stand(base).on(self.under), self.width + 2 * t)
        if self.vent:
            top = Datum.frame(at=(-20 * mm, base + 0.95 * self.outlet, 0 * mm), normal="-y")
            self.above = top
            self.tap = Extrude(Sketch.circle(13 * mm).on(top), until="next")

        # rounded as a casting is
        self.shoulder = Fillet(0.6 * t, edges_between=((self.volute.side, self.neck.side), self.case.end))
        self.root = Fillet(0.6 * t, edges_between=(self.nozzle.side, self.case.end))
        self.collar = Fillet(0.6 * t, edges_between=(self.suction.start, self.nozzle.side))
        self.cuff = Fillet(0.6 * t, edges_between=(self.discharge.start, self.neck.side))

        # hollowed, then machined
        self.casing = Combine(self.water, how="cut")
        self.opening = Holes(self.impeller + 4 * mm).through(self.back.end)
        half = 180 * deg / self.bolts
        self.suction_bolts = Holes(18 * mm, at=polar(self.bolts, self.inlet / 2 + 30 * mm, start=half)).through(self.suction.end)
        self.discharge_bolts = Holes(18 * mm, at=polar(self.bolts, self.outlet / 2 + 30 * mm, start=half)).through(self.discharge.end)
        self.studs = Holes(8.5 * mm, 1.3 * t, at=polar(12, base + 1.4 * t)).through(self.back.end)
        if self.vent:
            self.bleed = Holes(8.8 * mm).through(self.tap.start)

    def stand(self, base):
        """The foot: a floor pad and a web whose sides run up to touch a circle about the shaft."""
        k = Constrained()
        o, floor = k.point(0 * mm, 0 * mm, "shaft", fixed=True), -self.height
        half, up = 0.75 * self.impeller, 18 * mm
        a, b = k.point(-half, floor, "a"), k.point(half, floor, "b")
        c, d = k.point(half, floor + up, "c"), k.point(-half, floor + up, "d")
        r = 0.6 * base
        e, f = k.point(0.9 * r, 0.3 * r, "e"), k.point(-0.9 * r, 0.3 * r, "f")
        pad, right, left = k.line(a, b, "floor"), k.line(b, c, "right"), k.line(d, a, "left")
        side, over, other = k.line(c, e, "side"), k.arc(e, f, o, "over"), k.line(f, d, "other")
        k.horizontal(pad), k.vertical(right), k.vertical(left)
        k.up(o, a, floor), k.distance(a, b, 2 * half), k.across(o, b, half)
        k.up(b, c, up), k.equal(right, left)
        k.radius(over, r), k.tangent(side, over), k.tangent(other, over)
        return k.close()

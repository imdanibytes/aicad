"""The parts of a Strandbeest leg (shared by parts/leg.py and parts/strandbeest.py).

Intake. Purpose: a hand-cranked desk model of one leg of Theo Jansen's Strandbeest (given), a second leg on the
same crank 180 degrees out of phase (given, stretch). Bar lengths: Jansen's holy numbers at 2x, 1 unit = 2mm
(given). Process: FDM, PETG, 220 x 220 x 250mm bed, 0.4mm nozzle (given). Joints on bought M3 screws, a nut and
washers (given: "bought pins or screws"); an M3 screw with a captive nut, M3 washers 0.5mm and a 6mm D-shaft are
assumed. Bars 10mm wide, 4mm thick (6mm in layer 0), assumed.

Options. (1) One layer per bar: 7 bars, 7 layers, pins up to 7 layers long. (2) Colour the bars' conflict graph
(kin.py, analytic.py): bars that share a pin, or ever cross in plan, take different layers; every other pair
shares one. Three layers: layer 0 the crank and the two triangles, layer 1 bars j, c, f, layer 2 bar k. Chosen:
(2), the shortest pins (M3x10, x14), no layer skipped at any joint. (3) The hand crank on the axle: refused, bars j
and k sweep across the axle's position (0.2mm from it at crank 304 deg and 66 deg), so the axle must end at the
crank; the hand crank is the grip on the crank pin instead (a rotating handle on the crank's tip).

Printed: seven bars (the crank, bars j, k, c and f, the two triangles T1 and T2), the upright plate that holds
the crank axle and the fixed pivot, a floor plate it stands in, and the hand-crank grip.
Bought (process none): M3 screws with washers and a nut as the pins, a 6mm D-shaft axle.
"""
import math
from itertools import combinations

from aicad import (
    Angle,
    Assembly,
    D_SHAFT_6,
    M3,
    M3_FLAT,
    M3_HEATSET,
    Cylinder,
    Datum,
    Extrude,
    Holes,
    Part,
    Sketch,
    deg,
    hole,
    max_overhang,
    min_wall,
    mm,
    mm3,
    no_interference,
    reach,
    screw_fits,
    xyz,
)

import kin


class Link(Part):
    """One printed bar or triangle: slots between its pins, a clearance hole at each pin, a nut trap at the
    pins that carry the nut (on the face toward the upright), the crank's hub with its D bore.

    BODY names it in kin.BODY_DEF; SIDE +1 is a leg in front of the upright (layers grow toward +z), -1 behind
    it (printed upside down so the trap face is on the bed); FLIP puts the crank's arm along -x, which is how
    the second leg's crank sits 180 degrees on from the first on the same D flat."""

    process = "fdm"
    material = "petg"
    BODY = "C"
    SIDE = 1
    FLIP = False

    def build(self):
        spec = kin.BODY_DEF[self.BODY]
        thick = kin.thickness(spec["layer"]) * mm
        pts = kin.local(self.BODY)
        if self.FLIP:
            pts = {pin: (-x, y) for pin, (x, y) in pts.items()}
        for n, (p, q) in enumerate(spec["edges"]):
            (x0, y0), (x1, y1) = pts[p], pts[q]
            length = math.hypot(x1 - x0, y1 - y0)
            # a slot is the same turned half a turn: keep the sketch un-flipped so its faces' frames (and a D bore's
            # flat, read from them) do not depend on which way round the arm is drawn
            turn = (math.degrees(math.atan2(y1 - y0, x1 - x0)) + 90.0) % 180.0 - 90.0
            bar = Extrude(
                Sketch.slot((length + kin.W) * mm, kin.W * mm).at((x0 + x1) / 2 * mm, (y0 + y1) / 2 * mm, turn=turn * deg),
                thick,
            )
            self.add(f"bar{n}", bar)
        if "hub" in spec["kind"].values():
            self.add("hub", Extrude(Sketch.circle(8 * mm), thick))
        first = self.bar0
        toward_plate = first.start if self.SIDE > 0 else first.end
        outer = first.end if self.SIDE > 0 else first.start
        for pin, kind in spec["kind"].items():
            x, y = pts[pin]
            at = [xyz(x=x * mm, y=y * mm)]
            if kind in ("pass", "foot"):
                self.add(f"hole_{pin}", Holes(hole.clearance(M3), at=at).through(outer))
            elif kind[0] == "trap":
                self.add(f"hole_{pin}", Holes(hole.nut_trap(M3, depth=kind[1] * mm), at=at).through(toward_plate))
            elif kind == "hub":
                self.add(f"hole_{pin}", Holes(hole.bore(D_SHAFT_6, fit="press"), at=at).through(first.start))  # always from start: its flat faces +y

    def checks(self):
        yield min_wall()
        yield max_overhang()


def mirrored(cls):
    """The same bar for the leg behind the upright."""
    flip = cls.BODY == "C"
    return type(
        cls.__name__ + "B", (cls,), {"SIDE": -1, "FLIP": flip, "print_direction": (0, 0, -1), "__module__": cls.__module__}
    )


class Crank(Link):
    BODY = "C"


class BarJ(Link):
    BODY = "j"


class BarK(Link):
    BODY = "k"


class BarC(Link):
    BODY = "c"


class Tri1(Link):
    BODY = "T1"


class BarF(Link):
    BODY = "f"


class Tri2(Link):
    BODY = "T2"


CrankB = mirrored(Crank)
BarJB = mirrored(BarJ)
BarKB = mirrored(BarK)
BarCB = mirrored(BarC)
Tri1B = mirrored(Tri1)
BarFB = mirrored(BarF)
Tri2B = mirrored(Tri2)


class Collar(Part):
    """Single-leg model only: a hub on the back of the axle that holds the crank on it (the second leg's
    crank in the two-leg model)."""

    process = "fdm"
    material = "petg"
    SIDE = -1
    print_direction = (0, 0, -1)

    def build(self):
        self.hub = Extrude(Sketch.circle(8 * mm), kin.T0 * mm)
        self.bore = Holes(hole.bore(D_SHAFT_6, fit="press")).through(self.hub.end)

    def checks(self):
        yield min_wall()


class Axle(Part):
    """The crank axle: a 6mm D shaft (D_SHAFT_6), bought."""

    process = "none"
    material = "steel"

    def build(self):
        self.shaft = Extrude(Sketch.d_shape(D_SHAFT_6.d, D_SHAFT_6.flat), (kin.PLATE + 2 * (kin.T0 + kin.GAP0)) * mm)


def _rel(tip, zs):
    return tuple(z - tip for z in zs)


class Pin(Part):
    """A bought M3 screw, the washers between the layers it joins and its nut, one body, tip at z = 0.

    LENGTH is the screw under its head; WASHERS the z of each washer's lower face; NUT_Z the nut's lower
    face (None: no nut); HEX a hex bolt head (2mm: modelled round, across flats) in place of the socket head;
    TIP the z of the tip when it is placed in front of the upright. The nut is modelled round, as wide as
    its flats (5.5mm), so it sits in a hex pocket whichever way the bar has turned."""

    process = "none"
    material = "steel"
    LENGTH = 10.0
    WASHERS = ()
    NUT_Z = None
    NUT_H = 2.4
    HEX = False
    TIP = 6.5

    def build(self):
        self.shank = Cylinder(1.5 * mm, self.LENGTH * mm)
        for n, z in enumerate(self.WASHERS):
            self.add(f"washer{n}", self._disc(f"washer_level{n}", 3.5, z, kin.WASHER))
        if self.NUT_Z is not None:
            self.add("nut", self._disc("nut_level", M3.nut_af / mm / 2, self.NUT_Z, self.NUT_H))
        if self.HEX:
            self.add("head", Extrude(Sketch.circle(M3.nut_af / 2).on(self.shank.end), 2 * mm))
        else:
            self.add("head", Extrude(Sketch.circle(M3.head_d / 2).on(self.shank.end), M3.head_h))

    def _disc(self, name, r, z, h):
        level = Datum.offset(self.origin, z * mm)
        setattr(self, name, level)
        return Extrude(Sketch.circle(r * mm).on(level), h * mm)


class Pin2(Pin):
    """A joint of layers 0 and 1: M3x10 from the top of layer 1, its tip 0.5mm inside layer 0."""

    LENGTH = 10.0
    WASHERS = (5.5,)
    NUT_Z = 0.5
    TIP = 6.5


class Pin3(Pin):
    """A joint of layers 0, 1 and 2: M3x14."""

    LENGTH = 14.0
    WASHERS = (5.0, 9.5)
    NUT_Z = 0.5
    TIP = 7.0


class PinKnob(Pin):
    """The crank pin of the leg in front: M3x35, its head in the knob's counterbore."""

    LENGTH = 35.0
    WASHERS = (5.0, 9.5)
    NUT_Z = 0.5
    TIP = 7.0


class PinG2(Pin):
    """The fixed pivot of two legs: M3x40 through the upright (tip at z -23.5): two washers either side of the
    plate, a washer between each leg's layers, a plain nut behind the second leg."""

    LENGTH = 40.0
    TIP = -23.5
    WASHERS = _rel(-23.5, (5.0, 5.5, 12.0, -6.0, -5.5, -12.5))
    NUT_Z = -18.9 - TIP


class PinG1(Pin):
    """The fixed pivot of one leg: M3x25 through the upright (tip at z -8.5), a washer and a plain nut behind it."""

    LENGTH = 25.0
    TIP = -8.5
    WASHERS = _rel(-8.5, (5.0, 5.5, 12.0, -5.5))
    NUT_Z = -7.9 - TIP


class Knob(Part):
    """The hand crank's handle: a printed grip that spins free on the crank pin (a counterbored M3 screw head
    holds it on), the way a hand crank's handle does. 23.7mm tall so the M3x35 pin's tip ends 0.5mm past the nut."""

    process = "fdm"
    material = "petg"
    HEIGHT = 23.7

    def build(self):
        self.body = Cylinder(9 * mm, self.HEIGHT * mm)
        self.bore = Holes(hole.clearance(M3, seat="counterbore")).through(self.body.end)

    def checks(self):
        yield min_wall()


class Upright(Part):
    """The frame plate: holds the crank axle at O and the fixed pivot at G, stands in the floor plate's groove
    on three heat-set inserts in its bottom edge. Printed flat (106 x 212 x 10)."""

    process = "fdm"
    material = "petg"
    X0, X1, Y0, Y1 = -92.0, 14.0, -197.0, 16.0
    INSERT_X = (-70.0, -39.0, -8.0)

    def build(self):
        w, h = self.X1 - self.X0, self.Y1 - self.Y0
        self.plate = Extrude(Sketch.rect(w * mm, h * mm).at((self.X0 + self.X1) / 2 * mm, (self.Y0 + self.Y1) / 2 * mm), kin.PLATE * mm)
        self.axle_bore = Holes(hole.bore(6 * mm, fit="slide"), at=[xyz(x=0 * mm, y=0 * mm)]).through(self.plate.end)
        gx, gy = kin.G
        self.pivot_hole = Holes(hole.clearance(M3), at=[xyz(x=gx * mm, y=gy * mm)]).through(self.plate.end)
        self.inserts = Holes(
            hole.insert(M3_HEATSET), at=[xyz(x=x * mm, z=kin.PLATE / 2 * mm) for x in self.INSERT_X]
        ).through(self.plate.side["-v"])

    def checks(self):
        yield min_wall()


class Floor(Part):
    """The floor plate: 210 x 150 x 12, a groove for the upright's bottom edge, three countersunk M3 screws
    from underneath. Modelled in its print pose (z up); the assembly stands it with axis="+y"."""

    process = "fdm"
    material = "petg"
    X0, X1, DEPTH = -160.0, 50.0, 150.0
    THICK = 12.0
    GROOVE = 5.0

    def build(self):
        self.plate = Extrude(Sketch.rect((self.X1 - self.X0) * mm, self.DEPTH * mm).at((self.X0 + self.X1) / 2 * mm, 0 * mm), self.THICK * mm)
        groove_cx = (Upright.X0 + Upright.X1) / 2
        self.groove = Extrude(
            Sketch.rect((Upright.X1 - Upright.X0 + 4) * mm, (kin.PLATE + 0.5) * mm).on(
                self.plate.end, offset=((groove_cx - (self.X0 + self.X1) / 2) * mm, 0 * mm)
            ),
            self.GROOVE * mm,
            cut=True,
        )
        self.screws = Holes(
            hole.clearance(M3_FLAT, seat="countersink"), at=[xyz(x=x * mm, y=0 * mm) for x in Upright.INSERT_X]
        ).through(self.plate.start)

    def checks(self):
        yield min_wall()


class Mechanism(Assembly):
    """The leg (or two) on its upright and floor, in the linkage's own frame: x along the walk, y up, z out
    of the upright toward the viewer. The wrapper stands it up (parts/leg.py, parts/strandbeest.py)."""

    crank: Angle = 0 * deg
    BACK = False  # True: a second leg behind the upright, 180 degrees on

    def build(self):
        theta = math.radians(self.crank / deg)
        self.upright = Upright().at(0 * mm, 0 * mm, -kin.PLATE / 2 * mm)
        self.floor = Floor().at(0 * mm, (Upright.Y0 + Floor.GROOVE - Floor.THICK) * mm, 0 * mm, axis="+y")
        self.axle = Axle().at(0 * mm, 0 * mm, -(kin.PLATE / 2 + kin.GAP0 + kin.T0) * mm, turn=self.crank)
        self.leg("a", +1, theta)
        if self.BACK:
            self.leg("b", -1, theta + math.pi)
            gp = PinG2()
        else:
            self.collar = Collar().at(0 * mm, 0 * mm, -(kin.PLATE / 2 + kin.GAP0 + kin.T0) * mm, turn=self.crank)
            gp = PinG1()
        self.pivot = gp.at(kin.G[0] * mm, kin.G[1] * mm, gp.TIP * mm)

    def leg(self, p, side, tl):
        bodies = {
            "C": (Crank, CrankB), "j": (BarJ, BarJB), "k": (BarK, BarKB), "c": (BarC, BarCB),
            "T1": (Tri1, Tri1B), "f": (BarF, BarFB), "T2": (Tri2, Tri2B),
        }
        for name, (front, back) in bodies.items():
            x, y, phi = kin.pose(name, tl)
            if side < 0 and name == "C":
                phi -= math.pi  # the back crank's arm is drawn along -x
            z = kin.layer_z(kin.BODY_DEF[name]["layer"], side)
            self.add(f"{p}_{name}", (front if side > 0 else back)().at(x * mm, y * mm, z * mm, turn=math.degrees(phi) * deg))
        pts = kin.solve(tl)
        pins = {"J1": PinKnob if side > 0 else Pin3, "J2": Pin2, "J3": Pin2, "J4": Pin3, "J5": Pin2}
        for joint, cls in pins.items():
            pin = cls()
            x, y = pts[joint]
            if side > 0:
                self.add(f"{p}_pin_{joint}", pin.at(x * mm, y * mm, pin.TIP * mm))
            else:
                self.add(f"{p}_pin_{joint}", pin.at(x * mm, y * mm, -pin.TIP * mm, axis="-z"))
        if side > 0:
            self.add(f"{p}_knob", Knob().at(pts["J1"][0] * mm, pts["J1"][1] * mm, 21.5 * mm))

    def names(self):
        legs = ("a", "b") if self.BACK else ("a",)
        out = ["upright", "floor", "axle", "pivot"] + ([] if self.BACK else ["collar"])
        for p in legs:
            out += [f"{p}_{b}" for b in kin.BODY_DEF] + [f"{p}_pin_J{n}" for n in range(1, 6)]
        out.append("a_knob")
        return out

    def checks(self):
        names = self.names()
        # a nut trap's bridge layer (0.2mm over the bore, 1.41mm3) is drilled out by the screw: allowed there only
        traps = {frozenset(pair) for p in ("a", "b") for pair in (
            (f"{p}_C", f"{p}_pin_J1"), (f"{p}_T1", f"{p}_pin_J2"), (f"{p}_T1", f"{p}_pin_J3"),
            (f"{p}_T2", f"{p}_pin_J4"), (f"{p}_T2", f"{p}_pin_J5"))}
        for x, y in combinations(names, 2):
            allow = 1.5 * mm3 if frozenset((x, y)) in traps else 0 * mm3
            yield no_interference(getattr(self, x), getattr(self, y), allow=allow)
        for p in ("a", "b") if self.BACK else ("a",):
            g = lambda n: getattr(self, f"{p}_{n}")
            yield screw_fits(M3, 35 * mm if p == "a" else 14 * mm, through=self.a_knob.bore if p == "a" else g("k").hole_J1, into=g("C").hole_J1)
            yield screw_fits(M3, 10 * mm, through=g("j").hole_J2, into=g("T1").hole_J2)
            yield screw_fits(M3, 10 * mm, through=g("f").hole_J3, into=g("T1").hole_J3)
            yield screw_fits(M3, 14 * mm, through=g("k").hole_J4, into=g("T2").hole_J4)
            yield screw_fits(M3, 10 * mm, through=g("f").hole_J5, into=g("T2").hole_J5)
            # the heads face outward: a hex key reaches each one in place (the knob's counterbore for J1)
            yield reach(self.a_knob.bore if p == "a" else g("k").hole_J1)
            yield reach(g("j").hole_J2)
            yield reach(g("f").hole_J3)
            yield reach(g("k").hole_J4)
            yield reach(g("f").hole_J5)
        yield screw_fits(M3_FLAT, 12 * mm, through=self.floor.screws, into=self.upright.inserts)

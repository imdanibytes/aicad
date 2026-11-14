"""A spring-balanced desk lamp: two parallelogram arms on a swivelling yoke and a weighted steel foot.

Intake:
- Purpose: a desk lamp you push to any pose and that stays there (given), an Anglepoise/Luxo kind (given).
- Arms: a lower and an upper arm, 300mm between pins each (given "about 300mm"), each a parallelogram of two flat
  bars so the elbow block and the head block stay level (given); the yoke swivels on the foot (given); the head
  tilts on the head block (given).
- Balance: one extension spring per arm (assumed: one is enough at a desk lamp's ~0.5kg of head and arms), its
  rate, free length and initial tension from its wire, coil and coils (EN 13906-2's way; music wire, EN 10270-1 DH),
  anchored so its moment about the arm's pivot matches the arm's weight moment within 3% over the range (given:
  "a few percent"); the anchor and tail points are searched off-line (scratch/opt.py) for the model's own masses.
- Range (assumed): the lower arm 20 to 80deg above level, the upper arm -42 to 45deg; the head tilts +-60deg.
- Process (assumed): the bars, blocks and yoke cut from 5 and 8mm 6061 plate (cnc); the foot a turned steel disc
  (cnc); the shade printed in PETG; the LED module, heat sink, springs, switch, socket, cable and fasteners bought.
- Pivots (assumed): ISO 7379 6.5 M5 shoulder bolts with nylocs, the bars and blocks bored 6.5 H7 for them
  (shoulder f9: a running clearance fit); spring hooks on ISO 8734 4mm dowels pressed into the plates.
- The light (assumed): a 12V COB LED module (Ø40) on a 60mm round heat sink on top of the shade; a 2-core cable
  from the head down the arms, clipped to them, to a rocker switch and a DC socket in the foot.

Options considered:
1. Springs at the pivots of each arm, anchored on the yoke (lower) and on the elbow block (upper), each pulling a
   short tail behind the pivot. Chosen: each arm's balance is independent of the other's pose, because the
   parallelograms keep the elbow and head blocks level.
2. The Anglepoise 1227 layout: both arms' springs at the base, the upper arm driven by a rod down the lower arm.
   Its upper balance then couples to the lower arm's angle; more parts, harder to tune by hand.
3. A friction-held lamp (no springs): simpler, but it is not what was asked.

Layers (world y, mm): the yoke, elbow block and head block at [-4, 4]; the lower bars L1a [-10.2,-5.2] and L1b
[-16.4,-11.4] on -y; the upper bars L2a [5.2, 10.2] and L2b [11.4, 16.4] on +y; the lower spring at y -22.4, the
upper at +22.4. 1.2mm gaps hold ISO 7089 washers.
"""
import math

from aicad import thread
from aicad import (
    Angle,
    Assembly,
    Cylinder,
    Datum,
    Box,
    Extrude,
    Holes,
    Length,
    Part,
    Sketch,
    centre_of_mass,
    buy,
    check,
    deg,
    hole,
    kg,
    mass,
    mm,
    no_interference,
    xyz,
)
from aicad.kits import mech
from aicad.parts import DowelPin, Pivot, grips_ok
from aicad.parts import Foot as FOOT

G = 9.81  # m/s^2
# ---- the side view (x forward, z up, mm), the lamp as built: the lower arm at 45deg, the upper at 15deg
TH1, TH2 = 45.0, 15.0
L1 = L2 = 300.0
RANGE1 = (20.0, 80.0)  # the lower arm's angle above level
RANGE2 = (-42.0, 45.0)  # the upper arm's


def u(a, r=1.0):
    return (r * math.cos(math.radians(a)), r * math.sin(math.radians(a)))


def add(p, q):
    return (p[0] + q[0], p[1] + q[1])


def sub(p, q):
    return (p[0] - q[0], p[1] - q[1])


G1 = (-15.0, 175.0)  # the lower arm's main pivot on the yoke
G2 = add(G1, u(-20, 30))  # the parallel bar's
E1 = add(G1, u(TH1, L1))  # the elbow block's pins
E2 = add(G2, u(TH1, L1))
U1 = add(E1, (0.0, 35.0))  # 25 let L2a's bar reach pin e2's nut at -42deg  # the upper arm's pivots on the elbow block
U2 = add(U1, u(75, 30))
H1 = add(U1, u(TH2, L2))  # the head block's
H2 = add(U2, u(TH2, L2))
T = add(H1, (40.0, 0.0))  # the head's tilt pin

# ---- the springs: music wire d, mean coil D, active coils n, initial tension stress (MPa), and their anchor
# (from the pivot, in the still block's axes) and tail (radius, angle from the arm), from scratch/opt.py
SPRINGS = {
    "lower": dict(d=1.4, D=12.0, n=35, ti=110.0, anchor=(-80.00, -130.00), r=25.06, beta=147.33),
    "upper": dict(d=1.2, D=10.0, n=51, ti=110.0, anchor=(-78.17, -127.51), r=20.00, beta=144.58),
}
G_WIRE = 81500.0  # MPa, music wire (EN 13906-2 Table 2)


def spring_data(s):
    """rate (N/mm), initial tension (N), free length inside the hooks (mm) of a close-wound extension spring with
    two full machine loops (EN 13906-2: L0 = (n + 1) d + 2 Di)."""
    k = G_WIRE * s["d"] ** 4 / (8 * s["D"] ** 3 * s["n"])
    F0 = math.pi * s["d"] ** 3 * s["ti"] / (8 * s["D"])
    L0 = (s["n"] + 1) * s["d"] + 2 * (s["D"] - s["d"])
    return k, F0, L0


A1 = add(G1, SPRINGS["lower"]["anchor"])  # on the yoke
TAIL1 = add(G1, u(TH1 + SPRINGS["lower"]["beta"], SPRINGS["lower"]["r"]))  # on L1a, as built
A2 = add(U1, SPRINGS["upper"]["anchor"])  # on the elbow block
TAIL2 = add(U1, u(TH2 + SPRINGS["upper"]["beta"], SPRINGS["upper"]["r"]))  # on L2a, as built

# layers (world y)
CEN = (-4.0, 4.0)
L1A = (-10.2, -5.2)
L1B = (-16.4, -11.4)
L2A = (5.2, 10.2)
L2B = (11.4, 16.4)
SPRING_Y = 22.4
PIN = "ISO 7379 6.5 M5"
BORE = 6.5
EYE = 7.0  # an eye's radius round a pin
FOOT_R, FOOT_H = 115.0, 20.0
FEET_R, FEET_N = 105.0, 8  # SJ5303 bumpons under the foot
PUSH = 5.0  # N, a hand pressing the head down


def P(p, y=0.0):
    """A side-view point at world y, in a link's own axes (x, y the side view; z = -world y)."""
    return (p[0] * mm, p[1] * mm, -y * mm)


class Plate(Part):
    """A flat plate in its link's plane: strokes `PATHS` `WIDTH` wide, an eye round each pin, from world y `LAYER`;
    each pin bored 6.5 H7 for a shoulder bolt, each dowel 4mm H7 (pressed)."""

    process = "cut"
    material = "aluminium_6061"
    PATHS = []
    WIDTH = 12.0
    LAYER = CEN
    PINS = []
    DOWELS = []

    def build(self):
        y0, y1 = self.LAYER
        z0, t = -y1, y1 - y0
        self.plane = Datum.frame(at=(0 * mm, 0 * mm, z0 * mm), normal="+z")
        for i, path in enumerate(self.PATHS):
            self.add(f"bar{i}", Extrude(Sketch.stroke([(x * mm, y * mm) for x, y in path], self.WIDTH * mm).on(self.plane),
                                        t * mm))
        inner = {p for path in self.PATHS for p in path[1:-1]}
        ends = [p for path in self.PATHS for p in (path[0], path[-1]) if p not in inner]
        for i, (x, y) in enumerate(dict.fromkeys(ends)):  # round the ends; a corner is mitred
            self.add(f"eye{i}", Cylinder(EYE * mm, t * mm).at(x * mm, y * mm, z0 * mm))
        top = getattr(self, "bar0")
        self.bores = Holes(hole.bore(BORE * mm, fit="slide"),
                           at=[xyz(x=x * mm, y=y * mm) for x, y in self.PINS]).through(top.end)
        if self.process == "cut":
            self.allow("cut-small-hole", on=self.bores, reason="drilled and reamed 6.5 H7 after cutting")
        if self.DOWELS:
            self.dowel_holes = Holes(hole.dowel("ISO 8734 4"),
                                     at=[xyz(x=x * mm, y=y * mm) for x, y in self.DOWELS]).through(top.end)
            self.fit(self.dowel_holes, "H7")  # reamed after cutting: the m6 dowel pressed in
            self.allow("cut-small-hole", on=self.dowel_holes, reason="drilled and reamed 4 H7 after cutting")


def _tail_path(pivot, tail, end):
    return [[tail, pivot, end]]


class L1a(Plate):
    """The lower arm's main bar, with the spring's tail behind its pivot (a bell crank)."""

    PATHS = _tail_path(G1, TAIL1, E1)
    LAYER = L1A
    PINS = [G1, E1]
    DOWELS = [TAIL1]


class L1b(Plate):
    """The lower arm's parallel bar."""

    PATHS = [[G2, E2]]
    LAYER = L1B
    PINS = [G2, E2]


class L2a(Plate):
    """The upper arm's main bar, with its spring's tail behind the elbow."""

    PATHS = _tail_path(U1, TAIL2, H1)
    LAYER = L2A
    PINS = [U1, H1]
    DOWELS = [TAIL2]


class L2b(Plate):
    """The upper arm's parallel bar."""

    PATHS = [[U2, H2]]
    LAYER = L2B
    PINS = [U2, H2]


class YokePlate(Plate):
    """The yoke's upright, 8mm plate, screwed to the turntable: the lower arm's two pivots and its spring's anchor."""

    WIDTH = 20.0
    PATHS = [[(0.0, FOOT_H + 8 + 10), G1], [(0.0, FOOT_H + 8 + 10), G2], [(0.0, FOOT_H + 8 + 10), A1]]
    PINS = [G1, G2]
    DOWELS = [A1]


class ElbowBlock(Plate):
    """The elbow block, 8mm plate, kept level by the lower parallelogram: the lower bars' pins, the upper bars'
    pivots and the upper spring's anchor."""

    WIDTH = 18.0
    PATHS = [[E2, E1, U1, U2], [U1, A2]]
    PINS = [E1, E2, U1, U2]
    DOWELS = [A2]


class HeadBlock(Plate):
    """The head block, 8mm plate, kept level by the upper parallelogram: the upper bars' pins and the tilt pin."""

    WIDTH = 18.0
    PATHS = [[H2, H1, T]]
    PINS = [H1, H2, T]


class Turntable(Part):
    """The yoke's turntable, a 6061 disc turning on the foot about the swivel's shoulder bolt (its own z up)."""

    process = "cnc"
    material = "aluminium_6061"

    def build(self):
        self.disc = Cylinder(35 * mm, 8 * mm)
        self.bore = Holes(hole.bore(8 * mm, fit="slide"), at=[xyz(x=0 * mm, y=0 * mm)]).through(self.disc.end)


class FootDisc(Part):
    """The weighted foot: a turned steel disc (its own z up), tapped M6 in the middle for the swivel bolt."""

    process = "cnc"
    material = "steel"

    def build(self):
        self.disc = Cylinder(FOOT_R * mm, FOOT_H * mm)
        self.swivel = Holes(hole.tapped(thread.metric("M6"), thread_length=10 * mm), 13 * mm,
                            at=[xyz(x=0 * mm, y=0 * mm)]).through(self.disc.end)


class Box3(Part):
    """A bought box-shaped part standing on its own origin (its z up): `SIZE` (x, y, z) mm."""

    process = "none"
    material = "abs"
    SIZE = (10.0, 10.0, 10.0)

    def build(self):
        x, y, z = self.SIZE
        self.body = Box(x * mm, y * mm, z * mm)


class RockerSwitch(Box3):
    """A bought 12V rocker switch, 21 x 15mm, standing on the foot's top front (its leads into the foot)."""

    SIZE = (21.0, 15.0, 12.0)


class DcSocket(Box3):
    """A bought 5.5 x 2.1mm DC socket on the foot's top at the back, for the 12V plug-in supply."""

    SIZE = (14.0, 9.0, 11.0)


class Base(Assembly):
    """The foot, the turntable and the yoke's upright with the lower spring's anchor dowel: the lower linkage's
    ground."""

    def build(self):
        self.foot = FootDisc().at(0 * mm, 0 * mm, 0 * mm, axis="+y")
        self.feet = [FOOT("SJ5303").at(FEET_R * math.cos(2 * math.pi * i / FEET_N) * mm, 0 * mm,
                                       FEET_R * math.sin(2 * math.pi * i / FEET_N) * mm, axis="+y")
                     for i in range(FEET_N)]
        self.switch = RockerSwitch().at(75 * mm, FOOT_H * mm, 0 * mm, axis="+y")
        self.socket = DcSocket().at(-80 * mm, FOOT_H * mm, 0 * mm, axis="+y")
        self.turntable = Turntable().at(0 * mm, FOOT_H * mm, 0 * mm, axis="+y")
        self.yoke = YokePlate()
        # the anchor dowel: pressed through the yoke, out to -y past the spring's layer
        self.anchor = DowelPin("ISO 8734 4", length=32 * mm).at(A1[0] * mm, A1[1] * mm, -4 * mm, axis="+z")


class LowerMain(Assembly):
    """L1a and its tail dowel."""

    def build(self):
        self.bar = L1a()
        self.tail = DowelPin("ISO 8734 4", length=24 * mm).at(TAIL1[0] * mm, TAIL1[1] * mm, 5.2 * mm, axis="+z")


class UpperMain(Assembly):
    """L2a and its tail dowel."""

    def build(self):
        self.bar = L2a()
        self.tail = DowelPin("ISO 8734 4", length=24 * mm).at(TAIL2[0] * mm, TAIL2[1] * mm, -5.2 * mm, axis="-z")


class Elbow(Assembly):
    """The elbow block and the upper spring's anchor dowel."""

    def build(self):
        self.block = ElbowBlock()
        self.anchor = DowelPin("ISO 8734 4", length=32 * mm).at(A2[0] * mm, A2[1] * mm, 4 * mm, axis="-z")


class Shade(Part):
    """The shade, a printed PETG cup Ø100 x 60 (its own z down from its closed top), a hole in its top for the LED
    module's back to reach the heat sink above it."""

    process = "fdm"
    material = "petg"

    def build(self):
        self.cup = Cylinder(50 * mm, 60 * mm)
        self.inside = Extrude(Sketch.circle(48 * mm).on(self.cup.end), 57 * mm, cut=True)
        self.window = Extrude(Sketch.circle(21 * mm).on(self.cup.start), 3 * mm, cut=True)


class HeatSink(Part):
    """A bought 60mm round LED heat sink: a 4mm base and six radial fins 12mm tall (its own z up)."""

    process = "none"
    material = "aluminium_6061"

    def build(self):
        self.base = Cylinder(30 * mm, 4 * mm)
        for i in range(3):
            self.add(f"fin{i}", Box(58 * mm, 2 * mm, 12 * mm).at(0 * mm, 0 * mm, 4 * mm, turn=60 * i * deg))


class LedModule(Part):
    """A bought 12V COB LED module, Ø40 x 3 on its aluminium star (its own z down, its light out of z=3)."""

    process = "none"
    material = "aluminium_6061"

    def build(self):
        self.body = Cylinder(20 * mm, 3 * mm)


class HeadLug(Plate):
    """The head's lug, 5mm 6061, from the tilt pin down to the shade's top (screwed to it), in L1a's layer."""

    WIDTH = 14.0
    LAYER = L1A
    PATHS = [[(0.0, 0.0), (0.0, -25.0 + EYE)]]
    PINS = [(0.0, 0.0)]


class Head(Assembly):
    """The head, in its own axes about the tilt pin (as the head block's: x forward, y up): the lug, the shade
    below it, the heat sink on the shade's top and the LED module inside."""

    def build(self):
        self.lug = HeadLug()
        self.shade = Shade().at(45 * mm, -25 * mm, 0 * mm, axis="-y")
        self.sink = HeatSink().at(45 * mm, -25 * mm, 0 * mm, axis="+y")
        self.led = LedModule().at(45 * mm, -28 * mm, 0 * mm, axis="-y")


class HeadEnd(Assembly):
    """The head block and the head, tilted `tilt` about the tilt pin: the upper linkage's coupler."""

    tilt: Angle = 0 * deg

    def build(self):
        self.block = HeadBlock()
        self.head = Head().at(T[0] * mm, T[1] * mm, 0 * mm, turn=self.tilt)


class ExtensionSpring(mech.CoilSpring):
    """A music-wire extension spring, drawn as its coiled body between its hooks (the hooks are not drawn)."""

    material = "steel"


def _pivot(layers, sleeves=()):
    """A shoulder-bolt pivot through `layers` (world y spans, from its head's side at -y)."""
    return Pivot(PIN, layers=[(a * mm, b * mm) for a, b in layers], sleeves=sleeves)


class Lamp(Assembly):
    """The lamp at `shoulder` (the lower arm's turn from 45deg) and `elbow` (the upper arm's from 15deg)."""

    shoulder: Angle = 0 * deg
    elbow: Angle = 0 * deg
    tilt: Angle = 0 * deg
    DRAW_SPRINGS = True  # LampSweep (parts/lamp_sweep.py) leaves them out: turns_ok cannot stretch a spring

    def build(self):
        self.base = Base()
        self.l1a = LowerMain()
        self.l1b = L1b()
        self.elbow_end = Elbow()
        self.l2a = UpperMain()
        self.l2b = L2b()
        self.head_end = HeadEnd(tilt=self.tilt)
        b = {}
        b["g1"] = _pivot([L1A, CEN])
        b["g2"] = _pivot([L1B, CEN], sleeves=(1,))
        b["e1"] = _pivot([L1A, CEN])
        b["e2"] = _pivot([L1B, CEN], sleeves=(1,))
        b["u1"] = _pivot([CEN, L2A])
        b["u2"] = _pivot([CEN, L2B], sleeves=(1,))
        b["h1"] = _pivot([CEN, L2A])
        b["h2"] = _pivot([CEN, L2B], sleeves=(1,))
        b["t"] = _pivot([L1A, CEN])
        for k, v in b.items():
            setattr(self, f"pin_{k}", v)
        d = BORE * mm
        upper_parts = [self.l2a, self.l2b, self.head_end, b["u1"], b["u2"], b["h1"], b["h2"], b["t"]]
        self.lower = mech.Linkage(self.base, [
            mech.LinkPin("g1", self.base, G1, self.l1a, G1, d=d, bolt=[b["g1"]]),
            mech.LinkPin("g2", self.base, G2, self.l1b, G2, d=d, bolt=[b["g2"]]),
            mech.LinkPin("e1", self.l1a, E1, self.elbow_end, E1, d=d, bolt=[b["e1"]]),
            mech.LinkPin("e2", self.l1b, E2, self.elbow_end, E2, d=d, bolt=[b["e2"]]),
        ], drive="g1", range=((RANGE1[0] - TH1) * deg, (RANGE1[1] - TH1) * deg), at=self.shoulder, normal="-y",
            carried={self.elbow_end: upper_parts}, name="shoulder")
        self.lower.place()
        # the elbow block only moves along (a parallelogram): the upper linkage's plane moves with it
        a1 = math.radians(TH1 + self.shoulder.value)
        shift = (L1 * math.cos(a1) - (E1[0] - G1[0]), L1 * math.sin(a1) - (E1[1] - G1[1]))
        self.shift = shift
        self.upper = mech.Linkage(self.elbow_end, [
            mech.LinkPin("u1", self.elbow_end, U1, self.l2a, U1, d=d, bolt=[b["u1"]]),
            mech.LinkPin("u2", self.elbow_end, U2, self.l2b, U2, d=d, bolt=[b["u2"]]),
            mech.LinkPin("h1", self.l2a, H1, self.head_end, H1, d=d, bolt=[b["h1"]]),
            mech.LinkPin("h2", self.l2b, H2, self.head_end, H2, d=d, bolt=[b["h2"]]),
        ], drive="u1", range=((RANGE2[0] - TH2) * deg, (RANGE2[1] - TH2) * deg), at=self.elbow, normal="-y",
            origin=(shift[0] * mm, 0 * mm, shift[1] * mm), carried={self.head_end: [b["t"]]}, name="elbow")
        # upper.place() would place its ground (the elbow block) a second time (bad-joint): place its links here
        for link in (self.l2a, self.l2b, self.head_end):
            pu, pv, turn = self.upper.pose(link)
            x, _, z = self.upper.world(pu, pv)
            link.at(x * mm, 0 * mm, z * mm, turn=turn * deg, axis="-y")
        for lk, names in ((self.lower, ("g1", "g2", "e1", "e2")), (self.upper, ("u1", "u2", "h1", "h2"))):
            for n in names:
                x, _, z = lk.world(*lk.pin_point(n))
                b[n].at(x * mm, 0 * mm, z * mm, axis="+y")
        tx, tz = self.tilt_pin()
        b["t"].at(tx * mm, 0 * mm, tz * mm, axis="+y")
        # the springs, between their dowels at this pose
        for name, anchor, tail, y in (("lower", self.anchor1(), self.tail1(), -SPRING_Y),
                                      ("upper", self.anchor2(), self.tail2(), SPRING_Y)):
            if not self.DRAW_SPRINGS:
                break
            s = SPRINGS[name]
            k, F0, L0 = spring_data(s)
            dx, dz = tail[0] - anchor[0], tail[1] - anchor[1]
            L = math.hypot(dx, dz)
            hook = s["D"] - s["d"]
            body = L - 2 * hook
            spec = mech.CompressionSpring(s["d"] * mm, s["D"] * mm, s["n"], body * mm, material="music_wire")
            ax, az = anchor[0] + dx / L * hook, anchor[1] + dz / L * hook
            setattr(self, f"spring_{name}", ExtensionSpring(spec=spec, length=body * mm).at(
                ax * mm, y * mm, az * mm, axis=(dx / L, 0, dz / L)))
        self.port("shoulder_motion", self.lower)
        self.port("elbow_motion", self.upper)

    # ---- where things are at a pose (side view, mm)
    def th1(self):
        return TH1 + self.shoulder.value

    def th2(self):
        return TH2 + self.elbow.value

    def anchor1(self):
        return A1

    def tail1(self, th1=None):
        th1 = self.th1() if th1 is None else th1
        s = SPRINGS["lower"]
        return add(G1, u(th1 + s["beta"], s["r"]))

    def anchor2(self, th1=None):
        th1 = self.th1() if th1 is None else th1
        return add(self._shift(th1), A2)

    def tail2(self, th1=None, th2=None):
        th1 = self.th1() if th1 is None else th1
        th2 = self.th2() if th2 is None else th2
        s = SPRINGS["upper"]
        return add(self._shift(th1), add(U1, u(th2 + s["beta"], s["r"])))

    def _shift(self, th1):
        return sub(u(th1, L1), sub(E1, G1))

    def tilt_pin(self):
        th1, th2 = self.th1(), self.th2()
        return add(self._shift(th1), add(T, sub(u(th2, L2), u(TH2, L2))))

    # ---- the engineering checks aicad has no kit for: the balance, the springs, the tip
    def _side(self, *parts):
        """Mass (kg) and side-view centre (x, z mm) of `parts`, as built."""
        m = mass(*parts)
        c = centre_of_mass(*parts)
        return m.to(kg), (c[0].to(mm), c[2].to(mm))

    def _groups(self):
        """The masses that move together: still, rotating with each bar about its pivot, carried level by the
        elbow block, carried level by the head block (kg, side-view centres as built)."""
        th1 = self.th1()
        sh = self._shift(th1)
        g = {
            "still": self._side(self.base, self.pin_g1, self.pin_g2),
            "l1a": self._side(self.l1a) + (G1,),
            "l1b": self._side(self.l1b) + (G2,),
            "elbow": self._side(self.elbow_end, self.pin_e1, self.pin_e2, self.pin_u1, self.pin_u2),
            "l2a": self._side(self.l2a) + (add(U1, sh),),
            "l2b": self._side(self.l2b) + (add(U2, sh),),
            "head": self._side(self.head_end, self.pin_h1, self.pin_h2, self.pin_t),
        }
        if self.DRAW_SPRINGS:  # a spring's weight: half on each end (taken here with the block it is anchored on)
            g["springs"] = self._side(self.spring_lower, self.spring_upper)
        return g

    @staticmethod
    def _rot(p, c, d):
        a = math.radians(d)
        x, z = p[0] - c[0], p[1] - c[1]
        return (c[0] + x * math.cos(a) - z * math.sin(a), c[1] + x * math.sin(a) + z * math.cos(a))

    def _weight_torques(self, th1, th2):
        """The weight's moment (N.mm, lowering) about the lower arm's drive and the upper arm's at (th1, th2):
        virtual work, each bar turning about its own pivot, the blocks moving level."""
        g = self._groups()
        b1, b2 = self.th1(), self.th2()
        lower = upper = 0.0
        for k, piv in (("l1a", G1), ("l1b", G2)):
            m, c, p = g[k]
            r = self._rot(c, p, th1 - b1)
            lower += m * (r[0] - p[0])
        beyond = sum(g[k][0] for k in ("elbow", "l2a", "l2b", "head"))
        lower += beyond * L1 * math.cos(math.radians(th1))
        for k in ("l2a", "l2b"):
            m, c, p = g[k]
            r = self._rot(c, p, th2 - b2)
            upper += m * (r[0] - p[0])
        upper += g["head"][0] * L2 * math.cos(math.radians(th2))
        return G * lower, G * upper

    @staticmethod
    def _spring_torque(s, pivot, tail, anchor):
        """The spring's moment about `pivot` (N.mm, raising), its length and force."""
        k, F0, L0 = spring_data(s)
        dx, dz = anchor[0] - tail[0], anchor[1] - tail[1]
        L = math.hypot(dx, dz)
        F = F0 + k * (L - L0)
        rx, rz = tail[0] - pivot[0], tail[1] - pivot[1]
        return F / L * (rx * dz - rz * dx), L, F

    def _balance(self, arm, th):
        b1, b2 = self.th1(), self.th2()
        if arm == "lower":
            tg = self._weight_torques(th, b2)[0]
            ts, L, F = self._spring_torque(SPRINGS["lower"], G1, self.tail1(th), A1)
        else:
            tg = self._weight_torques(b1, th)[1]
            sh = self._shift(b1)
            ts, L, F = self._spring_torque(SPRINGS["upper"], add(U1, sh), self.tail2(b1, th), self.anchor2(b1))
        return tg, ts, L, F

    @staticmethod
    def _seg_dist(p, a, b):
        ax, az = b[0] - a[0], b[1] - a[1]
        t = max(0.0, min(1.0, ((p[0] - a[0]) * ax + (p[1] - a[1]) * az) / (ax * ax + az * az)))
        return math.hypot(a[0] + t * ax - p[0], a[1] + t * az - p[1])

    def _cable_points(self, th1, th2):
        """The cable's route (x, y, z mm) at (th1, th2): the head block, the upper arm's L2b near each end (outside
        it, +y), through a grommet in the elbow block, the lower arm's L1b near each end (outside it, -y), the yoke,
        the switch on the foot."""
        sh = self._shift(th1)
        d2 = sub(u(th2, L2), u(TH2, L2))
        a2, a1 = u(th2), u(th1)
        out2, out1 = (-a2[1] * 9, a2[0] * 9), (-a1[1] * 9, a1[0] * 9)  # along the bar's top edge
        u2 = add(U2, sh)
        e2 = add(G2, u(th1, L1))
        pts = [
            (add(add(T, (-12.0, 11.0)), add(sh, d2)), 19.0),
            (add(add(u2, u(th2, L2 - 25)), out2), 19.0),
            (add(add(u2, u(th2, 25)), out2), 19.0),
            (add(add(E1, (-14.0, 12.0)), sh), 0.0),  # the grommet through the elbow block
            (add(add(e2, u(th1 + 180, 25)), out1), -19.0),
            (add(add(G2, u(th1, 25)), out1), -19.0),
            ((G1[0] + 10, G1[1] - 40), -19.0),  # a clip on the yoke
            ((75.0, FOOT_H + 12), 0.0),  # the switch
        ]
        return [(p[0], y, p[1]) for p, y in pts]

    def checks(self):
        lengths = []
        for i in range(13):
            th1 = RANGE1[0] + (RANGE1[1] - RANGE1[0]) * i / 12
            for j in range(19):
                th2 = RANGE2[0] + (RANGE2[1] - RANGE2[0]) * j / 18
                pts = self._cable_points(th1, th2)
                lengths.append((sum(math.dist(a, b) for a, b in zip(pts, pts[1:])), th1, th2))
        lo, hi = min(lengths), max(lengths)
        cut = math.ceil(hi[0] * 1.05 / 10) * 10 + 2 * 10  # 5% slack, and 10mm at each end's terminal
        yield check("cable never stretched: its cut (longest route + 5%) covers every pose", cut - 20 >= hi[0],
                    measured=f"route {lo[0]:.0f} to {hi[0]:.0f}mm (longest at lower {hi[1]:.0f}deg, upper "
                    f"{hi[2]:.0f}deg), cut {cut}mm", expected=f">= {hi[0]:.0f}mm")
        yield check("cable's route changes under 50mm over the range (the joints neither pull nor bunch it)",
                    hi[0] - lo[0] < 50, measured=f"{hi[0] - lo[0]:.0f}mm; its loose loop {(cut - 20) - lo[0]:.0f}mm "
                    f"at its shortest (lower {lo[1]:.0f}deg, upper {lo[2]:.0f}deg)", expected="< 50mm")
        yield buy(f"2 x 0.5mm2 PVC flex, 5mm OD, {cut}mm", 1, why="the LED's lead, head to switch")
        yield buy("12V 1A plug-in supply, 5.5 x 2.1mm plug", 1, why="powers the 12V COB module")
        yield buy("cable clips, 5mm, self-adhesive", 6, why="hold the lead to the bars and the yoke")
        yield buy("rubber grommet 5mm in 8mm hole", 1, why="the lead through the elbow block")
        yield from grips_ok(self)
        yield mech.fits_ok(self)
        if not self.DRAW_SPRINGS:
            return
        # the balance: five poses of each arm, folded to reaching
        for arm, rng in (("lower", RANGE1), ("upper", RANGE2)):
            worst, rows = 0.0, []
            for i in range(5):
                th = rng[0] + (rng[1] - rng[0]) * i / 4
                tg, ts, L, F = self._balance(arm, th)
                e = ts / tg - 1
                worst = max(worst, abs(e))
                rows.append(f"{th:.0f}deg {ts / 1000:.3f}/{tg / 1000:.3f}N.m ({e * 100:+.1f}%)")
                yield check(f"{arm} arm balanced at {th:.0f}deg: spring moment within 3% of the weight's",
                            abs(e) <= 0.03, measured=f"{e * 100:+.2f}% (spring {ts / 1000:.3f}N.m, weight "
                            f"{tg / 1000:.3f}N.m, spring {L:.1f}mm at {F:.1f}N)", expected="within +-3%")
        # the springs over their range: never slack, body and hooks within EN 13906-2's / Shigley's static limits
        for arm, rng in (("lower", RANGE1), ("upper", RANGE2)):
            s = SPRINGS[arm]
            k, F0, L0 = spring_data(s)
            Ls, Fs = [], []
            for i in range(41):
                th = rng[0] + (rng[1] - rng[0]) * i / 40
                _, _, L, F = self._balance(arm, th)
                Ls.append(L)
                Fs.append(F)
            spec = mech.CompressionSpring(s["d"] * mm, s["D"] * mm, s["n"], L0 * mm, material="music_wire")
            Rm = float(spec.Rm) if isinstance(spec.Rm, (int, float)) else spec.Rm.value
            d, D, F = s["d"], s["D"], max(Fs)
            tau = spec.k * 8 * F * D / (math.pi * d ** 3)
            C1 = D / d  # the hook's bend radius is the coil's
            KA = (4 * C1 ** 2 - C1 - 1) / (4 * C1 * (C1 - 1))
            sigma = F * (KA * 16 * D / (math.pi * d ** 3) + 4 / (math.pi * d ** 2))
            yield check(f"{arm} spring stays stretched past its free length {L0:.1f}mm (never slack)",
                        min(Ls) > L0 + 1, measured=f"{min(Ls):.1f} to {max(Ls):.1f}mm", expected=f"> {L0 + 1:.1f}mm")
            yield check(f"{arm} spring body shear at its longest under 0.45 Rm (EN 13906-2, static)",
                        tau < 0.45 * Rm, measured=f"{tau:.0f}MPa at {F:.1f}N (k {k:.3f}N/mm, F0 {F0:.1f}N)",
                        expected=f"< {0.45 * Rm:.0f}MPa (Rm {Rm:.0f})")
            yield check(f"{arm} spring hook bending at its longest under 0.75 Rm (Shigley 10-35, static)",
                        sigma < 0.75 * Rm, measured=f"{sigma:.0f}MPa", expected=f"< {0.75 * Rm:.0f}MPa")
        # the springs' lines clear of the pivots' nuts in their layers (turns_ok cannot sweep a stretching spring)
        nut = (SPRINGS["lower"]["D"] + SPRINGS["lower"]["d"]) / 2 + 4.6  # its outside radius + an M5 nyloc's
        lo = min(self._seg_dist(p, A1, self.tail1(th))
                 for th in [RANGE1[0] + (RANGE1[1] - RANGE1[0]) * i / 40 for i in range(41)]
                 for p in (G1, G2, add(G2, u(th, L1))))
        yield check("lower spring clear of the nuts in its layer over the range", lo > nut,
                    measured=f"{lo:.1f}mm", expected=f"> {nut:.1f}mm")
        b1 = self.th1()
        sh = self._shift(b1)
        nut = (SPRINGS["upper"]["D"] + SPRINGS["upper"]["d"]) / 2 + 4.6
        lo = min(self._seg_dist(p, self.anchor2(b1), self.tail2(b1, th))
                 for th in [RANGE2[0] + (RANGE2[1] - RANGE2[0]) * i / 40 for i in range(41)]
                 for p in (add(U1, sh), add(U2, sh)))
        yield check("upper spring clear of the nuts in its layer over the range", lo > nut,
                    measured=f"{lo:.1f}mm", expected=f"> {nut:.1f}mm")
        # the tip: the whole lamp's centre inside its feet at every pose, any swivel, with 5N pressed down on the head
        g = self._groups()
        b1, b2 = self.th1(), self.th2()
        total = sum(v[0] for v in g.values())
        apothem = FEET_R * math.cos(math.radians(180 / FEET_N))
        worst = None
        for i in range(14):
            th1 = RANGE1[0] + (RANGE1[1] - RANGE1[0]) * i / 13
            for j in range(20):
                th2 = RANGE2[0] + (RANGE2[1] - RANGE2[0]) * j / 19
                d1 = sub(u(th1, L1), u(b1, L1))
                d2 = sub(u(th2, L2), u(b2, L2))
                mx = g["still"][0] * g["still"][1][0]
                if "springs" in g:
                    mx += g["springs"][0] * g["springs"][1][0]
                for k in ("l1a", "l1b"):
                    m, c, p = g[k]
                    mx += m * self._rot(c, p, th1 - b1)[0]
                mx += g["elbow"][0] * (g["elbow"][1][0] + d1[0])
                for k in ("l2a", "l2b"):
                    m, c, p = g[k]
                    mx += m * (self._rot(c, p, th2 - b2)[0] + d1[0])
                head_x = g["head"][1][0] + d1[0] + d2[0]
                mx += g["head"][0] * head_x
                x = mx / total
                # moments about the feet's edge on the head's side: weight holding, the 5N push tipping
                hold = total * G * (apothem - abs(x))
                push = PUSH * (abs(head_x) - apothem)
                ratio = hold / push if push > 0 else float("inf")
                if worst is None or ratio < worst[0]:
                    worst = (ratio, th1, th2, x, head_x)
        ratio, th1, th2, x, hx = worst
        yield check(f"lamp stands with {PUSH:.0f}N pressed down on the head at its worst pose, any swivel "
                    f"(feet's apothem {apothem:.0f}mm)", ratio >= 1.25,
                    measured=f"{ratio:.2f}x at lower {th1:.0f}deg, upper {th2:.0f}deg (centre {x:.0f}mm out, head "
                    f"{hx:.0f}mm out, {total:.2f}kg)", expected=">= 1.25x")
        yield check("lamp under 8kg", total < 8.0, measured=f"{total:.2f}kg", expected="< 8kg")


__main_part__ = Lamp

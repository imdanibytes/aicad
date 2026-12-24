"""A spring-balanced desk lamp: two parallelogram arms on a swivelling yoke, a steel foot, an LED head that tilts.

Intake (the brief, practice/depth-after-lamp-probe): two arms of about 300mm, each kept parallel by a parallelogram
(a main bar and a rod bar), on a yoke that swivels on a weighted foot; a head that tilts; extension springs that hold
each arm wherever it is left; bought pivots; an LED module and its heat sink in the head, its cable down the arms to a
switch in the base.

How it works: the yoke (ground) carries the lower parallelogram A-B-C-D (main bar A-C, rod bar B-D, the elbow block
C-D); the elbow block therefore never turns, and carries the upper parallelogram E-F-G-H (main bar E-G, rod bar
F-H, the head bracket G-H), so the head bracket stays level whatever the arms do, and the head tilts on it.
Each arm is balanced by one extension spring from a post above its pivot on the block that does not turn (the yoke,
the elbow block) to a pin on its main bar: the spring's moment about the pivot follows sin of the arm's angle from
upright, as the weight's does (a zero-length spring's geometry; the spring's initial tension takes up most of its free
length, so the residual is a few percent).

Plane and layers: every link is built in its own x, y (the side view: x forward, y up) at drive 0 (the lower arm
upright, the upper horizontal) and placed by `mech.Linkage(normal="-y")`, so its own z is the world's -y. The blocks
(yoke, elbow, head bracket) are 12mm plates at z -6..6; the main bars ride on +z (lower 6.5..11.5, upper on 6mm bosses
at 12.5..17.5), the rod bars on -z (lower -11.5..-6.5, upper -17.5..-12.5); the upper spring hangs at z +30, the lower
at z -28, beyond every bar.

Parts: made (cnc, 6061): the yoke and its base, the elbow block, the head bracket, four flat bars (20x5, 12x5, 16x5,
10x5), the shade with its pivot lug; the foot is a 230mm steel disc 15.5mm thick (5.1kg), turned. Bought: ISO 7379
shoulder bolts (5mm shoulder, M4) at the eight arm pivots and the head's, one ISO 7379 6.5 M5 as the swivel, two music
wire extension springs, the LED module and its heat sink (typical: a 10W COB on a 60mm pin heat sink), a rocker switch,
a 5.5x2.1 DC jack and a 12V wall adapter, the flex (igus CF9 3 x 0.14mm2, 4mm: catalogue).

Options: (1) one spring per arm on the zero-length geometry (a post above the pivot on the block that stays level,
a pin up the main bar), chosen: it balances at every angle with no cam; (2) two springs per arm in parallel, kept in
reserve if the forces grow; (3) a counterweight behind the yoke, rejected: it doubles the moving mass and the lamp's
reach over its foot. The spring geometry and the springs were picked by a least-squares study (scratch/spring_opt.py)
within springs_ok's limits, then confirmed by balance_ok (lower 2.8%, upper 3.8% of the largest gravity moment).

Checks (the brief's list): mech.turns_ok over each arm and both together (no link, bolt, spring or the flex
touching), mech.turns_ok of the head's tilt, mech.springs_ok (stress, loops, never slack, within L_n at every pose),
mech.balance_ok (within 5%), mech.fits_ok (5 H8 on the shoulders' f9: clearance), cables_ok over both arms and the
tilt (bend radius 5 x d moving, never stretched: every span has length and slack, clear of every part), and the
tip-over check (the centre of mass within 80% of the foot's radius at full reach).

Setups (machining-parts): the plates and bars are profiles cut from 12mm and 5mm 6061 plate in one setup on their
face, the bosses on the elbow and bracket a second setup from the other face; the spring posts and pins are 4mm
dowels pressed in afterwards (drawn as one with their parts). Edges are broken 0.3mm (not drawn).
Not modelled: friction in the pivots (it holds the residual), the switch's body (a typical rocker in the base's
front), the wall adapter.
"""
import math

from aicad import (Angle, Assembly, Box, Cylinder, Datum, Extrude, Holes, Part, Shell, Sketch, centre_of_mass, check,
                   deg, hole, joint, mass, mm, mm2, M4, M5, xyz)
from aicad.kits import mech
from aicad.parts import ShoulderBolt
from aicad.kits.wiring import Cable, CableSpec, cables_ok

# the pins, in the side view's (x forward, y up) at drive 0: lower arm upright, upper arm horizontal
A, B = (0.0, 100.0), (26.0, 85.0)          # yoke: main bar, rod bar (B 30mm from A, 60deg off the arm's range)
C, D = (0.0, 400.0), (26.0, 385.0)         # elbow block: the lower bars' ends (C - A = D - B: a parallelogram)
E, F = (0.0, 450.0), (0.0, 490.0)          # elbow block: the upper bars' roots (E-F upright: 30deg off its range)
G, H = (300.0, 450.0), (300.0, 490.0)      # head bracket
T = (330.0, 470.0)                          # the head's tilt pivot on the bracket
LOWER_A, LOWER_B = 45.0, 200.0              # the lower spring: its post 45mm above A, its pin 200mm up the main bar
UPPER_A, UPPER_B = 30.0, 180.0              # the upper spring: its post 30mm above E, its pin 180mm along the bar
P1 = (A[0], A[1] + LOWER_A)
Q1 = (A[0], A[1] + LOWER_B)
P2 = (E[0], E[1] + UPPER_A)
Q2 = (E[0] + UPPER_B, E[1])
W_LOWER_SPRING, W_UPPER_SPRING = -28.0, 30.0
HALF = 6.0                                   # a block plate's half thickness
SHOULDER = "ISO 7379 5 M4"

# the springs (EN 13906-2, music wire, half loops so a 4mm post goes through each); rates and tensions set by
# balance_ok's least-squares proposal
LOWER_SPRING = mech.ExtensionSpec(1.5 * mm, 18 * mm, 28, initial_stress=80, loops="half")
UPPER_SPRING = mech.ExtensionSpec(1.6 * mm, 19.2 * mm, 28, initial_stress=80, loops="half")

FLEX = "CF9_3X014"  # igus chainflex CF9 3 x 0.14mm2, 4mm, 5 x d moving: a 10W 12V LED draws 0.83A


class Shoulder(ShoulderBolt):
    """An ISO 7379 shoulder bolt whose shoulder carries its f9 (the catalogue's tolerance) for fits_ok, which reads a
    class only where a part declares it."""

    def build(self):
        super().build()
        self.fit(self.shoulder, "f9")


def _p(x, y, z=0.0):
    return (x * mm, y * mm, z * mm)


class Block(Part):
    """A 12mm 6061 plate in the side view's plane (z -6..6); subclasses add its outline, bosses, posts and the
    tapped holes the shoulder bolts thread into."""

    process = "cnc"
    material = "aluminium_6061"

    def plate(self, name, x0, x1, y0, y1):
        self.add(name, Extrude(Sketch.rect((x1 - x0) * mm, (y1 - y0) * mm).at((x0 + x1) / 2 * mm, (y0 + y1) / 2 * mm,
                                                                              -HALF * mm), 2 * HALF * mm))

    def ear(self, name, p, r, z0=-HALF, z1=HALF):
        self.add(name, Extrude(Sketch.circle(r * mm).at(p[0] * mm, p[1] * mm, z0 * mm), (z1 - z0) * mm))

    def tap(self, name, p, face_z, normal, screw=M4):
        """A tapped hole for a pivot's shoulder bolt, from the face at z = face_z, and the port the bolt seats on (its
        shoulder's end on that face's plane, the bolt's head 6mm (the shoulder) further out)."""
        d = self.add(f"{name}_mouth", Datum.frame(at=_p(0, 0, face_z), normal=normal))
        out = 1 if normal == "+z" else -1
        self.add(f"{name}_tap", Holes(hole.tapped(screw, thread_length=9 * mm), 11 * mm,
                                      at=[xyz(x=p[0] * mm, y=p[1] * mm)]).through(d))
        self.port(f"pin_{name}", self.add(f"{name}_seat", Datum.frame(at=_p(p[0], p[1], face_z + out * 6.0),
                                                                     normal=normal)))

    def post(self, name, p, z0, z1):
        """A 4mm spring post (a dowel pressed in, drawn as one with the plate) from z0 to z1, its port at the spring's
        layer."""
        self.add(name, Extrude(Sketch.circle(2 * mm).at(p[0] * mm, p[1] * mm, min(z0, z1) * mm), abs(z1 - z0) * mm))


class Yoke(Block):
    """The yoke: a 70 x 60 x 20mm base on the swivel (its M5 tapped from below, on the foot's axis), an upright 12mm
    plate holding pins A and B and the lower spring's post above A on its -z side; the switch sits in the base's
    front."""

    def build(self):
        self.base = Box(70 * mm, 20 * mm, 60 * mm).at(0 * mm, 26 * mm, -30 * mm)
        self.plate("stem", -12, 12, 36, 156)
        self.plate("web", 0, 26, 75, 95)
        self.ear("b_ear", B, 10)
        self.tap("A", A, HALF, "+z")
        self.tap("B", B, -HALF, "-z")
        self.post("spring_post", P1, -HALF, W_LOWER_SPRING - 4)
        self.port("spring", self.add("spring_at", Datum.frame(at=_p(P1[0], P1[1], W_LOWER_SPRING), normal="+z")))
        under = self.add("swivel_mouth", Datum.frame(at=_p(0, 16, 0), normal="-y"))
        self.swivel_tap = Holes(hole.tapped(M5, thread_length=10 * mm), 13 * mm,
                                at=[xyz(x=0 * mm, z=0 * mm)]).through(under)
        self.allow("cnc-undercut", on=self.base, reason="the spring post over the base is a 4mm dowel pressed in "
                   "after machining (drawn as one with the yoke), so the base's top is milled before it is there")
        # the cable arrives at the switch's terminal on the base's top, beside the stem
        self.port("switch", self.add("switch_at", Datum.frame(at=_p(-20, 36 + 2, -28), normal="+y")))


class Elbow(Block):
    """The elbow block: pins C and D (the lower bars), E and F (the upper bars, on 6mm bosses so they ride outside
    the lower bars), the upper spring's post above E on its +z side."""

    def build(self):
        self.plate("stem", -12, 12, 388, 500)
        self.plate("web", 0, 26, 375, 395)
        self.ear("d_ear", D, 10)
        self.ear("e_boss", E, 8, HALF, 2 * HALF)
        self.ear("f_boss", F, 8, -2 * HALF, -HALF)
        self.tap("C", C, HALF, "+z")
        self.tap("D", D, -HALF, "-z")
        self.tap("E", E, 2 * HALF, "+z")
        self.tap("F", F, -2 * HALF, "-z")
        self.post("spring_post", P2, HALF, W_UPPER_SPRING + 4)
        self.port("spring", self.add("spring_at", Datum.frame(at=_p(P2[0], P2[1], W_UPPER_SPRING), normal="+z")))
        # the cable passes the elbow on the block's front edge, mid-plate, running down
        self.port("cable", self.add("cable_at", Datum.frame(at=_p(-8, 440, -HALF - 2), normal="-y")))


class Bracket(Block):
    """The head bracket: pins G and H (on bosses, as at the elbow) and the head's tilt pin T on its +z face."""

    def build(self):
        self.plate("stem", 288, 342, 440, 500)
        self.ear("g_boss", G, 8, HALF, 2 * HALF)
        self.ear("h_boss", H, 8, -2 * HALF, -HALF)
        self.tap("G", G, 2 * HALF, "+z")
        self.tap("H", H, -2 * HALF, "-z")
        self.tap("T", T, HALF, "+z")
        self.port("tilt", self.add("tilt_at", Datum.frame(at=_p(T[0], T[1], HALF), normal="+z")))
        self.port("cable", self.add("cable_at", Datum.frame(at=_p(335, 462, -HALF - 2), normal="+y")))


class Bar(Part):
    """A 6061 flat bar from pin p0 to pin p1 (its ends round), in the layer z0..z1, its pivot holes 5mm H8 on the
    shoulder bolts' 5mm f9."""

    process = "cnc"
    material = "aluminium_6061"
    WIDTH = 20.0
    Z0, Z1 = 6.5, 11.5
    P0, P1 = A, C

    def build(self):
        (x0, y0), (x1, y1) = self.P0, self.P1
        length = math.hypot(x1 - x0, y1 - y0)
        turn = math.degrees(math.atan2(y1 - y0, x1 - x0))
        self.bar = Extrude(Sketch.slot((length + self.WIDTH) * mm, self.WIDTH * mm).at(
            (x0 + x1) / 2 * mm, (y0 + y1) / 2 * mm, self.Z0 * mm, turn=turn * deg), (self.Z1 - self.Z0) * mm)
        for name, (x, y) in (("root", self.P0), ("tip", self.P1)):
            d = self.add(f"{name}_at", Datum.frame(at=_p(0, 0, self.Z1), normal="+z"))
            h = self.add(f"{name}_hole", Holes(5 * mm, at=[xyz(x=x * mm, y=y * mm)]).through(d))
            self.fit(h, "H8")
        self.extra()

    def extra(self):
        pass


class LowerMain(Bar):
    """The lower main bar, 20x5, A to C, with the lower spring's 4mm pin 180mm up it, reaching across to -z."""

    def extra(self):
        self.pin = Extrude(Sketch.circle(2 * mm).at(Q1[0] * mm, Q1[1] * mm, (W_LOWER_SPRING - 4) * mm),
                           (self.Z0 - W_LOWER_SPRING + 4) * mm)
        self.port("spring", self.add("spring_at", Datum.frame(at=_p(Q1[0], Q1[1], W_LOWER_SPRING), normal="+z")))


class LowerRod(Bar):
    """The lower rod bar, 12x5, B to D; the cable is tied to its outer face (two cable ties), running down."""

    WIDTH = 12.0
    Z0, Z1 = -11.5, -6.5
    P0, P1 = B, D

    def extra(self):
        # the lower stop's flex leaves toward the switch, behind the yoke's B bolt
        # the flex lies on the bar's outer face along its back edge (6.7mm off its axis), so it passes beside the B and
        # D bolts' heads (4.5mm radius); the lower stop's flex leaves toward the switch
        for i, (y, n) in enumerate(((320.0, "-y"), (130.0, (-0.45, -0.9, 0)))):
            self.port(f"cable_{i}", self.add(f"cable_{i}_at", Datum.frame(at=_p(26 - 6.7, y, self.Z0 - 2), normal=n)))


class UpperMain(Bar):
    """The upper main bar, 16x5, E to G, the upper spring's pin 160mm along it, reaching out to +z."""

    WIDTH = 16.0
    Z0, Z1 = 12.5, 17.5
    P0, P1 = E, G

    def extra(self):
        self.pin = Extrude(Sketch.circle(2 * mm).at(Q2[0] * mm, Q2[1] * mm, self.Z1 * mm),
                           (W_UPPER_SPRING + 4 - self.Z1) * mm)
        self.port("spring", self.add("spring_at", Datum.frame(at=_p(Q2[0], Q2[1], W_UPPER_SPRING), normal="+z")))


class UpperRod(Bar):
    """The upper rod bar, 10x5, F to H; the cable tied to its outer face, running back to the elbow."""

    WIDTH = 10.0
    Z0, Z1 = -17.5, -12.5
    P0, P1 = F, H

    def extra(self):
        # the stop by F sends the flex down off the bar (square to it), behind the elbow's D bolt
        for i, (x, n) in enumerate(((180.0, "-x"), (15.0, "-y"))):
            self.port(f"cable_{i}", self.add(f"cable_{i}_at", Datum.frame(at=_p(x, 490, self.Z0 - 2.9), normal=n)))


class Shade(Part):
    """The head's shade: a 90mm 6061 cup 60mm deep, 1.5mm wall, open below, its pivot lug (16 x 5mm) standing on
    its top to the tilt pin T at z 6.5..11.5; the cable leaves through a grommet in its top."""

    process = "cnc"
    material = "aluminium_6061"

    def build(self):
        self.cup = Cylinder(45 * mm, 60 * mm).at(360 * mm, 365 * mm, 0 * mm, axis="+y")
        self.hollow = Shell(self.cup.bottom, 1.5 * mm)
        self.lug = Extrude(Sketch.rect(16 * mm, 46 * mm).at(T[0] * mm, (424 + 23) * mm, 6.5 * mm), 5 * mm)
        self.lug_eye = Extrude(Sketch.circle(8 * mm).at(T[0] * mm, T[1] * mm, 6.5 * mm), 5 * mm)
        d = self.add("pivot_at", Datum.frame(at=_p(0, 0, 11.5), normal="+z"))
        self.pivot_hole = Holes(5 * mm, at=[xyz(x=T[0] * mm, y=T[1] * mm)]).through(d)
        self.fit(self.pivot_hole, "H8")
        self.port("pivot", self.add("pivot_port", Datum.frame(at=_p(T[0], T[1], HALF), normal="+z")))
        self.port("cable", self.add("cable_at", Datum.frame(at=_p(321, 415, -26), normal="-x")))


class HeatSink(Part):
    """A 60mm round pin heat sink, 20mm tall (bought; typical for a 10W COB), screwed under the shade's top."""

    process = "none"
    material = "aluminium_6063"

    def build(self):
        self.body = Cylinder(30 * mm, 20 * mm).at(360 * mm, 403.4 * mm, 0 * mm, axis="+y")
        self.port("pivot", self.add("pivot_port", Datum.frame(at=_p(T[0], T[1], HALF), normal="+z")))


class LedModule(Part):
    """A 10W 12V COB LED module on a 50mm star board, 3mm thick (bought; typical)."""

    process = "none"
    material = "aluminium_6061"

    def build(self):
        self.board = Cylinder(25 * mm, 3 * mm).at(360 * mm, 400.3 * mm, 0 * mm, axis="+y")
        self.port("pivot", self.add("pivot_port", Datum.frame(at=_p(T[0], T[1], HALF), normal="+z")))


class Foot(Part):
    """The foot: a 230mm steel disc 15.5mm thick (S235, turned; 5.1kg), the swivel's shoulder bolt up through its middle
    from a 14mm counterbore 5mm deep."""

    process = "cnc"
    material = "steel"

    def build(self):
        self.disc = Cylinder(115 * mm, 15.5 * mm)
        self.bore = Extrude(Sketch.circle(3.25 * mm).on(self.disc.top), 15.5 * mm, cut=True)
        self.cbore = Extrude(Sketch.circle(7 * mm).on(self.disc.bottom), 5 * mm, cut=True)
        self.fit(self.bore, "H8")
        self.port("swivel", self.add("swivel_at", Datum.frame(at=(0 * mm, 0 * mm, 5 * mm), normal="-z")))


class Lamp(Assembly):
    """The lamp at `lower` (the lower arm's turn from upright: 0 upright, -75deg reaching forward), `upper` (the
    upper arm's from horizontal: +60deg up, -60deg folded down) and `tilt` (the head's, -20 to 45deg: at -30 the shade's back rim meets the bracket)."""

    lower: Angle = -40 * deg
    upper: Angle = 0 * deg
    tilt: Angle = 0 * deg

    def build(self):
        self.foot = Foot()
        self.yoke = Yoke()
        self.elbow = Elbow()
        self.bracket = Bracket()
        self.lower_main = LowerMain()
        self.lower_rod = LowerRod()
        self.upper_main = UpperMain()
        self.upper_rod = UpperRod()
        self.shade = Shade()
        self.heatsink = HeatSink()
        self.led = LedModule()
        bolts = {}
        for name in "ABCDEFGHT":
            bolts[name] = self.add(f"bolt_{name}", Shoulder(SHOULDER, length=6 * mm))
        self.swivel = Shoulder("ISO 7379 6.5 M5", length=10 * mm)
        joint(self.foot.swivel, self.swivel.axis)
        lm, lr, um, ur = self.lower_main, self.lower_rod, self.upper_main, self.upper_rod
        self.lower_lk = mech.Linkage(self.yoke, [
            mech.LinkPin("A", self.yoke, A, lm, A, d=5 * mm, bolt=bolts["A"]),
            mech.LinkPin("B", self.yoke, B, lr, B, d=5 * mm, bolt=bolts["B"]),
            mech.LinkPin("C", self.elbow, C, lm, C, d=5 * mm, bolt=bolts["C"]),
            mech.LinkPin("D", self.elbow, D, lr, D, d=5 * mm, bolt=bolts["D"]),
        ], drive="A", range=(-75 * deg, 0 * deg), at=self.lower, normal="-y", name="lower arm")
        self.lower_lk.place()
        self.upper_lk = mech.Linkage(self.elbow, [
            mech.LinkPin("E", self.elbow, E, um, E, d=5 * mm, bolt=bolts["E"]),
            mech.LinkPin("F", self.elbow, F, ur, F, d=5 * mm, bolt=bolts["F"]),
            mech.LinkPin("G", self.bracket, G, um, G, d=5 * mm, bolt=bolts["G"]),
            mech.LinkPin("H", self.bracket, H, ur, H, d=5 * mm, bolt=bolts["H"]),
        ], drive="E", range=(-60 * deg, 60 * deg), at=self.upper, normal="-y", name="upper arm",
            carried={self.bracket: [self.shade, self.heatsink, self.led, bolts["T"]]})
        self.upper_lk.place()
        for name, part in (("A", self.yoke), ("B", self.yoke), ("C", self.elbow), ("D", self.elbow),
                           ("E", self.elbow), ("F", self.elbow), ("G", self.bracket), ("H", self.bracket),
                           ("T", self.bracket)):
            joint(getattr(part, f"pin_{name}"), bolts[name].axis)
        joint(self.bracket.tilt, self.shade.pivot, flip=True, turn=self.tilt)
        for bolt in list(bolts.values()) + [self.swivel]:
            self.allow("parts-overlap", on=bolt, reason="the shoulder bolt's thread in its tapped hole: the tap drill "
                       "is drawn, the thread is cosmetic")
        joint(self.shade.pivot, self.heatsink.pivot, flip=True)
        joint(self.shade.pivot, self.led.pivot, flip=True)
        self.tilt_swing = mech.Swing(self.shade, about=self.bracket.tilt, range=(-20 * deg, 45 * deg), at=self.tilt,
                                     carried=[self.heatsink, self.led], rides=[bolts["T"]])
        self.lower_spring = mech.ExtensionSpring(LOWER_SPRING, self.yoke.spring, lm.spring, pin=4 * mm)
        self.upper_spring = mech.ExtensionSpring(UPPER_SPRING, self.elbow.spring, um.spring, pin=4 * mm)
        self.cable = Cable(FLEX, ends=(self.shade.cable, self.yoke.switch),
                           via=[ur.cable_0, ur.cable_1, lr.cable_0, lr.cable_1])
        self.allow("cable-unfixed", reason="each stop on a bar is a nylon cable tie round the bar and the flex (a "
                   "lamp's flex is tied, not clipped): the catalogue's clips are screw or adhesive mounts")

    def checks(self):
        arms = [self.lower_lk, self.upper_lk]
        # both arms together: swept alone, the lower arm leaves the upper arm (grounded on its elbow block) and the
        # springs where they are built, so only the pair is a true sweep
        yield mech.turns_ok(self, arms, name="sweep both arms")
        yield mech.turns_ok(self, self.tilt_swing)
        yield mech.springs_ok(self, arms)
        yield mech.balance_ok(self, arms, within=0.05)
        yield mech.fits_ok(self)
        yield from cables_ok(self, by=[self.lower_lk, self.upper_lk, self.tilt_swing])
        # tip-over (aicad has no stance check for a lamp): the centre of mass, seen from above, inside the foot's rim
        # with 20% of its radius to spare, as built and at full reach (the lower arm at -75deg, the upper horizontal)
        total = mass(self).value
        for name, angle in (("as built", None), ("full reach", -75.0)):
            x, y = self._com_xy(angle, total)
            r = math.hypot(x, y)
            yield check(f"centre of mass inside the foot, {name} (within 80% of its 115mm radius)", r < 92,
                        measured=f"{r:.1f}mm from the swivel's axis ({total / 1000:.2f}kg)", expected="< 92mm")

    def _com_xy(self, lower_angle, total):
        """The whole lamp's centre of mass (x, y mm, world) with the lower arm at `lower_angle` (None: as built) and
        the upper arm as built: each lower link moved by its planar motion, the upper arm and head by the elbow's."""
        c = centre_of_mass(self)
        com = [c[0].value * total, c[1].value * total, c[2].value * total]
        if lower_angle is None or self.upper.value != 0:
            return com[0] / total, com[1] / total
        upper = [self.upper_main, self.upper_rod, self.bracket, self.shade, self.heatsink, self.led] + [
            getattr(self, f"bolt_{n}") for n in "EFGHT"]
        groups = [(self.lower_main, [self.lower_main, self.bolt_A]), (self.lower_rod, [self.lower_rod]),
                  (self.elbow, [self.elbow, self.bolt_C, self.bolt_D] + upper)]
        for link, parts in groups:
            m = self.lower_lk.planar(link, lower_angle)
            n, o, t = m.normal, m.origin, math.radians(m.turn)
            for part in parts:
                pm = mass(part).value
                p = [v.value for v in centre_of_mass(part)]
                r = [p[i] - o[i] for i in range(3)]  # Rodrigues' turn about n through o, then the shift
                cr = (n[1] * r[2] - n[2] * r[1], n[2] * r[0] - n[0] * r[2], n[0] * r[1] - n[1] * r[0])
                dot = sum(n[i] * r[i] for i in range(3))
                q = [o[i] + r[i] * math.cos(t) + cr[i] * math.sin(t) + n[i] * dot * (1 - math.cos(t)) + m.shift[i]
                     for i in range(3)]
                for i in range(3):
                    com[i] += pm * (q[i] - p[i])
        return com[0] / total, com[1] / total


__main_part__ = Lamp

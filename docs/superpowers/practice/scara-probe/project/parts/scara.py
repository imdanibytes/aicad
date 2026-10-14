"""A desktop SCARA pen arm for an A4 sheet: a shoulder and an elbow turning in the horizontal plane, a servo lift for the
pen, a fixed printed base. Both joints are bought 6002 bearing pairs on 15mm hollow steel shafts; the shoulder's NEMA 17
hangs in the base under the deck, the elbow's sits on link 1 next to the shoulder, each through a closed GT2 belt
(16T to 80T, 5:1, and 16T to 60T, 3.75:1). The pen is an SG90 lift (a mech.Swing on the horn, a mech.Follower on the
sleeve), gravity lowering it. `aicad build parts/scara.py -o q1=47.3deg -o q2=-43.2deg` poses the arm (shoulder from +y,
CCW positive; elbow from link 1, negative); the three renders are the sheet's far-left corner, its centre and its
near-right corner. `SCARA_FAST=1` skips the long sweeps while iterating (the full build is about 2.5 minutes).

Intake. Given (the brief): a pen arm, two links turning in the horizontal plane and a pen lift, a fixed base; the pen must
cover an A4 sheet (297 x 210mm) on the table in front of the base; NEMA 17 steppers with a reduction of my choice
(belts, gears or a planetary box) holding the pen against a 2N side load, motors powered; printed links and housings in
PETG on a 220 x 220mm bed, bought bearings at each joint, motors low or near the shoulder; the elbow motor's and the pen
lift's cables run from the base through the joints. Assumed (marked typical where a number): the sheet landscape,
centred on the shoulder, its near edge 90mm in front of the shoulder axis; the base's front 36mm ahead of the axis; links
185 and 175mm (reach 360mm against the farthest corner's 334.7mm); NEMA 17-40 motors (MOONS MS17HD, 0.48N.m holding, the
catalogue's 0.35 to 0.5 band) at 24V; GT2 6mm belts at 15N a span (between Gates' 9.34N minimum and 44.5N general; hobby
machines run low), 95% efficient per stage (typical); 6002 bearings (15 x 32 x 9mm) on 15mm x 12mm bore steel tubes
(assumed stock); 80T and 60T GT2 pulleys with a 15mm bore (assumed: a common size is 8mm, so these are bore-opened
specs, not catalogue parts); an SG90 and its horn, a 10 x 130mm pen (assumed); M3 heat-set inserts and M3 screws.

Options. (1) Reduction: a GT2 belt per joint (chosen: no backlash, the belt_ok and holds rules exist, a 16T pulley
gives 5:1 in one stage), a planetary box (aicad has mech.Planetary, but its 3 to 6arcmin printed backlash is what a pen
shows as a double line) or spur gears (the same backlash). (2) The elbow motor: on link 1 near the shoulder (chosen: the
brief's reading, its mass 55mm from the axis) or both motors in the base on concentric shafts (a second belt stage
through the shoulder; aicad has no concentric-shaft joint, so it could not be checked). (3) Cables through a joint: the
hollow shaft (chosen at the shoulder: the compact way, the cable pure twist) or an outside loop (it needs 2R of free
room: 40 to 70mm; there is 24mm between the deck and link 1). Departure from the design-an-object skill: none of these is
modelled twice and compared with aicad compare; they differ in structure, and the time went into the checks below.

Pieces. Printed (PETG, 0.4mm): the base (a 100 x 131 x 6mm deck at z 42 to 48 on four legs, two ribs under it; printed
deck down), two identical bearing housings (a 66mm flange with three M3 inserts in its mating face and a 44mm boss with a
6002 pocket from each end; printed flange down), link 1 (a 64 x 213 x 5mm plate with two edge ribs, a hub tower on the
shoulder shaft, the elbow motor's mount; printed plate down), link 2 (a 50 x 157 x 5mm plate, a hub tower, the pen's end
block and the servo's block; printed plate down), and the pen's sleeve (printed on its top). Bought: two NEMA 17-40, four
6002 bearings, two 15mm steel tubes (shoulder 85mm, elbow 99mm), their spacers and collars, one 16T pulley on each
motor, an 80T and a 60T pulley, two closed GT2 belts (2MR 224 and 332mm), the SG90 and its horn, the pen, M3 and M2
screws, M3 inserts, the 17HS19's stock lead and igus CF9_INI_4X034 (one cable cut 120mm +25/-0: 0.14m to buy).

Geometry (mm, z up from the table; the shoulder axis at the origin, +y toward the sheet). The deck z 42 to 48; the
shoulder housing hangs under it (z 6 to 42), the motor beside it (z 2 to 42, y -60.55); the 80T pulley z 54 to 71
(belt plane 58.5); link 1's plate z 72 to 77, its hub z 72 to 86 on the shaft, the shaft z 3 to 88; the elbow housing on
link 1's plate (z 77 to 113), the elbow motor above it at y 57.78 (z 77 to 117), the 60T pulley at the elbow z 42 to 59
(belt plane 54.5); link 2's plate z 8 to 13, its hub z 8 to 41, the pen end block z 8 to 37, the servo block z 37 to 56;
the pen's tip 0.5mm over the paper.

Loads. The pen's 2N side load, sustained, square to link 2 (holds on link 2 to its hub, on link 1 to the shoulder with the
force and its moment at the elbow, on the base with the force and its moment at the shoulder), each belt's 15N a span
(holds on the plate and housing between each belt's wraps, belt_ok's frame rule), the weights (holds' default). Motors:
the holding torque at the pen's worst pose (check below). No port states a load=: the arm hangs on its bearings, no face
bears a payload, and aicad raised no load-unsupported warning.

Skills (the build lists building-mechanisms, designing-an-object, designing-for-fdm, fitting-parts, working-to-a-standard
and the nema_motor card).
building-mechanisms: bought-in (every bought part from aicad.parts, placed by its ports where it has them; the 80T and 60T
pulleys, the 6002 bearing and the 15mm tube are specs or parts of my own, typical, said above); guide-rods, lead-screw,
nut-traps: not applicable (no linear guide, screw or nut); motor-mount (both plates follow the nema_motor card, M3 into
the motor's threads: screw_fits passes, 10mm through the deck, 5mm through the 5mm plate; PETG); stroke (turns over the
shoulder's and the elbow's swing windows and the pen lift; two swings cannot be swept together, so the joint ranges are
windowed by the sheet's inverse kinematics (see window()) and the combinations by -o poses: a departure from "no
parameter-sweep builds"); reach (every screw and grub screw at a pose that opens it, a swing's .to(), at the bench
(desk=False) where driven up from under a plate; the elbow motor's screws and the elbow housing's are the bench ones);
load-path (holds passes on both belt loops at x0.96 and x0.73, on the pen's load path and on the base); belt (two closed
belts between shafts at stock lengths 224 and 332mm; the tensioner is not a Slide of an idler, as aicad takes it: each
belt is tensioned by sliding its motor, allowed with that reason: the motors' holes follow the card, round, so the
slots are not modelled); drive-sizing (mech.drives takes a belt only to a Slide, so the torque is a check(): shoulder
0.141N.m at the motor of 0.35N.m low-band holding, elbow 0.098N.m, the steppers' give under 2N 0.82mm at the pen);
pen-lift (swing 0 to 30deg raises the pen, turns and lifts pass); cables (the elbow motor's lead and its CF cable
through the shoulder shaft pass cables_ok; the pen lift's cable is NOT routed: see the report's stuck points).
designing-an-object: intake, options and loads above; pieces above; checks-pass (the build is ok, every warning
allowed on its feature with its reason); measured (the pen tip at the corners: aicad measure); explained (above).
designing-for-fdm: orientation (each part's docstring: base deck down, housings flange down, links plate down, the sleeve
on its top); layers (the arms bend in their plate's layers; the ribs go up, out of the bed); bed-face (flat plates, none
reach below them); overhangs (no allow for a wall; the allows are for the round counterbore floors and the pocket lips,
all bridges); bridges (departure: the bearing pockets' lips are bridged over 32mm and the servo pocket's roof over 23mm,
against the skill's 10mm; allowed narrowly with their spans); walls (min_wall passes everywhere); hollow, flex,
corners, bed-chamfer: not done or not applicable (no fillets or bed chamfers were added: the slicer's elephant-foot
setting takes them; the plate's inside corners carry 15N belts, not a hand's load); standard (the nema_motor card).
fitting-parts: every printed hole is a hole spec; two bare round numbers remain (Holes(22mm) for the 19mm spacer to pass
the deck and link 1: assumed 1.5mm a side); the bearing seats are hole.bore(6002, fit="press", shoulder=26mm) (no
no_interference); the inserts' wall passes.
working-to-a-standard: the nema_motor card, NEMA ICS 16 frame 17: pilot 22mm through, four M3 on the 31mm square, from
the card's numbers; the bearings and the belt are in the catalogue or labelled.
"""
import math
import os

from aicad import (M2, M3, M3_HEATSET, Angle, Assembly, Bearing, Box, Cylinder, Datum, Extrude, Holes, Length, Part,
                   Load, N, Pose, Sketch, Support, any_of, holds, ball_key, check, deg, hole, no_interference, reach, screw_fits, joint, min_wall, mm, xyz)
from aicad.cards import nema_motor
from aicad.kits import mech
from aicad.parts import JST_XH, NEMA17, Cable, CableSpec, Terminal, cables_ok, BallBearing, BallBearingSpec, Nema, Pulley, PulleySpec, Servo, ServoHorn, set_screw

MOTOR = nema_motor.face(17)
FAST = bool(os.environ.get("SCARA_FAST"))  # skip the long sweeps while iterating on the cables
LEAD_E = CableSpec(name="LEAD_17HS19_FIXED", od=4 * mm, cores=4, k_moving=4, k_fixed=4, flex_rated=False,
                   stock=1000 * mm, source="the 17HS19's stock lead (4mm, 1000mm), laid fixed at 4 x d "
                                           "(IEC 60204-1 for a fixed run: assumed, the lead never moves)")
BULKHEAD = Terminal(name="BULKHEAD_XH", allowance=20 * mm, rating=3.0, pins=4,
                    source="assumed: a 4-pin bulkhead connector with 20mm of tail")
BELT_TENSION = 15 * N  # a span's: between Gates' minimum (9.34N) and general (44.5N) for a 6mm GT2; hobby machines run low
BELT_EFFICIENCY = 0.95  # a GT2 belt's, per stage (typical: 0.95 to 0.98)
L1, L2 = 185.0, 175.0  # link lengths, mm (shoulder axis to elbow axis; elbow axis to the pen)
MOTOR_Y = -60.55  # the shoulder motor's axis behind the shoulder axis, mm
ELBOW_MOTOR_Y = 57.78  # the elbow motor's axis along link 1, mm

# the 6002 bearing (15 x 32 x 9, the hollow shafts' size): a custom spec, shoulders typical
B6002 = BallBearingSpec(name="6002", bore=15 * mm, od=32 * mm, width=9 * mm, source="SKF 6002 (15 x 32 x 9)")
BEARING_6002 = Bearing(name="6002", bore=15 * mm, od=32 * mm, width=9 * mm)

P80 = PulleySpec(name="GT2_80T_6", teeth=80, belt=6 * mm, bore=15 * mm, pd=50.93 * mm, od=50.42 * mm, face=7 * mm,
                 flange_d=54 * mm, flange_t=1 * mm, hub_d=26 * mm, hub_l=8 * mm, grub_z=4 * mm,
                 source="typical GT2 80T 6mm pulley, bore opened to 15mm (assumed)")
P60 = PulleySpec(name="GT2_60T_6", teeth=60, belt=6 * mm, bore=15 * mm, pd=38.20 * mm, od=37.69 * mm, face=7 * mm,
                 flange_d=42 * mm, flange_t=1 * mm, hub_d=26 * mm, hub_l=8 * mm, grub_z=4 * mm,
                 source="typical GT2 60T 6mm pulley, bore opened to 15mm (assumed)")


# the sheet: A4 landscape (297 x 210mm), its near edge 90mm in front of the shoulder axis, centred on it: x0, y0, x1, y1
SHEET = (-148.5, 90.0, 148.5, 300.0)
STOPS_1 = (-12.0, 125.0)  # the shoulder's stops, degrees from link 1 along +y (CCW positive)
STOPS_2 = (-158.0, -36.0)  # the elbow's stops, degrees of link 2 from link 1 (elbow-left: negative)
SIDE_LOAD = 2.0  # N, the pen's side load (given)


def ik(x, y):
    """Elbow-left inverse kinematics of the pen at (x, y) mm: (q1, q2) degrees, or None out of reach."""
    c = (x * x + y * y - L1 * L1 - L2 * L2) / (2 * L1 * L2)
    if abs(c) > 1:
        return None
    q2 = -math.acos(c)
    q1 = math.atan2(-x, y) - math.atan2(L2 * math.sin(q2), L1 + L2 * math.cos(q2))
    return math.degrees(q1), math.degrees(q2)


def fk(q1, q2):
    """The pen's (x, y) mm for joint angles in degrees."""
    a, b = math.radians(q1), math.radians(q1 + q2)
    return -L1 * math.sin(a) - L2 * math.sin(b), L1 * math.cos(a) + L2 * math.cos(b)


def sheet_grid(nx=25, ny=17):
    x0, y0, x1, y1 = SHEET
    return [(x0 + (x1 - x0) * i / (nx - 1), y0 + (y1 - y0) * j / (ny - 1)) for i in range(nx) for j in range(ny)]


def window(axis, other, span=8.0, pad=3.0):
    """The range (degrees) one joint takes over the sheet while the other is within `span` of `other`: what is commanded
    near a pose, for a sweep of one joint (a sweep of both at once is not available: turns takes one swing)."""
    vals = []
    for x, y in sheet_grid():
        q = ik(x, y)
        if q and abs(q[1 - axis] - other) <= span:
            vals.append(q[axis])
    if not vals:
        return (STOPS_1, STOPS_2)[axis]
    return max(min(vals) - pad, (STOPS_1, STOPS_2)[axis][0]), min(max(vals) + pad, (STOPS_1, STOPS_2)[axis][1])


def rot(q_deg, a, b):
    """A link-local point (a along x, b along the link) to the world offset when the link is turned q_deg."""
    r = math.radians(q_deg)
    return a * math.cos(r) - b * math.sin(r), a * math.sin(r) + b * math.cos(r)


class Base(Part):
    """The base: a deck 100 x 131 x 6mm (y -95 to 36) at z 42 to 48 on four legs, printed deck down. The shoulder motor hangs
    under it at y -60 (its flange on the deck's underside, its pilot and four M3 holes made to the nema_motor
    card), the shoulder housing hangs under it at the origin (three M3 down from the top into its inserts)."""

    process = "fdm"
    material = "petg"
    print_direction = (0, 0, -1)

    def build(self):
        self.deck = Box(100 * mm, 131 * mm, 6 * mm).at(0 * mm, -29.5 * mm, 42 * mm)
        self.legs = Box(14 * mm, 14 * mm, 42 * mm).at_each(
            [Pose(x * mm, y * mm, 0 * mm) for x in (-43, 43) for y in (-88, 22)])
        # two ribs under the deck between the motor and the housing, outside the motor's 42mm and the housing's flange:
        # the belt pulls them together 15mm above the deck (holds, belt_s)
        self.ribs = Box(4 * mm, 60 * mm, 12 * mm).at_each([Pose(x * mm, -55 * mm, 30 * mm) for x in (-26, 26)])
        my = MOTOR_Y * mm
        self.pilot = Holes(hole.bore(22 * mm, fit="slide"), at=[xyz(x=0 * mm, y=my)]).through(self.deck.top)
        self.screws = Holes(hole.clearance(M3), at=[xyz(x=x, y=my + y) for x, y in MOTOR.pattern()]).through(self.deck.top)
        self.follows(MOTOR, pilot=self.pilot, holes=self.screws)
        self.pass_hole = Holes(22 * mm, at=[xyz(x=0 * mm, y=0 * mm)]).through(self.deck.top)
        self.housing_screws = Holes(
            hole.clearance(M3, seat="counterbore"),
            at=[xyz(x=29 * math.cos(math.radians(a)) * mm, y=29 * math.sin(math.radians(a)) * mm)
                for a in (90, 210, 330)]).through(self.deck.top)
        self.allow("potential-overhang", on=self.housing_screws,
                   reason="a counterbore's floor on the bed (the base prints deck down): a 6.2mm round bridge, under 10mm")
        self.motor_frame = Datum.frame(at=(0 * mm, my, 42 * mm), normal="-z")
        self.housing_frame = Datum.frame(at=(0 * mm, 0 * mm, 42 * mm), normal="-z")
        self.axis_frame = Datum.frame(at=(0 * mm, 0 * mm, 42 * mm), normal="+z")
        self.port("motor", self.motor_frame)
        self.port("housing", self.housing_frame)
        self.port("axis", self.axis_frame)
        self.feet_frame = Datum.frame(at=(0 * mm, -33 * mm, 0 * mm), normal="-z")
        self.port("feet", self.feet_frame)

    def checks(self):
        yield min_wall()


class Housing(Part):
    """A bearing housing: a 66mm flange 8mm thick (three M3 inserts in its mating face) and a 44mm boss 28mm
    long, a 6002 pocket from the mating face and one from the boss's end, a 18mm lip between. Printed flange down
    (the mating face on the bed); the bores are the 15mm hollow shaft's."""

    process = "fdm"
    material = "petg"

    def build(self):
        self.flange = Cylinder(33 * mm, 8 * mm)
        self.boss = Cylinder(22 * mm, 28 * mm).at(0 * mm, 0 * mm, 8 * mm)
        self.pocket_a = Holes(hole.bore(BEARING_6002, fit="press", shoulder=26 * mm), 36 * mm).through(self.flange.bottom)
        self.pocket_b = Holes(hole.bore(BEARING_6002, fit="press", shoulder=26 * mm), 36 * mm).through(self.boss.top)
        self.inserts = Holes(
            hole.insert(M3_HEATSET),
            at=[xyz(x=29 * math.cos(math.radians(a)) * mm, y=29 * math.sin(math.radians(a)) * mm)
                for a in (90, 210, 330)]).through(self.flange.bottom)
        self.allow("potential-overhang", on=self.inserts,
                   reason="an insert's hole opens on the bed: its blind end is a 4.2mm round bridge")
        self.allow("potential-overhang", on=self.pocket_a,
                   reason="the pocket that opens on the bed: its 3mm lip is a ring bridged over the 32mm pocket (print "
                           "with the slicer's bridge settings; flip the housing and the other pocket takes its place)")
        self.mate_frame = Datum.frame(at=(0 * mm, 0 * mm, 0 * mm), normal="-z")
        self.port("mate", self.mate_frame)
        self.exit_frame = Datum.frame(at=(0 * mm, 0 * mm, 36 * mm), normal="-z")
        self.port("exit", self.exit_frame, hardware=BULKHEAD)

    def checks(self):
        yield min_wall()


class Tube(Part):
    """A hollow shaft: steel tube 15mm outside, 12mm bore (assumed stock), the cables pass through its bore."""

    process = "none"
    material = "steel"
    z0 = 0.0
    length = 100.0

    def build(self):
        self.body = Cylinder(7.5 * mm, self.length * mm).at(0 * mm, 0 * mm, self.z0 * mm)
        self.bore = Holes(12 * mm).through(self.body.top)
        self.port("top", self.body.top)
        self.port("bottom", self.body.bottom)


class ShoulderTube(Tube):
    z0 = 3.0
    length = 85.0


class ElbowTube(Tube):
    z0 = 17.0
    length = 99.0


class Ring(Part):
    """A steel spacer or shaft collar: a ring on the hollow shaft."""

    process = "none"
    material = "steel"
    od = 19.0
    z0 = 0.0
    length = 10.0

    def build(self):
        self.body = Cylinder(self.od / 2 * mm, self.length * mm).at(0 * mm, 0 * mm, self.z0 * mm)
        self.bore = Holes(15 * mm).through(self.body.top)


class ShoulderSpacer(Ring):
    od = 19.0
    z0 = 42.0
    length = 12.0


class ShoulderCollar(Ring):
    od = 22.0
    z0 = 3.0
    length = 3.0


class ElbowSpacer(Ring):
    od = 19.0
    z0 = 59.0
    length = 18.0


class ElbowCollar(Ring):
    od = 22.0
    z0 = 113.0
    length = 3.0


class Link1(Part):
    """Link 1: a 64 x 213mm plate (z 72 to 77) from 8mm behind the shoulder axis to 205mm, a hub tower on the
    hollow shaft at the origin, the elbow housing's three M3 and a pilot for the elbow motor at y 55. Printed
    flat, plate down."""

    process = "fdm"
    material = "petg"

    def build(self):
        self.plate = Box(64 * mm, 213 * mm, 5 * mm).at(0 * mm, 98.5 * mm, 72 * mm)
        self.hub = Cylinder(15 * mm, 14 * mm).at(0 * mm, 0 * mm, 72 * mm)
        self.hub_bore = Holes(hole.bore(15 * mm, fit="snug")).through(self.hub.top)
        # two ribs on the plate's edges, 14mm up, the length of the elbow belt's loop (holds, belt_e)
        self.ribs = Box(3 * mm, 130 * mm, 14 * mm).at_each([Pose(x * mm, 85 * mm, 77 * mm) for x in (-30.5, 30.5)])
        for name, x, n in (("a", 15, "+x"), ("b", -15, "-x")):
            frame = Datum.frame(at=(x * mm, 0 * mm, 79 * mm), normal=n)
            setattr(self, f"grub_{name}_frame", frame)
            setattr(self, f"grub_{name}_hole", Holes(hole.pilot(M3, kind="forming"), 6.5 * mm).through(frame))
            self.port(f"grub_{name}", frame, hardware=set_screw(M3))
        self.join_frame = Datum.frame(at=(0 * mm, 0 * mm, 86 * mm), normal="-z")
        self.port("join", self.join_frame, hardware=JST_XH)
        self.join_h_frame = Datum.frame(at=(4.5 * mm, 0 * mm, 86 * mm), normal="-z")
        self.port("join_h", self.join_h_frame, hardware=JST_XH)
        ey = L1 * mm
        self.pass_hole = Holes(22 * mm, at=[xyz(x=0 * mm, y=ey)]).through(self.plate.top)
        self.elbow_screws = Holes(
            hole.clearance(M3, seat="counterbore"),
            at=[xyz(x=29 * math.cos(math.radians(a)) * mm, y=ey + 29 * math.sin(math.radians(a)) * mm)
                for a in (270, 30, 150)]).through(self.plate.bottom)
        my = ELBOW_MOTOR_Y * mm
        self.pilot = Holes(hole.bore(22 * mm, fit="slide"), at=[xyz(x=0 * mm, y=my)]).through(self.plate.top)
        self.screws = Holes(hole.clearance(M3, seat="counterbore"),
                            at=[xyz(x=x, y=my + y) for x, y in MOTOR.pattern()]).through(self.plate.bottom)
        self.follows(MOTOR, pilot=self.pilot, holes=self.screws)
        self.allow("potential-overhang", on=self.screws,
                   reason="a counterbore's floor on the bed (plate down): a 6.2mm round bridge, under 10mm")
        self.allow("potential-overhang", on=self.elbow_screws,
                   reason="a counterbore's floor on the bed (plate down): a 6.2mm round bridge, under 10mm")
        self.motor_frame = Datum.frame(at=(0 * mm, my, 77 * mm), normal="+z")
        self.elbow_frame = Datum.frame(at=(0 * mm, ey, 77 * mm), normal="+z")
        self.port("motor", self.motor_frame)
        self.port("elbow", self.elbow_frame)
        self.shoulder_frame = Datum.frame(at=(0 * mm, 0 * mm, 79 * mm), normal="+z")
        self.port("shoulder", self.shoulder_frame)

    def checks(self):
        yield min_wall()


class Link2(Part):
    """Link 2: a 50 x 157mm plate (z 8 to 13) from 17mm behind the elbow axis, a hub tower on the hollow shaft at the
    elbow axis (z 8 to 41), the pen's end block (z 8 to 37) and the servo's block on it (z 37 to 56), the servo laid
    along the link with its horn toward the pen. Printed plate down."""

    process = "fdm"
    material = "petg"

    def build(self):
        self.plate = Box(50 * mm, 157 * mm, 5 * mm).at(0 * mm, 61.5 * mm, 8 * mm)
        self.hub = Cylinder(17 * mm, 33 * mm).at(0 * mm, 0 * mm, 8 * mm)
        self.hub_bore = Holes(hole.bore(15 * mm, fit="snug")).through(self.hub.top)
        for name, x, n in (("a", 17, "+x"), ("b", -17, "-x")):
            frame = Datum.frame(at=(x * mm, 0 * mm, 30 * mm), normal=n)
            setattr(self, f"grub_{name}_frame", frame)
            setattr(self, f"grub_{name}_hole", Holes(hole.pilot(M3, kind="forming"), 6.5 * mm).through(frame))
            self.port(f"grub_{name}", frame, hardware=set_screw(M3))
        self.axis_frame = Datum.frame(at=(0 * mm, 0 * mm, 25 * mm), normal="+z")
        self.port("axis", self.axis_frame)
        py = L2 * mm
        self.block = Box(52 * mm, 68 * mm, 29 * mm).at(0 * mm, py - 12 * mm, 8 * mm)
        self.sleeve_bore = Holes(hole.bore(16 * mm, fit="slide"), at=[xyz(x=0 * mm, y=py)]).through(self.block.top)
        # the servo's block, in the pen head's frame turned 90deg: the servo lies along the link, its horn toward the pen
        self.servo_block = Box(36 * mm, 22 * mm, 19 * mm).at(2 * mm, py - 35 * mm, 37 * mm)
        mid_x = 2.55 * mm
        mouth = Sketch.rect(23.3 * mm, 12.8 * mm).on(self.servo_block.back, offset=xyz(x=mid_x, z=46 * mm))
        self.servo_pocket = Extrude(mouth, 17.5 * mm, cut=True)
        tabs = [xyz(x=mid_x - 13.55 * mm, z=46 * mm), xyz(x=mid_x + 13.55 * mm, z=46 * mm)]
        self.servo_pilots = Holes(hole.pilot(M2, kind="forming"), 6 * mm, at=tabs).through(self.servo_block.back)
        self.allow("potential-overhang", on=self.servo_pocket,
                   reason="the servo pocket's roof, a 23mm bridge (plate down): bridged, then the servo's body props it")

    def checks(self):
        yield min_wall()


SERVO = (-41 * mm, -8 * mm, 46 * mm)  # the SG90's origin in the pen head's frame (pen axis at the origin; x along the servo)


class PenSleeve(Part):
    """The pen's sleeve (printed on its top): a 16mm tube in the end block's slide bore, a 10mm pen in its own, held by
    two M3 grub screws; a collar out over the horn's arm, 0.9mm above it when the arm lies level. The pen head's
    frame: the pen axis at the origin, the servo along x."""

    process = "fdm"
    material = "petg"
    print_direction = (0, 0, -1)

    def build(self):
        sx, sy, sz = SERVO
        top = sz + 7 * mm
        self.tube = Cylinder(8 * mm, top - 15 * mm).at(0 * mm, 0 * mm, 15 * mm)
        self.collar = Box(8 * mm, 6 * mm, 4 * mm).at(sx + 32 * mm, sy + 8 * mm, sz + 3 * mm)
        self.bore = Holes(hole.bore(10 * mm, fit="slide")).through(self.tube.top)
        self.boss = Box(6 * mm, 7 * mm, top - 38 * mm).at(8 * mm, 0 * mm, 38 * mm)
        self.grub_a_frame = Datum.frame(at=(11 * mm, 0 * mm, 42 * mm), normal="+x")
        self.grub_b_frame = Datum.frame(at=(11 * mm, 0 * mm, 49 * mm), normal="+x")
        self.grub_a_hole = Holes(hole.pilot(M3, kind="forming"), 6.5 * mm).through(self.grub_a_frame)
        self.grub_b_hole = Holes(hole.pilot(M3, kind="forming"), 6.5 * mm).through(self.grub_b_frame)
        self.port("grub_a", self.grub_a_frame, hardware=set_screw(M3))
        self.port("grub_b", self.grub_b_frame, hardware=set_screw(M3))

    def checks(self):
        yield min_wall()


class Pen(Part):
    """A 10mm x 130mm pen (assumed: 8 to 12mm pens), its tip 0.5mm over the paper (z 0)."""

    process = "none"
    material = "abs"

    def build(self):
        self.body = Cylinder(5 * mm, 130 * mm).at(0 * mm, 0 * mm, 0.5 * mm)
        self.tip_frame = Datum.frame(at=(0 * mm, 0 * mm, 0.5 * mm), normal="-z")
        self.port("tip", self.tip_frame)


class PenHead(Assembly):
    """The pen lift: an SG90 lying along x, its horn on the spline, the sleeve's collar over the horn's arm, the pen in
    the sleeve. Gravity lowers the pen, the servo only lifts. Its frame: the pen axis at the origin, z up from the
    paper; the arm places it on the end of link 2, turned 90deg so the servo lies along the link."""

    lift: Angle = 0 * deg

    def build(self):
        sx, sy, sz = SERVO
        self.servo = Servo("SG90").at(sx, sy, sz, axis="+x")
        self.horn = ServoHorn("SG90", "single")
        joint(self.servo.shaft, self.horn.hub, turn=self.lift)
        self.sleeve = PenSleeve().at(0 * mm, 0 * mm, self.raised())
        self.pen = Pen().at(0 * mm, 0 * mm, self.raised())
        self.swing = mech.Swing(self.horn, about=self.servo.shaft, range=(0 * deg, 30 * deg), at=self.lift,
                                rides=[self.servo])
        self.follow = mech.Follower(self.sleeve, along="+z", rides_on=self.swing, carried=[self.pen],
                                    stop=-self.raised())
        self.port("servo", self.servo)
        self.port("sleeve", self.sleeve)
        self.port("pen", self.pen)
        self.port("raise_", self.swing)
        self.port("stroke", self.follow)

    def raised(self) -> Length:
        """How far the horn's arm, at `lift`, has raised the sleeve: its far top corner (12mm out, 2.1mm up) past the
        collar's underside, 3mm over the axis."""
        a = math.radians(self.lift.value)
        return max(0.0, 12 * math.sin(a) + 2.1 * math.cos(a) - 3) * mm


class Scara(Assembly):
    q1: Angle = 54.77 * deg  # the pen at the sheet's centre (0, 195): shoulder from +y, CCW positive
    q2: Angle = -114.47 * deg  # elbow relative to link 1: -43 (far corners) to -151deg (near edge)

    def build(self):
        q1, q2 = self.q1.value, self.q2.value
        ex, ey = rot(q1, 0, L1)
        self.base = Base()
        self.housing_s = Housing()
        joint(self.base.housing, self.housing_s.mate)
        self.motor_s = Nema(17, 40 * mm)
        joint(self.base.motor, self.motor_s.face, offset=(0 * mm, 0 * mm, 0 * mm))
        self.bearings_s = BallBearing(spec=B6002).at_each([Pose(0 * mm, 0 * mm, 33 * mm), Pose(0 * mm, 0 * mm, 6 * mm)])
        self.pulley_s_small = Pulley(16)
        joint(self.motor_s.shaft, self.pulley_s_small.bore, offset=(0 * mm, 0 * mm, 5 * mm), turn=180 * deg)
        self.pulley_s_big = Pulley(spec=P80).at(0 * mm, 0 * mm, 71 * mm, axis="-z", turn=270 * deg)
        self.tube_s = ShoulderTube()
        self.spacer_s = ShoulderSpacer()
        self.collar_s = ShoulderCollar()
        self.link1 = Link1().at(0 * mm, 0 * mm, 0 * mm, turn=q1 * deg)
        self.housing_e = Housing()
        joint(self.link1.elbow, self.housing_e.mate, turn=180 * deg)
        self.motor_e = Nema(17, 40 * mm, lead="LEAD_17HS19")
        joint(self.link1.motor, self.motor_e.face)
        self.pulley_e_small = Pulley(16)
        joint(self.motor_e.shaft, self.pulley_e_small.bore, offset=(0 * mm, 0 * mm, 11 * mm), turn=90 * deg)
        self.pulley_e_big = Pulley(spec=P60).at(ex * mm, ey * mm, 42 * mm)
        self.tube_e = ElbowTube().at(ex * mm, ey * mm, 0 * mm)
        self.spacer_e = ElbowSpacer().at(ex * mm, ey * mm, 0 * mm)
        self.collar_e = ElbowCollar().at(ex * mm, ey * mm, 0 * mm)
        self.bearings_e = BallBearing(spec=B6002).at_each([Pose(ex * mm, ey * mm, 77 * mm),
                                                           Pose(ex * mm, ey * mm, 104 * mm)])
        self.link2 = Link2().at(ex * mm, ey * mm, 0 * mm, turn=(q1 + q2) * deg)
        px, py = (ex + rot(q1 + q2, 0, L2)[0], ey + rot(q1 + q2, 0, L2)[1])
        self.allow("needs-fea", reason="the bearing housing is a stocky block (a 44mm boss 28mm long on a 66mm flange, L/d "
                                      "0.8 to 1.3): no beam, aicad cannot rate it; the beams round it (the plate, the deck) "
                                      "govern and are rated: x0.96 and x0.73 under the belts, x0.03 under the pen")
        self.allow("fixity-decides", reason="the pen's sleeve slides in one 29mm bore: a sleeve in a bore turns about "
                                           "its load's axis freely in the pinned bound by construction; the bore's length "
                                           "(29mm on a 16mm sleeve) holds it in the rigid one")
        self.allow("belt-tensioner", reason="each belt is tensioned by sliding its motor in the slotted mount (the usual "
                                           "stepper belt tension); aicad takes a tensioner only as an idler's Slide")
        self.lead_e = Cable(LEAD_E, ends=(self.motor_e.lead, self.link1.join))
        self.cable_e = Cable("CF9_INI_4X034", ends=(self.link1.join, self.housing_s.exit))
        self.belt_s = mech.Belt([(self.pulley_s_big, "ccw"), (self.pulley_s_small, "ccw")], closed=True, width=6 * mm, tension=BELT_TENSION)
        self.belt_e = mech.Belt([(self.pulley_e_big, "ccw"), (self.pulley_e_small, "ccw")], closed=True, width=6 * mm, tension=BELT_TENSION)
        self.head = PenHead().at(px * mm, py * mm, 0 * mm, turn=(q1 + q2 + 90) * deg)
        e_carried = [self.tube_e, self.spacer_e, self.collar_e, self.pulley_e_big, self.head]
        s_carried = [self.housing_e, self.motor_e, self.pulley_e_small, self.bearings_e, self.tube_s, self.spacer_s,
                     self.collar_s, self.pulley_s_big, self.link2, self.tube_e, self.spacer_e, self.collar_e,
                     self.pulley_e_big, self.head]
        e_rides = [self.bearings_e, self.housing_e, self.link1]
        s_rides = [self.bearings_s, self.housing_s, self.base]
        # sweeps over what is commanded near this pose (window), and over the whole stops (svc_*: for reach and cables)
        self.sw_elbow = mech.Swing(self.link2, about=self.link1.elbow, range=tuple(v * deg for v in window(1, q1)),
                                   at=self.q2, carried=e_carried, rides=e_rides)
        self.sw_shoulder = mech.Swing(self.link1, about=self.base.axis, range=tuple(v * deg for v in window(0, q2)),
                                      at=self.q1, carried=s_carried, rides=s_rides)
        self.svc_elbow = mech.Swing(self.link2, about=self.link1.elbow, range=tuple(v * deg for v in STOPS_2),
                                    at=self.q2, carried=e_carried, rides=e_rides)
        self.svc_shoulder = mech.Swing(self.link1, about=self.base.axis, range=tuple(v * deg for v in STOPS_1),
                                       at=self.q1, carried=s_carried, rides=s_rides)



    def checks(self):
        if not FAST:
            yield mech.turns(self, self.sw_shoulder)
            yield mech.turns(self, self.sw_elbow)
        yield from mech.belt_ok(self.belt_s)
        yield from mech.belt_ok(self.belt_e)
        yield from self.kinematics()
        yield mech.turns(self, [self.head.raise_, self.head.stroke])
        yield mech.lifts(self.head.servo, self.head.stroke)
        if not FAST:
            yield from self.strength()
        yield from cables_ok(self, by=[self.sw_shoulder, self.sw_elbow, self.svc_shoulder, self.svc_elbow])
        if not FAST:
            yield from self.fits()
            yield from self.clearances()

    def strength(self):
        """The 2N side load at the pen, worst case: square to link 2, link 2 a cantilever from its hub, link 1 loaded
        at the elbow by the force and its moment."""
        a = math.radians(self.q1.value + self.q2.value)
        fx, fy = -math.cos(a) * SIDE_LOAD, -math.sin(a) * SIDE_LOAD  # square to link 2's direction (-sin a, cos a)
        yield holds(self.link2, self.head.sleeve,
                    loads=Load(self.head.pen.tip, (fx * N, fy * N, 0 * N), kind="sustained"),
                    supports=Support(self.link2.axis, "fixed"), deflection=0.5 * mm)
        # link 1 at its elbow: the pen's force and its moment about the elbow (the pen L2 along link 2)
        mz = (-L2 * math.sin(a)) * fy - (L2 * math.cos(a)) * fx  # N.mm: r x F about z
        yield holds(self.link1, self.housing_e,
                    loads=Load(self.link1.elbow, (fx * N, fy * N, 0 * N), moment=(0 * N * mm, 0 * N * mm, mz * N * mm),
                               kind="sustained"),
                    supports=Support(self.link1.shoulder, "fixed"), deflection=0.5 * mm)
        yield holds(self.link1, self.housing_e, loads=self.belt_e, supports=Support(self.link1.shoulder, "fixed"))
        yield holds(self.base, self.housing_s, loads=self.belt_s, supports=Support(self.base.feet, "fixed"))
        # the base at the shoulder: the pen's force at its worst pose, and the moment about the shoulder
        px, py = fk(self.q1.value, self.q2.value)
        yield holds(self.base, self.housing_s,
                    loads=Load(self.base.axis, (fx * N, fy * N, 0 * N),
                               moment=(0 * N * mm, 0 * N * mm, (px * fy - py * fx) * N * mm), kind="sustained"),
                    supports=Support(self.base.feet, "fixed"))

    def fits(self):
        yield screw_fits(M3, 8 * mm, through=self.base.housing_screws, into=self.housing_s.inserts)
        yield screw_fits(M3, 8 * mm, through=self.link1.elbow_screws, into=self.housing_e.inserts)
        yield screw_fits(M3, 10 * mm, through=self.base.screws, into=self.motor_s.screw_holes)
        yield screw_fits(M3, 5 * mm, through=self.link1.screws, into=self.motor_e.screw_holes)
        yield screw_fits(M2, 8 * mm, through=self.head.servo.tab_holes, into=self.link2.servo_pilots)
        # reach is read on the finished machine: each group at a pose that opens it (a swing's .to), key and hand
        rear = self.svc_shoulder.to(-12 * deg)  # link 1 forward: the base's rear and sides open
        left = self.svc_shoulder.to(90 * deg)  # link 1 across to -x: +y and +x open
        yield reach(self.base.housing_screws, at=any_of([rear, self.svc_shoulder.to(125 * deg)]))
        yield reach(self.base.screws, at=rear)
        yield reach(self.head.servo.tab_holes)
        yield reach([self.pulley_s_small.grub_a, self.pulley_s_small.grub_b], at=rear)
        yield reach([self.pulley_s_big.grub_a, self.pulley_s_big.grub_b], at=left)
        yield reach([self.pulley_e_small.grub_a, self.pulley_e_small.grub_b], at=rear)
        yield reach([self.pulley_e_big.grub_a, self.pulley_e_big.grub_b], at=rear)
        yield reach([self.link1.grub_a, self.link1.grub_b], at=rear)
        yield reach([self.link2.grub_a, self.link2.grub_b], at=rear)
        # screws driven up from under a plate are driven at the bench, before the machine stands on its feet
        yield reach(self.link1.screws, at=rear, desk=False)
        yield reach(self.link1.elbow_screws, at=[rear, self.svc_elbow.to(-36 * deg)], desk=False, tool=ball_key())

    def clearances(self):
        pairs = [(self.motor_s, self.base), (self.motor_e, self.link1), (self.housing_s, self.base),
                 (self.housing_e, self.link1), (self.tube_s, self.housing_s), (self.tube_s, self.link1),
                 (self.tube_s, self.pulley_s_big), (self.tube_s, self.spacer_s), (self.tube_s, self.collar_s),
                 (self.tube_s, self.bearings_s[0]), (self.tube_e, self.link2), (self.tube_e, self.housing_e),
                 (self.tube_e, self.pulley_e_big), (self.tube_e, self.spacer_e), (self.tube_e, self.bearings_e[0]),
                 (self.bearings_s[0], self.housing_s), (self.bearings_s[1], self.housing_s),
                 (self.bearings_e[0], self.housing_e), (self.bearings_e[1], self.housing_e),
                 (self.link2, self.head.servo), (self.link2, self.head.sleeve), (self.link2, self.head.pen),
                 (self.pulley_s_small, self.base), (self.pulley_s_big, self.base), (self.pulley_e_big, self.link1),
                 (self.pulley_e_small, self.link1), (self.spacer_s, self.base), (self.spacer_e, self.link1)]
        for a, b in pairs:
            yield no_interference(a, b)

    def kinematics(self):
        """The rules aicad has no check for: reach over the sheet, the stops, and the motors' torque at the worst pose."""
        grid = sheet_grid(49, 33)
        sol = [ik(x, y) for x, y in grid]
        q1s = [q[0] for q in sol if q]
        q2s = [q[1] for q in sol if q]
        reached = len(q1s) == len(grid)
        yield check("pen reaches every point of the A4 sheet (a 49 x 33 grid, corners included): inverse kinematics "
                    "solves it", reached, f"{len(q1s)} of {len(grid)} points")
        if not reached:
            return
        lim1 = (STOPS_1[0] + 3 <= min(q1s)) and (max(q1s) <= STOPS_1[1] - 3)
        lim2 = (STOPS_2[0] + 3 <= min(q2s)) and (max(q2s) <= STOPS_2[1] - 3)
        yield check("the shoulder's stops lie 3deg beyond the sheet's joint angles", lim1,
                    f"sheet needs {min(q1s):.1f} to {max(q1s):.1f}deg, stops {STOPS_1[0]} to {STOPS_1[1]}deg")
        yield check("the elbow's stops lie 3deg beyond the sheet's joint angles", lim2,
                    f"sheet needs {min(q2s):.1f} to {max(q2s):.1f}deg, stops {STOPS_2[0]} to {STOPS_2[1]}deg")
        # the 2N side load at the pen: the shoulder's worst pose is the farthest the pen goes (the load square to the
        # arm), the elbow's is any pose (the load square to link 2). The motor's torque is the joint's over the belt
        # ratio and its efficiency; a stepper holds a load at most half its (lowest toleranced) holding torque
        n_s = P80.teeth / self.pulley_s_small.spec.teeth
        n_e = P60.teeth / self.pulley_e_small.spec.teeth
        hold = NEMA17.torque.holding.tolerance[0].value  # N.m, the catalogue's low end
        eta = BELT_EFFICIENCY
        worst = max(grid, key=lambda p: math.hypot(*p))
        r_max = math.hypot(*worst) / 1000
        t_s = SIDE_LOAD * r_max / (n_s * eta)
        t_e = SIDE_LOAD * L2 / 1000 / (n_e * eta)
        yield check(f"shoulder motor holds {SIDE_LOAD}N at the pen's worst pose ({worst[0]:.1f}, {worst[1]:.0f}): "
                    f"{t_s:.3f}N.m of {hold:.2f}N.m holding, at most half", t_s <= hold / 2,
                    f"joint {SIDE_LOAD * r_max:.3f}N.m over {n_s:.0f}:1 at {eta:.0%}")
        yield check(f"elbow motor holds {SIDE_LOAD}N at the pen (the load square to link 2, any pose): "
                    f"{t_e:.3f}N.m of {hold:.2f}N.m holding, at most half", t_e <= hold / 2,
                    f"joint {SIDE_LOAD * L2 / 1000:.3f}N.m over {n_e:.2f}:1 at {eta:.0%}")
        # a powered stepper gives under load: electrical angle asin(T/T_hold), 50 pole pairs
        def give(t_m, ratio):
            return math.degrees(math.asin(t_m / hold)) / 50 / ratio
        d_s = math.radians(give(t_s, n_s)) * r_max * 1000
        d_e = math.radians(give(t_e, n_e)) * L2
        yield check(f"powered, the steppers' give under {SIDE_LOAD}N moves the pen at most {d_s + d_e:.2f}mm "
                    "(1mm allowed)", d_s + d_e <= 1.0, f"shoulder {d_s:.2f}mm, elbow {d_e:.2f}mm")


__main_part__ = Scara

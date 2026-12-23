"""A two-stage helical speed reducer, 12.4:1: aicad's gearbox example with load capacity (the helical reducer
generality test, 2026-10-27).

Intake (assumed: this is an example):
- Duty: a 0.75kW four-pole motor at 1440rpm drives the input (4.97N·m), a conveyor on the output, moderate shocks
  (K_A 1.5, ISO 6336-6 Annex B's guide value; first taken as 1.25, light shocks' value), 8 hours a day for 20000
  hours of bearing life.
- Ratio about 12.5: two helical stages of 67/19 teeth, 3.53 each, 12.43 in all, the output at 116rpm and 59N·m.
- Gears: normal modules 1.5mm (the first stage) and 2mm (the second), 20deg normal pressure angle, 15deg helix, no
  profile shift (19 teeth at 15deg cut no undercut). Steel 42CrMo4 quenched and tempered to about 300HV, hobbed
  (accuracy Q_v 8). Faces 20 and 26mm, wide enough for an overlap ratio over 1.
- Hands: the input pinion is right-handed, so its wheel is left; the second pinion is left-handed like the wheel on
  its shaft, so the two thrusts on the intermediate shaft oppose (144N net, not 324N).
- Housing: sand-cast grey iron EN-GJL-250, an open-top box parted at its top rim, drafted 1.5deg; machined on the
  rim (the cover's seat), the base and the two bearing walls' outer faces, with the bearing seats bored H7 in one
  setup. A milled aluminium cover. Bearing caps turned from steel bar, four M5 screws each.
- Shafts: the pinions are cut on their shafts (a 19-tooth pinion's root is too near a keyed bore's keyway: at
  Ø25 its hub would be about 1.4mm over the keyway); the wheels are keyed (DIN 6885-1) and held between a shoulder
  and a spacer. Deep-groove ball bearings, 6202, 6204 and 6205 (SKF), cross-located: each cap holds its bearing's
  outer ring outward, each inner ring against a shoulder or a spacer, so no shaft needs a circlip (none is fitted).
- Hardware (hardware-fits spec §5): lip seals DIN 3760 A, 15x26x7 on the input and 25x40x7 on the output, pressed
  into their caps' H8 bores and running on h11 journals; a DIN 988 shim ring between each of wall B's caps and its
  bearing (the shims set each shaft's end float: a cross-located shaft is free between its two caps by what the
  caps' spigots leave, so one side's caps are made 0.5mm short and shimmed back at assembly to 0.05 to 0.1mm of
  float: `gdt.stack_ok` finds a pack for every set of parts in tolerance, which at 0.3mm short there was not; wall B's, the side with no output seal, so the float is set without disturbing the output's seal); an oil
  drain plug DIN 908 M16x1.5 with its copper ring DIN 7603 A low in wall B, on a spot face; a breather cap (Ganter
  GN 552.1, M16x1.5) in the cover, which is also where the oil goes in.

Options considered: a one-piece open-top box with bored walls and a cover (chosen: one casting, the bores in line
from one setup); a housing split at the shafts' plane (the usual industrial reducer: easier to assemble, but its two
halves' half-bores are machined together, which aicad's holes don't model); a fabricated steel box (not a casting).

Layout: the shafts run along y at z = 100mm, in one plane along x: the input at x 0, the intermediate 66.8mm on,
the output 155.8mm on (the centre distances from the meshes). The second stage sits next to wall A (y -56 to -40),
the first next to wall B (y 28 to 44). The output leaves through wall A, the input through wall B.

What aicad checks: both meshes (`mech.meshes_ok`) and the train turning a mesh period (`mech.turns_ok`); each stage's
pitting and root bending (`mech.Rating`, ISO 6336); each shaft read from the model (`mech.ShaftLoads.of`: its gears'
places and mates from the train placed by its frame, its bearings' places, its steps from its cylinders): each
bearing's life and static safety under its share of the mesh forces and thrust (ISO 281), DIN 743's fatigue and
static safety at its shoulders and keyseats, its slope at the bearings, deflection at the gears and twist; each
key's pressure (DIN 6885-1); the fits (`mech.fits_ok`: k6 bearing seats, the wheels' keyed transition seats, the
spacers' clearances, the housing's H7 bores, the seals' H8 bores and h11 journals); the tolerances' stack-ups
(`gdt.stack_ok`: each shaft's end float, the gears' centre distances, the seals' run-out); the screws; the build order.
What it does not: the shoulders' drawn fillets (the shafts' corners are sharp; DIN 743 reads a 0.4mm turning
radius), the housing's stiffness, oil level, churning and heat."""
from aicad import (M5, M6, M8, Assembly, Angle, Length, Box, Cylinder, Datum, Extrude, Fillet, Holes, Part, Sketch,
                   Tolerance, build_order, deg, hole, joint, mm, no_interference, relate, rpm, s, screw_fits, sqrt,
                   thread, xyz, N, m)
from aicad.kits import gdt, mech
from aicad.kits.mech import BallBearing, ball_bearing
from aicad.parts import Breather, LipSeal, ScrewPlug, SealingRing, Shim, lip_seal, screw_plug, shim_for

# --- the gears: every size from these specs ---------------------------------------------------------------------
P1 = mech.GearSpec(19, 1.5 * mm, helix_angle=15 * deg, hand="right")  # the input pinion, cut on the input shaft
G1 = mech.GearSpec(67, 1.5 * mm, helix_angle=15 * deg, hand="left")
P2 = mech.GearSpec(19, 2 * mm, helix_angle=15 * deg, hand="left")  # the second pinion, cut on the intermediate shaft
G2 = mech.GearSpec(67, 2 * mm, helix_angle=15 * deg, hand="right")
STAGE1, STAGE2 = mech.Mesh(P1, G1), mech.Mesh(P2, G2)
W1, W2 = 20 * mm, 26 * mm  # the faces

# --- the duty and the ratings ----------------------------------------------------------------------------------
INPUT_SPEED = 1440 * rpm
INPUT_TORQUE = 4.97 * N * m  # 0.75kW at 1440rpm
LIFE = 20000 * 3600 * s
R1 = mech.Rating(STAGE1, torque=INPUT_TORQUE, speed=INPUT_SPEED, width=W1, material="42CrMo4")
R2 = mech.Rating(STAGE2, torque=R1.torque_b, speed=R1.speed_b, width=W2, material="42CrMo4")

# --- bearings (SKF 62 series) ----------------------------------------------------------------------------------
B_IN, B_MID, B_OUT = ball_bearing("6202"), ball_bearing("6204"), ball_bearing("6205")

# --- the layout, mm. The train's own frame: its z along the shafts (the reducer's +y), the input on its axis; a
# stage's gears share the plane where their teeth start (Mesh.pose_b's phase holds there) -----------------------
H = 100.0  # the shafts' height over the base
A1, A2 = STAGE1.centre_distance.value, STAGE2.centre_distance.value
X_IN, X_MID, X_OUT = 0.0, A1, A1 + A2
S1, S2 = 0.0, -32.0  # where stage 1's and stage 2's teeth start along the shafts
WALL_A, WALL_B = (-56.0, -40.0), (28.0, 44.0)  # each bearing wall's outer and inner faces at the rim (y)
SPIGOT = 2.0  # how far a cap's spigot goes into its bore, pressing the bearing's outer ring
A_FACE, B_FACE = WALL_A[0] + SPIGOT, WALL_B[1] - SPIGOT  # the bearings' outer faces
SHORT = 0.5  # a shaft's end stops short of its bearing's outer face, clear of the cap
DRAFT = 1.5 * deg
TOP = 180.0  # the rim: the parting line and the cover's seat
FLOOR = 14.0  # the floor's thickness
X_WALL = 12.0  # the end walls' thickness at the rim (x)
INNER_X = (-28.0, 237.0)  # the cavity at the rim (x)
COVER_X = (-10, 105, 220)  # the cover's screws along each bearing wall's rim
CAP_SCREWS = 4  # at 45deg off the shafts' plane, a pattern that reads the same from either side
SEAL_IN, SEAL_OUT = lip_seal("15x26x7"), lip_seal("25x40x7")  # DIN 3760 A: the input's and the output's
SHIM = 0.5  # mm: the shim under each of wall B's caps (DIN 988), its caps' spigots that much short
PLUG = screw_plug("DIN 908 M16x1.5")  # the oil drain, low in wall B
DRAIN = (205.0, 24.0)  # its axis (x, z): clear of the caps, its bore's bottom 2mm over the floor
SPOT = 43.0  # y: the drain's spot face, under the drafted wall's face (44 is machined only higher up)
BREATHER_AT = (105.0, 10.0)  # x, y in the cover: over G1, clear of the rim's screws


def keyed_bore(d, key):
    """A hub's bore of diameter `d` with `key`'s keyway (DIN 6885-1's t2) on +v."""
    r, w = d / 2, key.b / 2
    y0 = sqrt(r * r - w * w)
    return (Sketch.path(start=(w, y0)).line_to((w, r + key.t2)).line_to((-w, r + key.t2)).line_to((-w, y0))
            .arc_to((w, y0), through=(0 * mm, -r)).close())


def rect(x0, x1, y0, y1, z):
    """A rectangle from (x0, y0) to (x1, y1) at height z, mm."""
    return Sketch.rect((x1 - x0) * mm, (y1 - y0) * mm).at((x0 + x1) / 2 * mm, (y0 + y1) / 2 * mm, z * mm)


def rounded(x0, x1, y0, y1, z, r):
    """A rectangle from (x0, y0) to (x1, y1) at height z, its corners rounded r (mm)."""
    path = Sketch.path(start=(x0 * mm, y0 * mm))
    for p in ((x1, y0), (x1, y1), (x0, y1)):
        path = path.line_to((p[0] * mm, p[1] * mm)).fillet(r * mm)
    return path.close(fillet=r * mm).at(0 * mm, 0 * mm, z * mm)


def closer(mesh):
    """How much nearer a mesh's shafts can come before both flanks touch and the teeth bind: its flank gap over the sine
    of the pressure angle."""
    import math

    return mesh.flank_gap / math.sin(math.radians(20))


class Bearing(BallBearing):
    """A bearing with its makers' tolerances (ISO 492, normal class): bore and outside from the standard's table, the
    width 0/-0.12mm. Its two rings are one body here, so what they can move against each other, a radial clearance of
    up to 0.02mm (ISO 5753, normal) and the inner ring's run-out, is the bore's position in the outside (typical)."""

    def build(self):
        super().build()
        s = self.spec
        self.fit(self.bore, Tolerance.hole(*(v * mm for v in mech.fits.bearing_bore(s.bore))))
        self.fit(self.body.side, Tolerance.shaft(*(v * mm for v in mech.fits.bearing_od(s.od))))
        gdt.datum(self, "A", self.body.side)
        gdt.datum(self, "B", self.body.bottom)
        gdt.perpendicular(self, self.body.bottom, 0.02 * mm, "A")
        gdt.position(self, self.bore, 0.035 * mm, "A", "B")
        gdt.profile(self, self.body.top, 0.12 * mm, "A", "B", shift=-0.06 * mm)


class Turned(Part):
    """A part turned about its own z from steel bar."""

    process = "turn"
    material = "steel"

    def step(self, d, z0, z1):
        """A plain diameter `d` from z0 to z1 (mm)."""
        return Cylinder(d / 2 * mm, (z1 - z0) * mm).at(0 * mm, 0 * mm, z0 * mm)

    def turned_true(self, shoulder, lengths, rounds):
        """A shaft's geometric tolerances: ground on its two bearing seats, which are its axis (A-B); lengths from one
        `shoulder` (C)."""
        gdt.datum(self, "A", self.seat_a)
        gdt.datum(self, "B", self.seat_b)
        gdt.datum(self, "C", shoulder)
        gdt.position(self, self.seat_a, 0.005 * mm, "A-B")
        gdt.position(self, self.seat_b, 0.005 * mm, "A-B")
        gdt.perpendicular(self, shoulder, 0.01 * mm, "A-B")
        for face in lengths:
            gdt.profile(self, face, 0.05 * mm, "A-B", "C")
        for each in rounds:
            gdt.runout(self, each, 0.02 * mm, "A-B")


class InputShaft(Turned):
    """The input shaft with its pinion P1 cut on it (hobbed), along its own z from the pinion's start: the 6202 seats
    at each end (k6), shoulders for them, the seal's journal (Ø15 h11) and the Ø12 end (k6) with its 4x4 key for
    the motor's coupling. A gear part: turned, then hobbed (its collars stay under the pinion's root, so the hob runs
    out over them: `gear-runout`)."""

    process = "gear"
    traits = frozenset({"gear"})  # its teeth slide out of G1's along its axis (the build order)
    spec = P1

    def build(self):
        self.seat_a = self.step(15, A_FACE + SHORT - S1, -43)
        self.collar_a = self.step(20, -43, 0)
        self.teeth = Extrude(mech.gear_sketch(P1), W1, twist=P1.twist(W1))
        self.collar_b = self.step(20, W1.value, 31)
        self.seat_b = self.step(15, 31, B_FACE - S1)
        self.journal = self.step(15, B_FACE - S1, 54)  # the input seal's
        self.end = self.step(12, 54, 84)
        mech.keyseat(self, "key", d=12 * mm, z0=58 * mm, z1=78 * mm, fit="normal")
        for seat in (self.seat_a, self.seat_b, self.end):
            self.fit(seat, "k6")
        self.fit(self.journal, "h11")  # DIN 3760: the seal's lip runs on h11
        self.turned_true(self.collar_a.bottom, lengths=[self.collar_b.top], rounds=[self.collar_b, self.journal])


class IntermediateShaft(Turned):
    """The intermediate shaft with its pinion P2 cut on it, along its own z from P2's start: 6204 seats at each end
    (k6), a collar G1 is held against and G1's keyed seat (Ø25 k6), the spacer's run (Ø25 g6), then the far seat. A gear part, as the input shaft."""

    process = "gear"
    traits = frozenset({"gear"})  # its teeth slide out of G2's along its axis (the build order)
    spec = P2

    def build(self):
        o = -S2  # the train's z to this part's own
        self.seat_a = self.step(20, A_FACE + SHORT + o, -40 + o)
        self.collar_a = self.step(26, -40 + o, 0)
        self.teeth = Extrude(mech.gear_sketch(P2), W2, twist=P2.twist(W2))
        self.collar = self.step(30, W2.value, S1 + o)
        self.seat_g1 = self.step(25, S1 + o, S1 + W1.value + o)
        self.run = self.step(25, S1 + W1.value + o, 28 + o)
        self.seat_b = self.step(20, 28 + o, B_FACE - SHORT + o)
        mech.keyseat(self, "key", d=25 * mm, z0=(S1 + 2 + o) * mm, z1=(S1 + o) * mm + W1 - 2 * mm, fit="normal")
        for seat in (self.seat_a, self.seat_b, self.seat_g1):
            self.fit(seat, "k6")
        self.fit(self.run, "g6")  # the spacer slides on
        self.turned_true(self.collar_a.bottom, lengths=[self.collar.top], rounds=[self.seat_g1, self.run, self.collar])


class OutputShaft(Turned):
    """The output shaft, along its own z from G2's start: the Ø22 end (k6) with its 6x6 key, the seal's journal
    (Ø25 h11), the 6205 seat (k6), the spacer's run (Ø30 g6) and G2's keyed seat (Ø30 k6), a shoulder for G2, then the far
    seat."""

    def build(self):
        o = -S2
        self.end = self.step(22, -100 + o, -64 + o)
        self.journal = self.step(25, -64 + o, A_FACE + o)  # the output seal's
        self.seat_a = self.step(25, A_FACE + o, -39 + o)
        self.spacer_run = self.step(30, -39 + o, 0)
        self.seat_g2 = self.step(30, 0, W2.value)
        self.shoulder = self.step(35, W2.value, W2.value + 4)
        self.run = self.step(30, W2.value + 4, 27 + o)
        self.seat_b = self.step(25, 27 + o, B_FACE - SHORT + o)
        mech.keyseat(self, "end_key", d=22 * mm, z0=(-96 + o) * mm, z1=(-68 + o) * mm, fit="normal")
        mech.keyseat(self, "key", d=30 * mm, z0=2 * mm, z1=W2 - 2 * mm, fit="normal")
        for seat in (self.seat_a, self.seat_b, self.seat_g2, self.end):
            self.fit(seat, "k6")
        self.fit(self.spacer_run, "g6")  # the spacer slides on
        self.fit(self.journal, "h11")  # DIN 3760: the seal's lip runs on h11
        self.turned_true(self.shoulder.top, lengths=[self.shoulder.bottom, self.run.top],
                         rounds=[self.seat_g2, self.spacer_run, self.journal])


class Wheel(mech.SpurGear):
    """A wheel bored for its shaft (H7) with a DIN 6885-1 keyway: turned, then hobbed and the keyway broached (a gear
    part: its keyway runs through the bore along the axis, so `gear-keyway` reads it broachable)."""

    process = "gear"
    material = "steel"

    def build(self):
        super().build()
        self.fit(self.hole, "H7")  # on its keyed k6 seat: a transition fit
        gdt.datum(self, "A", self.hole)
        gdt.datum(self, "B", self.teeth.start)
        gdt.perpendicular(self, self.teeth.start, 0.015 * mm, "A")
        gdt.profile(self, self.teeth.end, 0.04 * mm, "A", "B")


class Spacer(Turned):
    """A spacer sleeve between a wheel and a bearing's inner ring: bore `d` (a slide fit, H7 on the shaft's g6 run:
    a clearance), `od`, `length`, from z `start` along its shaft."""

    d: Length = 25 * mm
    od: Length = 30 * mm
    length: Length = 8 * mm
    start: Length = 0 * mm

    def build(self):
        self.body = self.step(self.od.value, self.start.value, (self.start + self.length).value)
        self.bore = Holes(hole.bore(self.d, fit="slide")).through(self.body.top)
        self.fit(self.bore, "H7")
        gdt.datum(self, "A", self.bore)
        gdt.datum(self, "B", self.body.bottom)
        gdt.perpendicular(self, self.body.bottom, 0.02 * mm, "A")
        gdt.profile(self, self.body.top, 0.03 * mm, "A", "B")


class Cap(Turned):
    """A bearing cap: a flange on the wall's machined face and a spigot `SPIGOT` into the bore that holds the
    bearing's outer ring; four M5 screws on a circle 10mm over the bore. `through` leaves a hole for the shaft and
    a counterbore for its lip seal (DIN 3760, `seal_d` x `seal_w`, bored H8 as the seal asks), else it is blind.
    `shim` the shim ring's thickness the spigot is made short by (the shim between it and the bearing sets the
    shaft's float). Along its own z from the wall's face, inward -z."""

    bore_d: Length = 47 * mm
    through: Length = 0 * mm  # the shaft's diameter through it, 0mm for a blind cap
    seal_d: Length = 0 * mm  # the lip seal's outside diameter and width (a through cap)
    seal_w: Length = 0 * mm
    shim: Length = 0 * mm

    def build(self):
        pcd = self.bore_d.value + 10
        self.flange = self.step(pcd + 14, 0, 8)
        self.spigot = self.step(self.bore_d.value, -(SPIGOT - self.shim.value), 0)
        self.fit(self.spigot, "h8")
        gdt.datum(self, "A", self.flange.bottom)
        gdt.datum(self, "B", self.spigot)
        gdt.perpendicular(self, self.spigot, 0.02 * mm, "A")
        gdt.profile(self, self.spigot.bottom, 0.05 * mm, "A")
        self.screws = Holes(hole.clearance(M5, seat="counterbore"),
                            at=[polar(pcd / 2, 45 + 90 * k) for k in range(CAP_SCREWS)]).through(self.flange.top)
        if self.through.value:
            self.seal_bore = Holes(hole.bore(self.seal_d, fit="snug"), depth=self.seal_w).through(self.flange.top)
            self.fit(self.seal_bore, "H8")  # DIN 3760: the seal's outside is pressed into H8
            gdt.position(self, self.seal_bore, 0.05 * mm, "A", "B")
            self.shaft_hole = Holes(hole.bore(self.through + 1 * mm, fit="slide")).through(self.flange.top)


def polar(r, a):
    """(u, v) at radius r (mm) and angle a (deg) about the origin."""
    import math

    return (r * math.cos(math.radians(a)) * mm, r * math.sin(math.radians(a)) * mm)


class Housing(Part):
    """The housing: an open-top box, sand cast in grey iron, parted at its rim (z 180) and drafted 1.5deg, the
    cavity a hanging core of the cope. Machined: the rim (the cover's seat), the base, the two bearing walls' outer
    faces; bored: the six bearing seats (H7, in line, one setup); drilled and tapped: the caps' and the cover's M5 and
    M6 holes and four M8 holes in the base for mounting; spot faced, drilled and tapped M16x1.5 low in wall B, the
    oil drain."""

    def build(self):
        import math

        t = math.tan(math.radians(DRAFT.value))
        grow = TOP * t  # how far the outside grows from the base to the rim
        x0, x1 = INNER_X[0] - X_WALL, INNER_X[1] + X_WALL
        # the outside: widening to the rim; the bearing walls' faces then machined flat
        self.body = Extrude(rounded(x0 + grow, x1 - grow, WALL_A[0] - 4 + grow, WALL_B[1] + 4 - grow, 0, 6),
                            TOP * mm, taper=-DRAFT)
        self.face_a = Extrude(rect(x0 - 10, x1 + 10, WALL_A[0] - 10, WALL_A[0], TOP), TOP * mm, cut=True)
        self.face_b = Extrude(rect(x0 - 10, x1 + 10, WALL_B[1], WALL_B[1] + 10, TOP), TOP * mm, cut=True)
        self.cavity = Extrude(rounded(INNER_X[0], INNER_X[1], WALL_A[1], WALL_B[0], TOP, 12), (TOP - FLOOR) * mm,
                              cut=True, taper=DRAFT)
        self.inside = Fillet(4 * mm, edges_between=(self.cavity.side, self.cavity.end))
        self.machined(self.body.start, self.body.end, self.face_a, self.face_b)
        # the bearing seats, bored through each wall from outside
        for name, face, normal in (("a", WALL_A[0], "-y"), ("b", WALL_B[1], "+y")):
            for x, b in ((X_IN, B_IN), (X_MID, B_MID), (X_OUT, B_OUT)):
                tag = f"{name}_{'in' if x == X_IN else 'mid' if x == X_MID else 'out'}"
                frame = Datum.frame(at=(x * mm, face * mm, H * mm), normal=normal)
                setattr(self, f"at_{tag}", frame)
                setattr(self, f"seat_{tag}", Holes(hole.bore(b, fit="snug"), depth=30 * mm).through(frame))
                pcd = b.od.value + 10
                setattr(self, f"taps_{tag}", Holes(hole.tapped(M5, thread_length=10 * mm), depth=13 * mm,
                                                   at=[polar(pcd / 2, 45 + 90 * k) for k in range(CAP_SCREWS)]
                                                   ).through(frame))
        # datums: wall A's face, then its input and output bores; the six bores in line from one setup
        gdt.datum(self, "A", self.face_a.side["+v"])
        gdt.datum(self, "B", self.seat_a_in)
        gdt.datum(self, "C", self.seat_a_out)
        gdt.perpendicular(self, self.seat_a_in, 0.02 * mm, "A")
        for tag in ("a_mid", "a_out", "b_in", "b_mid", "b_out"):
            gdt.position(self, getattr(self, f"seat_{tag}"), 0.03 * mm, "A", "B", "C")
        for tag in ("a_in", "a_mid", "a_out", "b_in", "b_mid", "b_out"):
            self.fit(getattr(self, f"seat_{tag}"), "H7")
        gdt.profile(self, self.face_b.side["-v"], 0.05 * mm, "A")
        # the oil drain: a spot face for its ring on the drafted face, then the plug's thread through into the sump
        x, z = DRAIN
        self.drain_face = Datum.frame(at=(x * mm, (SPOT + 2) * mm, z * mm), normal="+y")
        self.drain_spot = Extrude(Sketch.circle(13 * mm).on(self.drain_face), 2 * mm, cut=True)
        self.drain_at = Datum.frame(at=(x * mm, SPOT * mm, z * mm), normal="+y")
        self.drain = Holes(hole.tapped(thread.metric(PLUG.thread))).through(self.drain_at)
        self.machined(self.drain_spot)
        rim_y = ((WALL_A[0] + WALL_A[1]) / 2, (WALL_B[0] + WALL_B[1]) / 2)
        self.cover_taps = Holes(hole.tapped(M6, thread_length=12 * mm), depth=16 * mm,
                                at=[xyz(x=x * mm, y=y * mm) for x in COVER_X for y in rim_y]).through(self.body.end)
        self.feet = Holes(hole.tapped(M8, thread_length=10 * mm), depth=14 * mm,
                          at=[xyz(x=x * mm, y=y * mm) for x in (x0 + grow + 12, x1 - grow - 12) for y in (-46, 34)]
                          ).through(self.body.start)


class Cover(Part):
    """The cover: a 6061 aluminium plate, 8mm, milled, on the rim with six M6 screws (a gasket of sealant); tapped
    M16x1.5 through for the breather, which is also the oil's filler."""

    process = "cnc"
    material = "aluminium_6061"

    def build(self):
        x0, x1 = INNER_X[0] - X_WALL, INNER_X[1] + X_WALL
        self.plate = Box((x1 - x0) * mm, (WALL_B[1] - WALL_A[0]) * mm, 8 * mm).at(
            (x0 + x1) / 2 * mm, (WALL_A[0] + WALL_B[1]) / 2 * mm, 0 * mm)
        rim_y = ((WALL_A[0] + WALL_A[1]) / 2, (WALL_B[0] + WALL_B[1]) / 2)
        self.screws = Holes(hole.clearance(M6), at=[xyz(x=x * mm, y=y * mm) for x in COVER_X for y in rim_y]
                            ).through(self.plate.top)
        self.vent = Holes(hole.tapped(thread.metric("M16x1.5")),
                          at=[xyz(x=BREATHER_AT[0] * mm, y=BREATHER_AT[1] * mm)]).through(self.plate.top)


class Reducer(Assembly):
    """The reducer, its input turned `turn` (the train's every member at its pose for it)."""

    turn: Angle = 0 * deg

    def build(self):
        self.housing = Housing()
        self.cover = Cover().at(0 * mm, 0 * mm, TOP * mm)
        self.input = InputShaft()
        self.mid = IntermediateShaft()
        self.output = OutputShaft()
        k1, k2 = mech.parallel_key(25 * mm), mech.parallel_key(30 * mm)
        self.g1 = Wheel(G1, W1, bore=keyed_bore(25 * mm, k1))
        self.g2 = Wheel(G2, W2, bore=keyed_bore(30 * mm, k2))
        self.key_g1 = mech.Key(d=25 * mm, length=W1 - 4 * mm)
        self.key_g2 = mech.Key(d=30 * mm, length=W2 - 4 * mm)
        self.key_out = mech.Key(d=22 * mm, length=28 * mm, middle=(-82 - S2) * mm)  # the coupling's: fitted last
        self.spacer_g1 = Spacer(d=25 * mm, od=30 * mm, length=(28 - S1) * mm - W1, start=(S1 - S2) * mm + W1)
        self.spacer_g2 = Spacer(d=30 * mm, od=36 * mm, length=7 * mm, start=(-39 - S2) * mm)
        # the train's own frame: z along the shafts from stage 1's plane (the reducer's +y), its u the reducer's -x
        # and v its +z (the face-frame rule for +y), so the stages, at 180deg, run along +x
        self.shafts_at = Datum.frame(at=(0 * mm, S1 * mm, H * mm), normal="+y")
        train = self.train()
        poses = train.poses(self.turn)
        train.place(poses)
        train.put(self.spacer_g1, poses[self.mid])  # built in their shafts' own axes
        train.put(self.spacer_g2, poses[self.output])
        train.put(self.key_out, poses[self.output])
        joint(self.mid.key_seat, self.key_g1.seat, flip=True)  # each key in its shaft's keyseat
        joint(self.output.key_seat, self.key_g2.seat, flip=True)
        # bearings and caps, still: each bearing's outer face on its cap's spigot
        for name, x, b in (("in", X_IN, B_IN), ("mid", X_MID, B_MID), ("out", X_OUT, B_OUT)):
            setattr(self, f"bearing_a_{name}", Bearing(b.name).at(x * mm, A_FACE * mm, H * mm, axis="+y"))
            setattr(self, f"bearing_b_{name}", Bearing(b.name).at(x * mm, B_FACE * mm, H * mm, axis="-y"))
            out, inp = name == "out", name == "in"  # the output leaves through wall A, the input through wall B
            setattr(self, f"cap_a_{name}", Cap(bore_d=b.od, through=(25 if out else 0) * mm,
                                               seal_d=(40 if out else 0) * mm, seal_w=(7 if out else 0) * mm
                                               ).at(x * mm, WALL_A[0] * mm, H * mm, axis="-y"))
            setattr(self, f"cap_b_{name}", Cap(bore_d=b.od, through=(15 if inp else 0) * mm,
                                               seal_d=(26 if inp else 0) * mm, seal_w=(7 if inp else 0) * mm,
                                               shim=SHIM * mm).at(x * mm, WALL_B[1] * mm, H * mm, axis="+y"))
            # wall B's shims, between each bearing's outer ring and its cap's short spigot (the module docstring)
            setattr(self, f"shim_{name}", Shim(shim_for(b.od, b.bore).name, s=SHIM * mm).at(
                x * mm, B_FACE * mm, H * mm, axis="+y"))
        # the lip seals, flush with their caps' outer faces, their lips (-z) to the oil
        self.seal_in = LipSeal(SEAL_IN.name).at(X_IN * mm, (WALL_B[1] + 8 - SEAL_IN.b.value) * mm, H * mm, axis="+y")
        self.seal_out = LipSeal(SEAL_OUT.name).at(X_OUT * mm, (WALL_A[0] - 8 + SEAL_OUT.b.value) * mm, H * mm,
                                                  axis="-y")
        # the oil drain plug on its copper ring, and the breather in the cover
        ring = SealingRing(PLUG.ring)
        self.drain_ring = ring.at(DRAIN[0] * mm, SPOT * mm, DRAIN[1] * mm, axis="+y")
        self.drain_plug = ScrewPlug(PLUG.name).at(DRAIN[0] * mm, (SPOT + ring.spec.s.value) * mm, DRAIN[1] * mm,
                                                  axis="-y")
        self.breather = Breather().at(BREATHER_AT[0] * mm, BREATHER_AT[1] * mm, (TOP + 8) * mm, axis="-z")

        self.held()

    def held(self):
        """How each part is held, in the order it is held (`gdt.stack_ok` reads it): the caps on their walls, each
        shaft's stack clamped along it, the bearings' rings in their bores, and last wall A's cap against its bearing.
        Wall B's bearing and its shim don't touch: what is left between them is the float."""
        for tag, shaft, shoulder in (("in", self.input, self.input.collar_b.top), ("mid", self.mid, self.spacer_g1.body.top),
                                     ("out", self.output, self.output.run.top)):
            a, b = getattr(self, f"bearing_a_{tag}"), getattr(self, f"bearing_b_{tag}")
            for wall, face in (("a", self.housing.face_a.side["+v"]), ("b", self.housing.face_b.side["-v"])):
                cap = getattr(self, f"cap_{wall}_{tag}")
                relate(cap.flange.bottom, face, "rests")
                relate(cap.spigot, getattr(self.housing, f"seat_{wall}_{tag}"), "slides")
            relate(shaft.seat_a, a.bore, "press")
            if tag == "mid":
                relate(self.g1.hole, self.mid.seat_g1, "press")
                relate(self.g1.teeth.start, self.mid.collar.top, "rests")
                relate(self.spacer_g1.bore, self.mid.run, "slides")
                relate(self.spacer_g1.body.bottom, self.g1.teeth.end, "rests")
            if tag == "out":
                relate(self.g2.hole, self.output.seat_g2, "press")
                relate(self.g2.teeth.end, self.output.shoulder.bottom, "rests")
                relate(self.spacer_g2.bore, self.output.spacer_run, "slides")
                relate(self.spacer_g2.body.top, self.g2.teeth.start, "rests")
                relate(a.body.top, self.spacer_g2.body.bottom, "rests")
            else:
                relate(a.body.top, shaft.collar_a.bottom, "rests")
            relate(shaft.seat_b, b.bore, "press")
            relate(b.body.top, shoulder, "rests")
            relate(a.body.side, getattr(self.housing, f"seat_a_{tag}"), "slides")
            relate(b.body.side, getattr(self.housing, f"seat_b_{tag}"), "slides")
            relate(a.body.bottom, getattr(self, f"cap_a_{tag}").spigot.bottom, "rests")

    def train(self):
        return mech.Train([(STAGE1, self.input, self.g1, 180 * deg), (STAGE2, self.mid, self.g2, 180 * deg)],
                          same_shaft=[(self.g1, self.mid, (S2 - S1) * mm), (self.g2, self.output)],
                          carried=[(self.key_g1, self.mid), (self.spacer_g1, self.mid), (self.key_g2, self.output),
                                   (self.spacer_g2, self.output), (self.key_out, self.output)],
                          frame=self.shafts_at)

    def checks(self):
        yield from STAGE1.checks(parts=(self.input, self.g1))  # each gear by its own part's process
        yield from STAGE2.checks(parts=(self.mid, self.g2))
        yield from R1.checks()
        yield from R2.checks()
        yield mech.meshes_ok(self.input, self.g1, STAGE1)
        yield mech.meshes_ok(self.mid, self.g2, STAGE2)
        yield mech.turns_ok(self, self.train())
        # each shaft read from the model: its gears' places along it and toward their mates, its turning sense (the
        # input turns ccw about its own +z), its bearings' places and its steps; its bearings' lives, DIN 743's
        # strength at its shoulders and keyseats, its deflection, slope and twist
        train, ratings = self.train(), [R1, R2]
        for name, shaft, tag in (("input", self.input, "in"), ("intermediate", self.mid, "mid"),
                                 ("output", self.output, "out")):
            yield from mech.ShaftLoads.of(self, shaft, train=train, ratings=ratings, name=name,
                                     bearings=[getattr(self, f"bearing_a_{tag}"), getattr(self, f"bearing_b_{tag}")]
                                     ).checks(life=LIFE)
        yield from mech.key_checks(25 * mm, R1.torque_b, (W1.value - 4 - 8) * mm, name="G1's key")
        yield from mech.key_checks(30 * mm, R2.torque_b, (W2.value - 4 - 8) * mm, name="G2's key")
        yield from mech.key_checks(22 * mm, R2.torque_b, (28 - 6) * mm, name="the output's key")
        for wall in "ab":
            for name in ("in", "mid", "out"):
                cap, housing_taps = getattr(self, f"cap_{wall}_{name}"), getattr(self.housing, f"taps_{wall}_{name}")
                yield screw_fits(M5, 12 * mm, through=cap.screws, into=housing_taps)
        yield screw_fits(M6, 20 * mm, through=self.cover.screws, into=self.housing.cover_taps)
        yield no_interference(self.housing, self.g2)
        yield no_interference(self.housing, self.g1)
        yield no_interference(self.cover, self.g2)
        yield mech.fits_ok(self)  # the k6 bearing seats, the wheels' keyed transition seats, the spacers' clearances,
        # the seals pressed into their H8 bores and running on h11 journals
        for tag in ("in", "mid", "out"):  # the room each shim has to fill
            yield gdt.stack_ok(getattr(self, f"bearing_b_{tag}").body.bottom, getattr(self, f"cap_b_{tag}").spigot.bottom,
                               at_least=0.05 * mm, at_most=0.1 * mm, filled=getattr(self, f"shim_{tag}").spec.thicknesses,
                               name=f"{tag}'s end float")
        yield gdt.stack_ok(self.input.collar_b, self.g1.hole, at_least=A1 * mm - closer(STAGE1), name="stage 1's centres")
        yield gdt.stack_ok(self.mid.collar, self.g2.hole, at_least=A2 * mm - closer(STAGE2), name="stage 2's centres")
        yield gdt.stack_ok(self.cap_a_out.seal_bore, self.output.journal, at_most=0.15 * mm, name="output seal's lip")
        yield gdt.stack_ok(self.cap_b_in.seal_bore, self.input.journal, at_most=0.15 * mm, name="input seal's lip")
        yield build_order(self)


__main_part__ = Reducer

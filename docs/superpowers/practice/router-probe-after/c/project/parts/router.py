"""A moving-gantry desktop CNC router for wood, plywood, MDF, plastics and light passes in aluminium (probe c).

    aicad build parts/router.py --root .        about 2 min 15 s (290 checks)
    aicad build parts/router.py -o y_pos=-150mm -o x_pos=150mm -o z_pos=-40mm     the axes moved

Intake. Given (the brief): at least 300 x 300mm of working area and 80mm of Z; a bought spindle (a 300-500W DC52 with
an ER11, or a 65mm trim router); a 1/8in or 6mm end mill; 6061 plates machined out (process cnc) or PETG/ASA printed
on a 220 x 220 x 250mm bed; a spoilboard that clamps work, a drag chain, a 100 x 75mm controller, rubber feet on a
bench, every screw reachable. Stated: the spindle's nose 45mm (the example's figure: no maker publishes it, measure
yours); the cutter a 6mm two-flute carbide end mill, 6 x 15 x 50mm (assumed: a common size; aicad's catalogue has no
6mm cutter, its 1/8in #102 is 38mm long); rapids 100mm/s on all three, 700mm/s² on Y, 1000 on X, 500 on Z at 20mm/s.

The cut: 30N, every axis driven against all of it. cutting_force("hardwood", <the 6mm 2F>, fz=0.05, ap=3, ae=6,
spindle=DC52_500W, rpm=12000) is 26.1N (kc 273N/mm² by unit power, ±40%); aluminium at 0.5mm deep, full width, fz
0.02: 6.6N (Kienzle, ±35%); the DC52's 190W at the cutter caps the tangential force at 50.4N at 12000rpm. 30N is the
wood-roughing design point aicad lists (25 to 30N).

Options (each chosen, and why).
1. Kinematics: a moving gantry (chosen: the spoilboard and the work never move, so a heavy clamp-down or a vice adds
   no moving mass and the machine is about 700 x 660mm on the bench, against a moving table's twice-the-travel depth)
   or a moving table (stiffer, one Y screw, no racking, but 600mm deep for 300mm of travel). Its price: two Y screws
   kept square (two motors, homed separately), a 24.9kg gantry moving on Y.
2. Guides: MGN12H on MGN12 rails, two rails an axis, four carriages a plate (chosen: preloaded recirculating balls,
   no play to tune out, small; their moment ratings are fine at 30N) over supported rods (soft, bushings wear) or
   MGN15 (stiffer, more cost and height; nothing aicad checks says MGN12 is short).
3. Drives: SFU1204 ball screws on BK10/BF10 on all three axes (chosen: no backlash beyond the nut's 0.05mm, η 0.91,
   4mm lead gives 4800mm/min at 1200rpm, stiff enough for light aluminium) over GT2 belts on X/Y (cheap, fast, but a
   belt's stretch under the cut is compliance at the tip, and aluminium wants stiffness) or Tr8 lead screws
   (backlash, η about 0.3, typical).
4. Motors: NEMA 23 (23HS22-2804S, 1.2N·m) at 48V on all four (chosen: X needs 165 of 169mN·m at 1500rpm, x1.0; a
   NEMA 17's holding torque is typically 0.4 to 0.5N·m, about a third) over NEMA 17.
5. Frame: machined 6061 beds (the stage's floor-and-ribs section, from aicad's examples/router) for Y and the X
   beam, on a base of three HFS5-2080 cross members and four HFS5-2040 slats under the spoilboard (chosen: the beds
   carry the rails and screws accurately; the extrusions are cheap, square and take T-nuts for clamping) over an
   all-plate base (a 600 x 600 plate is a large send-out job) or all-extrusion (rails on extrusion faces need
   shimming).
6. Spindle: the DC52 500W with its ERM11 (chosen: the ER collet's runout, a 3000-12000rpm range low enough for
   aluminium, 1.4kg, PWM speed from the controller) over a trim router (Makita RT0701C: 10000-30000rpm, too fast for
   aluminium with a 6mm cutter, 1.8kg, louder, its own 1/4in collet).
7. Z held unpowered by a 35N gas strut (bought, not modelled), as the example.

Pieces. Machined 6061: two Y beds, two Y motor plates, two foot plates (the gantry's), the left upright, the X beam,
X's motor plate (the right upright), X's plate, Z's bed, Z's plate with the spindle's cradle, two clamp caps, Z's
motor plate. MDF (cut on the machine): the spoilboard. Printed PETG: the controller tray. Bought: 4 SFU1204 (410, 410,
488, 198) with nuts, 4 BK10, 4 BF10, 4 slit couplers, 4 23HS22-2804S, MGN12 rails (4 x 460, 2 x 450, 2 x 240) and
16 MGN12H, the DC52 and the cutter, 2 igus 08.20.038 chains, 3 HFS5-2080 x 700, 4 HFS5-2040 x 390, 1 x 620, 11
HBLFSN5 brackets, HNTT5-5/-4 T-nuts, 6 Sorbothane 150_70 feet, a 35N gas strut, M3 to M6 screws, M3 heat-set inserts.

Layout (mm; the base frame's underside at z 0; the spoilboard's top at z 78, centred on x 0, y 0). The cross members
at y -160, 150 and 375; the Y beds on them at x ±235, their rails' plane at z 73, mid-travel at y 160; the gantry's
foot plates on them, the uprights outboard (x ±307.5 to ±322.5), the X beam between them, its rails' plane at y 134
behind the spindle, their centre at z 269; Z on X's plate. The tip: z 77 (1mm into the board) to 157; Z's bed ends
at z 149, so work up to about 70mm thick passes under it. 49.6kg on six feet.

What it passes (290 checks): turns over the three axes with the cutter allowed 2mm into the spoilboard (closest
2mm: each plate to its bed at the stroke's ends; the foot plate to the Y bed; both chains re-solved every step);
covers on the 300 x 300 area (0mm to spare); drives on all four motors (Y x1.2 each at 700mm/s², X x1.0, Z x9.6 with
its strut); feet_ok (7.8 to 8.7kg a foot); screw_fits and reach on every bought part's and made part's screws but the
brackets'; holds on the gantry's frame under the cut (0.003 to 0.012mm at the tip, the uprights and beam alone).

Fails (11, known, aicad's data): each HBLFSN5 bracket's hole on the slat's side is 2mm off the slot (its hole 12mm
from the corner, a 20-series slot 10mm). Not checked: the tip's deflection through the rails, carriages, plates and
spindle; the screws' stiffness; the clamp's grip; the two Y motors sharing the gantry (each is checked carrying all
of it); racking.
"""
from aicad import *
from aicad import hole
from aicad.kits import mech
from aicad.parts import Board, Bracket, TNut, Carriage, DragChain, EndMill, EndMillSpec, Extrusion, Foot, Rail, Spindle, BallScrew, \
    BallNut, EndSupport, Coupler, Nema

from lib.router_parts import (bracket_plan, BORE_Z, CAP_X, CONTROLLER, CRADLE_X, CROSS_T, FOOT_W, SLAT_H, SLATS, SPOIL, SPOIL_TOP,
                              UP_IN, UP_Z0, X_Y, X_Z, XS, Y_Z, YC, ClampCap, ControllerTray, FootPlate, RightFootPlate,
                              Spoilboard, Upright, XMotorPlate, XPlate, YBed, ZPlate, FOOT_Z, EDGE_X)
from lib.stage import BK_SETBACK, COUPLER_TURN, DEPTH, MOTOR_FACE, SET_SCREW, TOP, TRENCH_DEPTH, MotorPlate, Stage

Y_ACCEL = 700 * mm / s ** 2          # Y's rapids (see the docstring: two motors, each checked carrying all of it)
Y_SPEED = 100 * mm / s
CUT = 30 * N                       # the cut each axis is driven against (see the docstring)
NOSE = 45 * mm                     # the DC52's clamp band's lower edge to its collet nut's face (assumed, as the example)
CUTTER = EndMillSpec(name="E6_2F_50", shank=6 * mm, d=6 * mm, flute_l=15 * mm, oal=50 * mm, flutes=2, end="flat",
                     source="assumed: a common 6mm two-flute carbide flat end mill, 6 x 15 x 50mm (not in aicad's "
                            "catalog)")
CHAIN_Y = 60 * mm                  # X's chain on the beam's top (X frame: the rib's face)
CHAIN_Z = -26.5 * mm
CROSS_YS = (-160 * mm, 150 * mm, 375 * mm)   # the three HFS5-2080 cross members' centres in y
CROSS_X0, CROSS_X1 = -300 * mm, 400 * mm
SLAT_Y0, SLAT_Y1 = -200 * mm, 190 * mm
BED_SLOTS = (("f", 2), ("f", 1), ("m", 3), ("m", 2), ("b", 2), ("b", 1))   # YBed.MOUNTS' slots, in order
BRACKET_SLOTS = (0, 3)
CTRAY_X = 345 * mm                 # Y's chain tray (an HFS5-2040 flat) outside the right upright
FEET = [(sx * 280 * mm, y) for sx in (-1, 1) for y in CROSS_YS]


class ZStage(Stage):
    """Z, on X's plate: 80mm of travel, the spindle in its cradle, the cutter in its ERM11 collet."""

    stroke: Length = 80 * mm
    cs: Length = 85 * mm
    rail_len: Length = 240 * mm
    rail_y: Length = 56 * mm
    screw_len: Length = 198 * mm
    plate_len: Length = 150 * mm
    plate_width: Length = 165 * mm
    bk_at = 43 * mm
    accel = 500 * mm / s ** 2
    speed = 20 * mm / s
    cut = CUT
    counter = 35 * N

    def make_bed(self, lay):
        from lib.stage import Bed
        return Bed(x0=-self.rail_len / 2, x1=lay["x1"], rail_len=self.rail_len, rail_y=self.rail_y,
                   bk_x=lay["x_bk"], bf_x=lay["x_bf"], mount_x=112 * mm, mount_y=24 * mm)

    def make_plate(self):
        return ZPlate(length=self.plate_len, width=self.plate_width, cs=self.cs, rail_y=self.rail_y, access=8 * mm)

    def make_motor_plate(self, lay):
        return MotorPlate(x1=lay["x1"], t=self.mp_t, y_lo=-60 * mm, y_hi=60 * mm, z_lo=-DEPTH, z_hi=16 * mm,
                          slot_x=lay["x_set"])

    def extras(self, lay):
        self.spindle = Spindle("DC52_500W", nose=NOSE)
        joint(self.plate.saddle, self.spindle.clamp)
        self.cutter = EndMill(spec=CUTTER, collet="ERM11")
        joint(self.spindle.nut, self.cutter.nut)
        self.cap_a = ClampCap().at(self.pos + CRADLE_X - CAP_X, 0 * mm, BORE_Z)
        self.cap_b = ClampCap().at(self.pos + CRADLE_X + CAP_X, 0 * mm, BORE_Z)

    def extra_carried(self):
        return [self.spindle, self.cutter, self.cap_a, self.cap_b]

    def extra_ports(self):
        for name in ("spindle", "cutter", "cap_a", "cap_b"):
            self.port(name, getattr(self, name))

    def extra_checks(self):
        yield screw_fits(M5, 35 * mm, through=self.cap_a.screws, into=self.plate.cap_taps_a)
        yield screw_fits(M5, 35 * mm, through=self.cap_b.screws, into=self.plate.cap_taps_b)
        yield reach(self.cap_a.screws)
        yield reach(self.cap_b.screws)


class XStage(Stage):
    """X, the gantry's beam (its bed, 615mm between the uprights): carries Z and the drag chain for Z's cables."""

    stroke: Length = 300 * mm
    cs: Length = 100 * mm
    rail_len: Length = 450 * mm
    rail_y: Length = 46 * mm
    screw_len: Length = 488 * mm
    plate_len: Length = 150 * mm
    plate_width: Length = 245 * mm
    z_pos: Length = 0 * mm
    mp_t = 15 * mm
    left_ext = UP_IN - 225 * mm
    bk_at = UP_IN + 15 * mm - MOTOR_FACE - 150 * mm   # the motor plate's inner face on the beam's end at x 307.5
    cut = CUT

    def make_bed(self, lay):
        from lib.stage import Bed
        return Bed(x0=-self.rail_len / 2 - self.left_ext, x1=lay["x1"], rail_len=self.rail_len, rail_y=self.rail_y,
                   bk_x=lay["x_bk"], bf_x=lay["x_bf"], with_left=1 * mm)

    def make_plate(self):
        return XPlate(length=self.plate_len, width=self.plate_width, cs=self.cs, rail_y=self.rail_y)

    def make_motor_plate(self, lay):
        foot_z = Y_Z + FOOT_Z
        return XMotorPlate(x1=lay["x1"], t=self.mp_t, y_lo=UP_Z0 - X_Z, y_hi=70 * mm, z_lo=X_Y - (YC + 75 * mm),
                           z_hi=X_Y - (YC - 75 * mm), slot_x=lay["x_set"], foot_ya=foot_z - X_Z,
                           foot_za=X_Y - (YC + EDGE_X[0]), foot_zb=X_Y - (YC + EDGE_X[1]))

    def extras(self, lay):
        self.z = ZStage(pos=self.z_pos).at(self.pos, 0 * mm, TOP + DEPTH, turn=90 * deg)
        self.chain = DragChain("IGUS_08_20_R38", stroke=self.stroke, position=self.pos, tray=self.bed).at(
            0 * mm, CHAIN_Y, CHAIN_Z, axis="+y")

    def extra_carried(self):
        return [self.z]

    def chains(self):
        return [self.chain]

    def extra_ports(self):
        self.port("z", self.z)
        self.port("ztravel", self.z.travel)
        self.port("cutter", self.z.cutter)
        self.port("spindle", self.z.spindle)
        self.port("chain", self.chain)

    def extra_checks(self):
        yield screw_fits(M5, 16 * mm, through=self.z.bed.mount_taps, into=self.plate.z_taps)
        yield reach(self.z.bed.mount_taps, at=any_of([self.z.travel.to(-40 * mm), self.z.travel.to(40 * mm)]))


class YSide(Assembly):
    """One fixed side of Y, in the stage's frame (the travel along +x, the rails' plane at z = 0): a 6061 bed on the
    cross members, two MGN12 rails 500 long, an SFU1204 (410) on a BK10 and a BF10, a 25mm slit coupler, a
    23HS22-2804S on its plate at the back. The foot plate, carriages and nut that ride it are the gantry's."""

    stroke = 300 * mm
    rail_len = 460 * mm     # short of the motor plate (232.7): the carriages reach ±222.7
    rail_y = 46 * mm
    screw_len = 410 * mm
    mp_t = 12 * mm

    def build(self):
        x_bk = self.stroke / 2 + BK_SETBACK
        x1 = x_bk + MOTOR_FACE - self.mp_t
        x_bf = x_bk + 36.5 * mm - self.screw_len
        self.bed = YBed(x0=-360 * mm, x1=x1, rail_len=self.rail_len, rail_y=self.rail_y, bk_x=x_bk, bf_x=x_bf)
        self.mplate = MotorPlate(x1=x1, t=self.mp_t, slot_x=x_bk + MOTOR_FACE - SET_SCREW)
        self.rails = Rail("MGN12", self.rail_len).at_each(
            [Pose(-self.rail_len / 2, y, 0 * mm) for y in (self.rail_y, -self.rail_y)])
        self.bk = EndSupport("BK10").at(x_bk, 0 * mm, -TRENCH_DEPTH, turn=-90 * deg)
        self.screw = BallScrew("SFU1204", self.screw_len)
        joint(self.bk.shoulder, self.screw.shoulder)
        self.bf = EndSupport("BF10")
        joint(self.screw.float_shoulder, self.bf.shoulder)
        self.coupler = Coupler(6.35 * mm, 8 * mm, kind="slit")
        joint(self.screw.motor_tip, self.coupler.seat_b, turn=COUPLER_TURN)
        self.motor = Nema(23, model="23HS22-2804S")
        joint(self.coupler.seat_a, self.motor.shaft_tip)
        for name in ("bed", "mplate", "rails", "bk", "bf", "screw", "coupler", "motor"):
            self.port(name, getattr(self, name))

    def checks(self):
        for rail, taps in ((self.rails[0], self.bed.taps_a), (self.rails[1], self.bed.taps_b)):
            yield screw_fits(M3, 10 * mm, through=rail.holes, into=taps)
        yield screw_fits(M6, 35 * mm, through=self.bk.holes, into=self.bed.bk_taps)
        yield screw_fits(M6, 35 * mm, through=self.bf.holes, into=self.bed.bf_taps)
        yield screw_fits(M4, 12 * mm, through=self.motor.screw_holes, into=self.mplate.motor_taps)
        yield screw_fits(M5, 16 * mm, through=self.mplate.bed_screws, into=self.bed.end_taps)
        yield reach(self.motor.screw_holes)
        yield reach(self.mplate.bed_screws)


class Gantry(Assembly):
    """The moving gantry (gantry frame: the machine's, shifted along y by the Y position): two foot plates on four
    MGN12H each, each with its SFU1204 nut, the left upright, X's beam between it and X's motor plate (the right
    upright), Z on X's plate."""

    x_pos: Length = 0 * mm
    z_pos: Length = 0 * mm

    def build(self):
        self.foot_l = FootPlate(length=150 * mm, width=FOOT_W).at(-XS, YC, Y_Z, turn=90 * deg)
        self.foot_r = RightFootPlate(length=150 * mm, width=FOOT_W).at(XS, YC, Y_Z, turn=90 * deg)
        self.nut_l = BallNut("SFU1204")
        joint(self.foot_l.flange_seat, self.nut_l.flange)
        self.nut_r = BallNut("SFU1204")
        joint(self.foot_r.flange_seat, self.nut_r.flange)
        self.up_l = Upright(x_in=-UP_IN, axis_z=X_Z)
        self.x = XStage(z_pos=self.z_pos, pos=self.x_pos).at(0 * mm, X_Y, X_Z, axis="-y")
        for name in ("foot_l", "foot_r", "nut_l", "nut_r", "up_l", "x"):
            self.port(name, getattr(self, name))
        self.port("xtravel", self.x.travel)
        self.port("ztravel", self.x.ztravel)
        self.port("cutter", self.x.cutter)
        self.port("xmplate", self.x.mplate)

    def checks(self):
        yield screw_fits(M4, 20 * mm, through=self.nut_l.holes, into=self.foot_l.flange_taps)
        yield screw_fits(M4, 20 * mm, through=self.nut_r.holes, into=self.foot_r.flange_taps)
        yield screw_fits(M5, 20 * mm, through=self.up_l.bed_screws, into=self.x.bed.left_taps)
        yield screw_fits(M5, 20 * mm, through=self.up_l.foot_screws, into=self.foot_l.edge_taps)
        yield screw_fits(M5, 20 * mm, through=self.x.mplate.foot_screws, into=self.foot_r.edge_taps)
        # the frame experiment: the cut at the tip, through the uprights and the beam to the foot plates
        yield holds(self.up_l, self.x.bed, self.x.mplate, loads=[Load(self.x.cutter.tip, (CUT, 0 * N, 0 * N))],
                    supports=[Support(self.foot_l), Support(self.foot_r)])
        yield reach(self.up_l.bed_screws)
        yield reach(self.up_l.foot_screws)
        yield reach(self.x.mplate.foot_screws)


class Router(Assembly):
    """The machine; `x_pos`, `y_pos`, `z_pos` pose the axes."""

    x_pos: Length = 0 * mm
    y_pos: Length = 0 * mm
    z_pos: Length = 0 * mm

    def build(self):
        for tag, y in zip("fmb", CROSS_YS):
            setattr(self, f"cross_{tag}", Extrusion("HFS5-2080", length=CROSS_X1 - CROSS_X0).at(
                CROSS_X0, y, CROSS_T / 2, axis="+x", turn=90 * deg))
        for i, x in enumerate(SLATS):
            setattr(self, f"slat{i}", Extrusion("HFS5-2040", length=SLAT_Y1 - SLAT_Y0).at(
                x, SLAT_Y0, CROSS_T + SLAT_H / 2, axis="+y"))
        self.spoil = Spoilboard().at(0 * mm, 0 * mm, CROSS_T + SLAT_H)
        self.ctray = Extrusion("HFS5-2040", length=620 * mm).at(CTRAY_X, SLAT_Y0, CROSS_T + 10 * mm, axis="+y",
                                                                 turn=90 * deg)
        self.feet = Foot("SORBOTHANE_150_70").at_each([Pose(x, y, 0 * mm) for x, y in FEET])
        self.yl = YSide().at(-XS, YC, Y_Z, turn=90 * deg)
        self.yr = YSide().at(XS, YC, Y_Z, turn=90 * deg)
        self.gantry = Gantry(x_pos=self.x_pos, z_pos=self.z_pos).at(0 * mm, self.y_pos, 0 * mm)
        self.ychain = DragChain("IGUS_08_20_R38", stroke=300 * mm, position=self.y_pos, tray=self.ctray).at(
            CTRAY_X, YC, CROSS_T + 20 * mm, axis="+z", turn=90 * deg)
        poses = lambda xc: [Pose(xc - sy * 46 * mm, YC + self.y_pos + sx * 50 * mm, Y_Z, 90 * deg) for sy in (-1, 1)
                            for sx in (-1, 1)]
        self.carr_l = Carriage("MGN12H").at_each(poses(-XS))     # the gantry's eight carriages: here, so the Y slide
        self.carr_r = Carriage("MGN12H").at_each(poses(XS))      # carries them (drives reads their friction)
        self.yslide = mech.Slide(self.gantry, along="+y", range=(-150 * mm, 150 * mm), at=self.y_pos,
                                 carried=[self.carr_l, self.carr_r],
                                 rides=[self.yl.rails, self.yr.rails, self.yl.screw, self.yr.screw],
                                 chains=[self.ychain])
        self.tray = ControllerTray().at(0 * mm, CROSS_YS[2], CROSS_T)
        self.board = Board(spec=CONTROLLER)
        joint(self.tray.standoffs, self.board.mounting, turn=0 * deg)
        self.joinery()

    def tnut(self, name, slot, along, size="HNTT5-5"):
        """A T-nut in `slot`, `along` the slot from the slot frame's origin (the extrusion's middle)."""
        setattr(self, name, TNut(size))
        nut = getattr(self, name)
        joint(slot, nut.slot, offset=(0 * mm, along, 0 * mm))
        return nut

    def joinery(self):
        """The frame's screws and their T-nuts: the Y beds' floors down into the cross members (BED_SLOTS), each
        slat's two HBLFSN5 brackets (one at each cross member, on its +x face), the spoilboard's four countersunk
        screws into the outer slats' top slots, the controller tray's four M4 into the back cross member, the
        chain tray's three brackets."""
        cross = {tag: getattr(self, f"cross_{tag}") for tag in "fmb"}
        mid_x = (CROSS_X0 + CROSS_X1) / 2
        self.bed_nuts = []
        for side, xc in (("l", -XS), ("r", XS)):
            for i, (tag, slot) in enumerate(BED_SLOTS):
                for j, sy in enumerate((-1, 1)):    # the bed's local y = sy·24 across: machine x = xc - sy·24
                    n = self.tnut(f"bn_{side}{i}{j}", getattr(cross[tag], f"slot_x{slot}"), xc - sy * 24 * mm - mid_x)
                    self.bed_nuts.append((side, f"{i}{j}", n))
        self.brackets = []
        for i, xs in enumerate(SLATS):
            slat = getattr(self, f"slat{i}")
            sx, rows = bracket_plan(i)
            for tag, (yb, slot) in zip("fm", rows):
                setattr(self, f"br{i}{tag}", Bracket("HBLFSN5").at(xs + sx * 10 * mm, yb, CROSS_T,
                                                                  turn=0 * deg if sx > 0 else 180 * deg))
                b = getattr(self, f"br{i}{tag}")
                na = self.tnut(f"brn{i}{tag}a", getattr(cross[tag], f"slot_x{slot}"), xs + sx * 22 * mm - mid_x)
                nb = self.tnut(f"brn{i}{tag}b", getattr(slat, "slot_x1" if sx > 0 else "slot_-x1"),
                               yb - (SLAT_Y0 + SLAT_Y1) / 2)
                self.brackets.append((b, na, nb))
        for tag, (yb, slot) in zip("fmb", ((-130 * mm, 0), (160 * mm, 1), (385 * mm, 1))):   # the chain tray's
            setattr(self, f"cbr{tag}", Bracket("HBLFSN5").at(CTRAY_X + 20 * mm, yb, CROSS_T))   # on its outer face
            b = getattr(self, f"cbr{tag}")
            na = self.tnut(f"cbn{tag}a", getattr(cross[tag], f"slot_x{slot}"), CTRAY_X + 32 * mm - mid_x)
            nb = self.tnut(f"cbn{tag}b", getattr(self.ctray, "slot_-y0"), yb - (SLAT_Y0 + 310 * mm))
            self.brackets.append((b, na, nb))
        self.spoil_nuts = []
        for k, (sx, sy) in enumerate([(sx, sy) for sx in (-1, 1) for sy in (-1, 1)]):
            slat = getattr(self, "slat0" if sx < 0 else f"slat{len(SLATS) - 1}")
            n = self.tnut(f"sn{k}", getattr(slat, "slot_-y0"), sy * 160 * mm - (SLAT_Y0 + SLAT_Y1) / 2)
            self.spoil_nuts.append(n)
        self.tray_nuts = []
        for k, (sx, slot) in enumerate([(sx, slot) for sx in (-1, 1) for slot in (0, 3)]):
            self.tray_nuts.append(self.tnut(f"tn{k}", getattr(cross["b"], f"slot_x{slot}"), sx * 62 * mm - mid_x,
                                            size="HNTT5-4"))

    def checks(self):
        x, y, z = self.gantry.xtravel, self.yslide, self.gantry.ztravel
        yield mech.turns(self, [x, y, z], allow=[(self.gantry.cutter, self.spoil, 2 * mm)])
        area = (xyz(x=-150 * mm, y=-150 * mm, z=SPOIL_TOP), xyz(x=150 * mm, y=150 * mm, z=SPOIL_TOP))
        yield mech.covers(self.gantry.cutter.tip, area, by=[x, y, z])
        for side, nut in ((self.yl, self.gantry.nut_l), (self.yr, self.gantry.nut_r)):
            pair = mech.BallScrewPair(side.screw, nut, supports=(side.bk, side.bf), coupler=side.coupler)
            yield mech.drives(side.motor, self.yslide, via=pair, accel=Y_ACCEL, speed=Y_SPEED,
                              supply=48, force=CUT)
        yield feet_ok(self)
        # the base frame experiment: a Y bed's and the gantry's weight through the extrusions
        yield holds(self.yl.bed, self.cross_f, self.cross_m, self.cross_b, loads="weight")
        for foot, carr in ((self.gantry.foot_l, self.carr_l), (self.gantry.foot_r, self.carr_r)):
            for i in range(4):
                yield screw_fits(M3, 12 * mm, through=getattr(foot, f"cscrews{i}"), into=carr[i].taps)
        ends = any_of([self.yslide.to(p) for p in (-150 * mm, 0 * mm, 150 * mm)])
        for side, i, n in self.bed_nuts:
            yield screw_fits(M5, 12 * mm, through=getattr(getattr(self, f"y{side}").bed, f"mounts{i}"), into=n.thread)
            yield reach(getattr(getattr(self, f"y{side}").bed, f"mounts{i}"), at=ends)
        for b, na, nb in self.brackets:
            yield screw_fits(M5, 10 * mm, through=b.holes_a, into=na.thread)
            yield screw_fits(M5, 10 * mm, through=b.holes_b, into=nb.thread)
            yield reach(b.holes_a, at=any_of([self.yslide.to(p) for p in (-150 * mm, 150 * mm)]))
            yield reach(b.holes_b, tool=hex_key(4, room=18 * mm))   # the key's short arm: the slats are 40 apart
        for k, n in enumerate(self.spoil_nuts):
            yield screw_fits(M5_FLAT, 20 * mm, through=getattr(self.spoil, f"fix{k}"), into=n.thread)
            yield reach(getattr(self.spoil, f"fix{k}"))
        for k, n in enumerate(self.tray_nuts):
            yield screw_fits(M4, 6 * mm, through=getattr(self.tray, f"screws{k}"), into=n.thread)
            yield reach(getattr(self.tray, f"screws{k}"), tool=ball_key())
        yield screw_fits(M3, 8 * mm, through=self.board.mounting_holes, into=self.tray.inserts)
        yield reach(self.board.mounting_holes)
        for side in (self.yl, self.yr):
            yield reach(side.rails[0].holes, at=ends)
            yield reach(side.rails[1].holes, at=ends)
            yield reach(side.bk.holes, at=ends)
            yield reach(side.bf.holes, at=ends)
            yield reach([side.coupler.set_a, side.coupler.set_b], at=ends)


__main_part__ = Router

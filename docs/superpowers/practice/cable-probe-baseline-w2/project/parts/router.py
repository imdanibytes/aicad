"""A desktop CNC router, R1's showcase: one ball-screw axis (lib/stage.py's `Stage`) built once and placed three
times. A moving table on Y under a fixed gantry, X on the gantry's beam, Z on X's plate (Z nested in X: X exports
Z's travel, cutter and spindle). The plates are machined 6061 (`process = "cnc"`); every drive part is bought from
`aicad.parts`: MGN12 rails and MGN12H carriages, SFU1204 ball screws on a BK10 (fixed, at the motor) and a BF10,
Misumi 25mm slit couplers, NEMA 23 motors (StepperOnline 23HS22-2804S) on 48V drivers, a 52mm 500W DC spindle with
its ERM11 collet and a Carbide 3D #201 (1/4in, three flutes), an MDF spoilboard, an igus series 08 drag chain on X,
five Newport rated feet.

    aicad build parts/router.py                     about 65s cold, a second cached (aicad build lib/stage.py: one axis)
    aicad build parts/router.py -o x_pos=150mm -o y_pos=-150mm -o z_pos=-40mm      the axes moved (±150, ±150, ±40)

Intake. Given (R1 spec §5, after the router probe): 300 x 300 x 80mm of travel, a moving table, 6061 plates, MGN12H,
SFU1204 on BK10/BF10, NEMA 23 at 48V, a 52mm ER spindle with a catalogue cutter, a spoilboard, a drag chain on X,
rated feet; wood, MDF and plastics. Stated (nothing published decides them): the spindle's nose, 45mm from its clamp
band to its collet nut's face (`NOSE`: no maker publishes it, measure yours); the cut, 30N (below); Z's
counterbalance, 35N; rapids of 100mm/s at 1000mm/s² on X and Y, 20mm/s at 500mm/s² on Z. Assumed: the controller's
100 x 75mm board (the MKS DLC32's holes, kept).

The cut. cutting_force("hardwood", EndMill("C3D_201"), fz=0.04*mm, ap=2.5*mm, ae=6.35*mm) estimates 26N: a full-width
slot 2.5mm deep in maple at 0.04mm a tooth (kc 273N/mm² by unit power, ±40%). The design point is 30N, the research's
25 to 30N for wood roughing with a 1/4in cutter (aicad help cutting). Every axis is driven against all of it,
drives(..., force=30*N): along the slide, the conservative reading.

Options. (1) Kinematics: a moving table (chosen: one central Y screw, no racking, the gantry never moves, Z's cables the
only moving ones; its price the footprint) or a moving gantry (two Y screws or a cross-shaft, a lighter Y). (2) Guides:
MGN12H (chosen) or MGN15 or HGR15 (stiffer: R2's stiffness check says whether the cut needs them). (3) Drive: a ball
screw (chosen: η 0.91, a 4mm lead, 0.05mm of play the firmware takes out) or a belt (too soft to cut aluminium). (4)
The axes as one class placed three times (chosen: one design, checked once in its own frame, its travel and parts
exported) or three copies. (5) Z held when unpowered by a counterbalance (chosen: a 35N gas strut, bought, not
modelled) or a braked motor (the PKP268D28M-L: its 2.26N·m stalled on a 1204 pushes 3.2kN into a BK10 rated 3.1kN,
and drives warns stall-thrust).

Pieces. Per axis (lib/stage.py): the bed (a floor and two ribs, the screw's trench between them), the moving plate with
its nut's boss, the motor's plate. Y's plate is the table (340 x 340, an M6 grid) under the spoilboard; X's bed is the
gantry's beam and its motor plate the right upright; Z's plate carries the spindle's cradle and two caps. The router's
own: the base (585 x 534 x 12), the left upright, four foot brackets, the controller's printed tray and its board.
Bought: 3 SFU1204 (cut 428, 410 and 198mm) and their nuts, 3 BK10 and 3 BF10, 3 slit couplers 6.35 to 8mm, 3
23HS22-2804S, 6 MGN12 rails (2 x 500, 2 x 450, 2 x 240) and 12 MGN12H, the DC52 spindle and a #201, an igus
08.20.038 chain, 5 Newport M-SA2-FT-70, a 35N gas strut, M3 to M6 screws, M3 heat-set inserts.

Layout (mm; the base's top at z 0, the axes built mid-travel, the spindle's axis on x 0, y 0). The Y bed's floor on
the base, its travel along +y; the table's top at z 78, the spoilboard's at 90. The gantry's beam (X's bed) along x
between the left upright (x -250 to -235) and the right (X's motor plate, 229.7 to 244.7), its rails' plane at y 134
facing -y, their centre at z 272.5; Z's bed on X's plate, its travel along +z. The cutter's tip is at z 129, from 89
(1mm into the spoilboard) to 169 over Z's travel; Z's bed ends at z 152.5, so work up to about 60mm thick passes
under it. The machine is 596 x 580 x 509mm on its feet (Y's motor stands 46mm past the base at the back) and 48.3kg.
X's drag chain lies on the beam's top, its fixed end at mid-stroke, drawn whole (its lower run on the beam, its bend,
its upper run back to the plate).

The cutter and the floors. Z's cradle sits for the cutter chosen (`end_mill`, C3D_201 here): the cutter's stickout in
the ERM11 less the #201's 45.5mm moves the cradle along Z's plate (lib/router_parts.py's `cradle_x`), so a #102
(Router(end_mill=C3D_102): 20.1mm out, the cradle 25.4mm down the plate, 3.4mm past its end) ends 1mm into the
spoilboard at Z's low end as the #201 does. Y's and Z's beds bolt down with M5x12 under a 7.5mm counterbore: 5.5mm
into the base's taps or X's plate's, and the same screw takes a 6mm T-nut in a 20-series slot (5.8mm of thread) if a
copy stands its beds on extrusions.

What it passes (156 checks, no warnings). turns over the three axes, each pair along each slide in turn, the cutter
allowed 2mm into the spoilboard (closest: X's plate to its bed 2mm, Y's table over its motor 1.8mm; the cutter goes
1mm into the board), X's drag chain re-solved at every step, its lower run resting on the beam (its tray). covers on
the 300 x 300 working area (0mm to spare: the travel is the area). drives on each axis, four results each: the
torque (Y 155mN·m needed at 1500rpm against 169 available at 48V, x1.1; X 161, x1.1, its 10.3kg moving mass carrying
Z; Z 93.1 against 894 at 300rpm), the speed (critical speeds 9,556 to 56,157rpm and the DN limit 4,082rpm: x2.7),
the thrust (a stalled 1.2N·m motor pushes 1.72kN into a BK10 rated 3.1kN, x1.8; under the coupler's 2N·m, x1.7) and
the holding (Z's 34.9N weight, the strut's 35N within the guides' 2.4N friction of it: 32.5 to 37.2N holds it).
screw_fits and reach on every bought part's screws (rails, carriages, nuts, BK10s, BF10s, motors, the couplers'
clamp screws, the board) and the router's own. The NEMA 23 card on each motor plate. feet_ok: 9.06 to 10.1kg on each
of five feet, within their 8 to 12kg, three under the gantry at the back where the centre of mass is (63.1mm behind
the middle): six would carry 6 to 10kg each, under the window.

The axes moved (the second command: X and Y at a corner of their travel, Z 40mm down). The working area goes with the
table (its corners are read where the parts are built: y offset by y_pos), and every check passes as above but one:
feet_ok reads the built pose, and there feet[2] carries 7.82kg (the back left), under its 8kg: a foot-load
warning. The table's 5.3kg and X's 10.3kg move the centre of mass 63 x 33mm over the travel, more than five of these
feet under this base can keep within 8 to 12kg at every corner (estimated, placing them for it): the feet are placed
for the machine built mid-travel, the first command, where each is within its window.

Not checked (R2): the tip's deflection under the cut (the cutter, the carriages, the screw and the frame in series);
reach with a part removed (the carriage screws go in before the plates carry anything); the feet's M6 studs (a stud
has no hole for screw_fits).
"""
from aicad import *
from aicad import hole
from aicad.kits import mech
from aicad.parts import C3D_201, Board, Cable, DragChain, EndMill, EndMillSpec, Foot, Spindle, cables_ok

from lib.router_parts import (BORE_Z, BRACKET_Y, CAP_X, COLLET, CONTROLLER, SPOIL_T, ClampCap, ControllerTray,
                              CabledBed, CabledUpright, FootBracket, XMotorPlate, Spoilboard, Table, XPlate, ZPlate, cradle_x, TRAY_AT)
from lib.cabling import XH4, ChainRiser, Microswitch, SpeedController, clip, junction
from lib.stage import BK_SETBACK, DEPTH, MOTOR_FACE, TOP, Bed, MotorPlate, Stage

CUT = 30 * N                       # the cut each axis is driven against (stated: see the docstring)
NOSE = 45 * mm                     # the DC52's clamp band's lower edge to its collet nut's face (measure yours)
Y_Z = DEPTH                        # the Y bed's floor on the base's top
X_Y = 134 * mm                     # the beam's front face (the X rails' plane) in y: the spindle's axis over y = 0
X_Z = 272.5 * mm                   # the X rails' centre height: the tip 1mm into the spoilboard at Z's low end
SPOIL_TOP = Y_Z + TOP + SPOIL_T    # 90mm: the spoilboard's top over the base's
UP_L = -250 * mm                   # the left upright's outer face (15mm: its inner face the beam's end, at -235)
UP_R = 150 * mm + BK_SETBACK + MOTOR_FACE   # the right upright's outer face: X's motor plate, the motor's face
CHAIN_Y = 60 * mm                  # the chain's lower run on the beam's top, its tray (X frame: the rib's face, y 60)
CHAIN_Z = -26.5 * mm               # across the beam's 53mm top, in its middle
BASE_X0, BASE_X1 = -295 * mm, 290 * mm
BASE_Y0, BASE_Y1 = -262 * mm, 272 * mm
FEET = [(-270 * mm, -240 * mm), (266 * mm, -240 * mm), (-270 * mm, 250 * mm), (0 * mm, 250 * mm), (266 * mm, 250 * mm)]
Y_MOUNTS = (120 * mm, 215 * mm)    # the Y bed's floor screws into the base, along the Y travel, ±60 across


class YStage(Stage):
    """Y: the table, 340 x 340 on four MGN12H 150 apart, carrying the MDF spoilboard (its four M5 countersunk into the
    table's margin) and nothing else: 5.3kg moving."""

    lead_at = "+y"
    stroke: Length = 300 * mm
    cs: Length = 150 * mm
    rail_len: Length = 500 * mm
    rail_y: Length = 110 * mm
    screw_len: Length = 428 * mm
    plate_len: Length = 340 * mm
    plate_width: Length = 340 * mm
    bk_at = 52.5 * mm       # the carriages, 150 apart, stop 2.5mm short of the motor plate, the rails 0.2mm short
    cut = CUT

    def make_bed(self, lay):
        return Bed(x0=-self.rail_len / 2, x1=lay["x1"], rail_len=self.rail_len, rail_y=self.rail_y,
                   bk_x=lay["x_bk"], bf_x=lay["x_bf"], bolt_ya=40 * mm, bolt_yb=100 * mm, bolt_za=-46 * mm,
                   bolt_zb=-46 * mm, mount_x=Y_MOUNTS[0], mount_x2=Y_MOUNTS[1], mount_y=60 * mm)

    def make_plate(self):
        return Table(length=self.plate_len, width=self.plate_width, cs=self.cs, rail_y=self.rail_y, access=8 * mm)

    def make_motor_plate(self, lay):
        return MotorPlate(x1=lay["x1"], t=self.mp_t, y_lo=-130 * mm, y_hi=130 * mm, z_lo=-DEPTH, z_hi=10 * mm,
                          bolt_ya=40 * mm, bolt_yb=100 * mm, bolt_za=-46 * mm, bolt_zb=-46 * mm, slot_x=lay["x_set"])

    def extras(self, lay):
        self.spoil = Spoilboard().at(self.pos, 0 * mm, TOP)

    def extra_carried(self):
        return [self.spoil]

    def extra_ports(self):
        self.port("spoil", self.spoil)

    def extra_checks(self):
        yield screw_fits(M5_FLAT, 20 * mm, through=self.spoil.fix, into=self.plate.fix)
        yield reach(self.spoil.fix)


class ZStage(Stage):
    """Z, on X's plate: 80mm of travel. Its plate's cradle and two caps clamp the spindle's band (its lower edge on the
    cradle's lower face: the plate's `saddle`), the cutter in the spindle's ERM11 collet, 45.5mm out of the nut. Its
    3.56kg (34.9N along the slide) is held up by a 35N gas strut (bought, not modelled), within the guides' 2.4N of
    friction of the weight (drives' holding: 32.5 to 37.2N holds it; 40N would lift it, 30N let it fall)."""

    lead_at = "+y"
    stroke: Length = 80 * mm
    cs: Length = 85 * mm
    rail_len: Length = 240 * mm
    rail_y: Length = 56 * mm
    screw_len: Length = 198 * mm
    plate_len: Length = 150 * mm
    plate_width: Length = 165 * mm
    bk_at = 43 * mm         # at Z's low end the BK10's screws clear the spindle's top with a plain key (by 4.5mm)
    end_mill: EndMillSpec = C3D_201   # the cutter: the cradle follows its stickout (lib/router_parts.cradle_x)
    accel = 500 * mm / s ** 2
    speed = 20 * mm / s
    cut = CUT
    counter = 35 * N

    def make_bed(self, lay):
        return Bed(x0=-self.rail_len / 2, x1=lay["x1"], rail_len=self.rail_len, rail_y=self.rail_y,
                   bk_x=lay["x_bk"], bf_x=lay["x_bf"], mount_x=112 * mm, mount_y=24 * mm)

    def make_plate(self):
        return ZPlate(length=self.plate_len, width=self.plate_width, cs=self.cs, rail_y=self.rail_y, access=8 * mm,
                      cradle_x=cradle_x(self.end_mill))

    def make_motor_plate(self, lay):
        return MotorPlate(x1=lay["x1"], t=self.mp_t, y_lo=-60 * mm, y_hi=60 * mm, z_lo=-DEPTH, z_hi=16 * mm,
                          slot_x=lay["x_set"])

    def extras(self, lay):
        self.spindle = Spindle("DC52_500W", nose=NOSE)
        joint(self.plate.saddle, self.spindle.clamp)
        self.cutter = EndMill(spec=self.end_mill, collet=COLLET)
        joint(self.spindle.nut, self.cutter.nut)
        cx = self.pos + cradle_x(self.end_mill)
        self.zswitch = Microswitch().at(127.2 * mm, 73.2 * mm, -20 * mm, axis="-z", turn=180 * deg)
        self.cap_a = ClampCap().at(cx - CAP_X, 0 * mm, BORE_Z)
        self.cap_b = ClampCap().at(cx + CAP_X, 0 * mm, BORE_Z)

    def extra_carried(self):
        return [self.spindle, self.cutter, self.cap_a, self.cap_b]

    def extra_ports(self):
        for name in ("spindle", "cutter", "cap_a", "cap_b", "zswitch"):
            self.port(name, getattr(self, name))

    def extra_checks(self):
        yield screw_fits(M5, 35 * mm, through=self.cap_a.screws, into=self.plate.cap_taps_a)
        yield screw_fits(M5, 35 * mm, through=self.cap_b.screws, into=self.plate.cap_taps_b)
        yield reach(self.cap_a.screws)
        yield reach(self.cap_b.screws)


class XStage(Stage):
    """X, on the gantry's beam (its bed): carries Z (turned 90deg, its travel along X's +y) and the drag chain for Z's
    cables. The chain's fixed end is on the beam's top at mid-stroke, its moving end with the plate (`position=pos`),
    drawn whole: its lower run lies on the beam (its tray: tray=self.bed), its bend at `chain.bend(pos)` and its
    upper run back to the moving end. turns re-solves it at every step (Slide chains=): the lower run may rest on the
    beam; anything else it meets fails."""

    lead_at = "+y"
    stroke: Length = 300 * mm
    cs: Length = 100 * mm
    rail_len: Length = 450 * mm
    rail_y: Length = 46 * mm
    screw_len: Length = 410 * mm
    plate_len: Length = 150 * mm
    plate_width: Length = 245 * mm
    z_pos: Length = 0 * mm
    end_mill: EndMillSpec = C3D_201
    mp_t = 15 * mm
    left_ext = 10 * mm
    cut = CUT

    def make_bed(self, lay):
        return CabledBed(x0=-self.rail_len / 2 - self.left_ext, x1=lay["x1"], rail_len=self.rail_len, rail_y=self.rail_y,
                         bk_x=lay["x_bk"], bf_x=lay["x_bf"], with_left=1 * mm)

    def make_plate(self):
        return XPlate(length=self.plate_len, width=self.plate_width, cs=self.cs, rail_y=self.rail_y)

    def make_motor_plate(self, lay):
        return XMotorPlate(x1=lay["x1"], t=self.mp_t, y_lo=-X_Z, y_hi=70 * mm, z_lo=-126 * mm, z_hi=34 * mm,
                          tap_y=24 * mm - X_Z, tap_za=X_Y - BRACKET_Y[0], tap_zb=X_Y - BRACKET_Y[1],
                          slot_x=lay["x_set"])

    def extras(self, lay):
        self.z = ZStage(pos=self.z_pos, end_mill=self.end_mill).at(self.pos, 0 * mm, TOP + DEPTH, turn=90 * deg)
        self.riser = ChainRiser().at(self.pos, 0 * mm, 0 * mm)
        self.chain = DragChain("IGUS_08_30_R48", stroke=self.stroke, position=self.pos, tray=self.bed).at(
            0 * mm, CHAIN_Y, CHAIN_Z, axis="+y")

    def extra_carried(self):
        return [self.z, self.riser]

    def chains(self):
        return [self.chain]

    def extra_ports(self):
        self.port("z", self.z)
        self.port("ztravel", self.z.travel)
        self.port("cutter", self.z.cutter)
        self.port("spindle", self.z.spindle)
        self.port("chain", self.chain)
        self.port("riser", self.riser)
        self.port("z_motor", self.z.motor)
        self.port("zswitch", self.z.zswitch)

    def extra_checks(self):
        yield screw_fits(M5, 12 * mm, through=self.z.bed.mount_taps, into=self.plate.z_taps)
        yield reach(self.z.bed.mount_taps, at=any_of([self.z.travel.to(-40 * mm), self.z.travel.to(40 * mm)]))


class Base(Part):
    """The base plate, 585 x 534 x 12 6061 (the biggest piece sent out): the Y bed's eight M5 taps, the foot brackets'
    eight, the controller tray's four M4, and an M6 tap under each foot's stud."""

    process = "cnc"
    material = "aluminium_6061"

    def build(self):
        self.plate = Box(BASE_X1 - BASE_X0, BASE_Y1 - BASE_Y0, 12 * mm).at(
            (BASE_X0 + BASE_X1) / 2, (BASE_Y0 + BASE_Y1) / 2, -12 * mm)
        self.top = Datum.frame(at=(0 * mm, 0 * mm, 0 * mm), normal="+z")
        self.y_taps = Holes(hole.tapped(M5), 10 * mm,
                            at=[xyz(x=sx * 60 * mm, y=sy * y) for y in Y_MOUNTS for sx in (-1, 1) for sy in (-1, 1)]
                            ).through(self.top)
        for tag, x in (("r", UP_R + 26 * mm), ("l", UP_L - 26 * mm)):
            for i, y in enumerate(BRACKET_Y):
                setattr(self, f"bracket_taps_{tag}{i}", Holes(hole.tapped(M5), 10 * mm,
                                                             at=[xyz(x=x, y=y - 12 * mm), xyz(x=x, y=y + 12 * mm)]
                                                             ).through(self.top))
        tx, ty = TRAY_AT
        self.tray_taps = Holes(hole.tapped(M4), 8 * mm,
                               at=[xyz(x=tx + sx * 42 * mm, y=ty + sy * 55 * mm) for sx in (-1, 1) for sy in (-1, 1)]
                               ).through(self.top)
        clip(self, "x_lim_c", (-232.5 * mm, 125 * mm, 2.3 * mm), "+y")      # the X limit switch's cable on the base
        self.under = Datum.frame(at=(0 * mm, 0 * mm, -12 * mm), normal="-z")
        self.foot_taps = Holes(hole.tapped(M6), 10 * mm, at=[xyz(x=x, y=y) for x, y in FEET]).through(self.under)


class Router(Assembly):
    """The machine; `z_pos`, `x_pos`, `y_pos` pose the axes; `end_mill` is the cutter (Z's cradle follows it)."""

    z_pos: Length = 0 * mm
    x_pos: Length = 0 * mm
    y_pos: Length = 0 * mm
    end_mill: EndMillSpec = C3D_201

    def build(self):
        self.base = Base()
        self.feet = Foot("NEWPORT_M_SA2_FT_70").at_each([Pose(x, y, -12 * mm) for x, y in FEET])
        self.y = YStage(pos=self.y_pos).at(0 * mm, 0 * mm, Y_Z, turn=90 * deg)
        self.x = XStage(z_pos=self.z_pos, pos=self.x_pos, end_mill=self.end_mill).at(0 * mm, X_Y, X_Z, axis="-y")
        self.left = CabledUpright(x=UP_L, axis_z=X_Z, height=X_Z + 70 * mm)
        self.brackets_l = FootBracket().at_each([Pose(UP_L, y, 0 * mm, 180 * deg) for y in BRACKET_Y])
        self.brackets_r = FootBracket().at_each([Pose(UP_R, y, 0 * mm) for y in BRACKET_Y])
        self.tray = ControllerTray().at(*TRAY_AT, 0 * mm, turn=90 * deg)
        self.board = Board(spec=CONTROLLER)
        joint(self.tray.standoffs, self.board.mounting, turn=0 * deg)
        # the limit switches on the frame: X's on the left upright's inner face, where the X plate's edge reaches it at
        # the -150mm end; Y's on the left rib's outer face behind the carriages (a dog under the table trips it)
        self.x_switch = Microswitch().at(-231.8 * mm, 122 * mm, 280 * mm, axis="+y", turn=-90 * deg)
        self.y_switch = Microswitch().at(-127.2 * mm, 162 * mm, 25 * mm, turn=-90 * deg)
        self.allow("chain-separator", reason="series 08's separator thickness is unpublished; the slots take 23 of the 30mm inner "
                   "width, so a separator up to 3.5mm passes, and igus' separators are thinner than that (typical, "
                   "unverified)")
        self.drive = SpeedController().at(-178 * mm, 67 * mm, 0 * mm, turn=90 * deg)
        self.y_lead = Cable("LEAD_23HS22", ends=(self.y.motor.lead, self.tray.y_motor))
        self.x_cable = Cable("CF10_4X05C", ends=(self.x.motor.lead, self.tray.x_motor),
                             via=[self.x.mplate.top_clip, self.x.bed.x_motor_back0, self.x.bed.x_motor_back1, self.x.bed.x_motor_back2,
                                  self.left.x_motor_a, self.left.x_motor_b])
        self.z_lim_cable = Cable("CF9_3X014", ends=(self.x.zswitch.lugs, self.tray.z_lim),
                                 via=[self.x.riser.zlim_clip, self.x.chain, self.x.bed.z_lim_top, self.left.z_lim_a,
                                      self.left.z_lim_b])
        self.x_lim_cable = Cable("CF9_3X014", ends=(self.x_switch.lugs, self.tray.x_lim),
                                 via=[self.left.x_lim_a, self.base.x_lim_c])
        self.y_lim_cable = Cable("CF9_3X014", ends=(self.y_switch.lugs, self.tray.y_lim))
        self.spindle_cable = Cable("CF10_4G15C", ends=(self.x.spindle.lead, self.drive.spindle), current=10.4 * A,
                                   via=[self.x.riser.boom_clip, self.x.riser.spindle_clip, self.x.chain, self.x.bed.spindle_top,
                                        self.left.spindle_a, self.left.spindle_b])
        self.z_cable = Cable("CF10_4X05C", ends=(self.x.z_motor.lead, self.tray.z_motor),
                             via=[self.x.chain, self.x.bed.z_motor_top, self.left.z_motor_a, self.left.z_motor_b])

    def cables(self):
        """Every cable: fitted after the tray and the board are screwed down, so left out of reach's way."""
        return [self.y_lead, self.z_cable, self.x_cable, self.z_lim_cable, self.x_lim_cable, self.y_lim_cable,
                self.spindle_cable]

    def checks(self):
        x, y, z = self.x.travel, self.y.travel, self.x.ztravel
        yield from cables_ok(self, by=[x, y, z])
        yield mech.turns(self, [x, y, z], allow=[(self.x.cutter, self.y.spoil, 2 * mm)])  # into the spoilboard
        # the area on the table, which Y moves along +y: its corners are read where the parts are built, so they go
        # with the table's own position (at any -o y_pos=) and the spindle's axis over x 0, y 0 at mid-travel
        area = (xyz(x=-150 * mm, y=self.y_pos - 150 * mm, z=SPOIL_TOP),
                xyz(x=150 * mm, y=self.y_pos + 150 * mm, z=SPOIL_TOP))
        yield mech.covers(self.x.cutter.tip, area, by=[x, y, z], on=self.y.spoil)
        yield feet_ok(self)
        yield screw_fits(M5, 20 * mm, through=self.left.bed_screws, into=self.x.bed.left_taps)
        yield reach(self.left.bed_screws)
        for i, tag in enumerate("ab"):  # each foot bracket: two M5 across into its upright, two down into the base
            left, right = self.brackets_l[i], self.brackets_r[i]
            yield screw_fits(M5, 10 * mm, through=left.across, into=getattr(self.left, f"bracket_taps_{tag}"))
            yield screw_fits(M5, 10 * mm, through=right.across, into=getattr(self.x.mplate, f"bracket_taps_{tag}"))
            yield screw_fits(M5, 12 * mm, through=left.down, into=getattr(self.base, f"bracket_taps_l{i}"))
            yield screw_fits(M5, 12 * mm, through=right.down, into=getattr(self.base, f"bracket_taps_r{i}"))
            for bracket in (left, right):
                yield reach(bracket.across)
                yield reach(bracket.down)
        yield screw_fits(M4, 8 * mm, through=self.tray.screws, into=self.base.tray_taps)
        yield reach(self.tray.screws, tool=ball_key(), at=self.y.travel.to(-150 * mm), without=self.cables())   # W2: the tray is under the table's back edge: run it to the front
        yield screw_fits(M3, 8 * mm, through=self.board.mounting_holes, into=self.tray.inserts)
        yield reach(self.board.mounting_holes, at=self.y.travel.to(-150 * mm), without=self.cables())
        yield screw_fits(M5, 12 * mm, through=self.y.bed.mount_taps, into=self.base.y_taps)
        yield reach(self.y.bed.mount_taps, at=any_of([self.y.travel.to(-150 * mm), self.y.travel.to(150 * mm)]))


__main_part__ = Router

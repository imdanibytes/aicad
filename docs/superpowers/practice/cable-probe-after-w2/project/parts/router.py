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

The cables (the W2 after-probe's wiring; 12 cables, 5 catalogue clips, 367 checks pass in the three poses tried but the
back corner's feet_ok and the table-over-tray reaches, as before): each NEMA 23 and the spindle and Z's limit switch run to
a controller board and a spindle speed controller (two printed trays on the base under the table's left edge, behind the
left upright: TRAY_AT, DRV_AT), the three leads by a junction on the motor's plate, a CF10_4X05C (igus chainflex, 4 x
0.5mm2, shielded, 7mm, 5 x d) from there; X's chain is now an IGUS_08_30_R48 (the 9mm spindle cable bends at 5 x d = R45),
its moving end carried by `Tower` (lib/cable_parts.py: three plates on X's plate, the Z motor's and the spindle's
junctions, the chain cables start on its end face), its fixed end's cables run along the beam's top to a `Hanger` over
the beam's back edge, a clip on it, a clip on the beam's back face and down to the trays. See `aicad export
parts/router.py --format cables` (exports/cables/router.cuts.tsv). Limit switches (a micro switch with 3 wires: LIMIT_LEAD,
assumed, 1m): X's on the left upright (the plate's left edge at the -x end), Y's on a post on the base with a dog under the
table (the +y end), Z's on the Z bed's right side (the top end); each lever is modelled pressed, 0.5mm from its target at
the stroke's end. Not modelled: the tower's, the hanger's, the post's, the dog's and the switches' fasteners.

Not checked (R2): the tip's deflection under the cut (the cutter, the carriages, the screw and the frame in series);
reach with a part removed (the carriage screws go in before the plates carry anything); the feet's M6 studs (a stud
has no hole for screw_fits).
"""
from dataclasses import replace

from aicad import *
from aicad import hole
from aicad.kits import mech
from aicad.parts import (C3D_201, FERRULE_05, FERRULE_15, Board, BoardSpec, Cable, CableSpec, Clip, DragChain, EndMill,
                         EndMillSpec, Foot, Spindle, cables_ok)

from lib.router_parts import (BORE_Z, BRACKET_Y, CAP_X, COLLET, CONTROLLER, SPOIL_T, ClampCap, ControllerTray,
                              FootBracket, Spoilboard, Table, Upright, XPlate, ZPlate, cradle_x)
from lib.cable_parts import (JST_XH3, MF4, XT60, Dog, DriverTray, ElecTray, Hanger, Post, Switch, Tower,
                             tray_local)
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
TRAY_AT = (-182 * mm, 212 * mm)   # the controller board's tray, on the base behind the left upright's front, under the table
DRV_AT = (-192 * mm, 70 * mm)     # the spindle speed controller's tray, next to the board's, in front of it    # the controller's tray: on the base behind the left upright's front, under the table
CHAIN_X = 0 * mm                  # the chain's fixed end (mid-stroke) over the plate's x: the tower stands behind its end


SPINDLE_DRV = BoardSpec("SPINDLE_DRV", length=70 * mm, width=55 * mm, thickness=1.6 * mm, hole_d=3.2 * mm, parts_h=20 * mm,
                        holes=((4 * mm, 4 * mm), (66 * mm, 4 * mm), (4 * mm, 51 * mm), (66 * mm, 51 * mm)), screw=M3,
                        source="assumed: a 70 x 55mm DC spindle speed controller board, four M3 holes 62 x 47 apart "
                               "(the brief gives only 'next to the board')")
LIMIT_LEAD = CableSpec("LIMIT_LEAD", od=3 * mm, cores=3, flex_rated=False, stock=1000 * mm,
                       source="assumed: a mechanical endstop module's 3-wire lead, 1m (check the listing)")


class ZTower(Tower):
    """The tower's ports (local: x from the chain's end, y and z from its axis): A on the -y face (the Z motor's lead
    at z 465.7 and the spindle's cable at 485, both at the plate's x), B on the +x face (the chain cables' starts)."""

    pa = (("a_zmotor", -CHAIN_X, 465.7 * mm - 438.15 * mm, MF4),
          ("a_zlimit", 73.2 * mm - CHAIN_X, 400 * mm - 438.15 * mm, JST_XH3))
    pu = (("a_spindle", -CHAIN_X, 30 * mm - 160.5 * mm, 496 * mm - 438.15 * mm, XT60),)
    pb = (("b_zmotor", 11 * mm, 0 * mm, MF4), ("b_spindle", -10 * mm, 0 * mm, XT60), ("b_zlimit", 1 * mm, 0 * mm, JST_XH3))


class Tray(ElecTray):
    """The controller's tray at its new place, with the board's terminals as ports (world numbers through tray_local):
    the motors' and Z's limit on the board's top (n +z, heading down), X's and Y's limits on its front edge (n -y, the
    tray's -x)."""

    terminals = (("z_motor", *tray_local(-200 * mm, 188 * mm, TRAY_AT), 35.6 * mm, "+z", FERRULE_05),
                 ("x_motor", *tray_local(-200 * mm, 204 * mm, TRAY_AT), 35.6 * mm, "+z", FERRULE_05),
                 ("y_motor", *tray_local(-142 * mm, 267 * mm, TRAY_AT), 30 * mm, "-y", FERRULE_05),
                 ("z_limit", *tray_local(-200 * mm, 220 * mm, TRAY_AT), 35.6 * mm, "+z", JST_XH3),
                 ("x_limit", *tray_local(-225.8 * mm, 158.5 * mm, TRAY_AT), 30 * mm, "-x", JST_XH3),
                 ("y_limit", *tray_local(-148 * mm, 158.5 * mm, TRAY_AT), 30 * mm, "-x", JST_XH3))


class DrvTray(DriverTray):
    """The spindle controller's tray, its one terminal on the board's top."""

    terminals = (("spindle", *tray_local(-200 * mm, 110 * mm, DRV_AT), 35.6 * mm, "+z", FERRULE_15),)


class ZSwitch(Switch):
    lead_n = "-z"          # the stage's -z: the world's +y


class XSwitch(Switch):
    lead_n = "-z"          # down the upright's inner face


class YSwitch(Switch):
    lead_n = "+y"          # toward the board


class YMotorPlate(MotorPlate):
    """Y's motor plate with the Y motor's junction on its back face: A where the motor's lead arrives (world x -75.2,
    y 267, z 36; n +y), B where the extension cable starts (x -90, z 30; n -x). Stage axes: x_s = y, y_s = -x, z_s = z - 53."""

    def build(self):
        super().build()
        self.a_frame = Datum.frame(at=(264.4 * mm, 79 * mm, -17 * mm), normal="+x")
        self.port("a_ymotor", self.a_frame, hardware=MF4)
        self.b_frame = Datum.frame(at=(267 * mm, 90 * mm, -23 * mm), normal="+y")
        self.port("b_ymotor", self.b_frame, hardware=MF4)


class XMotorPlate(MotorPlate):
    """X's motor plate (the right upright) with a cable pass-through Ø14 at y 229, z 272.5 and the X motor's
    junction on either side of it: A on the outside (x 249.7) where the lead arrives heading -x, B inside (x 224.7)
    where the extension starts heading -x. Stage axes: y_s = z - 272.5, z_s = 134 - y."""

    def build(self):
        super().build()
        self.pass_through = Holes(14 * mm, at=[xyz(y=0 * mm, z=-95 * mm)]).through(self.motor_face)
        self.a_frame = Datum.frame(at=(246.5 * mm, 0 * mm, -95 * mm), normal="+x")
        self.port("a_xmotor", self.a_frame, hardware=MF4)
        self.b_frame = Datum.frame(at=(224.7 * mm, 0 * mm, -95 * mm), normal="-x")
        self.port("b_xmotor", self.b_frame, hardware=MF4)


class YStage(Stage):
    """Y: the table, 340 x 340 on four MGN12H 150 apart, carrying the MDF spoilboard (its four M5 countersunk into the
    table's margin) and nothing else: 5.3kg moving."""

    stroke: Length = 300 * mm
    cs: Length = 150 * mm
    rail_len: Length = 500 * mm
    rail_y: Length = 110 * mm
    screw_len: Length = 428 * mm
    plate_len: Length = 340 * mm
    plate_width: Length = 340 * mm
    lead_at = "+y"
    bk_at = 52.5 * mm       # the carriages, 150 apart, stop 2.5mm short of the motor plate, the rails 0.2mm short
    cut = CUT

    def make_bed(self, lay):
        return Bed(x0=-self.rail_len / 2, x1=lay["x1"], rail_len=self.rail_len, rail_y=self.rail_y,
                   bk_x=lay["x_bk"], bf_x=lay["x_bf"], bolt_ya=40 * mm, bolt_yb=100 * mm, bolt_za=-46 * mm,
                   bolt_zb=-46 * mm, mount_x=Y_MOUNTS[0], mount_x2=Y_MOUNTS[1], mount_y=60 * mm)

    def make_plate(self):
        return Table(length=self.plate_len, width=self.plate_width, cs=self.cs, rail_y=self.rail_y, access=8 * mm)

    def make_motor_plate(self, lay):
        return YMotorPlate(x1=lay["x1"], t=self.mp_t, y_lo=-130 * mm, y_hi=130 * mm, z_lo=-DEPTH, z_hi=10 * mm,
                          bolt_ya=40 * mm, bolt_yb=100 * mm, bolt_za=-46 * mm, bolt_zb=-46 * mm, slot_x=lay["x_set"])

    def extras(self, lay):
        self.spoil = Spoilboard().at(self.pos, 0 * mm, TOP)
        # the limit switch's dog (stroke's +y end), on the table's underside at world x -144, 80mm toward -y of the
        # table's middle; the stage's axes (x_s = y, y_s = -x, z_s = z - 53): turned so its 12 is along the world's x
        self.dog = Dog().at(self.pos - 80 * mm, 144 * mm, -15 * mm, turn=-90 * deg)

    def extra_carried(self):
        return [self.spoil, self.dog]

    def extra_ports(self):
        self.port("spoil", self.spoil)
        self.port("dog", self.dog)

    def extra_checks(self):
        yield screw_fits(M5_FLAT, 20 * mm, through=self.spoil.fix, into=self.plate.fix)
        yield reach(self.spoil.fix)


class ZStage(Stage):
    """Z, on X's plate: 80mm of travel. Its plate's cradle and two caps clamp the spindle's band (its lower edge on the
    cradle's lower face: the plate's `saddle`), the cutter in the spindle's ERM11 collet, 45.5mm out of the nut. Its
    3.56kg (34.9N along the slide) is held up by a 35N gas strut (bought, not modelled), within the guides' 2.4N of
    friction of the weight (drives' holding: 32.5 to 37.2N holds it; 40N would lift it, 30N let it fall)."""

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
    lead_at = "-x"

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
        self.cap_a = ClampCap().at(cx - CAP_X, 0 * mm, BORE_Z)
        self.cap_b = ClampCap().at(cx + CAP_X, 0 * mm, BORE_Z)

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
    """X, on the gantry's beam (its bed): carries Z (turned 90deg, its travel along X's +y) and the drag chain for Z's
    cables. The chain's fixed end is on the beam's top at mid-stroke, its moving end with the plate (`position=pos`),
    drawn whole: its lower run lies on the beam (its tray: tray=self.bed), its bend at `chain.bend(pos)` and its
    upper run back to the moving end. turns re-solves it at every step (Slide chains=): the lower run may rest on the
    beam; anything else it meets fails."""

    stroke: Length = 300 * mm
    cs: Length = 100 * mm
    rail_len: Length = 450 * mm
    rail_y: Length = 46 * mm
    screw_len: Length = 410 * mm
    plate_len: Length = 150 * mm
    plate_width: Length = 245 * mm
    z_pos: Length = 0 * mm
    end_mill: EndMillSpec = C3D_201
    lead_at = "-x"
    mp_t = 15 * mm
    left_ext = 10 * mm
    cut = CUT

    def make_bed(self, lay):
        return Bed(x0=-self.rail_len / 2 - self.left_ext, x1=lay["x1"], rail_len=self.rail_len, rail_y=self.rail_y,
                   bk_x=lay["x_bk"], bf_x=lay["x_bf"], with_left=1 * mm)

    def make_plate(self):
        return XPlate(length=self.plate_len, width=self.plate_width, cs=self.cs, rail_y=self.rail_y)

    def make_motor_plate(self, lay):
        return XMotorPlate(x1=lay["x1"], t=self.mp_t, y_lo=-X_Z, y_hi=70 * mm, z_lo=-126 * mm, z_hi=34 * mm,
                          tap_y=24 * mm - X_Z, tap_za=X_Y - BRACKET_Y[0], tap_zb=X_Y - BRACKET_Y[1],
                          slot_x=lay["x_set"])

    def extras(self, lay):
        self.z = ZStage(pos=self.z_pos, end_mill=self.end_mill).at(self.pos, 0 * mm, TOP + DEPTH, turn=90 * deg)
        self.chain = DragChain("IGUS_08_30_R48", stroke=self.stroke, position=self.pos, tray=self.bed).at(
            CHAIN_X, CHAIN_Y, CHAIN_Z, axis="+y")
        # the tower on the plate behind the chain's moving end: the junctions of Z's cables. Its A ports (the Z motor's
        # lead and the spindle's cable arrive) at the lead's x (the plate's x, 0): -CHAIN_X from the chain's end
        self.tower = ZTower()
        joint(self.chain.moving, self.tower.seat)
        # Z's limit switch (stroke top), on the Z bed's right side (world x 70 to 76.4, y 80 to 100, z 395 to 405, its
        # lever down to z 386: the Z plate's top edge reaches 387.5 at the stroke's top): in the stage's axes
        # (x, z - 272.5, 134 - y), carried with X; its lead leaves +y (stage -z)
        self.zsw = ZSwitch(cx=self.pos + 73.2 * mm, cy=127.5 * mm, cz=44 * mm, sx=6.4 * mm, sy=10 * mm, sz=20 * mm,
                          lx=self.pos + 73.2 * mm, ly=119 * mm, lz=44 * mm, tx=6.4 * mm, ty=7 * mm, tz=8 * mm,
                          px=self.pos + 73.2 * mm, py=127.5 * mm, pz=33.5 * mm)
        # the trunk's clips (the beam's top: stage +y; its back face: stage -z; stage y is the world's z over 272.5,
        # stage z the world's 134 less y): along the beam's top from the chain's fixed end, then down its back face
        # the hanger on the beam's top: its local z up the stage's +y, its y along the world's +y (the stage's -z): turn
        # about x so local z is stage +y
        self.hanger = Hanger().at(-140 * mm, 60 * mm, -9 * mm, axis="+y")
        self.clip_top = Clip("HT_MB4A", on=self.hanger, face="+z", at=xyz(x=0 * mm, y=62 * mm), along="x", fix="screw")
        self.clip_r1 = Clip("HT_MB4A", on=self.bed, face="-z", at=xyz(x=130 * mm, y=27.5 * mm), along="x", fix="screw")
        self.clip_r2 = Clip("HT_MB4A", on=self.bed, face="-z", at=xyz(x=-40 * mm, y=27.5 * mm), along="x", fix="screw")
        self.clip_back = Clip("HT_MB4A", on=self.bed, face="-z", at=xyz(x=-200 * mm, y=-42.5 * mm), along="y", fix="screw")

    def extra_carried(self):
        return [self.z, self.tower, self.zsw]

    def chains(self):
        return [self.chain]

    def extra_ports(self):
        self.port("z", self.z)
        self.port("ztravel", self.z.travel)
        self.port("cutter", self.z.cutter)
        self.port("spindle", self.z.spindle)
        self.port("chain", self.chain)
        self.port("tower", self.tower)
        self.port("zsw", self.zsw)
        self.port("z_motor", self.z.motor)
        self.port("clip_top", self.clip_top)
        self.port("hanger", self.hanger)
        self.port("clip_back", self.clip_back)
        self.port("clip_r1", self.clip_r1)
        self.port("clip_r2", self.clip_r2)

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
        dx, dy = DRV_AT
        self.drv_taps = Holes(hole.tapped(M4), 8 * mm,
                              at=[xyz(x=dx + sx * 32 * mm, y=dy + sy * 40 * mm) for sx in (-1, 1) for sy in (-1, 1)]
                              ).through(self.top)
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
        self.left = Upright(x=UP_L, axis_z=X_Z, height=X_Z + 70 * mm)
        self.brackets_l = FootBracket().at_each([Pose(UP_L, y, 0 * mm, 180 * deg) for y in BRACKET_Y])
        self.brackets_r = FootBracket().at_each([Pose(UP_R, y, 0 * mm) for y in BRACKET_Y])
        self.tray = Tray().at(*TRAY_AT, 0 * mm, turn=90 * deg)
        self.board = Board(spec=CONTROLLER)
        joint(self.tray.standoffs, self.board.mounting, turn=0 * deg)
        self.drv_tray = DrvTray().at(*DRV_AT, 0 * mm, turn=90 * deg)
        self.driver = Board(spec=SPINDLE_DRV)
        joint(self.drv_tray.standoffs, self.driver.mounting, turn=0 * deg)
        # limit switches: X's on the left upright's inner face (the lever to the plate's edge at -225 at the stroke's
        # -x end), Y's on a post on the base with a dog under the table, Z's on the Z bed (above)
        self.xsw = XSwitch(cx=-231.8 * mm, cy=114 * mm, cz=273 * mm, sx=6.4 * mm, sy=20 * mm, sz=10 * mm,
                           lx=-227.05 * mm, ly=114 * mm, lz=273 * mm, tx=3.1 * mm, ty=6 * mm, tz=4 * mm,
                           px=-231.8 * mm, py=114 * mm, pz=267.5 * mm)
        self.ypost = Post().at(-144 * mm, 94 * mm, 0 * mm)
        self.ysw = YSwitch(cx=-144 * mm, cy=94 * mm, cz=49 * mm, sx=6.4 * mm, sy=20 * mm, sz=10 * mm,
                           lx=-144 * mm, ly=81.25 * mm, lz=49 * mm, tx=6.4 * mm, ty=5.5 * mm, tz=4 * mm,
                           px=-144 * mm, py=104.5 * mm, pz=49 * mm)
        self.clip_xs1 = Clip("HT_MB4A", on=self.left, face="+x", at=xyz(y=114 * mm, z=200 * mm), along="z", fix="screw")
        self.x_limit = Cable(LIMIT_LEAD, ends=(self.xsw.lead, self.tray.x_limit), via=[self.clip_xs1])
        self.y_limit = Cable(LIMIT_LEAD, ends=(self.ysw.lead, self.tray.y_limit))
        self.z_limit_lead = Cable(LIMIT_LEAD, ends=(self.x.zsw.lead, self.x.tower.a_zlimit))
        self.z_limit = Cable("CF9_3X014", ends=(self.x.tower.b_zlimit, self.tray.z_limit),
                             via=[self.x.chain, self.x.clip_top, self.x.clip_back])
        self.allow("chain-separator", reason="igus publishes no thickness for series 08's separators; two of them and the "
                                             "23mm of slots leave 3.5mm each in the 30mm (aicad's bound): stated, check "
                                             "the maker's separator at purchase")
        self.s_cable = Cable("CF10_4G15C", ends=(self.x.spindle.lead, self.x.tower.a_spindle))
        self.s_chain = Cable("CF10_4G15C", ends=(self.x.tower.b_spindle, self.drv_tray.spindle), current=10.4 * A,
                             via=[self.x.chain, self.x.clip_top, self.x.clip_back])
        self.x_lead = Cable("LEAD_23HS22", ends=(self.x.motor.lead, self.x.mplate.a_xmotor))
        self.x_cable = Cable("CF10_4X05C", ends=(self.x.mplate.b_xmotor, self.tray.x_motor), current=2.8 * A,
                             via=[self.x.clip_r1, self.x.clip_r2, self.x.clip_back])
        self.y_lead = Cable("LEAD_23HS22", ends=(self.y.motor.lead, self.y.mplate.a_ymotor))
        self.y_cable = Cable("CF10_4X05C", ends=(self.y.mplate.b_ymotor, self.tray.y_motor), current=2.8 * A)
        self.z_lead = Cable("LEAD_23HS22", ends=(self.x.z_motor.lead, self.x.tower.a_zmotor))
        self.z_cable = Cable("CF10_4X05C", ends=(self.x.tower.b_zmotor, self.tray.z_motor), current=2.8 * A,
                             via=[self.x.chain, self.x.clip_top, self.x.clip_back])

    def checks(self):
        x, y, z = self.x.travel, self.y.travel, self.x.ztravel
        yield from cables_ok(self, by=[x, y, z])
        yield mech.turns(self, [x, y, z], allow=[(self.x.cutter, self.y.spoil, 2 * mm)])  # into the spoilboard  # into the spoilboard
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
        yield reach(self.tray.screws, tool=ball_key(), at=self.y.travel.to(-150 * mm))   # the table forward, off the tray
        yield screw_fits(M4, 8 * mm, through=self.drv_tray.screws, into=self.base.drv_taps)
        yield reach(self.drv_tray.screws, tool=ball_key(), at=self.y.travel.to(-150 * mm))
        yield screw_fits(M3, 8 * mm, through=self.driver.mounting_holes, into=self.drv_tray.inserts)
        yield reach(self.driver.mounting_holes, at=self.y.travel.to(-150 * mm))
        yield screw_fits(M3, 8 * mm, through=self.board.mounting_holes, into=self.tray.inserts)
        yield reach(self.board.mounting_holes, at=self.y.travel.to(-150 * mm))  # the table forward, off the board
        yield screw_fits(M5, 12 * mm, through=self.y.bed.mount_taps, into=self.base.y_taps)
        yield reach(self.y.bed.mount_taps, at=any_of([self.y.travel.to(-150 * mm), self.y.travel.to(150 * mm)]))


__main_part__ = Router

"""A desktop CNC router with a moving gantry on a fixed spoilboard: 300 x 300mm of X/Y travel, 80mm of Z.

    aicad build parts/router.py --root .              the machine mid-travel
    aicad build parts/router.py -o x_pos=150mm -o y_pos=-150mm -o z_pos=-40mm      the axes moved

Intake (given by the brief): cut wood, plywood, MDF and plastics, light passes in aluminium; at least 300 x 300mm of
working area and 80mm of Z; a bought spindle (a 300-500W DC spindle with a 52mm clamp and an ER11 collet, or a trim
router at its 65mm body); a 1/8in or 6mm end mill; a spoilboard with work clamping; cable management; a place for a
100 x 75mm controller; rubber feet on a bench; every screw reachable. Plates machined 6061 (send-out) or printed PETG/ASA
on a 220 x 220 x 250mm bed.

Choices (each with its why):
- Spindle: the DC52_500W (52mm, ER11-type ERM11 nut, 1.4kg, 3000-12000rpm at 48V; aicad catalog dc52_500w). Over a
  trim router (Makita RT0701C, 65mm, about 1.8kg, 10000-30000rpm): its 3000rpm floor lets a 1/8in cutter take a
  real chip in aluminium (a trim router's 10000rpm minimum burns small tools in aluminium), ER11 collets in 1/8in and
  6mm are cheap and accurate (0.01-0.05mm runout), it is quieter and lighter for Z, and its 48V supply is shared with
  the NEMA 23 drivers. Its 190W at the cutter caps the cut at 95N: far over what this frame is designed to.
- Cutter: Carbide 3D #102, 1/8in two-flute, 38.1mm long (aicad catalog c3d_102), in the ERM11: 20.1mm out of the nut.
- Kinematics: a moving gantry over a fixed spoilboard. The work (and an aluminium vice on it) never rides an axis, so
  Y's load does not change with the job, and the spoilboard bolts straight to the frame. Its price: two Y drives
  (both screws turned by two motors on one driver signal, or slaved axes in the controller) and the gantry's mass on
  Y. The other option, a moving table under a fixed gantry (aicad's examples/router), needs one Y screw but the table
  carries the work and the footprint doubles along Y.
- Guides: MGN12H on MGN12 rails, four carriages per axis (two a rail). MGN15 would be stiffer but needs larger beds;
  supported rods sag and rack. aicad has no tip-deflection check to say whether MGN12 is the limit (stuck point).
- Drives: SFU1204 ball screws (4mm lead, eta 0.91, about 0.05mm of nut play) on BK10/BF10 on every axis: belts stretch
  under a cut in aluminium; a lead screw has more backlash and wear. NEMA 23 (StepperOnline 23HS22-2804S, 1.2N.m) on
  48V drivers through Misumi 25mm slit couplers (2N.m): NEMA 17s cannot lift and accelerate Z's 3.4kg against 30N.
- Frame: four Misumi HFS5-4040 cross members (aicad catalog hfs5-4040) under two machined 6061 Y beds (the stage bed
  of lib/stage.py, lengthened to the front), the MDF spoilboard on the members' top slots. 4040 has two top slots on a
  40mm face (T-nuts at ±10 for the beds and the spoilboard), a stiffer section than a 2080 laid flat, and end taps for
  the foot blocks. The beds are the long members (53mm deep 6061), the extrusion ties them and carries the board.
- Z held unpowered by a 35N gas strut (bought, not modelled), as examples/router; drives says whether it holds.

The cut. cutting_force("hardwood", EndMill("C3D_102"), fz=0.04mm, ap=3mm, ae=3.175mm) = 20.9N (+-40%: 29N); MDF at
fz 0.05, ap 4: 11.6N; 6061 at fz 0.02, ap 0.5 slotting: 6.6N. The design point is 30N (the top of the hardwood spread,
and aicad's 25-30N wood-roughing design point), driven against on every axis.

Layout (mm; machine frame: the cross members' top z 0, the spindle's axis on x 0 and, mid-travel, y 0). The Y beds'
axes at x +-255, their rails' plane z 53, their plates' top z 78 where the uprights stand (y 100..260 behind the
spindle). The X beam (X's stage bed) between the left upright (x -250..-235) and X's motor plate (229.7..244.7), its
rails' plane at y 134 (facing -y) and its centre at z 225.9; Z on X's plate. The spoilboard's top at z 18; the cutter
tip at Z's low end 1mm into it. Feet under the front and rear members' ends.
"""
from aicad import *
from aicad import hole
from aicad.kits import mech
from aicad.kits import fdm
from aicad.parts import BallNut, Board, Carriage, DragChain, EndMill, Extrusion, Foot, Spindle, TNut

from lib.router_parts import (CRADLE_X, ChainMount, CHAIN_X, CTRAY_T, ChainTray, BORE_Z, BRK_Y, CAP_X, CONTROLLER, IN_HS, MEM_X0, MEM_X1, MEM_Z, MEMBER_Y, OUT_HS,
                              SPOIL_TOP, TNUT_HALF, UP_L, UP_R, XB, Y_RAIL_Z, Y_TOP, YC, ClampCap, ControllerTray,
                              FootBlock, FootBracket, GantryPlate, Spoilboard, Upright, XMotorPlate, XPlate, YSide, ZPlate)
from lib.stage import DEPTH, TOP, Bed, Stage

Y_ACCEL = 800 * mm / s ** 2        # Y's: each drives check puts the whole gantry on one of its two motors
CUT = 30 * N                       # the cut each axis is driven against (the docstring)
NOSE = 45 * mm                     # the DC52's clamp band to its collet nut (catalog: a listing's 'collet part about 45mm';
                                   # assumed: measure yours)
TIP_ABOVE = 179.1 * mm             # X's rails' centre over the spoilboard's top: the tip 1mm into it at Z's low end
                                   # (examples/router's 182.5 with a #201 45.5mm out; the #102 is 20.1mm out, -25.4;
                                   # the spindle 22mm lower in its cradle, +22; checked: aicad measure x.cutter.tip)
X_Z = SPOIL_TOP + TIP_ABOVE        # 225.9mm
X_Y = 134 * mm                     # the X rails' plane in y behind the spindle's axis
CHAIN_Y = 60 * mm                  # X's chain on the beam's top (X frame), as examples/router
CHAIN_Z = -26.5 * mm
FEET_Y = (MEMBER_Y[0], MEMBER_Y[2], MEMBER_Y[3])   # six feet: four carry 13 to 15kg at the back (feet_ok)
FOOT = "SORBOTHANE_150_70"         # 6.35 to 13.6kg each (aicad catalog sorbothane)
Y_ATT = 220 * mm                   # the Y chain's fixed end in y (its moving end over it mid-travel)
TRAY_Y = MEMBER_Y[3]


class ZStage(Stage):
    """Z, on X's plate: 80mm of travel; the DC52 clamped in the plate's cradle by two caps, the #102 in its ERM11.
    Held up unpowered by a 35N gas strut (counter=)."""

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
        return Bed(x0=-self.rail_len / 2, x1=lay["x1"], rail_len=self.rail_len, rail_y=self.rail_y,
                   bk_x=lay["x_bk"], bf_x=lay["x_bf"], mount_x=112 * mm, mount_y=24 * mm)

    def make_plate(self):
        return ZPlate(length=self.plate_len, width=self.plate_width, cs=self.cs, rail_y=self.rail_y, access=8 * mm)

    def make_motor_plate(self, lay):
        from lib.stage import MotorPlate
        return MotorPlate(x1=lay["x1"], t=self.mp_t, y_lo=-60 * mm, y_hi=60 * mm, z_lo=-DEPTH, z_hi=16 * mm,
                          slot_x=lay["x_set"])

    def extras(self, lay):
        self.spindle = Spindle("DC52_500W", nose=NOSE)
        joint(self.plate.saddle, self.spindle.clamp)
        self.cutter = EndMill("C3D_102", collet="ERM11")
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
    """X, on the gantry's beam (its bed): carries Z and the drag chain for Z's cables, lying on the beam's top.
    Its motor plate is the gantry's right upright, down to the right Y plate."""

    stroke: Length = 300 * mm
    cs: Length = 100 * mm
    rail_len: Length = 450 * mm
    rail_y: Length = 46 * mm
    screw_len: Length = 410 * mm
    plate_len: Length = 150 * mm
    plate_width: Length = 245 * mm
    z_pos: Length = 0 * mm
    mp_t = 15 * mm
    left_ext = 10 * mm
    cut = CUT

    def make_bed(self, lay):
        return Bed(x0=-self.rail_len / 2 - self.left_ext, x1=lay["x1"], rail_len=self.rail_len, rail_y=self.rail_y,
                   bk_x=lay["x_bk"], bf_x=lay["x_bf"], with_left=1 * mm)

    def make_plate(self):
        return XPlate(length=self.plate_len, width=self.plate_width, cs=self.cs, rail_y=self.rail_y)

    def make_motor_plate(self, lay):
        return XMotorPlate(x1=lay["x1"], t=self.mp_t, y_lo=Y_TOP - X_Z, y_hi=70 * mm, z_lo=-126 * mm, z_hi=34 * mm,
                           slot_x=lay["x_set"], foot_y=Y_TOP + 24 * mm - X_Z, brk_z=X_Y - BRK_Y)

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


class Router(Assembly):
    """The machine; `x_pos`, `y_pos`, `z_pos` pose the axes (each from mid-travel)."""

    x_pos: Length = 0 * mm
    y_pos: Length = 0 * mm
    z_pos: Length = 0 * mm

    def build(self):
        gy = self.y_pos
        # --- the frame: four 4040 cross members, a foot block on each end of the front and rear ones ---
        for i, y in enumerate(MEMBER_Y):
            setattr(self, f"member{i}", Extrusion("HFS5-4040", length=MEM_X1 - MEM_X0).at(MEM_X0, y, MEM_Z, axis="+x"))
        self.blocks_l = FootBlock().at_each([Pose(MEM_X0, y, MEM_Z) for y in FEET_Y])
        self.blocks_r = FootBlock().at_each([Pose(MEM_X1, y, MEM_Z, 180 * deg) for y in FEET_Y])
        self.feet = Foot(FOOT).at_each(
            [Pose(x, y, MEM_Z - 20 * mm) for x in (MEM_X0 - 12.5 * mm, MEM_X1 + 12.5 * mm) for y in FEET_Y])
        # --- the Y sides: beds on the members, the plates the gantry's feet ---
        self.yl = YSide().at(-XB, YC, Y_RAIL_Z, turn=90 * deg)
        self.yr = YSide().at(XB, YC, Y_RAIL_Z, turn=90 * deg)
        # the moving plates, carriages and nuts (stage frame (x, y, z) -> machine (xb - y, YC + x, Y_RAIL_Z + z))
        self.pl = GantryPlate(length=160 * mm, width=145 * mm, cs=100 * mm, rail_y=46 * mm, out_y=21 * mm,
                              in_y=-46 * mm, chain_taps=10 * mm).at(-XB, YC + gy, Y_RAIL_Z, turn=90 * deg)
        self.pr = GantryPlate(length=160 * mm, width=145 * mm, cs=100 * mm, rail_y=46 * mm, out_y=-15.7 * mm,
                              in_y=51.3 * mm).at(XB, YC + gy, Y_RAIL_Z, turn=90 * deg)
        cars = lambda xb: [Pose(xb - sy * 46 * mm, YC + gy + sx * 50 * mm, Y_RAIL_Z, 90 * deg)
                           for sy in (-1, 1) for sx in (-1, 1)]
        self.cars_l = Carriage("MGN12H").at_each(cars(-XB))
        self.cars_r = Carriage("MGN12H").at_each(cars(XB))
        self.nut_l = BallNut("SFU1204")
        joint(self.pl.flange_seat, self.nut_l.flange)
        self.nut_r = BallNut("SFU1204")
        joint(self.pr.flange_seat, self.nut_r.flange)
        bed_nuts = lambda xb: [Pose(xb + sx * 16 * mm, y + sy * TNUT_HALF, 0 * mm, 90 * deg)
                               for y in MEMBER_Y for sy in (-1, 1) for sx in (1, -1)]
        self.nuts_l = TNut("HNTT5-5").at_each(bed_nuts(-XB))
        self.nuts_r = TNut("HNTT5-5").at_each(bed_nuts(XB))
        # --- the Y drag chain on its printed tray (a 6061 bar) ---
        self.ctray = ChainTray()
        self.ctray_nuts = TNut("HNTT5-5").at_each([Pose(-387 * mm, y + TNUT_HALF, 0 * mm, 90 * deg) for y in MEMBER_Y])
        self.ychain = DragChain("IGUS_08_20_R38", stroke=300 * mm, position=gy, tray=self.ctray).at(
            CHAIN_X, Y_ATT, CTRAY_T, turn=90 * deg)
        self.cmount = ChainMount(end_y=Y_ATT).at(0 * mm, gy, 0 * mm)
        # --- the fixed spoilboard ---
        self.spoil = Spoilboard().at(0 * mm, 0 * mm, 0 * mm)
        self.spoil_nuts = TNut("HNTT5-5").at_each([Pose(sx * 165 * mm, y + TNUT_HALF, 0 * mm, 90 * deg)
                                                   for sx in (-1, 1) for y in MEMBER_Y[:3]])
        # --- the gantry: X's stage (Z on it), the left upright, four foot brackets ---
        self.x = XStage(z_pos=self.z_pos, pos=self.x_pos).at(0 * mm, X_Y + gy, X_Z, axis="-y")
        self.left = Upright(x=UP_L, axis_z=X_Z).at(0 * mm, gy, 0 * mm)
        self.brk_lo = FootBracket(hs=OUT_HS).at(UP_L, gy + BRK_Y, Y_TOP, turn=180 * deg)
        self.brk_li = FootBracket(hs=IN_HS).at(UP_L + 15 * mm, gy + BRK_Y, Y_TOP)
        self.brk_ro = FootBracket(hs=OUT_HS).at(UP_R, gy + BRK_Y, Y_TOP)
        self.brk_ri = FootBracket(hs=IN_HS).at(UP_R - 15 * mm, gy + BRK_Y, Y_TOP, turn=180 * deg)
        # --- the controller on the rear member ---
        self.tray = ControllerTray().at(0 * mm, TRAY_Y, 0 * mm)
        self.tray_nuts = TNut("HNTT5-4").at_each([Pose(sx * 58 * mm, TRAY_Y + sy * TNUT_HALF, 0 * mm, 90 * deg)
                                                  for sx in (-1, 1) for sy in (-1, 1)])
        self.board = Board(spec=CONTROLLER)
        joint(self.tray.standoffs, self.board.mounting, turn=0 * deg)
        # --- Y: one Slide moves both plates and the gantry; two screws, two motors ---
        self.yslide = mech.Slide(self.pl, along="+y", range=(-150 * mm, 150 * mm), at=gy,
                                 carried=[self.cars_l, self.nut_l, self.pr, self.cars_r, self.nut_r, self.x, self.left, self.brk_lo, self.brk_li, self.brk_ro,
                                          self.brk_ri, self.cmount],
                                 rides=[self.yl.rails, self.yr.rails, self.yl.screw, self.yr.screw],
                                 chains=[self.ychain])
        self.ypair_l = mech.BallScrewPair(self.yl.screw, self.nut_l, supports=(self.yl.bk, self.yl.bf),
                                          coupler=self.yl.coupler)
        self.ypair_r = mech.BallScrewPair(self.yr.screw, self.nut_r, supports=(self.yr.bk, self.yr.bf),
                                          coupler=self.yr.coupler)

    def checks(self):
        x, y, z = self.x.travel, self.yslide, self.x.ztravel
        ends = any_of([y.to(-150 * mm), y.to(150 * mm)])
        yield mech.turns(self, [x, y, z], allow=[(self.x.cutter, self.spoil, 2 * mm)])
        area = (xyz(x=-150 * mm, y=-150 * mm, z=SPOIL_TOP), xyz(x=150 * mm, y=150 * mm, z=SPOIL_TOP))
        yield mech.covers(self.x.cutter.tip, area, by=[x, y, z])
        for side, pair in ((self.yl, self.ypair_l), (self.yr, self.ypair_r)):
            yield mech.drives(side.motor, y, via=pair, accel=Y_ACCEL, speed=100 * mm / s, supply=48,
                              force=CUT)
        for side, plate, cars, nut in ((self.yl, self.pl, self.cars_l, self.nut_l),
                                       (self.yr, self.pr, self.cars_r, self.nut_r)):
            for i in range(4):
                yield screw_fits(M3, 12 * mm, through=getattr(plate, f"cscrews{i}"), into=cars[i].taps)
            yield screw_fits(M4, 20 * mm, through=nut.holes, into=plate.flange_taps)
            yield reach(nut.holes, tool=ball_key(), at=ends)
            yield reach(side.rails[0].holes, at=ends)
            yield reach(side.rails[1].holes, at=ends)
            yield reach(side.bk.holes, at=ends)
            yield reach(side.bf.holes, at=ends)
            yield reach([side.coupler.set_a, side.coupler.set_b], at=ends)
        for side, nuts in ((self.yl, self.nuts_l), (self.yr, self.nuts_r)):
            for k, nut in enumerate(nuts):
                yield screw_fits(M5, 12 * mm, through=getattr(side.bed, f"fs{k}"), into=nut.thread)
                yield reach(getattr(side.bed, f"fs{k}"), at=ends)
        for k, nut in enumerate(self.spoil_nuts):
            yield screw_fits(M5, 16 * mm, through=getattr(self.spoil, f"fix{k}"), into=nut.thread)
            yield reach(getattr(self.spoil, f"fix{k}"))
        for k, nut in enumerate(self.ctray_nuts):
            yield screw_fits(M5, 8 * mm, through=getattr(self.ctray, f"screws{k}"), into=nut.thread)
            yield reach(getattr(self.ctray, f"screws{k}"), at=ends)
        yield screw_fits(M4, 10 * mm, through=self.cmount.screws, into=self.pl.side_taps)
        yield reach(self.cmount.screws)
        yield feet_ok(self)
        for i, y_ in enumerate(FEET_Y):
            member = getattr(self, f"member{MEMBER_Y.index(y_)}")
            yield screw_fits(M5, 30 * mm, through=self.blocks_l[i].screws, into=member.end_a)
            yield screw_fits(M5, 30 * mm, through=self.blocks_r[i].screws, into=member.end_b)
            yield reach(self.blocks_l[i].screws)
            yield reach(self.blocks_r[i].screws)
        yield screw_fits(M5, 20 * mm, through=self.left.bed_screws, into=self.x.bed.left_taps)
        yield reach(self.left.bed_screws)
        for brk, taps, plate_taps in ((self.brk_lo, self.left.out_taps, self.pl.out_taps),
                                      (self.brk_li, self.left.in_taps, self.pl.in_taps),
                                      (self.brk_ro, self.x.mplate.out_taps, self.pr.out_taps),
                                      (self.brk_ri, self.x.mplate.in_taps, self.pr.in_taps)):
            yield screw_fits(M5, 12 * mm, through=brk.across, into=taps)
            yield screw_fits(M5, 12 * mm, through=brk.down, into=plate_taps)
            yield reach(brk.across)
            yield reach(brk.down, tool=ball_key())   # an inner bracket's, under the X beam: a ball-end key
        for k, nut in enumerate(self.tray_nuts):
            yield screw_fits(M4, 6 * mm, through=getattr(self.tray, f"screws{k}"), into=nut.thread)
            yield reach(getattr(self.tray, f"screws{k}"), tool=ball_key())
        yield screw_fits(M3, 8 * mm, through=self.board.mounting_holes, into=self.tray.inserts)
        yield reach(self.board.mounting_holes)


__main_part__ = Router

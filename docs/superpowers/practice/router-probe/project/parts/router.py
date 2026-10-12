"""A desktop CNC router, 300 x 300 x 80mm: moving table (Y), fixed gantry (X beam), Z on the X plate. Built from one ball-screw
stage class (lib/stage.py) placed three times.

(Intake and options are written up in the project's REPORT.md.)
"""

from aicad import *
from aicad import hole
from aicad.kits import mech
from aicad.parts import Board, Foot

from lib.router_parts import (BORE_Z, BRACKET_Y, CAP_X, CONTROLLER, SPOIL_T, UP_L, UP_R, Base, Bracket, ChainEnvelope,
                              ClampCap, ControllerTray, EndMill, Spindle, Spoilboard, Table, Upright, Workpiece, XPlate,
                              ZPlate)
from lib.stage import AXIS_Z, CARRIAGE_TOP, DEPTH, PLATE_T, Bed, MotorPlate, Stage

TOP = CARRIAGE_TOP + PLATE_T       # the moving plate's top, 25mm over the rails' plane
Y_Z = 53 * mm                      # the Y rails' plane over the base's top (the bed's depth)
X_Y = 134 * mm                     # the beam's front face (the X rails' plane) in y
X_Z = 275.5 * mm                     # the X rails' centre height
NOSE = 93 * mm                     # the spindle's nose is this far below the Z plate's centre along the travel


class YStage(Stage):
    stroke: Length = 300 * mm
    cs: Length = 150 * mm
    rail_len: Length = 500 * mm
    rail_y: Length = 110 * mm
    screw_len: Length = 450 * mm
    plate_len: Length = 340 * mm
    plate_width: Length = 340 * mm
    work_h: Length = 0 * mm
    accel = 1000 * mm / s**2
    speed = 100 * mm / s

    def make_bed(self, lay):
        return Bed(x0=-self.rail_len / 2 - self.left_ext, x1=lay["x1"], rail_len=self.rail_len, rail_y=self.rail_y, bk_x=lay["x_bk"],
                   bf_x=lay["x_bf"], bolt_ya=40 * mm, bolt_yb=100 * mm, bolt_za=-46 * mm, bolt_zb=-46 * mm,
                   mount_x=120 * mm, mount_x2=230 * mm, mount_y=60 * mm)

    def make_plate(self):
        return Table(length=self.plate_len, width=self.plate_width, cs=self.cs, rail_y=self.rail_y, access=8 * mm)

    def make_motor_plate(self, lay):
        return MotorPlate(x1=lay["x1"], t=self.mp_t, y_lo=-130 * mm, y_hi=130 * mm, z_lo=-DEPTH, z_hi=10 * mm,
                          bolt_ya=40 * mm, bolt_yb=100 * mm, bolt_za=-46 * mm, bolt_zb=-46 * mm)

    def extras(self, lay):
        self.spoil = Spoilboard().at(self.pos, 0 * mm, TOP)
        if self.work_h > 0 * mm:
            self.work = Workpiece(height=self.work_h).at(self.pos, 0 * mm, TOP + SPOIL_T)

    def extra_carried(self):
        return [self.spoil] + ([self.work] if self.work_h > 0 * mm else [])

    def extra_ports(self):
        self.port("spoil", self.spoil)
        if self.work_h > 0 * mm:
            self.port("work", self.work)

    def service_reach(self):
        return self.work_h == 0 * mm      # the rails' screws are serviced with no work on the table

    def extra_checks(self):
        yield screw_fits(M5_FLAT, 20 * mm, through=self.spoil.fix, into=self.plate.fix)
        yield reach(self.spoil.fix)


class ZStage(Stage):
    stroke: Length = 80 * mm
    cs: Length = 85 * mm
    rail_len: Length = 250 * mm
    rail_y: Length = 56 * mm
    screw_len: Length = 220 * mm
    plate_len: Length = 150 * mm
    plate_width: Length = 165 * mm
    accel = 500 * mm / s**2
    speed = 20 * mm / s

    def make_bed(self, lay):
        return Bed(x0=-self.rail_len / 2 - self.left_ext, x1=lay["x1"], rail_len=self.rail_len, rail_y=self.rail_y, bk_x=lay["x_bk"],
                   bf_x=lay["x_bf"], mount_x=112 * mm, mount_y=24 * mm)

    def make_plate(self):
        return ZPlate(length=self.plate_len, width=self.plate_width, cs=self.cs, rail_y=self.rail_y, access=8 * mm)

    def make_motor_plate(self, lay):
        return MotorPlate(x1=lay["x1"], t=self.mp_t, z_lo=-DEPTH, z_hi=16 * mm)

    def extras(self, lay):
        nose = self.pos - NOSE
        self.spindle = Spindle().at(nose, 0 * mm, BORE_Z, axis="+x")
        self.tool = EndMill().at(nose - 52 * mm, 0 * mm, BORE_Z, axis="+x")
        self.cap_a = ClampCap().at(self.pos - CAP_X, 0 * mm, BORE_Z)
        self.cap_b = ClampCap().at(self.pos + CAP_X, 0 * mm, BORE_Z)

    def extra_carried(self):
        return [self.spindle, self.tool, self.cap_a, self.cap_b]

    def extra_ports(self):
        self.port("spindle", self.spindle)
        self.port("tool", self.tool)
        self.port("cap_a", self.cap_a)
        self.port("cap_b", self.cap_b)

    def extra_checks(self):
        yield screw_fits(M5, 35 * mm, through=self.cap_a.screws, into=self.plate.cap_taps_a)
        yield screw_fits(M5, 35 * mm, through=self.cap_b.screws, into=self.plate.cap_taps_b)
        yield reach(self.cap_a.screws)
        yield reach(self.cap_b.screws)


class XStage(Stage):
    stroke: Length = 300 * mm
    cs: Length = 100 * mm
    rail_len: Length = 450 * mm
    rail_y: Length = 46 * mm
    screw_len: Length = 440 * mm
    plate_len: Length = 160 * mm
    plate_width: Length = 245 * mm
    mp_t = 15 * mm
    left_ext = 10 * mm
    z_pos: Length = 0 * mm
    accel = 1000 * mm / s**2
    speed = 100 * mm / s

    def make_bed(self, lay):
        return Bed(x0=-self.rail_len / 2 - self.left_ext, x1=lay["x1"], rail_len=self.rail_len, rail_y=self.rail_y, bk_x=lay["x_bk"],
                   bf_x=lay["x_bf"], with_left=1 * mm)

    def make_plate(self):
        return XPlate(length=self.plate_len, width=self.plate_width, cs=self.cs, rail_y=self.rail_y)

    def make_motor_plate(self, lay):
        return MotorPlate(x1=lay["x1"], t=self.mp_t, y_lo=-275.5 * mm, y_hi=70 * mm, z_lo=-126 * mm, z_hi=34 * mm,
                          tap_y=-251.5 * mm, tap_za=9 * mm, tap_zb=-101 * mm, slot_x=241.2 * mm)

    def extras(self, lay):
        self.z = ZStage(pos=self.z_pos).at(self.pos, 0 * mm, TOP + DEPTH, turn=90 * deg)
        self.chain = ChainEnvelope().at(0 * mm, 67 * mm, -52 * mm)

    def extra_carried(self):
        return [self.z]

    def extra_ports(self):
        self.port("z", self.z)
        self.port("ztravel", self.z.travel)
        self.port("tool", self.z.tool)
        self.port("spindle", self.z.spindle)
        self.port("chain", self.chain)

    def extra_checks(self):
        yield screw_fits(M5, 16 * mm, through=self.z.bed.mount_taps, into=self.plate.z_taps)
        yield reach(self.z.bed.mount_taps, at=any_of([self.z.travel.to(-40 * mm), self.z.travel.to(40 * mm)]))


class Router(Assembly):
    """The machine; `work_h` adds a work block (the clearance sweep), `z_pos`, `x_pos`, `y_pos` pose the axes."""

    work_h: Length = 0 * mm
    z_pos: Length = 0 * mm
    x_pos: Length = 0 * mm
    y_pos: Length = 0 * mm

    def build(self):
        self.base = Base()
        self.feet = Foot("SJ5532").at_each([Pose(x, y, -12 * mm) for x in (-250 * mm, 5 * mm, 260 * mm)
                                            for y in (-230 * mm, 240 * mm)])
        self.y = YStage(work_h=self.work_h, pos=self.y_pos).at(0 * mm, 0 * mm, Y_Z, turn=90 * deg)
        self.x = XStage(z_pos=self.z_pos, pos=self.x_pos).at(0 * mm, X_Y, X_Z, axis="-y")
        self.left = Upright()
        self.brackets_l = Bracket().at_each([Pose(UP_L, y, 0 * mm, 180 * deg) for y in BRACKET_Y])
        self.brackets_r = Bracket().at_each([Pose(UP_R, y, 0 * mm) for y in BRACKET_Y])
        self.tray = ControllerTray().at(-235 * mm, -100 * mm, 0 * mm, turn=90 * deg)
        self.board = Board(spec=CONTROLLER)
        joint(self.tray.standoffs, self.board.mounting, turn=0 * deg)

    def checks(self):
        low = 0.5 * mm + self.z_pos + 40 * mm       # the tool tip's height over the spoilboard at this Z pose
        yield gap(self.x.tool.tip, self.y.spoil.top, at_least=low - 0.05 * mm, at_most=low + 0.05 * mm)
        if self.work_h > 0 * mm:
            yield gap(self.x.tool.tip, self.y.work.top, at_least=20 * mm)
        # the gantry: the left upright on the beam's end, the brackets on both uprights and the base, the tray, the board
        yield screw_fits(M5, 20 * mm, through=self.left.bed_screws, into=self.x.bed.left_taps)
        yield reach(self.left.bed_screws)
        for i, (taps_l, taps_r) in enumerate((("bracket_taps_a", "bracket_taps_a"), ("bracket_taps_b", "bracket_taps_b"))):
            yield screw_fits(M5, 10 * mm, through=self.brackets_l[i].across, into=getattr(self.left, taps_l))
            yield screw_fits(M5, 10 * mm, through=self.brackets_r[i].across, into=getattr(self.x.mplate, taps_r))
            yield screw_fits(M5, 12 * mm, through=self.brackets_l[i].down, into=getattr(self.base, f"bracket_taps_l{i}"))
            yield screw_fits(M5, 12 * mm, through=self.brackets_r[i].down, into=getattr(self.base, f"bracket_taps_r{i}"))
            yield reach(self.brackets_l[i].across)
            yield reach(self.brackets_r[i].across)
            yield reach(self.brackets_l[i].down)
            yield reach(self.brackets_r[i].down)
        yield screw_fits(M4, 8 * mm, through=self.tray.screws, into=self.base.tray_taps)
        yield reach(self.tray.screws, tool=ball_key())
        yield screw_fits(M3, 8 * mm, through=self.board.mounting_holes, into=self.tray.inserts)
        yield reach(self.board.mounting_holes)
        yield screw_fits(M5, 16 * mm, through=self.y.bed.mount_taps, into=self.base.y_taps)
        yield reach(self.y.bed.mount_taps, at=any_of([self.y.travel.to(-150 * mm), self.y.travel.to(150 * mm)]))
        # the frame, a tool at the tip: the gantry's beam, its two uprights, the foot brackets, the base (the Z plate, the X plate
        # and their carriages are off this path: aicad has no stiffness for the rails' carriages)
        tip = self.x.tool.tip
        # a cutting force of 50N at the tip, assumed (see REPORT.md: Kc 700N/mm2, 1mm deep, 0.03mm a tooth, x2), along y (into the beam)
        # and along x (across the uprights, the weak way), each a case; the frame's own weight is the third
        gantry = (self.x.bed, self.left, self.x.mplate, self.base)
        yield holds(*gantry, loads=Load(tip, (0 * N, 50 * N, 0 * N), kind="short"))
        # a load along x is a free motion along the rails to holds(): the drive carries it, which holds cannot rate
        yield holds(*gantry, loads=Load(tip, (0 * N, 0 * N, -20 * N), kind="short"))
        yield mech.turns(self, [self.x.travel, self.y.travel])
        if self.work_h == 0 * mm:   # with a work block on the table Z stays at its pose (it would hit the block)
            yield mech.turns(self, [self.x.travel, self.x.ztravel])
            yield mech.turns(self, [self.y.travel, self.x.ztravel])


__main_part__ = Router

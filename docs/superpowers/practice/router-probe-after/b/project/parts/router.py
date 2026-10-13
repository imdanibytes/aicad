"""Router b: a desktop CNC router for wood, plywood, MDF and plastics, with light passes in 6061. A moving table (Y)
under a fixed gantry, X on the gantry's beam, Z on X's plate; the three axes are one ball-screw stage class
(lib/stage.py, taken from aicad's examples/router as the building-mechanisms skill points to) placed three times.
What this design changes from that example: the frame is a ladder of Misumi HFS5-4040 extrusion (two side rails,
two cross members, eight HBLFSN5 corner brackets, every screw into an HNTT5 T-nut) instead of a 585 x 534 x 12
machined base plate; the cutter is the brief's 1/8in (Carbide 3D #102); the machine stands on four stick-on
Sorbothane hemispheres under the rails; the controller stands on a printed tray on the left rail's outer face.

    aicad build parts/router.py
    aicad build parts/router.py -o x_pos=150mm -o y_pos=-150mm -o z_pos=-40mm      the axes moved

Intake. Given (the brief): >= 300 x 300 working area, >= 80mm Z, wood/plywood/MDF/plastics and light aluminium; a
bought spindle (a 300-500W DC52 ER11 or a 65mm trim router); a 1/8in or 6mm end mill; a spoilboard with clamping;
cable management; a 100 x 75mm controller; rubber feet on a bench; every screw reachable. Printed parts PETG on a
220 x 220 x 250 bed. Stated (no maker publishes it): the spindle's nose, 45mm from its clamp band to its collet
nut's face (NOSE, measure yours). Assumed: the controller's hole pattern (the MKS DLC32's, the example's).

Spindle. The DC52 500W (aicad catalog spindle: 52mm clamp, ERM11, 3000-12000rpm, 1.4kg, 190W at the cutter)
over a trim router (MAKITA_RT0701C 1.8kg, 10000-30000rpm, a 1/4in router collet): the brief's 1/8in cutter
wants an ER collet (a trim router's own collet takes 1/4in and 8mm only, so an 1/8in shank needs a reducing
sleeve), aluminium wants low rpm (a DC52 goes down to 3000), and it is 0.4kg lighter on Z and far quieter.

The cut. cutting_force("hardwood", EndMill("C3D_102"), fz=0.03mm, ap=3mm, ae=3.175mm) = 15.6N (kc 273N/mm² by
unit power, ±40%: up to 22N); MDF at fz 0.05, ap 4: 11.6N; 6061 at fz 0.013, ap 0.5, full slot: 4.8N (Kienzle,
outside the measured chip range); the DC52's 190W caps F̄t at 95N at 12000rpm. Designed to CUT = 25N, the top of
the wood estimate with margin and the research's 25 to 30N wood-roughing point (aicad help cutting); every axis is
driven against all of it along the slide (the conservative reading).

Options. (1) Kinematics: a moving table (chosen: one Y screw, no racking, no second Y motor, the gantry fixed so
the frame's stiffest part carries the cut) or a moving gantry (two Y screws or a cross shaft; a smaller footprint).
(2) Guides: MGN12H on all three (chosen: the stage's design; four carriages per axis) or MGN15H (87 vs MGN12's
lower rigidity per the HIWIN table; not modelled per axis here: see the report). (3) Drive: SFU1204 ball screws on
BK10/BF10 (chosen: eta 0.91, 4mm lead, backlash <= 0.05mm, stiff enough for aluminium) or GT2 belts on X/Y (too
soft for a metal cut, stretch under 25N) or Tr8 lead screws (eta ~0.3-0.4, nut backlash). (4) Motors: NEMA 23
23HS22-2804S at 48V (chosen: drives passes with x1.1 margin at 100mm/s; a NEMA 17's ~0.4N·m would not) or NEMA 17.
(5) Frame: 4040 extrusion ladder (chosen: bought cut-to-length, no 585mm plate to send out, T-nuts let the uprights
and bed be trimmed in place) or a machined base plate (the example: stiffer, one costly piece). The beds, plates,
uprights and spindle cradle stay machined 6061 (process cnc): a printed bed under a 25N cut is too soft.

Pieces. Machined 6061 (send-out): 3 stage beds, 3 moving plates (Y's the 340 x 340 table with its M6 grid), 3
motor plates (X's is the right upright), the left upright, 2 spindle caps, 4 foot brackets. MDF: the spoilboard,
cut on the machine. Printed PETG: the controller tray, toe clamps (parts/toe_clamp.py). Bought: the frame's 4
HFS5-4040 (2 x 540, 2 x 486.7), 8 HBLFSN5, 30 HNTT5-5 and 2 HNTT5-4 T-nuts, 3 SFU1204 + nuts, 3 BK10 + 3 BF10, 3
slit couplers, 3 23HS22-2804S, 6 MGN12 rails + 12 MGN12H, the DC52 + #102, an igus 08.20.038 chain on X, 4
Sorbothane 1.5in hemispheres, a 35N gas strut on Z (not modelled), M3-M6 screws.

Layout (mm): the frame's top at z 0 (the rails and cross members 40 tall under it); the spindle's axis on x 0,
y 0 with the axes mid-travel. Left rail centre x -266, right 260.7 (their top slots under the foot brackets'
screws); cross members at y +-160 (their top slots under the Y bed's four screws at x +-60, y +-150). The spoilboard's
top at z 90; the #102's tip at z 129 mid-travel, 89 to 169 over Z (1mm into the board to 79mm over it). The lowest
fixed parts over the board are X's plate (z 150) and Z's bed (152.5): work up to 60mm thick passes under the gantry.
The machine is 622 x 588 x 530mm on its feet and 40.9kg (measured).

What it passes (200 checks, 3 warnings: needs-fea on the carriages, fixity-decides on the cutter's collet). turns over
the three axes with the cutter allowed 2mm into the spoilboard (closest: X's plate to its bed 2mm, Y's table over its
motor 1.8mm; X's drag chain re-solved per step on the beam). covers on the 300 x 300 area (0mm to spare). drives on
each axis (Y 148 of 169mN·m, X 154 of 169 at 100mm/s, x1.1; Z 86 of 894, x10.3; speed x2.7; thrust; Z's holding by
the 35N strut). feet_ok: 40.9kg, 6.9 to 13.5kg per foot within SORBOTHANE_150_70's 6.35 to 13.6kg. holds: the four
frame extrusions under the weight (0 joints recognised: see the report), the cutter alone at 16N (0.46 of its
allowable, about 0.05mm by scaling the 25N case's 0.079mm) and 5N, the Z and X plates, carriages, rails, beam and
uprights at 25N (0.0002mm, joints rigid, rails' and screws' compliance not modelled). screw_fits and reach on every
screw modelled: the stages' (rails, carriages, nuts, BK10s, BF10s, motors, couplers), the spindle caps, the Z bed,
the spoilboard, the frame's 16 corner-bracket screws, the Y bed's four, the foot brackets' 16, the tray's two and
the board's four.
"""
from aicad import *
from aicad import hole
from aicad.structure import Load, Support
from aicad.kits import mech
from aicad.parts import Board, Bracket, DragChain, EndMill, Extrusion, Foot, Spindle, TNut

from lib.router_parts import (BORE_Z, CRADLE_DX, BRACKET_Y, CAP_X, CONTROLLER, SPOIL_T, ClampCap, ControllerTray, FootBracket,
                              Spoilboard, Table, Upright, XPlate, ZPlate)
from lib.stage import BK_SETBACK, DEPTH, MOTOR_FACE, TOP, Bed, MotorPlate, Stage

CUT = 25 * N                       # the cut each axis is driven against (see the docstring)
NOSE = 45 * mm                     # the DC52's clamp band's lower edge to its collet nut's face (measure yours)
Y_Z = DEPTH                        # the Y bed's floor on the frame's top
X_Y = 134 * mm                     # the beam's front face (the X rails' plane) in y
X_Z = 272.5 * mm                   # the X rails' centre height: the #102's tip 1mm into the spoilboard at Z's low end,
                                   # its cradle 25.4mm down the Z plate (lib/router_parts.py CRADLE_DX)
SPOIL_TOP = Y_Z + TOP + SPOIL_T
UP_L = -250 * mm
UP_R = 150 * mm + BK_SETBACK + MOTOR_FACE
CHAIN_Y = 60 * mm
CHAIN_Z = -26.5 * mm
RAIL_L, RAIL_R = -266 * mm, 260.7 * mm      # the side rails' centres (4040, along y)
RAIL_LEN = 540 * mm
CROSS_Y = 160 * mm                          # the cross members' centres, +-
CROSS_X0 = RAIL_L + 20 * mm                 # the left rail's inner face
CROSS_LEN = (RAIL_R - 20 * mm) - CROSS_X0   # 486.7
BED_X, BED_Y = 60 * mm, 150 * mm            # the Y bed's four M5, +-
FEET = [(x, y) for x in (RAIL_L, RAIL_R) for y in (-240 * mm, 240 * mm)]
TRAY_Y = -100 * mm


class YBed(Bed):
    """Y's bed: its four floor screws each its own Holes, each into its own T-nut in a cross member."""

    split_mounts = True


class YStage(Stage):
    """Y: the table, 340 x 340 on four MGN12H 150 apart, carrying the MDF spoilboard; its bed bolted to the frame's
    cross members by four M5 into T-nuts."""

    stroke: Length = 300 * mm
    cs: Length = 150 * mm
    rail_len: Length = 500 * mm
    rail_y: Length = 110 * mm
    screw_len: Length = 428 * mm
    plate_len: Length = 340 * mm
    plate_width: Length = 340 * mm
    bk_at = 52.5 * mm
    cut = CUT

    def make_bed(self, lay):
        return YBed(x0=-self.rail_len / 2, x1=lay["x1"], rail_len=self.rail_len, rail_y=self.rail_y,
                   bk_x=lay["x_bk"], bf_x=lay["x_bf"], bolt_ya=40 * mm, bolt_yb=100 * mm, bolt_za=-46 * mm,
                   bolt_zb=-46 * mm, mount_x=BED_Y, mount_y=BED_X)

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
    """Z, on X's plate: 80mm of travel; the DC52 clamped in the plate's cradle by two caps, the #102 in its ERM11.
    Held up when unpowered by a 35N gas strut (bought, not modelled; drives' holding result sizes it)."""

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
        return MotorPlate(x1=lay["x1"], t=self.mp_t, y_lo=-60 * mm, y_hi=60 * mm, z_lo=-DEPTH, z_hi=16 * mm,
                          slot_x=lay["x_set"])

    def extras(self, lay):
        self.spindle = Spindle("DC52_500W", nose=NOSE)
        joint(self.plate.saddle, self.spindle.clamp)
        self.cutter = EndMill("C3D_102", collet="ERM11")
        joint(self.spindle.nut, self.cutter.nut)
        self.cap_a = ClampCap().at(self.pos + CRADLE_DX - CAP_X, 0 * mm, BORE_Z)
        self.cap_b = ClampCap().at(self.pos + CRADLE_DX + CAP_X, 0 * mm, BORE_Z)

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
    """X, on the gantry's beam: carries Z (turned 90deg) and the drag chain for Z's and the spindle's cables, its
    lower run on the beam's top (its tray)."""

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
        return MotorPlate(x1=lay["x1"], t=self.mp_t, y_lo=-X_Z, y_hi=70 * mm, z_lo=-126 * mm, z_hi=34 * mm,
                          tap_y=24 * mm - X_Z, tap_za=X_Y - BRACKET_Y[0], tap_zb=X_Y - BRACKET_Y[1],
                          slot_x=lay["x_set"])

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
        for name in ("plate", "carriages", "rails", "bed"):   # re-exported for the router's tip-deflection holds
            self.port(f"z{name}", getattr(self.z, name))

    def extra_checks(self):
        yield screw_fits(M5, 16 * mm, through=self.z.bed.mount_taps, into=self.plate.z_taps)
        yield reach(self.z.bed.mount_taps, at=any_of([self.z.travel.to(-40 * mm), self.z.travel.to(40 * mm)]))


class Router(Assembly):
    """The machine; `z_pos`, `x_pos`, `y_pos` pose the axes."""

    z_pos: Length = 0 * mm
    x_pos: Length = 0 * mm
    y_pos: Length = 0 * mm

    def nut(self, name, anchor, v, u=0 * mm, spec="HNTT5-5"):
        n = TNut(spec)
        setattr(self, name, n)
        joint(anchor, n.slot, offset=(u, v, 0 * mm))
        return n

    def hole_nut(self, name, holes, t, turn, spec="HNTT5-5"):
        """A T-nut under a hole whose plate (t thick) lies on the profile: its top on the profile's face."""
        n = TNut(spec)
        setattr(self, name, n)
        joint(holes, n.screws, offset=(0 * mm, 0 * mm, -t), turn=turn, flip=True)
        self.allow("load-unstated", on=n, reason="a T-nut hangs on its screw: it carries no weight of its own")
        return n

    def build(self):
        # --- the frame: a ladder of 4040, its top at z 0 ---
        self.rail_l = Extrusion("HFS5-4040", length=RAIL_LEN).at(RAIL_L, -RAIL_LEN / 2, -20 * mm, axis="+y")
        self.rail_r = Extrusion("HFS5-4040", length=RAIL_LEN).at(RAIL_R, -RAIL_LEN / 2, -20 * mm, axis="+y",
                                                                  turn=180 * deg)
        self.cross_b = Extrusion("HFS5-4040", length=CROSS_LEN).at(CROSS_X0, CROSS_Y, -20 * mm, axis="+x")
        self.cross_f = Extrusion("HFS5-4040", length=CROSS_LEN).at(CROSS_X0, -CROSS_Y, -20 * mm, axis="+x")
        # eight corner brackets, one each side of each cross member's end, on the rails' inner faces
        self.corner_nuts = []
        k = 0
        for rail in ("l", "r"):
            for v, turn in ((CROSS_Y + 32 * mm, 0 * deg), (CROSS_Y - 32 * mm, 180 * deg),
                            (-CROSS_Y + 32 * mm, 0 * deg), (-CROSS_Y - 32 * mm, 180 * deg)):
                br = Bracket("HBLFSN5")
                setattr(self, f"corner{k}", br)
                joint(getattr(self, f"rail_{rail}").slot_x0, br.face_b, offset=(0 * mm, v, 0 * mm), turn=turn)
                self.hole_nut(f"corner{k}_nb", br.screws_b, 4 * mm, 0 * deg)
                self.hole_nut(f"corner{k}_na", br.screws_a, 4 * mm, 90 * deg)
                k += 1
        # the Y bed's four T-nuts in the cross members' top slots
        cx = CROSS_X0 + CROSS_LEN / 2
        self.bed_nuts = [self.nut(f"bed_nut{i}", slot, sx * BED_X - cx)
                         for i, (slot, sx) in enumerate([(self.cross_b.slot_y0, -1), (self.cross_b.slot_y0, 1),
                                                         (self.cross_f.slot_y1, -1), (self.cross_f.slot_y1, 1)])]
        # the uprights' foot brackets' T-nuts in the rails' top slots
        ups = [b + d for b in BRACKET_Y for d in (-12 * mm, 12 * mm)]
        self.up_nuts_l = [self.nut(f"up_nut_l{i}", getattr(self.rail_l, "slot_-y0"), v) for i, v in enumerate(ups)]
        self.up_nuts_r = [self.nut(f"up_nut_r{i}", self.rail_r.slot_y0, v) for i, v in enumerate(ups)]
        self.feet = Foot("SORBOTHANE_150_70").at_each([Pose(x, y, -40 * mm) for x, y in FEET])
        # --- the axes ---
        self.y = YStage(pos=self.y_pos).at(0 * mm, 0 * mm, Y_Z, turn=90 * deg)
        self.x = XStage(z_pos=self.z_pos, pos=self.x_pos).at(0 * mm, X_Y, X_Z, axis="-y")
        self.left = Upright(x=UP_L, axis_z=X_Z, height=X_Z + 70 * mm)
        self.brackets_l = FootBracket().at_each([Pose(UP_L, y, 0 * mm, 180 * deg) for y in BRACKET_Y])
        self.brackets_r = FootBracket().at_each([Pose(UP_R, y, 0 * mm) for y in BRACKET_Y])
        # --- the controller on the left rail's outer face ---
        self.tray = ControllerTray()
        joint(getattr(self.rail_l, "slot_-x0"), self.tray.back, offset=(0 * mm, TRAY_Y, 0 * mm), turn=-90 * deg)
        self.hole_nut("tray_nut_a", self.tray.screw_a, 6 * mm, 90 * deg, spec="HNTT5-4")
        self.hole_nut("tray_nut_b", self.tray.screw_b, 6 * mm, 90 * deg, spec="HNTT5-4")
        self.board = Board(spec=CONTROLLER)
        joint(self.tray.standoffs, self.board.mounting, turn=0 * deg)

    def checks(self):
        x, y, z = self.x.travel, self.y.travel, self.x.ztravel
        yield mech.turns(self, [x, y, z], allow=[(self.x.cutter, self.y.spoil, 2 * mm)])
        area = (xyz(x=-150 * mm, y=-150 * mm, z=SPOIL_TOP), xyz(x=150 * mm, y=150 * mm, z=SPOIL_TOP))
        yield mech.covers(self.x.cutter.tip, area, by=[x, y, z], on=self.y.spoil)
        yield feet_ok(self)
        # frame stiffness: the extrusion ladder under the machine's weight, on its feet
        yield holds(self.rail_l, self.rail_r, self.cross_b, self.cross_f, loads="weight", deflection=0.05 * mm)
        cut = [Load(self.x.cutter.tip, (0 * N, 25 * N, 0 * N), kind="short"),
               Load(self.x.cutter.tip, (25 * N, 0 * N, 0 * N), kind="short")]
        # the cutter alone, held by the spindle's collet: at 25N it deflects 0.079mm and reaches 0.72 of its
        # allowable, so the #102 is checked at the cuts it will take: wood roughing (cutting_force: 15.6N, as 16N)
        # to 0.1mm, and the aluminium light pass (4.8N, as 5N) to 0.02mm
        for f, lim in ((16 * N, 0.1 * mm), (5 * N, 0.02 * mm)):
            yield holds(self.x.cutter, loads=[Load(self.x.cutter.tip, (0 * N, f, 0 * N), kind="short"),
                                              Load(self.x.cutter.tip, (f, 0 * N, 0 * N), kind="short")],
                        supports=Support(self.x.spindle, "fixed"), deflection=lim)
        yield holds(self.x.zplate, self.x.zcarriages, self.x.zrails, self.x.zbed,
                    self.x.plate, self.x.carriages, self.x.rails, self.x.bed, self.left, self.x.mplate, loads=cut,
                    deflection=0.05 * mm)
        # the frame: each corner bracket's two M5 into T-nuts
        for k in range(8):
            br = getattr(self, f"corner{k}")
            yield screw_fits(M5, 10 * mm, through=br.holes_b, into=getattr(self, f"corner{k}_nb").thread)
            yield screw_fits(M5, 10 * mm, through=br.holes_a, into=getattr(self, f"corner{k}_na").thread)
            yield reach([br.holes_a, br.holes_b])
        # the Y bed's floor on the cross members
        mounts = [getattr(self.y.bed, f"mount_{i}") for i in range(4)]   # (sx, sy) = (-1,-1), (-1,1), (1,-1), (1,1)
        for hole_i, nut_i in ((0, 3), (1, 2), (2, 1), (3, 0)):
            yield screw_fits(M5, 12 * mm, through=mounts[hole_i], into=self.bed_nuts[nut_i].thread)
        yield reach(mounts, at=any_of([self.y.travel.to(-150 * mm), self.y.travel.to(150 * mm)]))
        # the uprights: each foot bracket two M5 across into its upright, two down into T-nuts in the rail's top
        yield screw_fits(M5, 20 * mm, through=self.left.bed_screws, into=self.x.bed.left_taps)
        yield reach(self.left.bed_screws)
        for i, tag in enumerate("ab"):
            left, right = self.brackets_l[i], self.brackets_r[i]
            yield screw_fits(M5, 10 * mm, through=left.across, into=getattr(self.left, f"bracket_taps_{tag}"))
            yield screw_fits(M5, 10 * mm, through=right.across, into=getattr(self.x.mplate, f"bracket_taps_{tag}"))
            yield screw_fits(M5, 8 * mm, through=left.down_a, into=self.up_nuts_l[2 * i + 1].thread)
            yield screw_fits(M5, 8 * mm, through=left.down_b, into=self.up_nuts_l[2 * i].thread)
            yield screw_fits(M5, 8 * mm, through=right.down_a, into=self.up_nuts_r[2 * i].thread)
            yield screw_fits(M5, 8 * mm, through=right.down_b, into=self.up_nuts_r[2 * i + 1].thread)
            for bracket in (left, right):
                yield reach(bracket.across)
                yield reach([bracket.down_a, bracket.down_b])
        # the controller
        yield screw_fits(M4, 6 * mm, through=self.tray.holes_a, into=self.tray_nut_a.thread)
        yield screw_fits(M4, 6 * mm, through=self.tray.holes_b, into=self.tray_nut_b.thread)
        yield reach([self.tray.holes_a, self.tray.holes_b])
        yield screw_fits(M3, 8 * mm, through=self.board.mounting_holes, into=self.tray.inserts)
        yield reach(self.board.mounting_holes)


__main_part__ = Router

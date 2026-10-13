"""R2 feasibility (unsure item 2): the spec §9's deliberately weak router as a `Router` subclass, built with today's
aicad (master 09de6b39) to see what it costs. The gantry's beam is one Misumi HFS5-4040 on a single HBLFSN5 bracket
at each upright; X runs on one MGN12 rail on the beam's front face (an HNTT5-3 under each rail hole: a 4040's face
takes one MGN12H, 27mm wide, not two on its 20mm-apart slots); Z runs on one MGN12 rail.

The beam sits over the screw, so X's drive keeps lib/stage.py's geometry (the screw 17mm behind the rails' plane, the
BK10 and BF10 39mm behind it, the nut's boss under the plate): the beam's section is centred 56mm over the screw (its
front face's lower slot at y 46, X's old rail_y), and each support stands on a machined block bolted to the beam's back
slots (four M5 into HNTT5-5): a BK10's 46mm hole pitch fits no pair of 20-series slots. The blocks are short, so they
add nothing to the beam's torsion. The beam's top is 6mm over the old bed's, so the left upright is 6mm taller and
X's chain lies on the beam's top.

    aicad build parts/weak_router.py
"""
from aicad import *
from aicad import hole
from aicad.kits import mech
from aicad.parts import (MGN12, BallNut, BallScrew, Board, Bracket, Carriage, Coupler, DragChain, EndSupport, Extrusion,
                         Foot, Nema, Rail, TNut, screw_data)

from lib.router_parts import BRACKET_Y, CONTROLLER, ControllerTray, FootBracket
from lib.stage import COUPLER_TURN, DEPTH, TOP, TRENCH_DEPTH, MotorPlate
from parts.router import FEET, SPOIL_TOP, TRAY_AT, UP_L, UP_R, X_Y, X_Z, Y_Z, Base, Router, XStage, YStage, ZStage

BK, BF = screw_data.BK10, screw_data.BF10
BEAM_Y = 56 * mm            # the 4040's axis over X's screw (X frame): its front face's slots at y 46 and 66
LEG = 10 * mm               # an HBLFSN5's hole from its corner's outside face
BR_SLOT_Z = -10 * mm        # the brackets on the beam's bottom face's front slot (slot_nx1), X frame z


class OneRail:
    """A Stage on one rail at +rail_y, two carriages (lib/stage.py's build and checks, the rail and carriages
    halved): the plate's cscrews2 and cscrews3 are the ones over them."""

    def build(self):
        lay = self.layout()
        self.bed = self.make_bed(lay)
        self.mplate = self.make_motor_plate(lay)
        self.rails = Rail("MGN12", self.rail_len).at_each([Pose(-self.rail_len / 2, self.rail_y, 0 * mm)])
        self.carriages = Carriage("MGN12H").at_each(
            [Pose(self.pos + sx * self.cs / 2, self.rail_y, 0 * mm) for sx in (-1, 1)])
        self.plate = self.make_plate().at(self.pos, 0 * mm, 0 * mm)
        self.bk = EndSupport("BK10").at(lay["x_bk"], 0 * mm, -TRENCH_DEPTH, turn=-90 * deg)
        self.screw = BallScrew("SFU1204", self.screw_len)
        joint(self.bk.shoulder, self.screw.shoulder)
        self.bf = EndSupport("BF10")
        joint(self.screw.float_shoulder, self.bf.shoulder)
        self.nut = BallNut("SFU1204")
        joint(self.plate.flange_seat, self.nut.flange)
        self.coupler = Coupler(6.35 * mm, 8 * mm, kind="slit")
        joint(self.screw.motor_tip, self.coupler.seat_b, turn=COUPLER_TURN)
        self.motor = Nema(23, model=self.model)
        joint(self.coupler.seat_a, self.motor.shaft_tip)
        self.extras(lay)
        self.slide = mech.Slide(self.plate, along="+x", range=(-self.stroke / 2, self.stroke / 2), at=self.pos,
                                carried=[self.carriages, self.nut, *self.extra_carried()],
                                rides=[self.rails, self.screw], chains=self.chains())
        self.pair = mech.BallScrewPair(self.screw, self.nut, supports=(self.bk, self.bf), coupler=self.coupler)
        self.port("travel", self.slide)
        for name in ("bed", "plate", "motor", "mplate", "rails", "carriages", "screw", "nut", "bk", "bf", "coupler"):
            self.port(name, getattr(self, name))
        self.extra_ports()

    def rail_checks(self):
        """The rail's screws into its bed (a Stage's taps_a; WeakX's T-nuts)."""
        yield screw_fits(M3, 10 * mm, through=self.rails[0].holes, into=self.bed.taps_a)

    def bed_checks(self):
        yield screw_fits(M6, 35 * mm, through=self.bk.holes, into=self.bed.bk_taps)
        yield screw_fits(M6, 35 * mm, through=self.bf.holes, into=self.bed.bf_taps)
        yield screw_fits(M5, 16 * mm, through=self.mplate.bed_screws, into=self.bed.end_taps)
        yield reach(self.mplate.bed_screws)

    def checks(self):
        yield mech.drives(self.motor, self.slide, via=self.pair, accel=self.accel, speed=self.speed, supply=48,
                          force=self.cut, counter=self.counter)
        yield mech.turns(self, self.slide)
        yield from self.rail_checks()
        for i in (2, 3):
            yield screw_fits(M3, 12 * mm, through=getattr(self.plate, f"cscrews{i}"), into=self.carriages[i - 2].taps)
        yield screw_fits(M4, 20 * mm, through=self.nut.holes, into=self.plate.flange_taps)
        yield from self.bed_checks()
        yield screw_fits(M4, 12 * mm, through=self.motor.screw_holes, into=self.mplate.motor_taps)
        ends = any_of([self.slide.to(p) for p in (-self.stroke / 2, 0 * mm, self.stroke / 2)])
        yield reach(self.rails[0].holes, at=ends)
        yield reach(self.nut.holes, tool=ball_key(), at=ends)
        yield reach(self.bk.holes, at=ends)
        yield reach(self.bf.holes, at=ends)
        yield reach(self.motor.screw_holes)
        yield reach([self.coupler.set_a, self.coupler.set_b], at=ends)
        yield from self.extra_checks()


class WeakZ(OneRail, ZStage):
    """Z on one MGN12 (its +y rib's), two MGN12H: its plate's roll about the rail is the blocks' alone. Two blocks
    lighter, its strut is 33.4N (the drives check's holding window)."""

    counter = 33.4 * N


class SupportBlock(Part):
    """A screw support's block (6061, 40 along the screw, 12 behind the beam): its front face against the beam's back
    face (X frame z -40), a 1mm pad under the support (its base at z -39, as lib/stage.py's trench floor), the
    support's M6 taps in the pad, four M5 counterbored from the back into T-nuts in the beam's back slots (y 46, 66).
    `at_x` the support's centre, `holes` 4 (a BK10: 46 x 13) or 2 (a BF10: 46 across)."""

    process = "cnc"
    material = "aluminium_6061"
    at_x: Length = 0 * mm
    four: Length = 1 * mm       # > 0: a BK10's four holes, else a BF10's two

    def build(self):
        x = self.at_x
        self.slab = Box(40 * mm, 108 * mm, 12 * mm).at(x, 22 * mm, -52 * mm)       # y -32 to 76, z -52 to -40
        self.pad = Box(40 * mm, 64 * mm, 1 * mm).at(x, 0 * mm, -40 * mm)           # y -32 to 32, z -40 to -39
        self.base = Datum.frame(at=(x, 0 * mm, -39 * mm), normal="+z")
        along = [-BK.pitch_along / 2, BK.pitch_along / 2] if self.four > 0 * mm else [0 * mm]
        self.taps = Holes(hole.tapped(M6), 12 * mm, at=[xyz(x=x + a, y=sy * BK.pitch / 2) for a in along
                                                         for sy in (-1, 1)]).through(self.base)
        self.back = Datum.frame(at=(x, 0 * mm, -52 * mm), normal="-z")
        self.screws = Holes(hole.clearance(M5, seat="counterbore"),
                            at=[xyz(x=x + dx, y=y) for dx in (-10 * mm, 10 * mm) for y in (BEAM_Y - 10 * mm,
                                                                                         BEAM_Y + 10 * mm)]
                            ).through(self.back)


class WeakMotorPlate(MotorPlate):
    """X's motor plate (the right upright), 6mm taller for the beam, an M5 tap on its inner face for the beam's
    bracket's leg b (X frame y 26, z -10)."""

    def build(self):
        super().build()
        self.inner = Datum.frame(at=(self.x1, 0 * mm, 0 * mm), normal="-x")
        self.beam_tap = Holes(hole.tapped(M5), 12 * mm, at=[xyz(y=BEAM_Y - 20 * mm - LEG, z=BR_SLOT_Z)]
                              ).through(self.inner)


class WeakX(OneRail, XStage):
    """X on one HFS5-4040 (its axis at y 56, z -20 in X's frame, from the left upright to the motor plate), one MGN12
    on its front face's lower slot (rail_y 46), the BK10 and BF10 on blocks behind it, a single HBLFSN5 under each end
    of the beam (leg a on its bottom face's front slot, leg b on the upright's inner face)."""

    def make_bed(self, lay):
        x0 = -self.rail_len / 2 - self.left_ext
        return Extrusion("HFS5-4040", length=lay["x1"] - x0).at(x0, BEAM_Y, -20 * mm, axis="+x")

    def make_motor_plate(self, lay):
        return WeakMotorPlate(x1=lay["x1"], t=self.mp_t, y_lo=-X_Z, y_hi=BEAM_Y + 20 * mm, z_lo=-126 * mm,
                              z_hi=34 * mm, tap_y=24 * mm - X_Z, tap_za=X_Y - BRACKET_Y[0],
                              tap_zb=X_Y - BRACKET_Y[1], slot_x=lay["x_set"])

    def extras(self, lay):
        x0 = -self.rail_len / 2 - self.left_ext
        mid = (x0 + lay["x1"]) / 2                       # the slot ports' origin along the beam
        xs = [-self.rail_len / 2 + h for h in MGN12.holes(self.rail_len)]
        self.rail_nuts = TNut("HNTT5-3").on(self.bed.slot_y0).at_each([Pose(0 * mm, x - mid, 0 * mm) for x in xs])
        self.bk_block = SupportBlock(at_x=lay["x_bk"], four=1 * mm)
        self.bf_block = SupportBlock(at_x=lay["x_bf"], four=0 * mm)
        self.block_nuts = TNut("HNTT5-5").on(self.bed.slot_ny0).at_each(
            [Pose(0 * mm, x + dx - mid, 0 * mm) for x in (lay["x_bk"], lay["x_bf"]) for dx in (-10 * mm, 10 * mm)])
        self.block_nuts_b = TNut("HNTT5-5").on(self.bed.slot_ny1).at_each(
            [Pose(0 * mm, x + dx - mid, 0 * mm) for x in (lay["x_bk"], lay["x_bf"]) for dx in (-10 * mm, 10 * mm)])
        self.br_l = Bracket("HBLFSN5")
        joint(self.bed.slot_nx1, self.br_l.face_a, offset=(0 * mm, x0 + LEG - mid, 0 * mm), turn=90 * deg)
        self.br_r = Bracket("HBLFSN5")
        joint(self.bed.slot_nx1, self.br_r.face_a, offset=(0 * mm, lay["x1"] - LEG - mid, 0 * mm), turn=-90 * deg)
        self.br_nut_l = TNut("HNTT5-5").on(self.bed.slot_nx1, offset=(0 * mm, x0 + LEG - mid))
        self.br_nut_r = TNut("HNTT5-5").on(self.bed.slot_nx1, offset=(0 * mm, lay["x1"] - LEG - mid))
        self.z = WeakZ(pos=self.z_pos, end_mill=self.end_mill).at(self.pos, 0 * mm, TOP + DEPTH, turn=90 * deg)
        self.chain = DragChain("IGUS_08_20_R38", stroke=self.stroke, position=self.pos, tray=self.bed).at(
            0 * mm, BEAM_Y + 20 * mm, -20 * mm, axis="+y")

    def extra_ports(self):
        super().extra_ports()
        self.port("br_l", self.br_l)

    def rail_checks(self):
        yield screw_fits(M3, 8 * mm, through=self.rails[0].holes, into=self.rail_nuts)

    def bed_checks(self):
        yield screw_fits(M6, 35 * mm, through=self.bk.holes, into=self.bk_block.taps)
        yield screw_fits(M6, 35 * mm, through=self.bf.holes, into=self.bf_block.taps)
        nuts = list(self.block_nuts) + list(self.block_nuts_b)
        yield screw_fits(M5, 12 * mm, through=self.bk_block.screws,
                         into=[nuts[0].thread, nuts[1].thread, nuts[4].thread, nuts[5].thread])
        yield screw_fits(M5, 12 * mm, through=self.bf_block.screws,
                         into=[nuts[2].thread, nuts[3].thread, nuts[6].thread, nuts[7].thread])
        for br, nut in ((self.br_l, self.br_nut_l), (self.br_r, self.br_nut_r)):
            yield screw_fits(M5, 10 * mm, through=br.holes_a, into=nut.thread)
            yield reach(br.holes_a, tool=ball_key())   # the right one's straight key meets the coupler
        yield screw_fits(M5, 10 * mm, through=self.br_r.holes_b, into=self.mplate.beam_tap)
        yield reach(self.br_r.holes_b, tool=ball_key())   # a straight key meets the BK10
        yield reach(self.bk_block.screws)
        yield reach(self.bf_block.screws)


class WeakUpright(Part):
    """The left upright, as parts/router.py's but 6mm taller (the beam's top) and with no screws into the beam's end:
    an M5 tap on its inner face for the beam's bracket's leg b, four M5 taps on its outside for the foot brackets."""

    process = "cnc"
    material = "aluminium_6061"
    x: Length = -250 * mm
    height: Length = 348.5 * mm

    def build(self):
        self.body = Box(15 * mm, 160 * mm, self.height).at(self.x + 7.5 * mm, 180 * mm, 0 * mm)
        self.face = Datum.frame(at=(self.x, 0 * mm, 0 * mm), normal="-x")
        self.inner = Datum.frame(at=(self.x + 15 * mm, 0 * mm, 0 * mm), normal="+x")
        # the bracket's leg b hole: X frame (y 26, z -10) is the machine's (y X_Y + 10, z X_Z + 26)
        self.beam_tap = Holes(hole.tapped(M5), 12 * mm, at=[xyz(y=X_Y - BR_SLOT_Z, z=X_Z + BEAM_Y - 20 * mm - LEG)]
                              ).through(self.inner)
        for tag, y in zip("ab", BRACKET_Y):
            setattr(self, f"bracket_taps_{tag}", Holes(hole.tapped(M5), 12 * mm,
                                                      at=[xyz(y=y + 12 * mm, z=24 * mm), xyz(y=y - 12 * mm, z=24 * mm)]
                                                      ).through(self.face))


class WeakRouter(Router):
    """parts/router.py's machine with WeakX (one 4040 on single brackets, one X rail) and WeakZ (one Z rail)."""

    def build(self):
        self.base = Base()
        self.feet = Foot("NEWPORT_M_SA2_FT_70").at_each([Pose(x, y, -12 * mm) for x, y in FEET])
        self.y = YStage(pos=self.y_pos).at(0 * mm, 0 * mm, Y_Z, turn=90 * deg)
        self.x = WeakX(z_pos=self.z_pos, pos=self.x_pos, end_mill=self.end_mill).at(0 * mm, X_Y, X_Z, axis="-y")
        self.left = WeakUpright(x=UP_L, height=X_Z + BEAM_Y + 20 * mm)
        self.brackets_l = FootBracket().at_each([Pose(UP_L, y, 0 * mm, 180 * deg) for y in BRACKET_Y])
        self.brackets_r = FootBracket().at_each([Pose(UP_R, y, 0 * mm) for y in BRACKET_Y])
        self.tray = ControllerTray().at(*TRAY_AT, 0 * mm, turn=90 * deg)
        self.board = Board(spec=CONTROLLER)
        joint(self.tray.standoffs, self.board.mounting, turn=0 * deg)

    def checks(self):
        """parts/router.py's checks less the left upright's four M5 into the beam's end, plus the left bracket's leg b
        into the upright."""
        x, y, z = self.x.travel, self.y.travel, self.x.ztravel
        yield mech.turns(self, [x, y, z], allow=[(self.x.cutter, self.y.spoil, 2 * mm)])
        area = (xyz(x=-150 * mm, y=self.y_pos - 150 * mm, z=SPOIL_TOP),
                xyz(x=150 * mm, y=self.y_pos + 150 * mm, z=SPOIL_TOP))
        yield mech.covers(self.x.cutter.tip, area, by=[x, y, z], on=self.y.spoil)
        yield feet_ok(self)
        yield screw_fits(M5, 10 * mm, through=self.x.br_l.holes_b, into=self.left.beam_tap)
        yield reach(self.x.br_l.holes_b, tool=ball_key())   # a straight key meets the BF10
        for i, tag in enumerate("ab"):
            left, right = self.brackets_l[i], self.brackets_r[i]
            yield screw_fits(M5, 10 * mm, through=left.across, into=getattr(self.left, f"bracket_taps_{tag}"))
            yield screw_fits(M5, 10 * mm, through=right.across, into=getattr(self.x.mplate, f"bracket_taps_{tag}"))
            yield screw_fits(M5, 12 * mm, through=left.down, into=getattr(self.base, f"bracket_taps_l{i}"))
            yield screw_fits(M5, 12 * mm, through=right.down, into=getattr(self.base, f"bracket_taps_r{i}"))
            for bracket in (left, right):
                yield reach(bracket.across)
                yield reach(bracket.down)
        yield screw_fits(M4, 8 * mm, through=self.tray.screws, into=self.base.tray_taps)
        yield reach(self.tray.screws, tool=ball_key())
        yield screw_fits(M3, 8 * mm, through=self.board.mounting_holes, into=self.tray.inserts)
        yield reach(self.board.mounting_holes)
        yield screw_fits(M5, 12 * mm, through=self.y.bed.mount_taps, into=self.base.y_taps)
        yield reach(self.y.bed.mount_taps, at=any_of([self.y.travel.to(-150 * mm), self.y.travel.to(150 * mm)]))


__main_part__ = WeakRouter

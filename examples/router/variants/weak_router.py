"""R2 (spec §9): a deliberately weak router, `Router`'s machine with the stiffness taken out where hobby routers lose it,
for `tip_ok` to fail and for its design moves to be compared, whole designs against it (`TwoZRails`, the strong router),
not one move at a time. The gantry's beam is one Misumi HFS5-4040 on a single HBLFSN5 bracket at each upright and
nothing else (a single bracket in the beam's torsion: a friction pivot; R2 fix G1: its right end was screwed end-on to
X's motor plate too, by two of MotorPlate's M5 lining up with the 4040's end taps: `WeakMotorPlate` has none); X runs on
one MGN12 rail on the beam's front face (an HNTT5-3 under each rail hole: a 4040's face takes one MGN12H, 27mm wide, not
two on its 20mm-apart slots); Z runs on one MGN12 rail. It has no cables, clips or chain mounts (the strong router's).
It is weak in stiffness, not in its fasteners: its stages' screws are the router's (R2 fix F's lengths, each engaging
2·d; Z's bed's M5x16 allowed as the router's are), its blocks' and brackets' taps run through. Its own checks are its
tip's and its left bracket's screw: `tip_ok`, the router's wood check (20N against 0.1mm, the Onsrud read at its cut's
peak at the router's feed), fails even at its stiff end along every axis: X 205µm (its first mode 6.28Hz, Dunkerley 5.27
to Rayleigh 13.8), Y 645µm (6.98Hz, 5.7 to 7.33), Z 241µm (6.98Hz, 5.7 to 6.99). The two single brackets come first
along Y and Z (each a friction pivot about its leg's screw, a placeholder: a second bracket, a joining plate, or a
brace), then their T-nut joints and the beam's torsion (It the warping solve on Misumi's traced outline, banded to a
typical 0.1·I: its closed joint cells untested) and X's single rail's roll; along X the spindle's nose (read from its
shaft, fab gaps 2026-11-08) and then the feet's joints (R3: the base a plate superelement, its stiff end where it is
screwed, no longer R2's x0.284 plate band). At the soft end, both pivots free, the beam rolls on them: Y's and Z's soft
ends are a mechanism. The design moves replace rotations with axial paths: `TwoZRails` (Z back on two rails) lowers the
band a little (X 195µm, Y 631µm); the strong router's closed U beam on two rails between plate uprights screwed face to
face (`parts/router.py`) is the move that counts (Y 74.7 to 484µm, a straddle the spindle's nose and the cutter decide).
First built in the feasibility study (its 192 lines, 90 of them copies of `Stage` and `Router`, here the `OneRail` mixin
and `WeakRouter.build`).

The beam sits over the screw, so X's drive keeps lib/stage.py's geometry (the screw 17mm behind the rails' plane, the
BK10 and BF10 39mm behind it, the nut's boss under the plate): the beam's section is centred 56mm over the screw (its
front face's lower slot at y 46, X's old rail_y), and each support stands on a machined block bolted to the beam's back
slots (four M5 into HNTT5-5): a BK10's 46mm hole pitch fits no pair of 20-series slots. The blocks are short, so they
add nothing to the beam's torsion. The beam's top is 6mm over the old bed's, so the left upright is 6mm taller and
X's chain lies on the beam's top.

    aicad build variants/weak_router.py --only tip_ok

It lives outside parts/: `aicad test` builds parts/, and this one fails by design."""
from aicad import *
from aicad import hole
from aicad.kits import cnc, mech
from aicad.kits.mech import MGN12, BallNut, BallScrew, Carriage, Coupler, EndSupport, Nema, Rail, screw_data
from aicad.kits.cnc import Board, Bracket, Extrusion, TNut
from aicad.parts import Foot

from lib.router_parts import BRACKET_Y, CHAIN_SPEC, CONTROLLER, ControllerTray, FootBracket
from lib.stage import COUPLER_TURN, DEPTH, TOP, TRENCH_DEPTH, MotorPlate, tap
from parts.router import (BURR, FEET, TRAY_AT, UP_L, UP_R, WOOD_TIP, X_Y, X_Z, Y_Z, Base, Router, XStage, YStage,
                          ZStage, tip_cut)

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

    def bed_checks(self):  # Stage's screws (R2 fix F's lengths: each engages 2·d)
        yield screw_fits(M6, 40 * mm, through=self.bk.holes, into=self.bed.bk_taps)
        yield screw_fits(M6, 40 * mm, through=self.bf.holes, into=self.bed.bf_taps)
        yield screw_fits(M5, 20 * mm, through=self.mplate.bed_screws, into=self.bed.end_taps)
        yield reach(self.mplate.bed_screws)

    def checks(self):
        yield mech.drives_ok(self.motor, self.slide, via=self.pair, accel=self.accel, speed=self.speed, supply=48,
                          force=self.cut, counter=self.counter)
        yield mech.turns_ok(self, self.slide)
        yield from self.rail_checks()
        for i in (2, 3):
            yield screw_fits(M3, 12 * mm, through=getattr(self.plate, f"cscrews{i}"), into=self.carriages[i - 2].taps)
        yield screw_fits(M4, 20 * mm, through=self.nut.holes, into=self.plate.flange_taps)
        yield from self.bed_checks()
        yield screw_fits(M4, 16 * mm, through=self.motor.screw_holes, into=self.mplate.motor_taps)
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


class ZOnTwoRails(ZStage):
    """The first move: Z back on its two rails (the strong router's Z)."""


class SupportBlock(Part):
    """A BK10's block (6061, 40 along the screw, 12 behind the beam): its front face against the beam's back face (X
    frame z -40), a 1mm pad under the support (its base at z -39, as lib/stage.py's trench floor), the support's four
    M6 taps through the pad and the slab (13mm: an M6x40 engages 12.5mm, 2·d), four M5 counterbored from the back into
    T-nuts in the beam's back slots (y 46, 66). `at_x` the support's centre; `BfBlock` a BF10's (two taps, 46
    across)."""

    process = "cnc"
    material = "aluminium_6061"
    at_x: Length = 0 * mm
    four = True                 # a BK10's four holes (46 x 13), else a BF10's two

    def build(self):
        x = self.at_x
        self.slab = Box(40 * mm, 108 * mm, 12 * mm).at(x, 22 * mm, -52 * mm)       # y -32 to 76, z -52 to -40
        self.pad = Box(40 * mm, 64 * mm, 1 * mm).at(x, 0 * mm, -40 * mm)           # y -32 to 32, z -40 to -39
        self.base = Datum.frame(at=(x, 0 * mm, -39 * mm), normal="+z")
        along = [-BK.pitch_along / 2, BK.pitch_along / 2] if self.four else [0 * mm]
        self.taps = Holes(hole.tapped(M6), at=[xyz(x=x + a, y=sy * BK.pitch / 2) for a in along
                                               for sy in (-1, 1)]).through(self.base)
        self.back = Datum.frame(at=(x, 0 * mm, -52 * mm), normal="-z")
        self.screws = Holes(hole.clearance(M5, seat="counterbore"),
                            at=[xyz(x=x + dx, y=y) for dx in (-10 * mm, 10 * mm) for y in (BEAM_Y - 10 * mm,
                                                                                         BEAM_Y + 10 * mm)]
                            ).through(self.back)


class BfBlock(SupportBlock):
    """A BF10's block: two M6 taps, 46 across."""

    four = False


class WeakMotorPlate(MotorPlate):
    """X's motor plate (the right upright), 6mm taller for the beam, an M5 tap through it for the beam's bracket's leg
    b (X frame y 26, z -10), and no screws into the beam's end (`end_screws`: R2 fix G1, T8 I1): the beam's right end
    hangs on its one bracket, as its left does. MotorPlate's four M5 into a bed's end were inherited, and two of them
    lined up with the 4040's end taps, screwing the beam to the plate."""

    end_screws = False

    def build(self):
        super().build()
        self.inner = Datum.frame(at=(self.x1, 0 * mm, 0 * mm), normal="-x")
        self.beam_tap = Holes(hole.tapped(M5), at=[xyz(y=BEAM_Y - 20 * mm - LEG, z=BR_SLOT_Z)]).through(self.inner)


class WeakX(OneRail, XStage):
    """X on one HFS5-4040 (its axis at y 56, z -20 in X's frame, from the left upright to the motor plate), one MGN12
    on its front face's lower slot (rail_y 46), the BK10 and BF10 on blocks behind it, a single HBLFSN5 under each end
    of the beam (leg a on its bottom face's front slot, leg b on the upright's inner face). `z_rails` Z's rails."""

    z_rails = 1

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
        self.bk_block = SupportBlock(at_x=lay["x_bk"])
        self.bf_block = BfBlock(at_x=lay["x_bf"])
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
        z = ZOnTwoRails if self.z_rails == 2 else WeakZ
        self.z = z(pos=self.z_pos, end_mill=self.end_mill).at(self.pos, 0 * mm, TOP + DEPTH, turn=90 * deg)
        self.allow("short-engagement", on=self.plate, reason="Z's bed's four M5x16 engage 9.5mm (1.9·d) in the 12mm "
                   "plate, the most a stock length gives under the bed's 6.5mm of floor: an M5x20 would come 1.5mm out "
                   f"of the plate's back face, {BURR}")
        self.chain = cnc.DragChain(CHAIN_SPEC, stroke=self.stroke, position=self.pos, tray=self.bed).at(
            0 * mm, BEAM_Y + 20 * mm, -20 * mm, axis="+y")

    def extra_carried(self):
        return [self.z]

    def extra_ports(self):
        for name in ("z", "chain", "br_l"):
            self.port(name, getattr(self, name))
        self.port("ztravel", self.z.travel)
        self.port("cutter", self.z.cutter)
        self.port("spindle", self.z.spindle)

    def extra_checks(self):
        # R2 fix G1: the router's M5x16 (was the feasibility study's M5x12: 5.5mm, 1.1·d), allowed here, where they are
        # driven, as XStage allows its own (fix F2): this variant is weak in stiffness, not in its screws
        yield screw_fits(M5, 16 * mm, through=self.z.bed.mount_taps, into=self.plate.z_taps)

    def rail_checks(self):
        yield screw_fits(M3, 8 * mm, through=self.rails[0].holes, into=self.rail_nuts)

    def bed_checks(self):
        yield screw_fits(M6, 40 * mm, through=self.bk.holes, into=self.bk_block.taps)
        yield screw_fits(M6, 40 * mm, through=self.bf.holes, into=self.bf_block.taps)
        nuts = list(self.block_nuts) + list(self.block_nuts_b)
        yield screw_fits(M5, 12 * mm, through=self.bk_block.screws,
                         into=[nuts[0].thread, nuts[1].thread, nuts[4].thread, nuts[5].thread])
        yield screw_fits(M5, 12 * mm, through=self.bf_block.screws,
                         into=[nuts[2].thread, nuts[3].thread, nuts[6].thread, nuts[7].thread])
        for br, nut in ((self.br_l, self.br_nut_l), (self.br_r, self.br_nut_r)):
            yield screw_fits(M5, 10 * mm, through=br.holes_a, into=nut.thread)
            yield reach(br.holes_a, tool=ball_key())   # the right one's straight key meets the coupler
        yield screw_fits(M5, 16 * mm, through=self.br_r.holes_b, into=self.mplate.beam_tap)  # 2·d, tapped through
        yield reach(self.br_r.holes_b, tool=ball_key())   # a straight key meets the BK10
        yield reach(self.bk_block.screws)
        yield reach(self.bf_block.screws)


class WeakXTwoZ(WeakX):
    """WeakX carrying a Z on two rails (the first design move)."""

    z_rails = 2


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
        self.beam_tap = Holes(hole.tapped(M5), at=[xyz(y=X_Y - BR_SLOT_Z, z=X_Z + BEAM_Y - 20 * mm - LEG)]
                              ).through(self.inner)
        for tag, y in zip("ab", BRACKET_Y):  # tapped through, as the router's Upright (R2 fix F)
            setattr(self, f"bracket_taps_{tag}", Holes(hole.tapped(M5),
                                                      at=[xyz(y=y + 12 * mm, z=24 * mm), xyz(y=y - 12 * mm, z=24 * mm)]
                                                      ).through(self.face))


class WeakRouter(Router):
    """parts/router.py's machine with WeakX (one 4040 on single brackets, one X rail) and WeakZ (one Z rail); its
    checks are the tip's, the router's wood check, and its left bracket's leg into the left upright."""

    z_rails = 1

    def build(self):
        self.base = Base()  # its holes drilled under the parts on it, as the router's (matched holes)
        self.feet = Foot("NEWPORT_M_SA2_FT_70").at_each([Pose(x, y, -12 * mm) for x, y in FEET])
        drill(self.base, "foot_taps", *tap(M6, 10 * mm), under=[f.base for f in self.feet])
        self.y = YStage(pos=self.y_pos).at(0 * mm, 0 * mm, Y_Z, turn=90 * deg)
        drill(self.base, "y_taps", hole.tapped(M5), under=self.y.bed.mount_taps)
        x = WeakXTwoZ if self.z_rails == 2 else WeakX
        self.x = x(z_pos=self.z_pos, pos=self.x_pos, end_mill=self.end_mill).at(0 * mm, X_Y, X_Z, axis="-y")
        self.left = WeakUpright(x=UP_L, height=X_Z + BEAM_Y + 20 * mm)
        self.brackets_l = FootBracket().at_each([Pose(UP_L, y, 0 * mm, 180 * deg) for y in BRACKET_Y])
        self.brackets_r = FootBracket().at_each([Pose(UP_R, y, 0 * mm) for y in BRACKET_Y])
        for tag, brackets in (("r", self.brackets_r), ("l", self.brackets_l)):
            for i, bracket in enumerate(brackets):
                drill(self.base, f"bracket_taps_{tag}{i}", *tap(M5, 10 * mm), under=bracket.down)
        self.tray = ControllerTray().at(*TRAY_AT, 0 * mm, turn=90 * deg)
        drill(self.base, "tray_taps", hole.tapped(M4), under=self.tray.screws)
        self.board = Board(spec=CONTROLLER)
        joint(self.tray.standoffs, self.board.mounting, turn=0 * deg)

    def checks(self):
        x, y, z = self.x.travel, self.y.travel, self.x.ztravel
        # the router's wood check (R2 fix G1): its 20N, its cutter read at its cut's peak at the router's feed
        yield cnc.tip_ok(self.x.cutter.tip, self.y.spoil, load=WOOD_TIP, within=0.1 * mm, by=[x, y, z],
                          cut=tip_cut(self.end_mill, "hardwood", self.fz, self.x.spindle))
        # the left bracket's leg b into the left upright (the right one's is WeakX's)
        yield screw_fits(M5, 16 * mm, through=self.x.br_l.holes_b, into=self.left.beam_tap)
        yield reach(self.x.br_l.holes_b, tool=ball_key())


class TwoZRails(WeakRouter):
    """The first move: Z on two rails."""

    z_rails = 2


__main_part__ = WeakRouter

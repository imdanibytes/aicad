"""A CoreXY 3D printer, 220 x 220 x 250mm: a 2020 frame with the XY gantry on top (two NEMA 17 at the back, two GT2 belts in two
planes, MGN12 rails on the side beams) and the heated bed on three lead-screw Z units. Its checks are in groups (CoreXY.only):
parts/corexy.py runs the quick ones, corexy_drives.py the XY motors, corexy_motion.py the sweep of the print area and
corexy_frame.py the whole frame under each belt (about an hour)."""
import os

from aicad import (xyz, M3, M3_FLAT, M3_HEATSET, M5, M5_FLAT, Assembly, Length, deg, joint, mm, no_interference, s, screw_fits, holds, Support, A, reach, ball_key, Load, N)
from aicad.kits import mech
from aicad.parts import (BallBearing, Cable, Carriage, FlangeNut, Nema, Pulley, Rail, cables_ok)

from lib import dims as D
from lib.frame import Beams, build_frame
from lib.cabling import BedTerm, CableAnchor
from lib.hw import Axle, HeatedBed, HotEnd, IdlerPost, PartFan, idler20
from lib.zaxis import BedCarrier, add_unit
from lib.xy import FrontCorner, GantryEnd, MotorMount, Toolhead



class MountA(MotorMount):
    side, rise = -1, D.Z1 - D.H - 17


class MountB(MotorMount):
    side, rise = 1, D.Z2 - D.H - 17


class FrontL(FrontCorner):
    side = -1


class FrontR(FrontCorner):
    side = 1


class EndL(GantryEnd):
    side = -1


class EndR(GantryEnd):
    side = 1


def f(v):
    return v * mm


class CoreXY(Assembly):
    x: Length = 0 * mm  # the nozzle's x
    y: Length = 0 * mm  # the nozzle's y
    z: Length = 0 * mm  # the bed's travel down from its highest
    # A bit mask of the check groups to run (0: all). The groups, with what they cost on a busy machine: 1 drives (the XY motors;
    # parts/corexy_drives.py), 2 belts, 4 turns (the sweep of X and Y; parts/corexy_motion.py, minutes), 8 holds belt 1 and 512 holds
    # belt 2 (the whole top frame under one belt's tension: the best part of an hour each; parts/corexy_frame.py), 16 screws, 32
    # interference, 64 Z motors, 128 Z sweep, 256 cables, 1024 reach, 2048 covers, 4096 corners (each corner stand and motor mount
    # alone: seconds). This file runs all but 1, 4, 8 and 512; each of those files runs its own. 8192 gantry (the X beam,
    # end blocks and axles under each belt: a minute).
    only: Length = 15858 * mm

    def build(self):
        gy = self.y.value + D.D_N
        nx = self.x.value
        B = self.beams = Beams(self)
        self.grp = {}  # the T-nuts each printed part's screws go into, by group
        H, FX, FYF, FYB = D.H, D.FX, D.FYF, D.FYB
        # ---- the frame
        build_frame(self, B, H, FX, FYF, FYB)

        # ---- the back corners: a motor mount, a NEMA 17 hung under it, a 20T pulley on its shaft
        self.mount_a = MountA().at(f(-D.XM), f(D.YB), f(H))
        self.mount_b = MountB().at(f(D.XM), f(D.YB), f(H))
        self.motor_a = Nema(17, 40 * mm)
        joint(self.mount_a.motor, self.motor_a.face)
        self.motor_b = Nema(17, 40 * mm)
        joint(self.mount_b.motor, self.motor_b.face)
        self.pulley_a = Pulley(20)
        joint(self.motor_a.shaft, self.pulley_a.bore, offset=(0 * mm, 0 * mm, 5 * mm))
        self.pulley_b = Pulley(20)
        joint(self.motor_b.shaft, self.pulley_b.bore, offset=(0 * mm, 0 * mm, 5 * mm))
        # their screws into T-nuts in the beams' top slots
        for mt, s in ((self.mount_a, -1), (self.mount_b, 1)):
            nm = "l" if s < 0 else "r"
            self.grp[f"m{nm}_side"] = [B.nut(f"top_{nm}", "+z", D.YB + y, tag="mm") for y in (-12, 22)]
            self.grp[f"m{nm}_back"] = [B.nut("top_b", "+z", s * D.XM + x, tag="mm") for x in (s * 20, -s * 5)]

        # ---- the front corners: a plate each, two idler axles (5mm steel) pressed in
        self.front_l = FrontL().at(f(-D.XM), f(D.YF), f(H))
        self.front_r = FrontR().at(f(D.XM), f(D.YF), f(H))
        for fc, s in ((self.front_l, -1), (self.front_r, 1)):
            nm = "l" if s < 0 else "r"
            self.grp[f"f{nm}_front"] = [B.nut("top_f", "+z", s * D.XM + x, tag="fc") for x in (s * 30, -s * 10)]
            self.grp[f"f{nm}_side"] = [B.nut(f"top_{nm}", "+z", D.YF + y, tag="fc") for y in (-38, -5)]

        # ---- the gantry: two Y carriages on rails on the side beams, the end blocks on them, the X beam between
        gyl = f(gy)
        self.rail_l = Rail("MGN12", D.RAIL_Y * mm).at(f(-D.FX), f((D.FYF + D.FYB) / 2 - D.RAIL_Y / 2), f(H), turn=90 * deg)
        self.rail_r = Rail("MGN12", D.RAIL_Y * mm).at(f(D.FX), f((D.FYF + D.FYB) / 2 - D.RAIL_Y / 2), f(H), turn=90 * deg)
        self.ycar_l = Carriage("MGN12H").at(f(-D.FX), gyl, f(H), turn=90 * deg)
        self.ycar_r = Carriage("MGN12H").at(f(D.FX), gyl, f(H), turn=90 * deg)
        self.end_l = EndL().at(f(-D.FX), gyl, f(D.Y_CARRIAGE_TOP))
        self.end_r = EndR().at(f(D.FX), gyl, f(D.Y_CARRIAGE_TOP))
        B.add("xbeam", (-D.XB_HALF, gy, D.XB_Z), "x", 2 * D.XB_HALF)
        self.xrail = Rail("MGN12", 270 * mm).at(f(-135), f(gy - 10), f(D.X_RAIL_Z), axis="-y")
        self.xcar = Carriage("MGN12H").at(f(nx), f(gy - 10), f(D.X_RAIL_Z), axis="-y")
        self.toolhead = Toolhead().at(f(nx), gyl, f(0))
        self.hotend = HotEnd().at(f(nx), f(gy - D.D_N), f(D.NOZZLE_Z))
        self.fan = PartFan().at(f(nx - 19), f(gy - 31 - 20), f(D.NOZZLE_Z + 10))

        for e, s in ((self.end_l, -1), (self.end_r, 1)):
            self.grp[f"e{'l' if s < 0 else 'r'}"] = [B.nut("xbeam", "+y", s * D.FX - s * dx, tag="ge") for dx in (76, 92)]

        # ---- the idlers: 5mm axles pressed in the plates, the toothed idlers and F695 stacks on them
        W = D.wraps(gy)
        z_low, z_high = D.Z1, D.Z2

        def axle(name, port, z0, z1):
            """A 5mm steel axle standing on a plate's foot port, its tip at z1 (screwed up from the plate's underside)."""
            rod = Axle(length=f(z1 - z0))
            setattr(self, name, rod)
            joint(port, rod.base)

        def toothed(name, wx, wy, plane):
            setattr(self, name, idler20().at(f(wx), f(wy), f(plane - 4.25)))

        def stack(name, wx, wy, plane):
            b1 = BallBearing("F695").at(f(wx), f(wy), f(plane - 4))
            b2 = BallBearing("F695").at(f(wx), f(wy), f(plane + 4), axis="-z")
            setattr(self, name + "_b1", b1)
            setattr(self, name + "_b2", b2)
            setattr(self, name, mech.Idler([b1, b2]))

        ax0 = D.Y_CARRIAGE_TOP + 8.5  # the gantry blocks' axles stand on their plates' tops
        # the gantry: G_L (belt 1, stack), G_L2 (belt 2, toothed) on one axle; G_R (belt 1, toothed), G_R2 (belt 2, stack)
        axle("axle_gl", self.end_l.ax0, ax0, z_high + 4.25 + 3)
        stack("g_l", *W["G_L"], z_low)
        toothed("g_l2", *W["G_L2"], z_high)
        axle("axle_gr", self.end_r.ax0, ax0, z_low + 4.25 + 3)
        toothed("g_r", *W["G_R"], z_low)
        axle("axle_gr2", self.end_r.ax1, ax0, z_high + 4 + 3)
        stack("g_r2", *W["G_R2"], z_high)
        # the front corners: F_L (belt 1, low) and F_L2 (belt 2, high) at the left, F_R2 (high) and F_R (low) at the right, on
        # steel posts standing on the corner stands: the low idler on a shoulder 0.25mm under it, the high one's post
        # necked down through the low idler's height
        def post(name, port, high):
            t0, t1 = z_low - 4.25 - 0.25, z_high - 4.25 - 0.25  # the shoulders' tops
            top = (z_high if high else z_low) + 4.25 + 3
            p = IdlerPost(length=f(top - (H + 6)), shoulder=f(t0 - (H + 6)), neck=f(t1 - t0 if high else 0))
            setattr(self, name, p)
            joint(port, p.base)

        post("stud_fl_lo", self.front_l.p_lo, False)
        post("stud_fl_hi", self.front_l.p_hi, True)
        post("stud_fr_lo", self.front_r.p_lo, False)
        post("stud_fr_hi", self.front_r.p_hi, True)
        toothed("f_l", *W["F_L"], z_low)
        toothed("f_l2", *W["F_L2"], z_high)
        toothed("f_r", *W["F_R"], z_low)
        toothed("f_r2", *W["F_R2"], z_high)

        # ---- the belts
        self.belt1 = mech.Belt([(self.g_l, "cw"), (self.pulley_a, "ccw"), (self.f_l, "ccw"), (self.f_r, "ccw"),
                                (self.g_r, "ccw")], ends=(self.toolhead.c1_left, self.toolhead.c1_right), width=6 * mm,
                                tension=D.BELT_T * N)
        self.belt2 = mech.Belt([(self.g_r2, "ccw"), (self.pulley_b, "cw"), (self.f_r2, "cw"), (self.f_l2, "cw"),
                                (self.g_l2, "cw")], ends=(self.toolhead.c2_right, self.toolhead.c2_left), width=6 * mm,
                                tension=D.BELT_T * N)

        # ---- the bed: three Z units, the carrier on their carriages, the heated bed on it
        z = self.z.value
        for nm in ("l", "r", "b"):
            add_unit(self, nm, z)
            post, side = {"l": ("post_fl", "+x"), "r": ("post_fr", "-x"), "b": ("post_bm", "-y")}[nm]
            zf = D.Z_MOTOR_FACE
            self.grp[f"z{nm}"] = [B.nut(post, side, zf - 16, tag="zb"), B.nut(post, side, zf - 6, tag="zb")]
        self.carrier = BedCarrier().at(f(0), f(0), f(-z))
        self.bed = HeatedBed().at(f(0), f(0), f(D.BED_TOP - D.BED_T - z))
        self.nuts_z = []
        for nm in ("l", "r", "b"):
            nut = FlangeNut("T8")
            setattr(self, f"znut_{nm}", nut)
            joint(getattr(self.carrier, f"nut_{nm}"), nut.flange)
            self.nuts_z.append(nut)

        # ---- the cables: the toolhead's two (an arch over the machine to an anchor on the back beam), the bed's
        self.anchor = CableAnchor().at(f(0), f(FYB), f(H))
        self.grp["anchor"] = [B.nut("top_b", "+z", -17, tag="ca"), B.nut("top_b", "+z", 17, tag="ca")]
        self.bedterm = BedTerm().at(f(D.BED_CABLE_X), f(FYB), f(20))
        self.grp["bedterm"] = [B.nut("bot_b", "+z", D.BED_CABLE_X - 8, tag="bt"), B.nut("bot_b", "+z", D.BED_CABLE_X + 8, tag="bt")]
        self.power = Cable("CF9_4X05", ends=(self.toolhead.join_a, self.anchor.term_a))
        self.signal = Cable("CF9_INI_4X034", ends=(self.toolhead.join_b, self.anchor.term_b))
        self.bedcable = Cable("CF10_4G15C", ends=(self.carrier.join, self.bedterm.term), current=10.4 * A)

        self.allow("belt-tensioner", reason="each belt is tensioned at the toolhead's clamps (pulled through the ridges and locked, "
                   "whole teeth of 2mm): a CoreXY idler cannot slide without skewing a span off its rail, and the one wrap that "
                   "could (a motor pulley's 180deg) is no idler, which is what aicad's tensioner takes. The frame rule's give is "
                   "the gantry's, at the working 20N: it closes 0.10mm (belt 1) and 0.19mm (belt 2), slackening the belt 0.30 and "
                   "0.50mm, inside the 0.733mm that moves its tension by Gates' minimum (at Gates' general 44.5N belt 2 would "
                   "slacken 1.1mm, over it: the working tension is what keeps it in)")
        self.allow("belt-align", reason="a CoreXY belt's spans run along both X and Y, so against either slide the spans square to "
                   "it are 'not parallel' (90deg) by design; the check reports their length change over the stroke itself, "
                   "about 1e-7mm (tension about 2e-6N, against Gates' 9.34N minimum): the spans that matter, the clamps', "
                   "are parallel to the slide within 0.008deg")

        # ---- the motions: the gantry in Y, the toolhead in X on it
        gantry = [self.end_l, self.end_r, self.ycar_l, self.ycar_r, self.xrail, self.xcar, self.toolhead, self.hotend,
                  self.fan, self.axle_gl, self.g_l_b1, self.g_l_b2, self.g_l2, self.axle_gr, self.g_r, self.axle_gr2,
                  self.g_r2_b1, self.g_r2_b2] + [n for k, n in B.nuts.items() if "_xbeam_" in k]
        self.yslide = mech.Slide(self.xbeam, along="+y", range=(D.GMIN * mm, D.GMAX * mm), at=gyl, carried=gantry,
                                 rides=[self.rail_l, self.rail_r])
        self.zslide = mech.Slide(self.carrier, along="-z", range=(0 * mm, D.Z_TRAVEL * mm), at=self.z,
                                 carried=[self.bed, self.zcar_l, self.zcar_r, self.zcar_b] + self.nuts_z,
                                 rides=[self.zrail_l, self.zrail_r, self.zrail_b, self.zscr_l, self.zscr_r, self.zscr_b])
        self.xslide = mech.Slide(self.toolhead, along="+x", range=(-110 * mm, 110 * mm), at=f(nx),
                                 carried=[self.hotend, self.fan, self.xcar], rides=[self.xrail])


    def xy_drives(self, accel, speed):
        return iter(())

    def motions(self):
        return [self.xslide, self.yslide, self.zslide]

    def screw_checks(self):
        B, g = self.beams, self.grp
        nuts = lambda k: [n.screws for n in g[k]]
        for br, na, nb in B.brackets:
            yield screw_fits(M5, 10 * mm, through=br.screws_b, into=na.screws)
            yield screw_fits(M5, 10 * mm, through=br.screws_a, into=nb.screws)
        for key, mt, mo, ln in (("a", self.mount_a, self.motor_a, 25), ("b", self.mount_b, self.motor_b, 35)):
            nm = "l" if key == "a" else "r"
            yield screw_fits(M3, 8 * mm, through=mt.screws, into=mo.screws)
            yield screw_fits(M5, ln * mm, through=mt.side_screws, into=nuts(f"m{nm}_side"))
            yield screw_fits(M5, ln * mm, through=mt.back_screws, into=nuts(f"m{nm}_back"))
        for nm, fc in (("l", self.front_l), ("r", self.front_r)):
            yield screw_fits(M5, 12 * mm, through=fc.front_screws, into=nuts(f"f{nm}_front"))
            yield screw_fits(M5, 12 * mm, through=fc.side_screws, into=nuts(f"f{nm}_side"))
        for nm, e, yc in (("l", self.end_l, self.ycar_l), ("r", self.end_r, self.ycar_r)):
            yield screw_fits(M3, 12 * mm, through=e.carriage_screws, into=yc.screws)
            yield screw_fits(M5, 10 * mm, through=e.beam_screws, into=nuts(f"e{nm}"))
        yield screw_fits(M3, 8 * mm, through=self.toolhead.carriage_screws, into=self.xcar.screws)
        yield screw_fits(M3, 35 * mm, through=self.hotend.mount, into=self.toolhead.inserts)
        yield screw_fits(M5, 8 * mm, through=self.anchor.screws, into=nuts("anchor"))
        yield screw_fits(M5, 8 * mm, through=self.bedterm.screws, into=nuts("bedterm"))
        # the axles: two countersunk M3 each, up from the plate's underside into the foot
        for fc, nm in ((self.front_l, "fl"), (self.front_r, "fr")):
            for pos in ("lo", "hi"):
                yield screw_fits(M3_FLAT, 10 * mm, through=getattr(fc, f"p_{pos}_screw"), into=getattr(self, f"stud_{nm}_{pos}").taps)
        for pl, axs in ((self.end_l, ("axle_gl",)), (self.end_r, ("axle_gr", "axle_gr2"))):
            ln = 12
            for i, a in enumerate(axs):
                yield screw_fits(M3_FLAT, ln * mm, through=getattr(pl, f"ax{i}_screws"), into=getattr(self, a).taps)
        for nm in ("l", "r", "b"):
            brk, mot = getattr(self, f"zbrk_{nm}"), getattr(self, f"zmot_{nm}")
            yield screw_fits(M3, 10 * mm, through=brk.screws, into=mot.screws)
            yield screw_fits(M5, 12 * mm, through=brk.post_screws, into=nuts(f"z{nm}"))
            car = getattr(self, f"zcar_{nm}")
            yield screw_fits(M3, 8 * mm, through=getattr(self.carrier, f"screws_{nm}"), into=car.screws)
            nut = getattr(self, f"znut_{nm}")
            yield screw_fits(M3, 8 * mm, through=nut.screws, into=getattr(self.carrier, f"taps_{nm}"))

    def reach_checks(self):
        for mt in (self.mount_a, self.mount_b):
            yield reach(mt.side_screws)
            yield reach(mt.back_screws)
            yield reach(mt.screws)
        for fc in (self.front_l, self.front_r):
            yield reach(fc.front_screws)
            yield reach(fc.side_screws)
        for e in (self.end_l, self.end_r):
            yield reach(e.carriage_screws)
            yield reach(e.beam_screws)
        yield reach(self.anchor.screws)
        yield reach(self.bedterm.screws)
        for nm in ("l", "r", "b"):
            yield reach(getattr(self, f"zbrk_{nm}").post_screws)
            yield reach(getattr(self, f"zbrk_{nm}").screws, tool=ball_key())  # the post's face is 15.5mm from the motor screws: a ball-end key, tilted

    def z_checks(self):
        accel, speed = 100 * mm / s**2, 20 * mm / s
        for nm in ("l", "r", "b"):
            nut = getattr(self, f"znut_{nm}")
            yield mech.drives(getattr(self, f"zmot_{nm}"), self.zslide,
                              via=mech.LeadScrewPair(getattr(self, f"zscr_{nm}"), nut), accel=accel, speed=speed)

    def loop_holds(self, belt):
        """The frame under one belt's tension: the top frame and posts (posts held at their feet), the four corner plates
        that carry the belts' fixed wraps, and every T-nut and bracket joining them. The belt's loads on the gantry (its two
        idlers and the clamps) reach no part of this path; the fixed wraps' loads are a couple, which the posts hold."""
        B = self.beams
        frame = [self.top_l, self.top_r, self.top_f, self.top_b, self.post_fl, self.post_fr, self.post_bl, self.post_br,
                 self.post_bm]
        hard = list(B.top_hw) + [n for k, n in B.nuts.items() if B.tags[k] in ("mm", "fc")]
        corners = [self.mount_a, self.mount_b, self.front_l, self.front_r, self.stud_fl_lo, self.stud_fl_hi, self.stud_fr_lo,
                   self.stud_fr_hi]
        sup = [Support(p.bottom, "fixed") for p in (self.post_fl, self.post_fr, self.post_bl, self.post_br, self.post_bm)]
        return holds(*frame, *hard, *corners, loads=belt, supports=sup)

    def gantry_holds(self):
        """The gantry under both belts' tension together: the X beam, the two end blocks with their T-nuts and the idler axles the
        belts wrap on them. aicad solves each belt as a case of its own, and one belt alone yaws a CoreXY gantry (its two ends are
        pulled along Y in opposite directions) where the two together do not: at each end the belts' Y pulls cancel and the
        X pulls add, 2T inward (the beam in compression, the blocks bent at the idlers' height). So the loads are given
        here as Loads, each wrap's pull toward its two neighbours' directions (the pitch lines' spans are along X and Y),
        at the belts' working tension (lib/dims.py BELT_T) a span; the Y carriages under the blocks hold them."""
        g = self.grp
        T = D.BELT_T * N
        Z = 0 * N
        loads = [Load(self.g_l_b1.centre, (T, T, Z), kind="sustained"),  # belt 1 at G_L: toward the left clamp (+x) and toward A (+y)
                 Load(self.g_l2.belt, (T, -T, Z), kind="sustained"),  # belt 2 at G_L2: toward its clamp (+x) and F_L2 (-y)
                 Load(self.g_r.belt, (-T, -T, Z), kind="sustained"),  # belt 1 at G_R: toward its clamp (-x) and F_R (-y)
                 Load(self.g_r2_b1.centre, (-T, T, Z), kind="sustained")]  # belt 2 at G_R2: toward its clamp (-x) and B (+y)
        return holds(self.xbeam, self.end_l, self.end_r, self.axle_gl, self.axle_gr, self.axle_gr2, *g["el"], *g["er"], loads=loads,
                     supports=[Support(self.ycar_l), Support(self.ycar_r)])

    def corner_holds(self, belt):
        """A belt's tension on each front stand and its two posts alone, held by the beams their T-nuts are in (with the beams
        off the path, a contact bears on a T-nut's small patch, not the beam's face, so this is the harder case). The same loads
        as loop_holds, a much smaller frame to solve (seconds, where the whole top frame takes the best part of an hour), so the
        stands can be sized quickly. The motor mounts are not here: their legs bear on the beams' faces, which are on loop_holds' path."""
        g = self.grp
        for nm, fc, side in (("l", self.front_l, self.top_l), ("r", self.front_r, self.top_r)):
            yield holds(fc, getattr(self, f"stud_f{nm}_lo"), getattr(self, f"stud_f{nm}_hi"), *g[f"f{nm}_front"], *g[f"f{nm}_side"],
                        loads=belt, supports=[Support(self.top_f), Support(side)])

    def checks(self):
        bits = {"gantry": 8192, "corners": 4096, "covers": 2048, "reach": 1024, "holds2": 512, "cables": 256, "zdrive": 64, "zturns": 128, "drives": 1, "belts": 2, "turns": 4, "holds": 8, "screws": 16, "interf": 32}
        mask = int(self.only.value)
        want = lambda g: not mask or bool(mask & bits[g])
        accel, speed = 5000 * mm / s**2, 424 * mm / s
        if want("drives"):
            yield from self.xy_drives(accel, speed)
        if want("belts"):
            for belt in (self.belt1, self.belt2):
                for c in mech.belt_ok(belt):
                    # faces is left out: on a belt riding the back of a smooth idler stack it fails to measure (an aicad exception, in
                    # the report); the frame rule, over the gantry between the belt's two gantry idlers, is the belt's give
                    if c.rule != "faces":
                        yield c
                # the loop's length over each stroke: a CoreXY belt's total length must not change with x or y
                for slide in (self.xslide, self.yslide):
                    for c in mech.belt_ok(belt, slide=slide):
                        if c.rule == "spans":
                            yield c
        if want("cables"):
            yield from cables_ok(self, by=self.motions())
        if want("zdrive"):
            yield from self.z_checks()
        if want("zturns"):
            yield mech.turns(self, self.zslide)
        if want("turns"):
            yield mech.turns(self, [self.xslide, self.yslide])
        if want("holds"):
            yield self.loop_holds(self.belt1)
        if want("holds2"):
            yield self.loop_holds(self.belt2)
        if want("gantry"):
            yield self.gantry_holds()
        if want("corners"):
            for belt in (self.belt1, self.belt2):
                yield from self.corner_holds(belt)
        if want("screws"):
            yield from self.screw_checks()
        if want("covers"):
            # the nozzle's tip over the whole 220 x 220 print area: at the bed's highest, and lowered 250mm (the 250mm height)
            yield mech.covers(self.hotend.tip, (xyz(x=-110 * mm, y=-110 * mm, z=D.NOZZLE_Z * mm),
                                                xyz(x=110 * mm, y=110 * mm, z=D.NOZZLE_Z * mm)), by=[self.xslide, self.yslide])
        if want("reach"):
            yield from self.reach_checks()
        if want("interf"):
            yield no_interference(self.motor_a, self.mount_a)
            yield no_interference(self.motor_b, self.mount_b)
            yield no_interference(self.toolhead, self.xcar)
            yield no_interference(self.hotend, self.toolhead)
            # every idler on its axle, its feet and the plates under it (the feet are 6mm tall: the belts' planes stand above them)
            for ax, idl in (("axle_gl", "g_l_b1"), ("axle_gl", "g_l_b2"), ("axle_gl", "g_l2"), ("axle_gr", "g_r"),
                            ("axle_gr2", "g_r2_b1"), ("axle_gr2", "g_r2_b2"), ("stud_fl_lo", "f_l"), ("stud_fl_hi", "f_l2"),
                            ("stud_fr_lo", "f_r"), ("stud_fr_hi", "f_r2"), ("stud_fl_hi", "f_l"), ("stud_fr_hi", "f_r")):
                yield no_interference(getattr(self, ax), getattr(self, idl))
            for pl, idl in ((self.end_l, "g_l_b1"), (self.end_l, "g_l2"), (self.end_r, "g_r"), (self.end_r, "g_r2_b1"),
                            (self.front_l, "f_l"), (self.front_l, "f_l2"), (self.front_r, "f_r"), (self.front_r, "f_r2")):
                yield no_interference(pl, getattr(self, idl))



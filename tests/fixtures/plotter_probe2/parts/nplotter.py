"""The probe's plotter with its two axes as sub-assemblies (A1 planning): the same parts, places and checks as
parts/plotter.py (the E1 after-probe's flat model, verbatim), the axes placed (Y turned 90deg) instead of mapped by
`Place`, every part a check names reached through the axis' exports."""
from aicad import (M2, M3, M3_FLAT, Angle, Assembly, Length, Pose, ball_key, deg, mm, no_interference, reach, s,
                   screw_fits)
from aicad.kits import mech, structure
from aicad.parts import Foot

from lib.controller import Controller
from lib.axis import PAPER_Z
from lib.naxis import NBedAxis, NPenAxis
from parts.plotter import BASE_T, CTL_X, CTL_Y, XO, YO, Base

ACCEL, SPEED = 2000 * mm / s**2, 200 * mm / s


class NPlotter(Assembly):
    x_travel: Length = 0 * mm
    y_travel: Length = 0 * mm
    lift: Angle = 0 * deg

    def build(self):
        self.base = Base()
        self.feet = Foot("SJ5003").at_each([Pose(x, y, -BASE_T) for x in (-245 * mm, 211 * mm)
                                            for y in (-270 * mm, 0 * mm, 266 * mm)])
        self.ctl = Controller(self, "ctl", CTL_X, CTL_Y)
        self.x = NPenAxis(pos=self.x_travel, lift=self.lift).at(XO, YO, PAPER_Z)
        self.y = NBedAxis(pos=self.y_travel).at(0 * mm, 0 * mm, 0 * mm, turn=90 * deg)
        self.allow("needs-fea", reason="an idler's mount is a solid block (L/d about 1): no beam to read, and the frame "
                                       "round it holds")

    def axis_checks(self, ax):
        x = ax.travel
        yield from mech.belt_ok(ax.belt, slide=x)
        yield mech.turns_ok(self, x)
        yield mech.drives_ok(ax.motor, x, via=ax.belt, accel=ACCEL, speed=SPEED)
        yield mech.sag_ok(ax.rods[0], x)
        yield mech.sag_ok(ax.rods[1], x)
        yield screw_fits(M3, 8 * mm, through=ax.bridge.screws, into=ax.motor.screw_holes)
        yield screw_fits(M3, 20 * mm, through=ax.mount.pull, into=ax.slider.nut)
        yield reach(ax.bridge.screws)
        yield reach(ax.mount.pull)
        yield reach([ax.pulley.grub_a, ax.pulley.grub_b])
        yield no_interference(ax.motor, ax.bridge)
        yield no_interference(ax.slider, ax.mount)

    def pen_checks(self, ax):
        yield mech.turns_ok(self, [ax.lift_swing, ax.pen_follower])
        yield mech.lifts_ok(ax.servo, ax.pen_follower)
        yield screw_fits(M2, 8 * mm, through=ax.servo.tab_holes, into=ax.carriage.servo_pilots)
        yield reach(ax.servo.tab_holes, at=ax.travel.to(0 * mm))
        yield reach([ax.sleeve.grub_a, ax.sleeve.grub_b], at=ax.travel.to(0 * mm))
        yield no_interference(ax.servo, ax.carriage)
        yield no_interference(ax.sleeve, ax.carriage)

    def bed_checks(self, ax):
        yield screw_fits(M3, 10 * mm, through=ax.deck.screws, into=ax.carriage.deck_inserts)
        away = ax.travel.to(120 * mm)
        yield reach(ax.deck.screws, at=away)
        yield reach(ax.bed.screws, at=away)
        yield no_interference(ax.deck, ax.carriage)
        yield screw_fits(M3_FLAT, 10 * mm, through=ax.bed.screws, into=ax.deck.corner_inserts)

    def checks(self):
        yield from self.ctl.checks()
        yield reach(self.ctl_case.base_screws)
        yield reach(self.ctl_lid.screws)
        yield from self.axis_checks(self.x)
        yield from self.pen_checks(self.x)
        yield from self.axis_checks(self.y)
        yield from self.bed_checks(self.y)
        yield mech.turns_ok(self, [self.x.travel, self.y.travel])
        yield screw_fits(M3, 8 * mm, through=self.ctl_case.base_screws, into=self.base.ctl_bolts)
        for a, ax, away in (("x", self.x, self.y.travel.to(145 * mm)), ("y", self.y, None)):
            tall = ax.geo.tall
            towers = [(ax.mount, "mount"), (ax.left_end, "left"), (ax.right_end, "right")]
            towers += [(ax.post_a, "post_a"), (ax.post_b, "post_b")] if tall else [(ax.bridge, "bridge")]
            for tower, key in towers:
                length = 50 * mm if (key == "bridge") else 45 * mm if (key == "mount" and not tall) else 10 * mm
                yield screw_fits(M3, length, through=tower.foot_screws, into=getattr(self.base, f"{a}_{key}"))
                kw = {"at": away} if away is not None else {}
                if key in ("left", "right"):
                    kw["tool"] = ball_key()
                yield reach(tower.foot_screws, **kw)
            if tall:
                yield screw_fits(M3, 8 * mm, through=ax.bridge.post_screws_a, into=ax.post_a.inserts)
                yield screw_fits(M3, 8 * mm, through=ax.bridge.post_screws_b, into=ax.post_b.inserts)
                yield reach(ax.bridge.post_screws_a)
                yield reach(ax.bridge.post_screws_b)
                path = (ax.post_a, ax.post_b, ax.bridge, ax.rods, ax.mount)
                sup = [structure.Support(self.base), structure.Support(ax.post_a.sole, "fixed"), structure.Support(ax.post_b.sole, "fixed")]
            else:
                path = (ax.bridge, ax.rods, ax.mount)
                sup = [structure.Support(self.base), structure.Support(ax.bridge.sole_a, "fixed"), structure.Support(ax.bridge.sole_b, "fixed")]
            yield structure.holds_ok(*path, loads=ax.belt, supports=sup + [structure.Support(ax.mount.sole, "fixed")])


__main_part__ = NPlotter

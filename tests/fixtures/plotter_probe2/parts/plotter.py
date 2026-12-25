"""A 3D-printed 2-axis pen plotter for A4 paper: a fixed gantry carries the pen along X, a moving paper bed carries the
sheet along Y; two NEMA 17 steppers on GT2 6mm belts, 8mm rods and LM8UU, an SG90 lifts the pen. Everything printed is
PETG (ASA beside the motors); the base and the paper bed are bought, cut-to-size board.

Intake. Given by the brief: a pen plotter for A4 (drawing area at least 200 x 280mm); FDM, PETG, 0.4mm nozzle, a
220 x 220 x 250mm bed (large pieces split); two NEMA 17 on GT2 belts and 20T pulleys; 8mm rods with LM8UU (or MGN12);
a pen of 8 to 12mm lifted 3 to 5mm by an SG90; tensionable belts; a 60 x 55mm controller board under a printed cover;
it stands on rubber feet on a desk; every screw reachable with a screwdriver or hex key once assembled. Assumed (all
typical, none from the brief): 200mm/s and 2000mm/s^2 (a hobby plotter's), NEMA 17-40 motors, 6mm GT2, M3 screws and
M3 heat-set inserts, an M3 tee-nut (5mm barrel hole, 5.5mm of barrel) hammered into the base from below at the bench,
the controller's holes (3.5mm in from its corners) and its 12mm of
parts; a pen weighing 17g (aicad's example); a base of 8mm plywood (490 x 570mm) and a paper bed of 4mm hardboard
(300 x 220mm, entered as plywood: aicad has no hardboard), both bought and cut to size.

Options. (1) Kinematics: a moving bed on Y and a fixed gantry on X (chosen), a moving gantry (the X axis, its motor
and its pen riding on two Y rails driven from one side), or a moving bed on both axes (no). Moving bed: the Y motor
and belt stand still, the load that moves on Y is a 0.5kg bed, one belt in the middle pulls a carriage on two rods
(no skew, which a one-sided gantry drive would have: it needs a second motor or a cross-shaft); the X carriage
carries only the pen and an SG90 (0.26kg). The price is the footprint: 490 x 570mm, the bed's travel plus the bed.
(2) Guides: 8mm rods with LM8UU (chosen: the bearing pockets, rod seats, rod sag and the belt frame are checks aicad has
for them) or MGN12 rails (stiffer and more expensive; the same belt axis would do; not modelled). (3) CoreXY: not
modelled by aicad (its belts are flat in one plane), and two plain axes need only two belts. (4) A belt (chosen: a 20T
pulley moves 40mm a turn, 0.2mm a full step, 0.0125mm a 1/16 microstep) or a lead screw (slower, holds a
vertical axis; not wanted). (5) An open belt clamped in the carriage (chosen) or a closed loop (shaft to shaft only).
(6) A moving-gantry second model was not built, so aicad compare was not used to rank the kinematics: the choice rests
on the reasoning above (stuck point in the report).

Pieces (one Part each; process fdm unless noted): per axis the two rod end blocks (printed upright on a foot that runs
toward the carriage), the motor bridge, the idler mount, the idler's slider (a Slide the pull screw moves), the
carriage; the pen axis' bridge is a plate on two posts (ASA, for the tall tower); the pen sleeve; the bed axis' deck;
the controller's case and cover. Bought: the base, the paper bed, six rubber feet, two NEMA 17, two 20T pulleys,
two 20T idlers, two GT2 6mm belts (1m each, cut), four 8mm rods, eight LM8UU, an SG90 and its horn, a pen, the
controller, screws, inserts, tee-nuts.

Layout (mm): x and y are the world's; the pen axis' rods lie along x at y -60 and -20, z 98 (25 above the paper); its
carriage's pen is at x 0..+-105 (travel +-105), y 0; the paper plane z 72.5 (the bed's top); the bed's carriage runs on
two rods along y at x +-20, z 25 (travel +-145, so the pen reaches 210 x 290mm of an A4 sheet, 3.5mm short of its
long edges); belts' planes z 57 (Y) and z 130 (X). The base's top is z 0.

Loads. The weight of the bed (0.5kg) rides on the Y carriage's four LM8UU and its two rods, which end in the end blocks
(one pressed, one floating, by the guide-rods rule); the pen's 0.26kg rides the same way on the gantry; a belt's pull
(44.5N a span at Gates' general tension, 89N on each tower) is carried by the rods, bearing on both towers (the stiff
belt loop), the towers held down by their feet. aicad's holds_ok() cannot pass a load through a sliding bearing (see the
report), so the weight is covered by mech.sag_ok on each rod and the belt loop by holds_ok() on its towers and rods.

Skills. building-mechanisms: bought-in (aicad.parts throughout; the pen, the controller, the tee-nuts, the bed and
the base are assumed, labelled); guide-rods (the left block presses the front rod, the rest slide); bearing-
retention (shouldered press pockets, two from either end); lead-screw (none: belts); motor-mount (the bridge plate
follows nema_motor, screw_fits M3x8 into the motor's 4.5mm threads, ASA); stroke (mech.turns_ok on each axis and on both
together, the bearings, the servo, the sleeve, the deck and the bed carried); reach (every screw: see checks(); the
deck's and bed's screws with the bed run out to +120mm, the pen axis' foot screws with it at +145mm, its end
blocks' with a ball-end key); nut-traps (the slider's captive M3 nut, dropped in from the top); load-path (holds on
each belt loop, belt_ok's frame rule); belt (belt_ok passes on both belts; each tensioner a locked pull screw whose
24mm of range takes up far more than belt_ok's need); drive-sizing (mech.drives_ok and mech.sag_ok on both axes); pen-lift
(mech.Swing and mech.Follower, 0 to 30deg lifts the pen 4.82mm, mech.lifts_ok passes). designing-for-fdm: each part's
orientation is its docstring's; the bridges print on their side, the posts and towers upright, the bed's deck flat.
fitting-parts: every hole is a hole spec (clearance, insert, pilot, bore, nut_trap, belt_clamp). housing-
electronics (parts/controller.py).

Print files: `aicad export parts/plotter.py --format stl --each` (out/print/).
"""
from aicad import (M3, M3_FLAT, Insert, ball_key, Angle, Assembly, Box, Datum, Holes, Length, Part, Pose, deg, hole, mm,
                   reach, screw_fits, xyz)
from aicad.kits import mech, structure
from aicad.parts import Foot

from lib.controller import Controller
from lib.axis import PAPER_Z, X_GEO, Y_GEO, BedAxis, PenAxis, Place

XO, YO = -16 * mm, -40 * mm  # the pen axis's origin in the world: the pen (x 16, y 40 on its carriage) lands on x 0, y 0
BASE_X0, BASE_X1 = -262 * mm, 228 * mm
BASE_Y0, BASE_Y1 = -287 * mm, 283 * mm
BASE_T = 8 * mm

CTL_X, CTL_Y = -212 * mm, -175 * mm  # the controller's case centre: a free corner of the base, off the bed's reach

X_PLACE = Place(XO, YO, PAPER_Z)
Y_PLACE = Place(0 * mm, 0 * mm, 0 * mm, quarter=True)


# An M3 tee nut (a barrel nut with a flange, hammered into the board from below at the bench): a typical size, assumed
# (a 5mm barrel hole, 5.5mm of barrel), not from aicad.parts.
M3_TNUT = Insert(name="M3_TNUT", bolt=M3, hole_d=5 * mm, depth=5.5 * mm)


class Base(Part):
    """A 490 x 570 x 8mm plywood board (bought, cut to size) the whole machine stands on: its top at z 0, M3 clearance
    holes under every tower, screwed up from below into the towers' inserts."""

    process = "none"
    material = "plywood"

    def build(self):
        cx, cy = (BASE_X0 + BASE_X1) / 2, (BASE_Y0 + BASE_Y1) / 2
        self.board = Box(BASE_X1 - BASE_X0, BASE_Y1 - BASE_Y0, BASE_T).at(cx, cy, -BASE_T)
        self.under = Datum.frame(at=(0 * mm, 0 * mm, -BASE_T), normal="-z")
        self.top = Datum.frame(at=(0 * mm, 0 * mm, 0 * mm), normal="+z")

        def holes(points):
            # an M3 tee nut hammered in from below, at the bench, takes each screw
            return Holes(hole.insert(M3_TNUT), at=[xyz(x=px, y=py) for px, py in points]).through(self.top)

        def towers(place, geo, kind):
            if kind == "bridge":
                return [place.point(geo.motor_x + dx, dy) for dx, dy in geo.bridge_screws]
            if kind == "post_a":
                return [place.point(geo.motor_x - 29 * mm, dy) for dy in (-35 * mm, 35 * mm)]
            if kind == "post_b":
                return [place.point(geo.motor_x + 29 * mm, dy) for dy in (-48 * mm, 48 * mm)]
            if kind == "mount":
                return [place.point(geo.idler_x + x, y) for x, y in geo.mount_screws]
            sx = -1 if kind == "left" else 1
            return [place.point(sx * (geo.end_x + 10 * mm) - sx * dx, dy) for dx in (25 * mm, 39 * mm)
                    for dy in (-29 * mm, 29 * mm)]

        self.ctl_bolts = Holes(hole.insert(M3_TNUT), at=[xyz(x=CTL_X, y=CTL_Y + sy * (75 * mm / 2 + 4 * mm))
                                                    for sy in (-1, 1)]).through(self.top)
        for axis, place, geo in (("x", X_PLACE, X_GEO), ("y", Y_PLACE, Y_GEO)):
            if geo.tall:
                setattr(self, f"{axis}_post_a", holes(towers(place, geo, "post_a")))
                setattr(self, f"{axis}_post_b", holes(towers(place, geo, "post_b")))
            else:
                setattr(self, f"{axis}_bridge", holes(towers(place, geo, "bridge")))
            setattr(self, f"{axis}_mount", holes(towers(place, geo, "mount")))
            setattr(self, f"{axis}_left", holes(towers(place, geo, "left")))
            setattr(self, f"{axis}_right", holes(towers(place, geo, "right")))


class Plotter(Assembly):
    x_travel: Length = 0 * mm
    y_travel: Length = 0 * mm
    lift: Angle = 0 * deg

    def build(self):
        self.base = Base()
        self.feet = Foot("SJ5003").at_each([Pose(x, y, -BASE_T) for x in (-245 * mm, 211 * mm)
                                            for y in (-270 * mm, 0 * mm, 266 * mm)])
        self.ctl = Controller(self, "ctl", CTL_X, CTL_Y)
        self.xa = PenAxis(self, "x", X_PLACE, self.x_travel, self.lift)
        self.ya = BedAxis(self, "y", Y_PLACE, self.y_travel)
        self.allow("needs-fea", reason="an idler's mount is a solid block (L/d about 1): no beam to read, and the frame "
                                       "round it holds")

    def checks(self):
        yield from self.ctl.checks()
        yield reach(self.ctl_case.base_screws)
        yield reach(self.ctl_lid.screws)
        yield from self.xa.mech_checks(self)
        yield from self.ya.mech_checks(self)
        yield mech.turns_ok(self, [self.xa.slide(), self.ya.slide()])
        yield screw_fits(M3, 8 * mm, through=self.ctl_case.base_screws, into=self.base.ctl_bolts)
        for a, ax, away in (("x", self.xa, self.ya.slide().to(145 * mm)), ("y", self.ya, None)):
            towers = [(ax.mount, "mount"), (ax.left_end, "left"), (ax.right_end, "right")]
            towers += [(ax.post_a, "post_a"), (ax.post_b, "post_b")] if ax.geo.tall else [(ax.bridge, "bridge")]
            for tower, key in towers:
                length = 50 * mm if (key == "bridge") else 45 * mm if (key == "mount" and not ax.geo.tall) else 10 * mm
                yield screw_fits(M3, length, through=tower.foot_screws,
                                 into=getattr(self.base, f"{a}_{key}"))
                # the pen axis's feet lie under the bed's travel: reached with the bed run out to its end
                kw = {"at": away} if away is not None else {}
                if key in ("left", "right"):  # the end blocks' screws stand under the bed's edge: a ball-end key
                    kw["tool"] = ball_key()
                yield reach(tower.foot_screws, **kw)
            if ax.geo.tall:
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


__main_part__ = Plotter

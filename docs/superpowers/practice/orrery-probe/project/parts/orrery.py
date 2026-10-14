"""A hand-cranked orrery printed in PETG: the Sun on a fixed post, the Earth on an arm that turns round it once a year,
the Moon on a smaller arm that turns round the Earth once a sidereal month. The crank turns once per sidereal month
(27.32 days), so a year is 13.36 turns of it. `aicad build parts/orrery.py -o crank=1203deg` sets a date (the crank's
angle is 360deg x days / 27.32: lib.dims.crank_for(days)); 0deg is the epoch, the Earth on +x and a new moon.

Intake (given): the Earth round the Sun once in 365.25 days, the Moon round the Earth once in 27.32 days (sidereal),
each ratio within 1%; the Sun on a fixed central post; nested shafts or tubes where the drive passes through a turning
arm; printed gears and parts, PETG on a 0.4mm nozzle and a 220 x 220mm bed; bought bearings where shafts turn.
Chosen: one crank turn is one sidereal month (the brief allows another ratio: a day would be 365 turns of the crank for
a year, 13.4 is a handful), and every gear is module 1.5mm (the FDM default), 7mm wide, a 608 as wide. Assumed
(typical, labelled): bought 8mm steel rod, a D filed along it where a gear keys to it; a 6806 (30 x 42 x 7mm, not in
aicad's catalogue) with the light series' usual shoulders; M3 heat-set inserts. The scale is a toy's, not true: the
Sun 28mm across, the Earth 99mm from it, the Moon 28mm from the Earth.

Options. (1) How the Moon is driven: its arm turns once a month in space (13.37 times the Earth arm's turn), so its
drive must reach the Earth arm's far end from the axis, passing through the arm: a second tube round the post, turned by
the crank, and a relay of gears along the arm (Gc on the tube, an idler J, Gp at the Earth; Gc and Gp equal, one idler,
so Gp turns with Gc in the arm's own frame and so the Moon arm turns with the tube in space). Chosen over a belt along
the arm (a belt needs a closed loop round the tube) and over a planetary epicycle off a fixed sun gear (the Moon needs
13.37x, a sun gear 12x the planet: the planet would be 3 teeth). (2) The Earth's 13.37:1 from the crank: two spur
stages (15 -> 46, 14 -> 61 teeth: 13.3619, -0.056% of the true 13.3693; the search over all tooth counts to 0.05% picked
the smallest set whose big gear clears the Moon tube); a third stage or a worm is bigger. (3) The crank's own sense: an
idler between the crank's gear A and the Moon tube's A2 keeps the Moon tube turning the crank's way, as the Earth tube
does through its two reversals: both arms turn counterclockwise from above, the way the planets go, the crank too.
(4) Three tubes on bearings: the post (fixed, 8mm), the Moon tube (30mm) on two 608s on the post, the Earth tube (48mm) on
two 6806s on the Moon tube: the post is the only part held to the floor, every ring turns on the one inside it.

Pieces (printed, PETG). Floor and deck (200 x 200mm, on four columns); the crank's handle; the gears X 15, Y 46, Y2 14,
A 30 on the two rods, the idler I 22; the Moon tube (its gear A2 30 at the foot) and the Earth tube (its gear D 61 at
the foot, a cone flange at the top for the arm); the Earth arm; Gc 28, J 38 and Gp 28 (with a hub and three inserts);
the Moon arm (its Moon cut flat to print on it); the Sun and the Earth (balls cut flat 45deg below the equator, they print
on the flat with no support); eleven sleeve spacers. Bought: six 8mm rods (the post 114mm, the crank's shaft 59 and the
countershaft 47, both D-cut; the idler's pin and J's pin 20, the Earth's stub 46), ten 608s, two 6806s, eleven M3 heat-set
inserts, four M3x10 (the arm to the Earth tube), three M3x8 (the Moon arm to Gp), four M3 flat head x16 (floor to
columns).

Layout (mm; z up, the floor's top at z 10). The post on the axis from z 2 to 116, the Sun's centre at z 112. Three gear
levels in the base at z 12, 22 and 32 (each 7 thick, 3 apart): the Moon tube's A2, the idler I and the crank's A at the
lowest, the crank's X and the countershaft's Y at the middle, Y2 and the Earth tube's D at the top; the deck at z 43 to 53,
the crank's handle at z 55, the Earth arm at z 73 to 81, the relay's three gears at z 83 to 90, the Moon arm at z 100
to 106. The countershaft is 56.5 from the axis, straight toward the front; the crank 78 from it, the idler midway. The
Earth is 99 from the Sun (Gc to J 49.5, J to Gp 49.5), the Moon 28 from the Earth.

Proof. Each mesh: the flank gap at its pose against the mesh's own (mech.meshes), the analytic checks on its
gears and the teeth turning clear over one period (mech.turns). Each train's ratio: the Earth arm's turns and the Moon
arm's turns for one crank turn, read from mech.Train's motion, checked against the true days (the checks below, with
the error). The year: the base's train and the Earth arm (carried by the Earth tube) turned from the epoch through the Earth
tube's whole turn, 61 steps, the arm against the deck, the handle, the shafts, the post, the Sun and the Moon tube (a
raised handle fails it: tested). The Moon's whole orbit round the Earth, in the arm's own frame, where the Sun, the post and
the tubes (round about the axis) look the same at every turn of the arm, so the Moon arm is swept against everything it
can reach on the arm and against Gc. The Moon arm's nearest approach to the Sun is at the epoch, where it points at it
(measured: 51mm). Screws: screw_fits, reach. Pairs of the base's parts at rest: no_interference.

Printing. Floor and deck 200mm (the deck printed top down, its columns standing up from it and its bearing seats open
upward); gears flat on the bed; the Moon and Earth tubes standing on their gears (78 and 41mm tall); the cone flange
under the arm prints with no support; the balls on their flats; the Moon arm flat with its Moon on it. The bearing
seats' retaining steps are 1mm rings round the maker's opening (allowed, with that reason); each ball's blind bore is an
8mm bridge (allowed).
Skills. building-mechanisms: bought-in (rods and bearings as aicad.parts, a 6806 and a D-cut rod stated); stroke (the
year and the Moon's orbit, above); n/a: guide-rods, lead-screw, motor-mount, nut-traps, load-path, drive-sizing,
pen-lift, belt, cables. fitting-parts: every seat a hole.bore, every screw's length screw_fits, every insert hole.insert.
designing-for-fdm: print directions above.
"""
from itertools import combinations

from aicad import (M3, M3_FLAT, Angle, Assembly, Pose, Support, check, deg, holds, mm, no_interference, reach,
                   screw_fits)
from aicad.kits import mech
from aicad.parts import BallBearing, Rod

from lib.arm_assembly import EarthArm
from lib.arms import Ball
from lib.base import Deck, Floor, Handle
from lib.dims import (A, AI, B6806, CJ, DECK_Z, DIR_AI, DIR_IA2, DIR_XY, DIR_Y2D, EARTH_INSERT_START, I, IA2, JP, L1, L2,
                      L3, MONTH, MOON_HEADING0, PC, PI, PS, SHAFT, SUN_Z, X, XY, Y, Y2, Y2D, YEAR)
from lib.gears import DRod, HubGear, IdlerGear, Spacer
from lib.tubes import MOON_STEP_D, EarthTube, MoonTube

SPACER_D = 11 * mm  # a spacer sleeve touches only a 608's inner ring (10mm shoulder to 12.2mm at most)
SUN_R = 14 * mm


def xy(point):
    return point[0] * mm, point[1] * mm


class Orrery(Assembly):
    crank: Angle = 0 * deg  # 360deg a sidereal month; lib.dims.crank_for(days) for a date

    def build(self):
        # ---- the printed base
        self.floor = Floor()
        self.deck = Deck().at(0 * mm, 0 * mm, DECK_Z)
        self.handle = Handle()
        # ---- the gears, unplaced until the train has said where each goes
        self.x = HubGear(spec=X)
        self.y = HubGear(spec=Y)
        self.y2 = HubGear(spec=Y2)
        self.a = HubGear(spec=A)
        self.i = IdlerGear(spec=I, hub_d=26 * mm, hub_h=3 * mm)
        self.moon_tube = MoonTube()
        self.earth_tube = EarthTube(insert_start=EARTH_INSERT_START)
        train = self.drive()
        p = train.poses(self.crank)

        def put(part, z):
            pose = p[part]
            return part.at(Pose(pose.u + PC[0] * mm, pose.v + PC[1] * mm, z, pose.turn))
        put(self.x, L2)
        put(self.a, L1)
        put(self.y, L2)
        put(self.y2, L3)
        put(self.i, L1)
        put(self.moon_tube, L1)
        put(self.earth_tube, L3)
        self.handle.at(PC[0] * mm, PC[1] * mm, 55 * mm, turn=p[self.x].turn)
        # ---- bought: the rods and the bearings
        self.post = Rod(SHAFT, length=114 * mm).at(0 * mm, 0 * mm, 2 * mm)
        self.crank_rod = DRod(length=59 * mm).at(*xy(PC), 3 * mm, turn=p[self.x].turn)
        self.counter_rod = DRod(length=47 * mm).at(*xy(PS), 3 * mm, turn=p[self.y].turn)
        self.pin_i = Rod(SHAFT, length=20 * mm).at(*xy(PI), 2 * mm)
        seats = [(PC, 3), (PC, 43), (PS, 3), (PS, 43), ((0, 0), 12), ((0, 0), 83), (PI, 12)]
        self.b608 = BallBearing("608").at_each([Pose(*xy(c), z * mm) for c, z in seats])
        self.b6806 = BallBearing(spec=B6806).at_each([Pose(0 * mm, 0 * mm, 32 * mm), Pose(0 * mm, 0 * mm, 66 * mm)])
        # ---- printed spacers that set each gear's height on its rod
        stack = [(PC, 10, 2), (PC, 19, 3), (PC, 29, 14), (PC, 50, 5), (PS, 10, 12), (PS, 29, 3), (PS, 39, 4),
                 (PI, 10, 2), ((0, 0), 10, 2)]
        for k, (c, z, h) in enumerate(stack):
            self.add(f"spacer_{k}", Spacer(od=SPACER_D, height=h * mm).at(*xy(c), z * mm))
        # ---- the Sun on the post, the Earth arm turned by the Earth tube
        self.sun = Ball(radius=SUN_R, bore=SHAFT, bore_depth=14 * mm).at(0 * mm, 0 * mm, SUN_Z - SUN_R * 0.7071)
        p0 = train.poses(0 * deg)  # the epoch
        arm_turn = p[self.earth_tube].turn - p0[self.earth_tube].turn  # 0 at the epoch
        # the Moon arm's turn beyond Gp's: Gp's turn at the epoch (through the two relay meshes from the Moon tube's
        # turn) taken from the heading the Moon arm should have then, so the Moon sits between the Earth and the Sun
        gp0 = JP.pose_b(angle_a=CJ.pose_b(angle_a=p0[self.moon_tube].turn, at=0 * deg).turn, at=0 * deg).turn
        self.arm = EarthArm(rel=p[self.moon_tube].turn - arm_turn, moon_offset=MOON_HEADING0 - gp0).at(
            0 * mm, 0 * mm, 0 * mm, turn=arm_turn)

    def drive(self, with_arm=False):
        """The base's train: the crank's X turns Y (Y2 on its rod turns the Earth tube's D), the crank's A turns the idler I
        and I turns the Moon tube's A2. The handle is carried by X, the Earth arm, when it is built, by the Earth tube."""
        return mech.Train([(XY, self.x, self.y, DIR_XY), (Y2D, self.y2, self.earth_tube, DIR_Y2D),
                           (AI, self.a, self.i, DIR_AI), (IA2, self.i, self.moon_tube, DIR_IA2)],
                          same_shaft=[(self.y, self.y2, L3 - L2), (self.x, self.a, L1 - L2)],
                          carried=[(self.handle, self.x)] + ([(self.arm, self.earth_tube)] if with_arm else []))

    def checks(self):
        train = self.drive(with_arm=True)
        # ---- each mesh: the flank gap at the pose, its own analytic checks, and the teeth turning clear
        yield mech.meshes(self.x, self.y, XY)
        yield mech.meshes(self.y2, self.earth_tube, Y2D)
        yield mech.meshes(self.a, self.i, AI)
        yield mech.meshes(self.i, self.moon_tube, IA2)
        for mesh in (XY, Y2D, AI, IA2, CJ, JP):
            yield from mesh.checks()
        yield mech.turns(self, train)
        # ---- a whole year: the Earth tube once round, the arm carried with it, against everything it passes
        year = train.input_for(self.earth_tube, 360 * deg)
        passes = [self.deck, self.handle, self.crank_rod, self.counter_rod, self.post, self.sun, self.moon_tube,
                  self.floor]
        yield mech.turns(self, train, over=year, steps=60, name="a year", also=[(self.arm, other) for other in passes])
        # ---- a crank turn: the handle's knob round the crank shaft against what it passes (the Earth tube's flange, the deck)
        yield mech.turns(self, train, over=360 * deg, steps=72, name="a crank turn",
                         also=[(self.handle, other) for other in (self.earth_tube, self.deck, self.moon_tube, self.arm,
                                                                  self.post, self.sun)])
        # ---- the ratios, from the train: the arms' turns for one crank turn
        crank_turn = 360 * deg
        earth = abs(train.motion(self.earth_tube, crank_turn).value)  # the Earth arm's turn, degrees
        moon_tube = abs(train.motion(self.moon_tube, crank_turn).value)  # the Moon tube's
        # in the arm's frame the relay turns Gp as Gc turns: Gc's turn there is the Moon tube's less the arm's
        gp_in_arm = abs(self.arm.relay.motion(self.arm.gp, (moon_tube - earth) * deg).value)
        moon = earth + gp_in_arm  # the Moon arm's turn in space
        days_per_turn = MONTH * 360 / moon  # the Moon arm's period in days, the crank turn being a sidereal month
        year_days = days_per_turn * 360 / earth
        yield check(f"the Moon arm turns {moon / 360:.4f} times a crank turn: its period {days_per_turn:.3f} days "
                    f"against the sidereal month's {MONTH}", abs(days_per_turn - MONTH) / MONTH < 0.01)
        yield check(f"the Earth arm turns once in {360 / earth:.3f} crank turns = {year_days:.2f} days against the "
                    f"year's {YEAR} ({(year_days - YEAR) / YEAR * 100:+.3f}%)", abs(year_days - YEAR) / YEAR < 0.01)
        yield check(f"the Moon goes round the Earth {moon / earth:.4f} times a year against the true "
                    f"{YEAR / MONTH:.4f} ({(moon / earth - YEAR / MONTH) / (YEAR / MONTH) * 100:+.3f}%)",
                    abs(moon / earth - YEAR / MONTH) / (YEAR / MONTH) < 0.01)
        yield check("the Earth and Moon arms turn the same way (both counterclockwise from above)",
                    train.motion(self.earth_tube, crank_turn).value * train.motion(self.moon_tube, crank_turn).value > 0)
        # ---- the bought bearings' shoulders, which aicad does not read off a printed step or a sleeve
        yield check("the Moon tube's step under the 6806 is at least its shaft shoulder", MOON_STEP_D >= B6806.shaft_shoulder)
        yield check("a spacer sleeve touches a 608's inner ring: over its 10mm shoulder, under its 12.2mm maximum",
                    10 * mm <= SPACER_D <= 12.2 * mm)
        # ---- the screws that hold it together, and the hand that reaches them
        yield screw_fits(M3, 10 * mm, through=self.arm.plate.screws, into=self.earth_tube.inserts)
        yield screw_fits(M3_FLAT, 16 * mm, through=self.floor.screws, into=self.deck.inserts)
        yield reach(self.arm.plate.screws)  # the arm's four, from above, the key's hand zone clear of Gc
        yield reach(self.arm.moon_arm.screws)  # the Moon arm's three, from above, beside the Earth's flat
        yield reach(self.floor.screws, desk=False)  # the floor's four, from below: the machine is turned over at the bench
        # ---- the Earth arm as a cantilever (the Earth tube holds it)
        yield holds(self.arm.plate, supports=Support(self.earth_tube))
        # ---- at rest, nothing touches that should not: every pair of the base's parts
        base = [self.floor, self.deck, self.handle, self.x, self.y, self.y2, self.a, self.i, self.moon_tube,
                self.earth_tube, self.post, self.crank_rod, self.counter_rod, self.pin_i, self.sun]
        for a, b in combinations(base, 2):
            yield no_interference(a, b)


__main_part__ = Orrery

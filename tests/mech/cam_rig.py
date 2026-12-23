"""A small valve train for the cam tests (`test_cam.py`): a two-lobe camshaft along x over two bucket followers,
each a bucket, a valve and a retainer (its face at its own origin, its body down its own -z), a still head (two
rails beside the buckets), and a still stop under the valves (`Rig.stop_z`: moved up, a valve meets it at full
lift); `Timed`, the same over a slider-crank whose piston rises under valve 0, the cam tied to its crank (`mech.tie`);
and `Pair`, two one-lobe camshafts (an intake and an exhaust) tied to one slider-crank, swept as one motion."""
from aicad import Angle, Assembly, Box, Cylinder, Length, Part, deg, gap, mm, rpm
from aicad.kits import mech

CURVE = mech.LiftCurve(17 * mm, 8 * mm, 110 * deg, at=1 * mm, ramp=(0.25 * mm, 25 * deg))
LOBES = [mech.Lobe(CURVE, width=14 * mm, z=20 * mm, phase=0 * deg),
         mech.Lobe(CURVE, width=14 * mm, z=70 * mm, phase=180 * deg)]
SPRING = mech.CompressionSpring(3.5 * mm, 24 * mm, 5, 45 * mm, material="music_wire")
AXIS_Z = 80.0  # the camshaft's axis: along x at y 0, z 80
LASH = 0.2


class Bucket(Part):
    def build(self):
        self.cup = Cylinder(15 * mm, 20 * mm).at(0 * mm, 0 * mm, -20 * mm)
        self.port("face", self.cup.top)


class Valve(Part):
    def build(self):
        self.stem = Cylinder(3 * mm, 74 * mm).at(0 * mm, 0 * mm, -100 * mm)
        self.disc = Cylinder(14 * mm, 3 * mm).at(0 * mm, 0 * mm, -103 * mm)


class Retainer(Part):
    def build(self):
        self.ring = Cylinder(11 * mm, 6 * mm).at(0 * mm, 0 * mm, -26 * mm)


class ValveSet(Assembly):
    def build(self):
        self.bucket = Bucket()
        self.valve = Valve()
        self.retainer = Retainer()
        self.port("face", self.bucket.face)


class Rail(Part):
    """A rail beside the buckets (8mm across y, z 25 to 50): one each side, y 18 to 26."""

    def build(self):
        self.bar = Box(120 * mm, 8 * mm, 25 * mm).at(50 * mm, 0 * mm, 25 * mm)


class Stop(Part):
    def build(self):
        self.plate = Box(120 * mm, 50 * mm, 4 * mm).at(50 * mm, 0 * mm, -4 * mm)


class Rig(Assembly):
    angle: Angle = 0 * deg
    stop_z = -52.0  # the stop's top (mm); the valves' discs reach z -48 at full lift
    speed = 3000.0  # the cam's rpm for its checks
    gaps = False  # check each lobe's gap to its bucket instead of the sweep and the train

    def build(self):
        self.camshaft = mech.Camshaft(LOBES, d=20 * mm, length=100 * mm)
        self.valves = [ValveSet(), ValveSet()]
        self.head = [Rail().at(0 * mm, 22 * mm, 0 * mm), Rail().at(0 * mm, -22 * mm, 0 * mm)]
        if self.stop_z is not None:
            self.stop = Stop().at(0 * mm, 0 * mm, self.stop_z * mm)
        self.cams = mech.CamDrive(self.camshaft, self.followers(), axis="+x", origin=(0, 0, AXIS_Z), **self.drive())
        self.tied()
        self.cams.place()
        self.port("cams", self.cams)

    def followers(self) -> list:
        return [mech.CamFollower(v, i, along="-z", lash=LASH * mm, face=30 * mm, spring=SPRING, installed=37 * mm,
                                 rides=self.head) for i, v in enumerate(self.valves)]

    def drive(self) -> dict:
        return {"range": (0 * deg, 360 * deg), "at": self.angle}

    def tied(self) -> None:
        """Tie the drive before it is placed (`Timed`'s, to its crank): none."""

    def checks(self):
        if self.gaps:
            for i, v in enumerate(self.valves):
                want = max(LASH - CURVE.lift(self.cams.lobe_angle(i)), 0.0)
                yield gap(getattr(self.camshaft, f"face_{i}"), v.face, at_least=max(want - 0.01, 0.0) * mm,
                          at_most=(want + 0.01) * mm, nearest=True, name=f"lobe {i} to its bucket")
            return
        yield mech.turns_ok(self, self.cams)
        yield from self.cams.checks(speed=self.speed * rpm)


# --- a slider-crank under valve 0, the cam tied to its crank at half its speed --------------------------------------
CRANK_R, ROD_L = 20.0, 60.0


class Ground(Part):
    def build(self):
        self.block = Box(10 * mm, 10 * mm, 5 * mm).at(0 * mm, -30 * mm, -20 * mm)


class Crank(Part):
    def build(self):
        self.arm = Box(4 * mm, 24 * mm, 5 * mm).at(0 * mm, 10 * mm, -20 * mm)


class Rod(Part):
    def build(self):
        self.bar = Box(4 * mm, 64 * mm, 5 * mm).at(0 * mm, 30 * mm, -14 * mm)


class Piston(Part):
    """Its crown 10mm above its frame (its own +y, the rig's +z), 20mm square, x 22 to 32 placed."""

    def build(self):
        self.crown = Box(20 * mm, 20 * mm, 10 * mm).at(0 * mm, 0 * mm, -5 * mm)


class Timed(Rig):
    """The rig over a slider-crank whose piston rises under valve 0 to z -45 at top dead centre (crank 0 and 360),
    the cam turning at half the crank's speed: `timing` 90deg opens valve 0 about bottom dead centre (clear), 0deg
    at top dead centre (the valve meets the crown)."""

    stop_z = None
    timing = 90.0

    def build(self):
        self.ground = Ground()
        self.crank = Crank()
        self.rod = Rod()
        self.piston = Piston()
        self.cycle = mech.Linkage(
            self.ground, [mech.LinkPin("main", self.ground, (0, 0), self.crank, (0, 0)),
                          mech.LinkPin("big end", self.rod, (0, 0), self.crank, (0, CRANK_R)),
                          mech.LinkPin("gudgeon", self.piston, (0, 0), self.rod, (0, ROD_L))],
            slides=[mech.LinkSlide("bore", self.piston, (0, 0), self.ground, (0, 0), along=(0, 1))],
            drive="main", range=(0 * deg, 720 * deg), at=self.angle, normal="+x", origin=(27, 0, -135),
            guess={self.rod: (0, CRANK_R, 0 * deg), self.piston: (0, CRANK_R + ROD_L, 0 * deg)}, name="cycle")
        self.cycle.place()
        self.port("cycle", self.cycle)
        super().build()

    def drive(self) -> dict:
        return {}

    def tied(self) -> None:
        mech.tie(self.cams, to=self.cycle, ratio=0.5, phase=self.timing * deg)

    def checks(self):
        yield mech.turns_ok(self, [self.cycle, self.cams])


# --- two cam drives on one slider-crank: an intake and an exhaust camshaft, one coordinate -----------------------------
ONE_LOBE = [mech.Lobe(CURVE, width=14 * mm, z=20 * mm, phase=0 * deg)]


class WidePiston(Part):
    """The piston with its crown 69mm along its own +z (the rig's +x, 22 to 91 placed): under both valves."""

    def build(self):
        self.crown = Box(20 * mm, 20 * mm, 69 * mm).at(0 * mm, 0 * mm, -5 * mm)


class Finger(Part):
    """A tab the exhaust train carries (`Pair.finger`), under the intake's retainer: x 32 to 60, its top `top`."""

    top: Length = 0 * mm

    def build(self):
        self.tab = Box(28 * mm, 8 * mm, 4 * mm).at(46 * mm, 0 * mm, self.top - 4 * mm)


class Pair(Assembly):
    """One slider-crank (`Timed`'s, its piston `WidePiston`, rising to z -45 at top dead centre, crank 0, 360 and
    720) and two one-lobe camshafts on one axis (x, z 80), each tied to the crank at half its speed: the intake's
    (x 0 to 45, its valve at x 27) and the exhaust's (x 50 to 95, its valve at x 77), both over the crown. `intake`
    and `exhaust` are the timings: 90 and -90deg put each nose at a bottom dead centre (crank 540 and 180), clear.
    Built at `angle` (180: the exhaust valve fully open, where a sweep leaving it frozen meets the rising piston).
    `finger`: the exhaust train carries a tab `FINGER_GAP` under the intake's retainer as built, which the intake's
    opening runs into while the exhaust stays shut."""

    angle: Angle = 180 * deg
    intake = 90.0
    exhaust = -90.0
    exhaust_ratio = 0.5  # the exhaust cam's turn per degree of the crank (its tie's ratio)
    finger = False
    FINGER_GAP = 2.0

    def build(self):
        self.ground = Ground()
        self.crank = Crank()
        self.rod = Rod()
        self.piston = WidePiston()
        self.cycle = mech.Linkage(
            self.ground, [mech.LinkPin("main", self.ground, (0, 0), self.crank, (0, 0), bolt=self.main_bolts()),
                          mech.LinkPin("big end", self.rod, (0, 0), self.crank, (0, CRANK_R)),
                          mech.LinkPin("gudgeon", self.piston, (0, 0), self.rod, (0, ROD_L))],
            slides=[mech.LinkSlide("bore", self.piston, (0, 0), self.ground, (0, 0), along=(0, 1))],
            drive="main", range=(0 * deg, 720 * deg), at=self.angle, normal="+x", origin=(27, 0, -135),
            guess={self.rod: (0, CRANK_R, 0 * deg), self.piston: (0, CRANK_R + ROD_L, 0 * deg)}, name="cycle")
        self.cycle.place()
        self.port("cycle", self.cycle)
        self.head = [Rail().at(0 * mm, 22 * mm, 0 * mm), Rail().at(0 * mm, -22 * mm, 0 * mm)]
        self.intake_cam = mech.Camshaft(ONE_LOBE, d=20 * mm, length=45 * mm)
        self.exhaust_cam = mech.Camshaft(ONE_LOBE, d=20 * mm, length=45 * mm)
        self.intake_valve = ValveSet()
        self.exhaust_valve = ValveSet()
        carried = []
        if self.finger:
            self.tab = Finger(top=self.finger_top() * mm)
            carried = [self.tab]
        self.intake_cams = mech.CamDrive(self.intake_cam, [self.follower(self.intake_valve)], axis="+x",
                                         origin=(0, 0, AXIS_Z), name="intake cams")
        self.exhaust_cams = mech.CamDrive(self.exhaust_cam, [self.follower(self.exhaust_valve, carried)], axis="+x",
                                          origin=(50, 0, AXIS_Z), name="exhaust cams")
        mech.tie(self.intake_cams, to=self.cycle, ratio=0.5, phase=self.intake * deg)
        mech.tie(self.exhaust_cams, to=self.cycle, ratio=self.exhaust_ratio, phase=self.exhaust * deg)
        self.intake_cams.place()
        self.exhaust_cams.place()
        self.port("intake_cams", self.intake_cams)
        self.port("exhaust_cams", self.exhaust_cams)

    def main_bolts(self) -> list:
        """What the crank turns in on the ground (`LinkPin bolt=`): none."""
        return []

    def follower(self, valve, carried=()):
        return mech.CamFollower(valve, 0, along="-z", lash=LASH * mm, face=30 * mm, spring=SPRING, installed=37 * mm,
                                carried=carried, rides=self.head)

    def finger_top(self) -> float:
        """The tab's top: `FINGER_GAP` under the intake retainer's underside (its own z -26) as built."""
        lift = CURVE.lift(0.5 * self.angle.value + self.intake)
        return AXIS_Z - (CURVE.base.value + max(lift, LASH)) - 26.0 - self.FINGER_GAP

    def checks(self):
        yield mech.turns_ok(self, [self.cycle, self.intake_cams, self.exhaust_cams])

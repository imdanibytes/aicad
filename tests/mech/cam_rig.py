"""A small valve train for the cam tests (`test_cam.py`): a two-lobe camshaft along x over two bucket followers,
each a bucket, a valve and a retainer (its face at its own origin, its body down its own -z), a still head (two
rails beside the buckets), and a still stop under the valves (`Rig.stop_z`: moved up, a valve meets it at full
lift); and `Timed`, the same over a slider-crank whose piston rises under valve 0, the cam timed to its crank."""
from aicad import Angle, Assembly, Box, Cylinder, Part, deg, gap, mm, rpm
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
        self.cams.place()
        self.port("cams", self.cams)

    def followers(self) -> list:
        return [mech.CamFollower(v, i, along="-z", lash=LASH * mm, face=30 * mm, spring=SPRING, installed=37 * mm,
                                 rides=self.head) for i, v in enumerate(self.valves)]

    def drive(self) -> dict:
        return {"range": (0 * deg, 360 * deg), "at": self.angle}

    def checks(self):
        if self.gaps:
            for i, v in enumerate(self.valves):
                want = max(LASH - CURVE.lift(self.cams.lobe_angle(i)), 0.0)
                yield gap(getattr(self.camshaft, f"face_{i}"), v.face, at_least=max(want - 0.01, 0.0) * mm,
                          at_most=(want + 0.01) * mm, name=f"lobe {i} to its bucket")
            return
        yield mech.turns_ok(self, self.cams)
        yield from self.cams.checks(speed=self.speed * rpm)


# --- a slider-crank under valve 0, the cam timed to its crank at half its speed -------------------------------------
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
        return {"by": self.cycle, "ratio": 0.5, "timing": self.timing * deg}

    def checks(self):
        yield mech.turns_ok(self, [self.cycle, self.cams])

"""The engineering checks (G2b Task 8, spec §3, §9): mass read in checks(); drives (Oriental's chain, MOONS' pull-out,
the inertia ratio), sag (the beam bounds), lifts (half the stall); each with its record."""
import math

import pytest

from aicad import Assembly, Box, Datum, Holes, N, Part, build, check, deg, g, hole, kg, mass, mm, s, xyz
from aicad.core.graph import ModelError
from aicad.kits import mech
from aicad.parts import Idler, Nema, Pulley, Rod, Servo

R = 20 * 2 / math.pi / 2
PLANE = 10 * mm


class Gantry(Part):
    """A steel block over the top run (its mass the gantry's), its two clamp frames on the run."""

    process = "none"
    material = "steel"
    depth = 30.6 * mm  # 100 x 50 x 30.6mm of steel: 1201g; with the band's 6.7g the probe's 1.2kg gantry

    def build(self):
        self.block = Box(100 * mm, 50 * mm, self.depth).at(150 * mm, R * mm + 30 * mm, PLANE)
        self.a = Datum.frame(at=(135 * mm, R * mm, PLANE), normal="+z", turn=180 * deg)
        self.b = Datum.frame(at=(165 * mm, R * mm, PLANE), normal="+z")
        self.port("clamp_a", self.a)
        self.port("clamp_b", self.b)


class Axis(Assembly):
    gantry_depth = 30.6 * mm
    motor_length = 40 * mm
    accel = 2000 * mm / s ** 2
    speed = 200 * mm / s

    def build(self):
        self.motor = Nema(17, self.motor_length).at(0 * mm, 0 * mm, -10 * mm, axis="-z")
        self.pulley = Pulley(20)
        self.idler = Idler(20).at(300 * mm, 0 * mm, 5.75 * mm)
        self.gantry = type("G", (Gantry,), {"depth": self.gantry_depth})()
        self.belt = mech.Belt([(self.pulley, "ccw"), (self.idler, "ccw")], ends=(self.gantry.clamp_a,
                                                                                  self.gantry.clamp_b))

    def train(self):
        slide = mech.Slide(self.gantry, along="+x", range=(0 * mm, 100 * mm))
        return mech.Train([(self.belt, self.pulley, slide)])

    def checks(self):
        yield mech.drives(self.motor, self.train(), accel=self.accel, speed=self.speed, friction=1.2 * N)
        yield check("the gantry's mass is read", self.gantry.mass > 1 * kg, measured=mass(self.gantry))


def _drives(**attrs):
    result = build(type("A", (Axis,), attrs)())
    return next(c for c in result.checks if c.name.startswith("drives")), result


def test_the_probes_gantry_passes_and_its_inertia_ratio_is_about_9():
    """Spec §9.1: the inertia ratio on the probe's gantry (1.2kg, 20T, 40mm motor), about 9 (MOONS' 57g·cm² rotor:
    8.6); spec §3's chain: about 58mN·m needed at 300rpm, 331 available."""
    c, result = _drives()
    m = next(i.value for i in c.inputs if i.name == "m").to(kg)
    assert 1.19 < m < 1.22
    ratio = m * 1000 * R ** 2 / 5700
    assert c.status == "pass" and c.warns is None and f"inertia ratio {ratio:.1f} (limit 10, Oriental)" in c.message
    need = (1.2 * R / 0.85 + (m * 2000 / 1000 * R / 0.85 + 57e-7 * 2000 / R * 1000)) * 2 / 1000  # N·m
    assert c.measured.to(N * mm) / 1000 == pytest.approx(need, rel=1e-3)
    assert "at 300rpm, 331mN·m available" in c.message and "MOONS 2013" in c.message
    assert {"m", "a", "v", "r", "η", "S_f", "holding", "rotor"} <= {i.name for i in c.inputs}
    read = next(x for x in result.checks if x.name == "the gantry's mass is read")
    assert read.status == "pass" and read.measured.to(g) == pytest.approx(1201.6, abs=1)


def test_drives_warns_at_a_9_5_to_1_inertia_ratio():
    """Spec §9.2: drives warns at a 9.5:1 inertia ratio (a 1.34kg gantry)."""
    c, result = _drives(gantry_depth=34 * mm)
    m = next(i.value for i in c.inputs if i.name == "m").to(kg)
    assert m * 1000 * R ** 2 / 5700 == pytest.approx(9.5, abs=0.1)
    assert c.status == "pass" and c.warns == "inertia-ratio" and "close" in c.message
    assert any(d.code == "inertia-ratio" and d.level == "warning" for d in result.diagnostics)


@pytest.mark.parametrize("attrs, words", [
    ({"accel": 60000 * mm / s ** 2}, "short; a longer motor, a smaller pulley or less acceleration"),
    ({"speed": 1300 * mm / s}, "past MOONS' pull-out curve (1800rpm, 24V)"),
    ({"motor_length": 20 * mm}, "has no torque data in aicad.parts"),
])
def test_drives_fails(attrs, words):
    c, _ = _drives(**attrs)
    assert c.status == "fail" and words in c.message, c.message


def test_mass_outside_a_build_names_where_it_works():
    with pytest.raises(ModelError) as exc:
        mass(Rod(8 * mm, 100 * mm))
    assert exc.value.code == "bad-check-args" and "aicad measure" in exc.value.message


class Block(Part):
    process = "fdm"

    def build(self):
        self.body = Box(10 * mm, 20 * mm, 20 * mm)
        self.seat = Holes(hole.bore(8 * mm, fit="slide"), at=[xyz(y=0 * mm, z=10 * mm)]).through(self.body.left)


class Rail(Assembly):
    """An 8mm rod 400mm long along x, in two 10mm blocks at its ends: a 380mm free span."""

    d = 8 * mm

    def build(self):
        self.a = Block().at(5 * mm, 0 * mm, 0 * mm)
        self.b = Block().at(395 * mm, 0 * mm, 0 * mm)
        self.rod = Rod(self.d, length=400 * mm).at(0 * mm, 0 * mm, 10 * mm, axis="+x")

    def checks(self):
        yield mech.sag(self.rod, 1.0197 * kg, 400 * mm, share=2)
        yield mech.sag(self.rod, 1.0197 * kg, share=2, name="from its supports")


def test_sag_by_the_research_numbers():
    """axis_sizing_checks §5: 8mm, 400mm, 5N: 0.166mm simply supported + 0.032mm of its own weight."""
    result = build(Rail())
    c = next(x for x in result.checks if x.name.startswith("sag"))
    assert c.measured.value == pytest.approx(0.1658 + 0.0321, abs=2e-3) and c.warns == "rod-sag"
    assert "0.0413mm with fixed ends" in c.message or "with fixed ends" in c.message
    ten = build(type("T", (Rail,), {"d": 10 * mm})())
    c10 = next(x for x in ten.checks if x.name.startswith("sag"))
    assert c10.measured.value == pytest.approx(0.0679 + 0.0207, abs=2e-3) and c10.warns is None


def test_sag_reads_its_span_from_its_supports():
    result = build(Rail())
    c = next(x for x in result.checks if x.name == "from its supports")
    span = next(i.value for i in c.inputs if i.name == "span")
    assert span.value == pytest.approx(380.0, abs=0.01)


def test_a_vertical_rod_does_not_sag():
    """Gravity is -z: a rod standing vertical carries its load along it."""

    class Upright(Rail):
        def build(self):
            self.rod = Rod(self.d, length=400 * mm).at(0 * mm, 0 * mm, 10 * mm, axis="+z")

    c = next(x for x in build(Upright()).checks if x.name.startswith("sag"))
    assert c.measured.value == pytest.approx(0, abs=1e-9) and c.warns is None and "stands vertical" in c.message


class Lift(Assembly):
    load = 30 * g
    preload = None

    def build(self):
        self.servo = Servo("SG90")

    def checks(self):
        yield mech.lifts(self.servo, self.load, arm=12 * mm, preload=self.preload)


@pytest.mark.parametrize("attrs, status, warns, words", [
    ({}, "pass", None, "on a 12mm arm"),
    ({"preload": 5 * N}, "pass", "servo-preload", "rubber bands can dramatically reduce"),
    ({"load": 1 * kg}, "fail", None, "short"),
])
def test_lifts(attrs, status, warns, words):
    result = build(type("L", (Lift,), attrs)())
    c = next(x for x in result.checks if x.name.startswith("lifts"))
    assert (c.status, c.warns) == (status, warns) and words in c.message, c.message


def test_a_gantry_on_two_rods_reports_its_racking():
    """Spec §3: racking, info inside drives for a one-sided gantry: the yaw as radial load on the bushings against
    their rating, the span against 1m."""
    from aicad import Pose
    from aicad.parts import LinearBearing

    class Railed(Axis):
        def build(self):
            super().build()
            y0 = R * mm + 30 * mm
            self.rods = Rod(8 * mm, length=400 * mm).at_each([Pose(-50 * mm, y0 + dy, 30 * mm) for dy in
                                                                (-20 * mm, 20 * mm)])
            self.bushes = LinearBearing("LM8UU").at_each([Pose(x, y0 + dy, 30 * mm) for x in (110 * mm, 166 * mm)
                                                          for dy in (-20 * mm, 20 * mm)])

        def train(self):
            slide = mech.Slide(self.gantry, along="+x", range=(0 * mm, 100 * mm), carried=[self.bushes],
                               rides=[self.rods])
            return mech.Train([(self.belt, self.pulley, slide)])

    c = next(x for x in build(Railed()).checks if x.name.startswith("drives"))
    assert c.status == "pass" and "racking: the belt" in c.message and "THK 388E" in c.message, c.message
    assert "the rods 40mm apart, under the 1m" in c.message, c.message

    class Plain(Railed):
        """The same gantry on its rods with no bushings among its parts: printed bores, the 2:1 rule."""

        def train(self):
            slide = mech.Slide(self.gantry, along="+x", range=(0 * mm, 100 * mm), rides=[self.rods])
            return mech.Train([(self.belt, self.pulley, slide)])

    c = next(x for x in build(Plain()).checks if x.name.startswith("drives"))
    assert c.status == "pass" and "over bushings at most 100mm long" in c.message, c.message
    assert "a plain bushing binds at (the 2:1 rule, PBC" in c.message, c.message

"""The engineering checks (G2b Task 8, spec §3, §9): mass read in checks(); drives (Oriental's chain, MOONS' pull-out,
the inertia ratio), sag (the beam bounds), lifts (half the stall); each with its record."""
import math

import pytest

from aicad import Assembly, Box, Datum, Holes, N, Part, build, check, cm, deg, g, hole, kg, mass, mm, s, xyz
from aicad import s as s_
from aicad.core.graph import ModelError
from aicad.kits import mech
from aicad.kits.mech import Idler, Nema, Pulley, Rod, Servo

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
    friction = 1.2 * N
    closed_loop = False

    def motor_part(self):
        return Nema(17, self.motor_length)

    def build(self):
        self.motor = self.motor_part().at(0 * mm, 0 * mm, -10 * mm, axis="-z")
        self.pulley = Pulley(20)
        self.idler = Idler(20).at(300 * mm, 0 * mm, 5.75 * mm)
        self.gantry = type("G", (Gantry,), {"depth": self.gantry_depth})()
        self.belt = mech.Belt([(self.pulley, "ccw"), (self.idler, "ccw")], ends=(self.gantry.clamp_a,
                                                                                  self.gantry.clamp_b))

    def train(self):
        slide = mech.Slide(self.gantry, along="+x", range=(0 * mm, 100 * mm))
        return mech.Train([(self.belt, self.pulley, slide)])

    def checks(self):
        yield mech.drives_ok(self.motor, self.train(), accel=self.accel, speed=self.speed, friction=self.friction,
                          closed_loop=self.closed_loop)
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
    ({"motor_length": 20 * mm}, "has no torque data in the mech kit"),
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
        yield mech.sag_ok(self.rod, 1.0197 * kg, 400 * mm, share=2)
        yield mech.sag_ok(self.rod, 1.0197 * kg, share=2, name="from its supports")


def test_sag_by_the_research_numbers():
    """axis_sizing_checks §5: 8mm, 400mm, 5N: 0.166mm simply supported + 0.032mm of its own weight."""
    result = build(Rail())
    c = next(x for x in result.checks if x.name.startswith("sag"))
    assert c.measured.value == pytest.approx(0.1658 + 0.0321, abs=2e-3) and c.warns == "rod-sag"
    assert "0.0479mm with fixed ends" in c.message  # 0.0414 for the load + 0.0064 of its own weight
    ten = build(type("T", (Rail,), {"d": 10 * mm})())
    c10 = next(x for x in ten.checks if x.name.startswith("sag"))
    assert c10.measured.value == pytest.approx(0.0679 + 0.0207, abs=2e-3) and c10.warns is None


def test_sag_reads_its_span_from_its_supports():
    result = build(Rail())
    c = next(x for x in result.checks if x.name == "from its supports")
    span = next(i.value for i in c.inputs if i.name == "span")
    assert span.value == pytest.approx(380.0, abs=0.01)


class Threaded(Part):
    """A block with a modelled M5 thread on it (a `Thread` feature: its spec a ThreadSpec, no hole spec)."""

    process = "none"
    material = "steel"

    def build(self):
        from aicad import Thread, thread

        self.body = Box(10 * mm, 10 * mm, 10 * mm)
        self.stud = Thread(thread.metric("M5"), 6 * mm).at(0 * mm, 0 * mm, 10 * mm)


def test_sag_reads_its_supports_past_a_modelled_thread():
    """The span search reads each sibling's bores: a Thread's spec is no hole spec (the CoreXY probe's holds crash,
    "'ThreadSpec' object has no attribute 'purpose'", in the sag's span search too)."""

    class WithStud(Rail):
        def build(self):
            super().build()
            self.stud = Threaded().at(200 * mm, 40 * mm, 0 * mm)

    c = next(x for x in build(WithStud()).checks if x.name == "from its supports")
    assert "failed to measure" not in c.message, c.message
    span = next(i.value for i in c.inputs if i.name == "span")
    assert span.value == pytest.approx(380.0, abs=0.01), c.message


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
        yield mech.lifts_ok(self.servo, self.load, arm=12 * mm, preload=self.preload)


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
    from aicad.kits.mech import LinearBearing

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


# --- fix round 1 (Task 8 review) -------------------------------------------------------------------------------------


def _input(c, name):
    return next(i for i in c.inputs if i.name == name)


def test_a_motor_with_its_curve_records_the_pull_out_it_used():
    """I1: the fraction of holding and the speed are inputs: MOONS' curve for a table motor, a datasheet value."""
    c, _ = _drives()
    out, speed = _input(c, "pull-out"), _input(c, "speed")
    assert out.value == pytest.approx(0.69) and out.provenance == "datasheet" and "MOONS" in out.source
    assert speed.value.value == pytest.approx(300) and speed.provenance == "derived"
    assert "(MOONS 2013, 24V, 2A)" in c.message


@pytest.mark.parametrize("motor", [
    lambda: Nema(17, 40 * mm, torque=0.48 * N * 1000 * mm),  # a datasheet's torque: the table's curve is not its
    # R1: a declared NEMA 23 takes the lower of Novanta's curves by supply (tests/parts/test_nema23.py)
])
def test_a_motor_with_no_curve_of_its_own_takes_moons_shape_not_a_flat_fraction(motor):
    """I1: at 1800rpm about 0.2 of holding (the lowest of MOONS' three curves, 0.18), never the flat 0.7; typical."""
    c, _ = _drives(motor_part=lambda self: motor(), speed=1200 * mm / s, accel=200 * mm / s ** 2)
    out = _input(c, "pull-out")
    assert out.value == pytest.approx(0.18) and out.provenance == "typical", (out, c.message)
    assert "MOONS 2013 curve shape (24V, about 2A) assumed for this motor" in out.source
    holding = _input(c, "holding").value.to(N * mm) / 1000
    assert c.expected.to(N * mm) / 1000 == pytest.approx(holding * 0.18, rel=1e-6)


@pytest.mark.parametrize("given, declared, datasheet", [
    ({"torque": 0.5 * N * 1000 * mm}, "holding", "rotor"),
    ({"inertia": 60 * g * cm ** 2}, "rotor", "holding"),
])
def test_a_declared_motor_value_is_declared_and_the_tables_stays_datasheet(given, declared, datasheet):
    """I2: each value labelled by its own source, not the merged spec's."""
    c, _ = _drives(motor_part=lambda self: Nema(17, 40 * mm, **given))
    assert _input(c, declared).provenance == "declared" and "MOONS" not in _input(c, declared).source
    assert _input(c, datasheet).provenance == "datasheet" and "MOONS" in _input(c, datasheet).source


def _screw_drive(accel, force=None):
    from tests.mech.test_lead_screw import Stand

    class Driven(Stand):
        motor_accel = accel

        def build(self):
            super().build()
            self.motor = Nema(17, 40 * mm).at(0 * mm, 0 * mm, -60 * mm)

        def checks(self):
            lead = mech.LeadScrewPair(self.screw, self.nut)
            slide = mech.Slide(self.carriage, along="+z", range=(0 * mm, 60 * mm),
                               carried=[self.nut, self.bearings], rides=[self.rods])
            yield mech.drives_ok(self.motor, slide, via=lead, accel=self.motor_accel, speed=10 * mm / s, force=force)

    return next(c for c in build(Driven()).checks if c.name.startswith("drives"))


def test_a_lead_screw_drive_takes_the_screws_efficiency_and_names_the_screw_in_its_advice():
    """I3: η = tan λ / tan(λ + φ'), φ' = atan(μ / cos 15deg): a Tr8x2 on a 0.15 nut about 0.36, not a belt's 0.85."""
    ok = _screw_drive(500 * mm / s ** 2)
    eta, mu = _input(ok, "η"), _input(ok, "μ nut")
    lam = math.atan(2 / (math.pi * 7))
    phi = math.atan(0.15 / math.cos(math.radians(15)))
    assert eta.value == pytest.approx(math.tan(lam) / math.tan(lam + phi)) and 0.3 < eta.value < 0.4
    assert eta.provenance == "derived" and mu.value == pytest.approx(0.15) and mu.provenance == "typical"
    assert ok.status == "pass" and "Tr8x2 lead screw" in ok.message and "belt" not in ok.message, ok.message
    # final review M6: at 20000mm/s² on a 2mm lead the rotor's J·α is most of the torque: a coarser lead cures it
    short = _screw_drive(20000 * mm / s ** 2)
    assert short.status == "fail" and "a coarser lead (J·α is most of the torque" in short.message, short.message
    assert "a finer lead" not in short.message and "pulley" not in short.message
    pushed = _screw_drive(500 * mm / s ** 2, force=200 * N)  # F·l/(2πη) most of it: a finer lead, or a ball screw
    assert pushed.status == "fail" and "a finer lead" in pushed.message and "a ball screw" in pushed.message, \
        pushed.message
    assert "pulley" not in pushed.message and "coarser" not in pushed.message


def test_drives_of_a_slide_via_its_belt():
    class Via(Axis):
        def checks(self):
            slide = mech.Slide(self.gantry, along="+x", range=(0 * mm, 100 * mm))
            yield mech.drives_ok(self.motor, slide, via=self.belt, accel=self.accel, speed=self.speed,
                              friction=self.friction)

    c = next(x for x in build(Via()).checks if x.name.startswith("drives"))
    assert c.status == "pass" and "x5.7" in c.message, c.message


def test_drives_via_a_belt_with_no_pulley_names_the_fix():
    """Review minor 12: a belt of idlers alone drives nothing: bad-check-args at the line, not a kernel failure."""

    class Idled(Axis):
        def build(self):
            self.motor = Nema(17, 40 * mm).at(0 * mm, 0 * mm, -10 * mm, axis="-z")
            self.first = Idler(20).at(0 * mm, 0 * mm, 5.75 * mm)
            self.idler = Idler(20).at(300 * mm, 0 * mm, 5.75 * mm)
            self.gantry = Gantry()
            self.belt = mech.Belt([(self.first, "ccw"), (self.idler, "ccw")], ends=(self.gantry.clamp_a,
                                                                                    self.gantry.clamp_b))

        def checks(self):
            slide = mech.Slide(self.gantry, along="+x", range=(0 * mm, 100 * mm))
            yield mech.drives_ok(self.motor, slide, via=self.belt, accel=self.accel, speed=self.speed)

    [c] = [x for x in build(Idled()).checks if x.status == "fail"]
    assert c.code == "bad-check-args" and "no pulley" in c.message, c.message


@pytest.mark.parametrize("attrs, warns, words", [
    ({"gantry_depth": 34 * mm, "closed_loop": True}, None, "(limit 30, Oriental)"),
    ({"gantry_depth": 40 * mm}, "inertia-ratio", ": over it"),
    ({"friction": None}, None, "a printed bushing's μ 0.25 (a placeholder)"),
])
def test_drives_closed_loop_over_the_limit_and_its_friction_by_the_bearings(attrs, warns, words):
    c, _ = _drives(**attrs)
    assert c.status == "pass" and c.warns == warns and words in c.message, c.message
    if attrs.get("closed_loop"):
        assert "closed-loop driver" not in c.message


def test_sag_and_lifts_record_what_they_were_given():
    """Review minors 7, 8: the rod's diameter, a default share's provenance, the lifts preload."""
    r = next(x for x in build(Rail()).checks if x.name.startswith("sag"))
    assert _input(r, "d").value == 8 * mm and _input(r, "d").provenance == "datasheet"
    lone = build(type("One", (Rail,), {"checks": lambda self: [mech.sag_ok(self.rod, 1 * kg, 400 * mm)]})())
    share = _input(next(x for x in lone.checks if x.name.startswith("sag")), "share")
    assert share.value == 1 and share.provenance == "typical"
    lift = build(type("L", (Lift,), {"preload": 5 * N})())
    c = next(x for x in lift.checks if x.name.startswith("lifts"))
    assert _input(c, "preload").value == 5 * N and _input(c, "preload").provenance == "declared"


# --- G2b final fixes: drives in a placed axis (R-I3, the after-probe's nested axis) --------------------------------


class RailedAxis(Axis):
    """The gantry on two rods and four LM8UU (as `test_a_gantry_on_two_rods_reports_its_racking`'s)."""

    def build(self):
        from aicad import Pose
        from aicad.kits.mech import LinearBearing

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


class Turned(Assembly):
    """An axis placed in another assembly, turned 90deg about z (its slide along world y, still level)."""

    def build(self):
        self.axis = RailedAxis().at(0 * mm, 0 * mm, 0 * mm, turn=90 * deg)


class Upright(Assembly):
    """The axis stood up: its +x (the slide) along world -z, so the motor lifts the gantry."""

    def build(self):
        self.axis = Axis().at(0 * mm, 0 * mm, 0 * mm, axis="+y", turn=90 * deg)


def _drives_of(part):
    return next(c for c in build(part).checks if c.name.startswith("drives"))


def test_a_nested_axis_turned_about_z_drives_as_it_does_flat():
    """The after-probe (scratch/nest90.py): `drives` of an axis nested in another assembly and turned 90deg failed
    with "division by zero": the racking measured the placed rods across the slide's unplaced direction."""
    flat, turned = _drives_of(RailedAxis()), _drives_of(Turned())
    assert turned.status == "pass", turned.message
    assert turned.measured.to(N * mm) == pytest.approx(flat.measured.to(N * mm), rel=1e-9)
    rack = lambda c: c.message[c.message.index("; racking"):]  # noqa: E731
    assert "the rods 40mm apart" in rack(turned) and rack(turned) == rack(flat), turned.message


def test_an_axis_stood_up_lifts_its_gantrys_weight():
    """G2b final fixes (R-I3): gravity is the built root's -z, read with the axis' placement: stood up, the gantry's
    weight joins the load (it read the axis' own z, so a vertical axis needed what a flat one did)."""
    c = _drives_of(Upright())
    m = next(i.value for i in c.inputs if i.name == "m").to(kg)
    assert "(friction 1.2N and weight 11.8N, the slide vertical: drives adds the weight along it itself" in c.message, \
        c.message
    need = ((1.2 + m * 9.80665) * R / 0.85 + (m * 2000 / 1000 * R / 0.85 + 57e-7 * 2000 / R * 1000)) * 2 / 1000
    assert c.measured.to(N * mm) / 1000 == pytest.approx(need, rel=1e-3)


def test_drives_names_the_weight_it_adds_and_says_friction_is_the_drag_alone():
    """Router probe: the agent did not know drives adds a vertical axis' weight itself, passed it again as friction=,
    and doubled it. The line names the weight and what friction= is; the inputs carry it; a level axis has none."""
    c = _drives_of(Upright())
    m = next(i.value for i in c.inputs if i.name == "m").to(kg)
    weight = next(i for i in c.inputs if i.name == "weight")
    assert weight.value.to(N) == pytest.approx(m * 9.80665, rel=1e-6) and weight.provenance == "derived"
    assert "vertical" in weight.source and "drives adds it" in weight.source
    assert "so friction= is the guides' drag alone" in c.message, c.message
    flat, _ = _drives()
    assert "(friction) and η" in flat.message and not [i for i in flat.inputs if i.name == "weight"], flat.message
    turned = _drives_of(Turned())  # turned about z: still level, no weight from rounding
    assert "(friction) and η" in turned.message, turned.message


def test_help_belts_says_drives_adds_the_weight_and_what_friction_is():
    text = " ".join(line.strip() for line in mech.belts_text().splitlines())
    assert "On a slide off level (a Z axis, stood up or inclined), drives adds the weight of what moves along it" in text
    assert "friction= is the guides' drag alone" in text and "never add the weight to it, or it counts twice" in text


def test_drives_of_a_train_whose_first_link_is_a_gear_stage_is_refused():
    """G2b final fixes (review N1): drives took the first belt or lead-screw link anywhere in the Train, so a gear
    stage before it was dropped silently (the torque, rpm and inertia read as if the screw were on the motor)."""
    from aicad.errors import AicadError
    from tests.mech.test_lead_screw import G20, Geared

    class Driven(Geared):
        def build(self):
            super().build()
            self.motor = Nema(17, 40 * mm).at(0 * mm, -40 * mm, 150 * mm)

        def train(self):
            lead = mech.LeadScrewPair(self.screw, self.nut)
            slide = mech.Slide(self.nut, along="+z", range=(0 * mm, 60 * mm), carried=[self.carriage, self.bearings],
                               rides=[self.rods])
            return mech.Train([(mech.Mesh(G20, G20), self.drive, self.driven), (lead, self.screw, slide)],
                              same_shaft=[(self.driven, self.screw)])

    s = Driven().record()
    with pytest.raises(AicadError) as exc:
        mech.drives_ok(s.motor, s.train(), accel=500 * mm / s_ ** 2, speed=10 * mm / s_)
    assert exc.value.code == "bad-check-args" and "first link" in exc.value.message, exc.value.message
    assert "via=" in exc.value.message, exc.value.message


@pytest.mark.parametrize("over, words", [
    ({"speed": -200 * mm / s_}, "drives speed is the slide's top speed, a finite size of 0 or more"),
    ({"accel": -2000 * mm / s_ ** 2}, "drives accel is the slide's peak acceleration, a finite size of 0 or more"),
    ({"accel": -0.001 * mm / s_ ** 2}, "drives accel is"),
    ({"force": math.nan * N}, "drives force is a finite force along the slide"),
    ({"friction": -5 * N}, "drives friction is the guides' drag, a finite force of 0N or more"),
])
def test_drives_refuses_a_negative_value(over, words):
    """R1 batch 10 B3: speed=-200mm/s passed all four results where +200 fails the torque ('at -3000rpm'); a negative
    accel or friction passed with 'nothing asked'. Each is refused at the line."""
    from aicad.errors import AicadError

    kw = {"accel": 2000 * mm / s_ ** 2, "speed": 200 * mm / s_, **over}
    a = Axis().record()
    with pytest.raises(AicadError) as exc:
        mech.drives_ok(a.motor, a.train(), **kw)
    assert exc.value.code == "bad-check-args" and words in exc.value.message, exc.value.message
    assert "*" in exc.value.message, exc.value.message  # names a value that works


@pytest.mark.parametrize("over", [{"speed": math.nan * mm / s_}, {"accel": math.inf * mm / s_ ** 2},
                                  {"friction": math.nan * N}, {"counter": math.inf * N},
                                  {"counter": (10 * N, math.inf * N)}])
def test_drives_refuses_a_non_finite_value(over):
    """R1 batch 10 B3: a NaN passed 'at nanrpm'."""
    from aicad.core.units import UnitError

    a = Axis().record()
    with pytest.raises(UnitError, match=f"drives {next(iter(over))}: must be a finite"):
        mech.drives_ok(a.motor, a.train(), **{"accel": 2000 * mm / s_ ** 2, "speed": 200 * mm / s_, **over})


def test_the_pull_out_is_never_read_at_a_negative_or_nan_speed():
    """R1 batch 10 B3: `_pullout_at` gave the 0rpm fraction for a negative rpm and the last for NaN."""
    from aicad.kits.mech.catalogue.drive_data import MOTOR_TORQUE, pullout_shape_at

    for bad in (-1.0, math.nan, math.inf):
        with pytest.raises(ModelError) as exc:
            pullout_shape_at(bad)
        assert exc.value.code == "bad-check-args"
        with pytest.raises(ModelError):
            MOTOR_TORQUE[(17, 40)].at_supply(bad, 24.0)
    assert pullout_shape_at(0.0) == pytest.approx(0.71)


def test_every_reader_of_a_steppers_torque_scales_it_by_its_set_current():
    """A NEMA 17 (2A winding) its driver sets to 0.5A gives a quarter of its torque wherever it is read: the torque
    rule and the any-coordinate drive's alike (#212)."""
    from types import SimpleNamespace

    from aicad.core.units import A
    from aicad.kits.mech.catalogue.data import NEMA17
    from aicad.kits.mech.kernel.balance_measured import _available
    from aicad.kits.mech.kernel.sizing_measured import stepper_torque

    def decl(current):
        return SimpleNamespace(motor=SimpleNamespace(spec=NEMA17), kind="stepper", supply=24.0, current=current,
                               current_by="the driver")

    share = 0.5 / NEMA17.torque.current
    assert share < 1
    whole, part = (stepper_torque(decl(a), NEMA17.torque, 300.0)[0] for a in (None, 0.5 * A))
    assert part == pytest.approx(share * whole)
    whole, part = (_available(decl(a), 300.0)[0] for a in (None, 0.5 * A))
    assert part == pytest.approx(share * whole)
    assert any(i.name == "set current" for i in _available(decl(0.5 * A), 300.0)[3])

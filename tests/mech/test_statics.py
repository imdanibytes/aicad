"""E5 (engine spec §2.5, §4 row E5): statics by
virtual work.

- **The engine** (`aicad.kits.mech.statics`, read on the model by `kits.mech.kernel.virtual_work.Statics`): a swinging
  bar's generalised force is m g (x cos + z sin) of its turn, its inertia its moment about the pivot; a block on a
  vertical slide's is its weight and its mass; a stated `Load` adds its virtual work; a spring's force and its wire's
  weight count.
- **`mech.balance_ok`**: a bar balanced by a zero-free-length spring passes with no residual; off balance it fails
  naming the worst pose and the spring change that balances it; the depth lamp's springs checked over both arms.
- **`mech.drives_ok` on any coordinate**: a `DcMotor` on a swing, refusals; the blower's impeller sized with a BLDC.
- **Bought parts' mass**: a `DcMotor` weighs its catalogue mass; a spring member weighs its wire.
"""
import math
import shutil
from pathlib import Path

import pytest

from aicad import build, build_file, mm, s
from aicad.errors import AicadError
from aicad.core.units import N, rpm
from aicad.kernel.mass import MassReader, mass_inertia
from aicad.kits import mech
from aicad.core.surroundings import STANDARD_GRAVITY as G
from aicad.kits.mech import DcMotor
from aicad.profile import Profile
from aicad.kits.structure.holds import Load

from tests.mech.e5_rigs import ZERO, Pendulum, balancing_a, statics

REPO = Path(__file__).resolve().parents[2]
IGNORE = shutil.ignore_patterns("out", ".aicad", "__pycache__", "exports", "renders", "fab")


@pytest.fixture(scope="module")
def plain():
    return build(Pendulum(), checks=False)


def _moment(result, parts):
    grams, c = MassReader(result.built, Profile()).centre(parts)
    return grams, c


@pytest.mark.parametrize("q", [-30.0, -10.0, 0.0, 25.0, 60.0])
def test_a_swinging_bars_generalised_force_is_its_weights_moment(plain, q):
    rig = plain.built.part
    grams, (x, _, z) = _moment(plain, [rig.bar, rig.tail])
    got = statics(plain, [rig.swing]).at((q,))
    a = math.radians(q)
    want = grams / 1000 * G * (x * math.cos(a) + z * math.sin(a)) / 1000  # N·m per radian
    assert got.gravity[0] == pytest.approx(want, rel=1e-6)
    assert got.members == (0.0,) and got.loads == (0.0,)


def test_a_swinging_bars_inertia_is_its_moment_about_the_pivot(plain):
    rig = plain.built.part
    nodes = [plain.built.children["bar"], plain.built.children["tail"]]
    grams, c, inertia = mass_inertia(nodes, Profile())
    want = (inertia[1][1] + grams * (c[0] ** 2 + c[2] ** 2)) * 1e-9  # g·mm² -> kg·m²
    for q in (-30.0, 20.0):
        assert statics(plain, [rig.swing]).at((q,)).inertia[0] == pytest.approx(want, rel=1e-6)


def test_a_block_on_a_vertical_slide_weighs_its_weight(plain):
    rig = plain.built.part
    grams = MassReader(plain.built, Profile())(rig.block)
    got = statics(plain, [rig.lift]).at((20.0,))
    assert got.gravity[0] == pytest.approx(-grams / 1000 * G, rel=1e-6)  # N, against +z
    assert got.inertia[0] == pytest.approx(grams / 1000, rel=1e-6)


def test_the_order_motions_are_listed_in_changes_nothing(plain):
    rig = plain.built.part
    one = statics(plain, [rig.swing, rig.lift]).at((15.0, 30.0))
    two = statics(plain, [rig.lift, rig.swing]).at((30.0, 15.0))
    assert one.gravity == pytest.approx(two.gravity[::-1]) and one.inertia == pytest.approx(two.inertia[::-1])


def test_a_stated_load_adds_its_virtual_work(plain):
    rig = plain.built.part
    load = Load(rig.tail.hook, (0 * N, 0 * N, -5 * N))
    for q in (0.0, 40.0):
        st = statics(plain, [rig.swing], loads=[load]).at((q,))
        assert st.loads[0] == pytest.approx(5 * rig.b / 1000 * math.cos(math.radians(q)), rel=1e-6)


def _balanced(off: float = 1.0):
    probe = build(type("P", (Pendulum,), {"spring": ZERO})(), checks=False)
    a = balancing_a(probe, ZERO) * off

    class Balanced(Pendulum):
        spring = ZERO

        def build(self):
            self.a = a
            super().build()

        def checks(self):
            yield mech.balance_ok(self, self.swing)

    return Balanced


def test_a_zero_free_length_spring_balances_a_bar_at_every_angle():
    result = build(_balanced()(), checks=False)
    rig = result.built.part
    st = statics(result, [rig.swing])
    for q in (-30.0, -5.0, 20.0, 60.0):
        got = st.at((q,))
        assert abs(got.total[0]) < 1e-6 * abs(got.gravity[0]) + 1e-9, got
        assert got.members[0] < 0 < got.gravity[0]


def test_balance_ok_passes_a_balanced_bar_and_names_the_fix_for_one_off_balance():
    result = build(_balanced()())
    [check] = [c for c in result.checks if c.name == "balance_ok"]
    assert check.passed and "0.0% of its largest gravity moment" in check.message, check.message
    assert "needs the springs measured or an anchor to adjust" in check.message  # a soft spring's +-10% F0 is 6.8%
    result = build(_balanced(1.2)())
    [check] = [c for c in result.checks if c.name == "balance_ok"]
    assert not check.passed
    assert "of its largest gravity moment" in check.message and "coil: initial tension" in check.message, check.message
    assert "leaves 0.0%" in check.message, check.message  # a zero-length spring: its rate alone balances it


def test_a_spring_member_weighs_its_wire_not_its_drawn_envelope():
    result = build(_balanced()(), checks=False)
    rig = result.built.part
    wire = rig.coil.own_grams()
    d, D, n = 0.6, 10.0, 60
    assert wire == pytest.approx(math.pi * d * d / 4 * (n + 1 + 2) * math.hypot(math.pi * D, d) * 7.85 / 1000)
    assert MassReader(result.built, Profile())(rig.coil) == pytest.approx(wire, rel=1e-9)  # mass() too (#91)


@pytest.mark.parametrize("kw, words", [
    (dict(within=2), "within is a fraction"),
    (dict(within=0.05, loads=[3]), "loads are structure.Load"),
])
def test_balance_ok_refusals(kw, words):
    class Bad(Pendulum):
        def checks(self):
            yield mech.balance_ok(self, self.swing, **kw)

    [check] = build(Bad()).checks
    assert not check.passed and words in check.message, check.message


def test_balance_ok_is_the_checking_assemblys():
    with pytest.raises(AicadError) as err:
        mech.balance_ok(Pendulum(), [])
    assert "checking assembly" in str(err.value)


# --- drives on any coordinate -----------------------------------------------------------------------------------------

class Driven(Pendulum):
    motor_name = "42BLF01"
    speed = 60.0
    ramp = 0.5

    def build(self):
        super().build()
        self.motor = DcMotor(self.motor_name).at(0 * mm, -150 * mm, 0 * mm)

    def checks(self):
        yield mech.drives_ok(self.motor, self.swing, speed=self.speed * rpm, accel=self.ramp * s, ratio=50)


def test_a_dc_motor_on_a_swing_holds_and_turns_it():
    [check] = build(Driven()).checks
    assert check.passed, check.message
    assert "42BLF01 bldc" in check.message and "statics" in check.message, check.message


def test_a_dc_motor_too_slow_for_its_ratio_fails():
    [check] = build(type("Fast", (Driven,), {"speed": 200.0})()).checks  # 10000rpm at the motor
    assert not check.passed and "past its 6548rpm no-load speed at 24V" in check.message, check.message


def test_a_dc_motor_weighs_its_catalogue_mass():
    result = build(Driven(), checks=False)
    # its body, pilot and shaft at its catalogue 300g (its holes and the shaft's flat a few tenths of a gram less)
    assert MassReader(result.built, Profile())(result.built.part.motor) == pytest.approx(300.0, rel=2e-3)


@pytest.mark.parametrize("kw, words", [
    (dict(speed=10 * mm / s, accel=1 * s), "a rotary coordinate"),
    (dict(speed=60 * rpm, accel=1 * s, ratio=-2), "ratio is motor turns"),
    (dict(speed=60 * rpm, accel=1 * s, drag=3), "FanLaw"),
    (dict(speed=60 * rpm, accel=1 * s, lead=8 * mm), "rotary one takes ratio"),
])
def test_drives_on_any_coordinate_refusals(kw, words):
    class Bad(Driven):
        def checks(self):
            yield mech.drives_ok(self.motor, self.swing, **kw)

    [check] = build(Bad()).checks
    assert not check.passed and words in check.message, check.message


def test_a_fan_law_scales_as_the_square_of_speed():
    fan = mech.FanLaw(0.02 * N * mm * 1000, at=4000 * rpm)
    assert fan.torque_at(2000) == pytest.approx(0.005)


# --- the probes' objects ---------------------------------------------------------------------------------------------

def _project(name: str, tmp_path) -> Path:
    return Path(shutil.copytree(REPO / "tests" / "fixtures" / name, tmp_path / name, ignore=IGNORE))


def test_the_depth_lamps_springs_balance_its_arms_or_say_by_how_much(tmp_path):
    root = _project("lamp_probe", tmp_path)
    [check] = build_file("parts/lamp_springs.py:Balanced", root=root).checks
    message = check.message
    assert "shoulder: residual" in message and "elbow: residual" in message, message
    assert "initial tension +-10% (a coiler's) moves it" in message, message
    # the probe's springs on the model's own masses (its shade's print by its infill): both arms over 5%, with the change
    # to each spring that balances them, its free length following its coils so its loops still take their pins (#346)
    assert not check.passed, message
    assert "spring_upper: initial tension 7.46 to" in message and "leaves" in message, message
    assert "43.7 active coils, its free length 70.2 to 83.8mm" in message, message


def test_the_depth_lamp_balanced_with_the_change_balance_ok_names(tmp_path):
    root = _project("lamp_probe", tmp_path)
    [check] = build_file("parts/lamp_springs.py:Rebalanced", root=root).checks
    assert check.passed, check.message


def test_the_blowers_impeller_is_driven_by_a_bldc(tmp_path):
    root = _project("blower_probe", tmp_path)
    result = build_file("parts/blower.py", root=root, only=["drives"])
    [check] = result.checks
    assert check.passed, check.message
    assert "42BLF01" in check.message and "drag" in check.message, check.message


@pytest.mark.parametrize("make, words", [
    (lambda: __import__("aicad.kits.mech", fromlist=["Nema"]).Nema(17, 40 * mm), "pull-out"),
    (lambda: __import__("aicad.kits.mech", fromlist=["Servo"]).Servo("SG90"), "SG90: stall"),
])
def test_a_stepper_or_a_servo_on_a_swing_reads_its_own_torque_line(make, words):
    class Other(Driven):
        def build(self):
            Pendulum.build(self)
            self.motor = make().at(0 * mm, -150 * mm, 0 * mm)

        def checks(self):
            yield mech.drives_ok(self.motor, self.swing, speed=10 * rpm, accel=1 * s, ratio=5)

    [check] = build(Other()).checks
    assert words in check.message and "statics" in check.message, check.message


def test_a_load_along_its_ports_own_way_turns_with_the_part():
    """`Load(port, 10N)` on a port that says `load="+y"` pushes along the part's own +y, not along the port's normal:
    100mm out it turns the arm at 1N·m at every angle, the arm carrying the direction round (#202)."""
    from aicad import Assembly, Box, Datum, Part, deg

    class Arm(Part):
        def build(self):
            self.body = Box(100 * mm, 10 * mm, 10 * mm)
            self.pivot_at = Datum.frame(at=(-50 * mm, 0 * mm, 5 * mm), normal="+z")
            self.tip_at = Datum.frame(at=(50 * mm, 0 * mm, 5 * mm), normal="+x")
            self.port("pivot", self.pivot_at)
            self.port("tip", self.tip_at, load="+y")

    class Rig(Assembly):
        def build(self):
            self.arm = Arm()
            self.swing = mech.Swing(self.arm, about=self.arm.pivot, range=(0 * deg, 90 * deg))

    result = build(Rig(), checks=False)
    top = result.built.part
    from aicad.kits.mech.kernel.virtual_work import Statics

    held = Statics(result.built, [top.swing], label="t", source=None, profile=result.profile,
                   loads=[Load(top.arm.tip, 10 * N)])
    assert [held.at((q,)).loads[0] for q in (0.0, math.radians(60))] == pytest.approx([1.0, 1.0], rel=1e-6)

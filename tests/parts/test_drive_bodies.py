"""The drive's bought-in parts as parts (G2b Task 3, spec §1): each builds one valid solid, process "none" with a
material; the drawing's extents; ports where the belt, the shaft and the screws are."""
import pytest

from aicad import Assembly, N, build, g, joint, m, mm
from aicad.kernel.evaluate import evaluate, port_frame
from aicad.kernel.faces import bounds, is_valid, solids_of, volume
from aicad.parts import Board, Foot, Idler, Nema, Pulley, Servo, ServoHorn
from aicad.parts import drive_data as dd
from aicad.process import MATERIALS


def _box(part) -> tuple:
    return tuple(round(c, 3) for c in bounds(evaluate(part).body.shape))


PARTS = [Pulley(20), Pulley(16), Pulley(20, belt=9 * mm), Idler(20), Idler(None), Idler(16), Servo("SG90"),
         Servo("MG90S"), ServoHorn("SG90", "single"), ServoHorn("SG90", "cross"), Foot("SJ5027"), Foot("SJ5023"),
         Foot("720"), Board("arduino_uno"), Board("eibotboard"), Board("skr_mini_e3_v3"), Board("mks_dlc32")]


@pytest.mark.parametrize("part", PARTS, ids=lambda p: f"{type(p).__name__}-{p.spec.name}")
def test_each_builds_one_valid_solid_bought_in(part):
    body = evaluate(part).body.shape
    assert is_valid(body) and len(solids_of(body)) == 1
    assert part.process == "none" and part.material in ("aluminium_6061", "servo", "nylon", "rubber", "fr4")
    result = build(part)
    assert result.ok and not [d for d in result.diagnostics if d.level == "warning"], [
        d.message for d in result.diagnostics]


def test_the_20t_pulley():
    x0, y0, z0, x1, y1, z1 = _box(Pulley(20))
    assert (x0, x1, z0, z1) == (-8.0, 8.0, 0.0, 14.5)  # hub 5.5 + flange 1 + face 7 + flange 1, Ø16
    built = evaluate(Pulley(20))
    belt = port_frame(built, built.part.belt)
    assert tuple(round(c, 6) for c in belt.origin) == (0.0, 0.0, 10.0) and tuple(belt.n) == (0.0, 0.0, 1.0)
    assert built.part.belt.hardware is dd.PULLEY_20T
    grub = port_frame(built, built.part.grub_a)
    assert tuple(round(c, 6) for c in grub.origin) == (8.0, 0.0, 3.25) and str(built.part.grub_a.hardware) == "M3 set screw"


def test_idlers():
    assert _box(Idler(20))[2:6:3] == (0.0, 8.5) and _box(Idler(20))[0] == -9.0  # 6.5 + 2 x 1, flanges Ø18
    assert _box(Idler(None))[0] == -9.0 and Idler(20, bore=5 * mm).spec.bore == 5 * mm


def test_the_sg90():
    x0, y0, z0, x1, y1, z1 = _box(Servo("SG90"))
    assert (round(x1 - x0, 3), y1 - y0, z0, z1) == (32.3, 12.2, 0.0, 30.3)  # tabs across, shaft top 30.3
    built = evaluate(Servo("SG90"))
    shaft = port_frame(built, built.part.shaft)
    assert tuple(round(c, 6) for c in shaft.origin) == (0.0, 0.0, 30.3)  # the output axis is the origin's
    holes = port_frame(built, built.part.tabs)
    xs = sorted(round(p[0], 3) for p in holes.points)
    assert round(xs[1] - xs[0], 3) == 27.1  # MCAD's 27.1, not the probe's 27.5
    mass = volume(built.body.shape) / 1000 * MATERIALS["servo"]
    assert mass == pytest.approx(9.0, abs=0.2)  # TowerPro's 9g: the fitted effective density


def test_the_horn_seats_on_the_shaft():
    class Lift(Assembly):
        def build(self):
            self.servo = Servo("SG90")
            self.horn = ServoHorn("SG90", "single")
            joint(self.servo.shaft, self.horn.hub)

    built = evaluate(Lift())
    tip = port_frame(built, built.part.horn.tip)
    assert round(tip.origin[0], 3) == 12.0 and round(tip.origin[2], 3) >= 30.3  # the arm 12mm out, above the shaft


def test_feet():
    assert _box(Foot("SJ5027"))[2:6:3] == (-7.9, 0.0)  # hangs below its mounting face
    assert _box(Foot("SJ5023"))[0] == -10.3
    built = evaluate(Foot("720"))
    screw = port_frame(built, built.part.screw)
    assert round(screw.origin[2], 3) == -1.7 and built.part.screw.hardware.name == "M3"


def test_boards():
    x0, y0, z0, x1, y1, z1 = _box(Board("eibotboard"))
    assert (round(x1 - x0, 3), z0, z1) == (56.896, 0.0, 11.6)  # 1.6 board + 10 components
    built = evaluate(Board("eibotboard"))
    pattern = port_frame(built, built.part.mounting)
    assert sorted({round(abs(p[0]), 3) for p in pattern.points}) == [24.13]
    assert built.part.mounting.hardware.name == "M3" and built.part.bottom.load is not None


def test_nema_takes_a_datasheet():
    motor = Nema(17, 40 * mm, torque=0.45 * N * m, inertia=60 * g * (10 * mm) ** 2)
    assert motor.spec.torque.holding == 0.45 * N * m and Nema(17).spec.torque.holding.to(N * m) == pytest.approx(0.48)

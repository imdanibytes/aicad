"""The drive's bought-in parts as parts (G2b Task 3, spec §1): each builds one valid solid, process "none" with a
material; the drawing's extents; ports where the belt, the shaft and the screws are."""
import pytest

from aicad import (M3, M3_HEATSET, Assembly, Box, Cylinder, Holes, N, Part, build, g, hole, joint, m, mm,
                   screw_fits)
from aicad.errors import AicadError
from aicad.kernel.evaluate import evaluate, port_frame
from aicad.kernel.faces import bounds, is_valid, solids_of, volume
from aicad.kits.cnc import Board
from aicad.parts import Foot
from aicad.kits.mech import Idler, Nema, Pulley, Servo, ServoHorn
from aicad.kits.cnc import board_data as bd
from aicad.kits.mech import drive_data as dd
from aicad.materials import density


def _box(part) -> tuple:
    return tuple(round(c, 3) for c in bounds(evaluate(part).body.shape))


PARTS = [Pulley(20), Pulley(16), Pulley(20, belt=9 * mm), Idler(20), Idler(None), Idler(16), Servo("SG90"),
         Servo("MG90S"), ServoHorn("SG90", "single"), ServoHorn("SG90", "cross"), Foot("SJ5027"), Foot("SJ5023"),
         Foot("720"), Board("arduino_uno"), Board("eibotboard"), Board("skr_mini_e3_v3"), Board("mks_dlc32")]


def _grams(part) -> float:  # the body's volume (cm3) over the material's density (g/cm3); Task 8 adds `mass()`
    return volume(evaluate(part).body.shape) / 1000 * density(part.material)


@pytest.mark.parametrize("part", PARTS, ids=lambda p: f"{type(p).__name__}-{p.spec.name}")
def test_each_builds_one_valid_solid_bought_in(part):
    body = evaluate(part).body.shape
    assert is_valid(body) and len(solids_of(body)) == 1
    assert part.process == "none" and part.material in ("aluminium_6061", "servo", "servo_mg90s", "nylon", "rubber",
                                                        "pcb_assembly")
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
    assert tuple(round(c, 6) for c in grub.origin) == (8.0, 0.0, 3.25)
    assert str(built.part.grub_a.hardware) == "M3 set screw"


def test_the_pulley_second_grub_and_the_idler_frames():
    built = evaluate(Pulley(20))
    grub = port_frame(built, built.part.grub_b)
    assert tuple(round(c, 6) for c in grub.origin) == (0.0, 8.0, 3.25) and tuple(grub.n) == (0.0, 1.0, 0.0)
    built = evaluate(Idler(20))
    belt, top, bore = (port_frame(built, getattr(built.part, n)) for n in ("belt", "top", "bore"))
    assert [round(f.origin[2], 6) for f in (bore, belt, top)] == [0.0, 4.25, 8.5]
    assert [tuple(f.n) for f in (bore, belt, top)] == [(0.0, 0.0, -1.0), (0.0, 0.0, 1.0), (0.0, 0.0, 1.0)]
    assert built.part.belt.hardware is dd.IDLER_20T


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
    assert _grams(Servo("SG90")) == pytest.approx(9.0, abs=0.2)  # TowerPro's 9g: the fitted effective density


def test_each_servo_weighs_its_datasheet():
    for name in ("SG90", "MG90S"):
        part = Servo(name)
        assert _grams(part) == pytest.approx(part.spec.mass.to(g), abs=0.2), name  # SG90 9g, MG90S 13.4g


def test_the_tab_holes_are_the_drawn_2mm():
    built = evaluate(Servo("SG90"))
    (bore,) = built.part.tab_holes.spec.segments
    assert bore.d.value == 2.0 and built.part.tabs.hardware.name == "M2"  # not ISO 273's 2.2
    assert tuple(round(c, 3) for c in port_frame(built, built.part.tabs).origin)[2] == 19.5  # the tab's top
    assert tuple(port_frame(built, built.part.tabs).n) == (0.0, 0.0, 1.0)
    assert tuple(port_frame(built, built.part.base).n) == (0.0, 0.0, -1.0)


def _lift(name="SG90", style="single"):
    class Lift(Assembly):
        def build(self):
            self.servo = Servo(name)
            self.horn = ServoHorn(name, style)
            joint(self.servo.shaft, self.horn.hub)

    return evaluate(Lift())


def test_the_horn_seats_over_the_spline():
    built = _lift()
    tip = port_frame(built, built.part.horn.tip)
    # the hub rests on the case top (27), over the 3.3mm spline: the arm's midplane 4 - 1.5/2 up the hub
    assert tuple(round(c, 3) for c in tip.origin) == (12.0, 0.0, 30.25)
    assert tuple(round(c, 6) for c in tip.n) == (1.0, 0.0, 0.0)
    built = _lift("MG90S")  # its spline stands 4.1 over the case, which tops at 28.4
    assert round(port_frame(built, built.part.horn.tip).origin[2], 3) == 28.4 + 4 - 0.75


def test_the_horn_hub_is_bored_for_the_spline():
    horn = evaluate(ServoHorn("SG90", "single")).body.shape
    x0, y0, z0, x1, y1, z1 = bounds(horn)
    assert (round(z0, 3), round(z1, 3)) == (0.0, 4.0)  # the hub 4 tall, its bottom on the case top when seated
    deeper = evaluate(ServoHorn("MG90S", "single")).body.shape  # its spline stands 4.1 over the case: a deeper bore
    assert volume(deeper) < volume(horn) - 1.0


def test_horn_arms_and_a_servo_it_refuses():
    for style, tips in (("single", 1), ("double", 2), ("cross", 4)):
        part = ServoHorn("SG90", style)
        assert len(part.spec.arms) == tips
        built = _lift("SG90", style)
        assert tuple(round(c, 3) for c in port_frame(built, built.part.horn.tip).origin)[:2] == (12.0, 0.0)
        x0, y0, z0, x1, y1, z1 = _box(ServoHorn("SG90", style))
        assert (x0 < -11.9, y0 < -11.9) == (tips > 1, tips > 2) and x1 == 12.0  # the 180deg and 90/270deg arms
    with pytest.raises(AicadError) as e:
        ServoHorn("SG91", "single")
    assert e.value.code == "bad-part"
    with pytest.raises(AicadError):
        ServoHorn("SG90", "triple")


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


def test_the_uno_holes_are_not_mirrored():
    """The asymmetric Uno: each hole, placed in the world on the n -z mounting face, is where the drawing puts it."""
    built = evaluate(Board("arduino_uno"))
    pattern = port_frame(built, built.part.mounting)
    assert tuple(pattern.n) == (0.0, 0.0, -1.0)
    world = sorted((round(float(pattern.point(u, v)[0]), 2), round(float(pattern.point(u, v)[1]), 2))
                   for u, v in pattern.points)
    drawn = sorted((round(x - 34.29, 2), round(y - 26.67, 2))
                   for x, y in ((13.97, 2.54), (15.24, 50.8), (66.04, 35.56), (66.04, 7.62)))
    assert world == drawn
    top, bottom = port_frame(built, built.part.top), port_frame(built, built.part.bottom)
    assert (round(top.origin[2], 3), tuple(top.n)) == (1.6, (0.0, 0.0, 1.0)) and tuple(bottom.n) == (0.0, 0.0, -1.0)


class Standoffs(Part):
    """A 90 x 70 x 4mm tray with four Ø8 x 5mm standoffs on the Uno's holes, an M3 heat-set insert in each."""

    process = "fdm"

    def build(self):
        self.tray = Box(90 * mm, 70 * mm, 4 * mm)
        self.standoffs = Cylinder(4 * mm, 5 * mm).on(self.tray.top).at_each(bd.ARDUINO_UNO.pattern())
        self.inserts = Holes(hole.insert(M3_HEATSET)).through(self.standoffs.top)
        self.port("board", self.inserts, hardware=M3_HEATSET)


class Mounted(Assembly):
    def build(self):
        self.tray = Standoffs()
        self.pcb = Board("arduino_uno")
        joint(self.tray.board, self.pcb.mounting)

    def checks(self):
        yield screw_fits(M3, 8 * mm, through=self.pcb.mounting_holes, into=self.tray.inserts)


def test_a_board_screws_down_from_above_into_its_standoffs():
    """Stuck point 6 (A1 after-probe 3): the board's holes are drilled from its top, so an M3 driven down through
    them into the standoffs' inserts below runs the inserts' way; its `mounting` port stays on the underside."""
    result = build(Mounted())
    [c] = [c for c in result.checks if c.name.startswith("screw_fits")]
    assert c.passed, c.message
    assert c.message == "M3x8 engages 6.4mm in the 6.7mm insert hole (needs 4.7mm), coaxial within 0.00mm"


def test_boards_weigh_what_boards_do():
    # Arduino's own 25g (A000066's weight, typical for the Uno alone); the pcb_assembly density is fitted to it
    assert _grams(Board("arduino_uno")) == pytest.approx(25.0, abs=0.5)
    for name, lo, hi in (("skr_mini_e3_v3", 25, 60), ("mks_dlc32", 25, 60), ("eibotboard", 8, 25)):
        assert lo <= _grams(Board(name)) <= hi, name


def test_nema_takes_a_datasheet():
    motor = Nema(17, 40 * mm, torque=0.45 * N * m, inertia=60 * g * (10 * mm) ** 2)
    assert motor.spec.torque.holding == 0.45 * N * m and Nema(17).spec.torque.holding.to(N * m) == pytest.approx(0.48)

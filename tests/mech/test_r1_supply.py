"""drives(..., supply=) (R1 spec §3): a NEMA 23 reads its pull-out at the highest curve at or under the supply, past
1200rpm as 1/speed (Gecko) to 2400rpm; a NEMA 23 needs a supply; a NEMA 17's MOONS curves are 24V. On the G2b belt
axis of tests/mech/test_sizing.py (a 20T pulley: 200mm/s is 300rpm)."""
import pytest

from aicad import N, build, g, m, mm, s
from aicad.kits import mech
from aicad.parts import Nema
from tests.mech.test_sizing import Axis

CM2 = (10 * mm) ** 2


class Supplied(Axis):
    supply = None
    model = "23HS22-2804S"

    def motor_part(self):
        return Nema(23, model=self.model) if self.model else Nema(17, self.motor_length)

    def checks(self):
        yield mech.drives(self.motor, self.train(), accel=self.accel, speed=self.speed, friction=self.friction,
                          supply=self.supply)


def _drives(**attrs):
    result = build(type("S", (Supplied,), attrs)())
    return next(c for c in result.checks if c.name.startswith("drives"))


def _input(c, name):
    return next(i for i in c.inputs if i.name == name)


def test_a_nema_23_needs_its_supply():
    c = _drives()
    assert c.status == "fail" and "pull-out depends on its driver's supply: give it, drives(..., supply=48)" in \
        c.message and "24V, 45V, 75V" in c.message, c.message


@pytest.mark.parametrize("supply, fraction, words", [
    (24, 68 / 102, "M-2222-3.0's curve, its closest twin at 24V (for a 24V supply)"),
    (48, 76 / 102, "M-2222-3.0's curve, its closest twin at 45V (for a 48V supply)"),
])
def test_the_curve_at_or_under_the_supply(supply, fraction, words):
    c = _drives(supply=supply)
    assert c.status == "pass" and words in c.message, c.message
    assert _input(c, "pull-out").value == pytest.approx(fraction) and _input(c, "pull-out").provenance == "typical"
    assert _input(c, "supply").value == supply


def test_past_the_curve_as_one_over_speed_then_refused():
    c = _drives(supply=24, speed=1200 * mm / s, accel=200 * mm / s ** 2)  # 1800rpm
    assert _input(c, "pull-out").value == pytest.approx(8 / 102 * 1200 / 1800)
    assert "past 1200rpm as 1/speed (Gecko)" in c.message
    c = _drives(supply=24, speed=1700 * mm / s, accel=200 * mm / s ** 2)  # 2550rpm
    assert c.status == "fail" and "(read to 1200rpm, carried as 1/speed to 2400rpm): slow it" in c.message, c.message


def test_a_higher_supply_is_named_when_short_at_speed():
    c = _drives(supply=24, speed=1000 * mm / s, accel=3000 * mm / s ** 2)  # 1500rpm
    assert c.status == "fail" and "or a higher supply (45V: its pull-out holds to higher speeds)" in c.message, \
        c.message


def test_a_nema_17_reads_moons_24v_curve_at_24v_and_over():
    assert _drives(model="", supply=48).status == "pass"
    c = _drives(model="", supply=12)
    assert c.status == "fail" and "no pull-out curve at 12V or under" in c.message and "24V or more" in c.message


@pytest.mark.parametrize("supply", ["48V", 0, -12, True])
def test_a_supply_is_a_plain_positive_number_of_volts(supply):
    result = build(type("S", (Supplied,), {"supply": supply})())
    [c] = [c for c in result.checks if not c.passed]
    assert "supply is the driver's supply in volts, a plain number like 48 (supply=48)" in c.message, c.message


def test_a_declared_nema_17_without_a_table_has_moons_shape_at_24v_and_over_only():
    """A NEMA 17 with no table (20mm) and a datasheet's values takes MOONS' curve shape: the 24V one."""
    own = lambda self: Nema(17, 20 * mm, torque=0.2 * N * m, inertia=20 * g * CM2)  # noqa: E731
    assert _drives(motor_part=own, supply=48).status == "pass"
    c = _drives(motor_part=own, supply=12)
    assert c.status == "fail" and "no pull-out curve at 12V or under" in c.message and "24V or more" in c.message

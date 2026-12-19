"""drives(..., supply=) (R1 spec §3): a NEMA 23 reads its pull-out at the highest curve at or under the supply, past
1200rpm as 1/speed (Gecko) to 2400rpm; a NEMA 23 needs a supply; a NEMA 17's MOONS curves are 24V. On the G2b belt
axis of tests/mech/test_sizing.py (a 20T pulley: 200mm/s is 300rpm)."""
import pytest

from aicad import N, build, g, m, mm, s
from aicad.kits import mech
from aicad.kits.mech import Nema
from tests.mech.test_sizing import Axis

CM2 = (10 * mm) ** 2


class Supplied(Axis):
    supply = None
    model = "23HS22-2804S"

    def motor_part(self):
        return Nema(23, model=self.model) if self.model else Nema(17, self.motor_length)

    def checks(self):
        yield mech.drives_ok(self.motor, self.train(), accel=self.accel, speed=self.speed, friction=self.friction,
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
    (24, 62 / 102, "M-2222-3.0's curve, its closest twin at 24V (for a 24V supply)"),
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


# --- the batch-3 review (T6-I1, the T6 minors) --------------------------------------------------------------------


def test_a_declared_nema_23s_pull_out_is_typical_not_datasheet():
    """T6-I1: a Nema(23, torque=, inertia=) has no curve of its own: the lower of Novanta's, assumed, so `typical`."""
    own = lambda self: Nema(23, torque=1.26 * N * m, inertia=300 * g * CM2)  # noqa: E731
    c = _drives(motor_part=own, supply=48)
    assert _input(c, "pull-out").provenance == "typical", _input(c, "pull-out")
    assert "the lower of Novanta's two curves" in _input(c, "pull-out").source


def test_a_model_with_its_own_curve_reads_it_as_the_datasheets():
    """An own-curve model (Novanta's M-2222-3.0) through drives: its curve, holding and rotor are the maker's."""
    c = _drives(model="M-2222-3.0", supply=48)
    assert c.status == "pass" and "Novanta's curve at 45V (for a 48V supply)" in c.message, c.message
    assert [_input(c, n).provenance for n in ("pull-out", "holding", "rotor")] == ["datasheet"] * 3
    assert _input(c, "pull-out").value == pytest.approx(76 / 102)


def test_the_makers_holding_and_an_assumed_rotor():
    """The 23HS22's holding torque is its maker's drawing's (StepperOnline, read 2026-10-27: a datasheet; a
    reseller's, typical, before), its rotor assumed (the M-2222's: typical)."""
    c = _drives(supply=48)
    assert [_input(c, n).provenance for n in ("holding", "rotor")] == ["datasheet", "typical"]
    assert "StepperOnline" in _input(c, "holding").source and "M-2222-3.0" in _input(c, "rotor").source


def test_the_roll_off_speeds_in_the_messages_come_from_the_curve():
    """Past the curve's last reading (1200rpm) as 1/speed to ROLL_OFF times it (2400rpm): the words are derived."""
    from aicad.kits.mech import drive_data as dd

    c = _drives(supply=24, speed=1700 * mm / s, accel=200 * mm / s ** 2)  # 2550rpm
    last = dd.M2222_CURVES[0][1][-1][0]
    assert f"read to {last:g}rpm, carried as 1/speed to {dd.ROLL_OFF.value * last:g}rpm" in c.message, c.message


def test_a_higher_supply_past_the_motors_useful_voltage_is_not_offered():
    """Gecko's 32·√L: the 23HS22's 2.5mH winding gains little past about 51V. Batch 7 (audit I6): "a higher supply up
    to about 51V" was offered at 48V, and 51V read the same 45V curve (no curve lies between): no supply is offered,
    the reason is said, and a curve past the rule is credited as measured, said so where it is read."""
    c = _drives(supply=48, speed=1300 * mm / s, accel=6000 * mm / s ** 2)
    assert c.status == "fail", c.message
    assert "up to about 51V" not in c.message and "a higher supply (" not in c.message, c.message
    assert "not a higher supply: its next curve is 75V, past the about 51V its 2.5mH winding makes use of (Gecko's " \
           "32·√L)" in c.message, c.message
    assert _drives(supply=51, speed=1300 * mm / s, accel=6000 * mm / s ** 2).message == c.message.replace(
        "for a 48V supply", "for a 51V supply")
    at75 = _drives(supply=75, speed=1300 * mm / s, accel=6000 * mm / s ** 2)
    assert "its 75V curve credited as measured, past the about 51V Gecko's 32·√L gives its 2.5mH winding" in \
        at75.message, at75.message


def test_a_named_supply_changes_the_result():
    """Audit I6: the supply a short torque names is one with a curve within the winding's rule, and giving it reads
    that curve."""
    c = _drives(supply=24, speed=1000 * mm / s, accel=3000 * mm / s ** 2)
    assert "or a higher supply (45V: its pull-out holds to higher speeds)" in c.message, c.message
    named = _drives(supply=45, speed=1000 * mm / s, accel=3000 * mm / s ** 2)
    assert named.expected.value > c.expected.value and "at 45V (for a 45V supply)" in named.message, named.message

"""NEMA 23 by model and supply (R1 spec §2): the listed models with their holding torque, rotor inertia and pull-out
curves at 24, 45 and 75V (Novanta's, read to about ±10%; a model with no curve of its own its twin's), past the
curve as 1/speed (Gecko) to twice its last speed; a braked model; a declared NEMA 23 the lower of Novanta's curves."""
import pytest

from aicad import N, g, m, mm
from aicad.parts import Nema, PartError, data, drive_data as dd

CM2 = (10 * mm) ** 2


def test_the_models():
    m22 = dd.nema23_model("23HS22-2804S")
    assert m22.length.value == 56 and m22.torque.holding.to(N * m) == pytest.approx(1.2)
    assert m22.torque.rotor.source is dd.ROTOR_23_TYPICAL and m22.torque.twin == "M-2222-3.0"
    pkp = dd.nema23_model("PKP268D28M-L")
    assert pkp.brake.to(N * m) == pytest.approx(2.26) and pkp.brake.source is dd.BRAKE_TYPICAL
    assert dd.nema23_model("M-2231-3.0").torque.twin == "" and dd.nema23_model("M-2231-3.0").torque.source is \
        dd.NOVANTA_23
    with pytest.raises(PartError) as exc:
        dd.nema23_model("23HS45")
    assert "23HS22-2804S, 23HS30-2804S" in exc.value.message and "drives(..., supply=)" in exc.value.message


@pytest.mark.parametrize("supply, rpm, volts, mnm, past", [
    (24, 300, 24, 800.0, False),  # 68N·cm of the M-2222's 102 at 300rpm, x 1.2N·m
    (24, 1500, 24, 75.3, True),   # 8N·cm at 1200, then 1/speed: x 1200/1500
    (48, 1500, 45, 169.4, True),  # 48V reads the 45V curve: 18N·cm at 1200
    (75, 1500, 75, 470.6, True),
    (48, 600, 45, 670.6, False),
])
def test_the_23hs22_by_supply(supply, rpm, volts, mnm, past):
    t = dd.nema23_model("23HS22-2804S").torque
    fraction, curve, beyond = t.at_supply(rpm, supply)
    assert curve == volts and beyond is past
    assert fraction * 1200 == pytest.approx(mnm, abs=0.1)


@pytest.mark.parametrize("supply, rpm", [(None, 300), (12, 300), (48, 2500)])
def test_no_curve_without_a_supply_under_its_lowest_or_past_twice_its_last_speed(supply, rpm):
    fraction, _, _ = dd.nema23_model("23HS22-2804S").torque.at_supply(rpm, supply)
    assert fraction is None


def test_a_nema_17s_moons_curve_is_24v():
    t = data.nema(17).torque
    assert t.supplies() == (24.0,) and t.at_supply(300, 24)[1] == 24.0 and t.at_supply(300, 12)[0] is None
    assert t.at_supply(300, 48)[0] == t.pullout_at(300)


def test_a_motor_by_model_and_its_brake():
    motor = Nema(23, model="PKP268D28M-L")
    assert motor.spec.length.value == 112.5 and motor.spec.shaft.value == 8 and motor.spec.brake is not None
    assert motor.spec.part == 'Nema(23, model="PKP268D28M-L")' and motor.spec.name == "NEMA23 PKP268D28M-L"
    own = Nema(23, model="23HS22-2804S", brake=1.5 * N * m)
    assert own.spec.brake.to(N * m) == pytest.approx(1.5)
    with pytest.raises(PartError) as exc:
        Nema(17, model="23HS22-2804S")
    assert "models for NEMA 23 only" in exc.value.message
    assert Nema(23, 56 * mm, model="23HS22-2804S").spec.length.value == 56  # its own length, restated
    with pytest.raises(PartError) as exc:
        Nema(23, 77 * mm, model="23HS22-2804S")
    assert "23HS22-2804S at 56mm only" in exc.value.message and "without length=" in exc.value.message


def test_a_declared_nema_23_takes_the_lower_of_novantas_curves():
    t = Nema(23, torque=1.26 * N * m, inertia=300 * g * CM2).spec.torque
    assert t.source is dd.NEMA23_SHAPE_SOURCE and t.supplies() == (24.0, 45.0, 75.0)
    fraction, volts, _ = t.at_supply(600, 48)
    assert volts == 45 and fraction == pytest.approx(min(57 / 102, 53 / 169))

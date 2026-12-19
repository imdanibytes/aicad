"""NEMA 23 by model and supply (R1 spec §2): the listed models with their holding torque, rotor inertia and pull-out
curves at 24, 45 and 75V (Novanta's, read to about ±10%; a model with no curve of its own its twin's), past the
curve as 1/speed (Gecko) to twice its last speed; a braked model; a declared NEMA 23 the lower of Novanta's curves."""
import pytest

from aicad import N, g, m, mm
from aicad.kits.mech import Nema, drive_data as dd
from aicad.parts import PartError
from aicad.kits.mech.catalogue import data

CM2 = (10 * mm) ** 2


def test_the_models():
    m22 = dd.nema23_model("23HS22-2804S")
    assert m22.length.value == 56 and m22.torque.holding.to(N * m) == pytest.approx(1.26)
    assert m22.torque.rotor.source is dd.ROTOR_23_TYPICAL and m22.torque.twin == "M-2222-3.0"
    pkp = dd.nema23_model("PKP268D28M-L")
    assert pkp.brake.to(N * m) == pytest.approx(2.26) and pkp.brake.source is dd.BRAKE_TYPICAL
    assert dd.nema23_model("M-2231-3.0").torque.twin == "" and dd.nema23_model("M-2231-3.0").torque.source is \
        dd.NOVANTA_23
    with pytest.raises(PartError) as exc:
        dd.nema23_model("23HS45")
    assert "23HS22-2804S, 23HS30-2804S" in exc.value.message and "drives(..., supply=)" in exc.value.message


@pytest.mark.parametrize("supply, rpm, volts, mnm, past", [
    (24, 300, 24, 729.4, False),  # 62N·cm of the M-2222's 102 at 300rpm, x 1.2N·m (batch 7: the fact-check's 62)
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
    assert 'Nema(23, model="23HS22-2804S")' in exc.value.message, exc.value.message  # T6-I2: the fix that works
    assert Nema(23, 56 * mm, model="23HS22-2804S").spec.length.value == 56  # its own length, restated
    with pytest.raises(PartError) as exc:
        Nema(23, 77 * mm, model="23HS22-2804S")
    assert "23HS22-2804S at 56mm only" in exc.value.message and "without length=" in exc.value.message


def test_a_declared_nema_23_takes_the_lower_of_novantas_curves():
    t = Nema(23, torque=1.26 * N * m, inertia=300 * g * CM2).spec.torque
    assert t.source is dd.NEMA23_SHAPE_SOURCE and t.supplies() == (24.0, 45.0, 75.0)
    fraction, volts, _ = t.at_supply(600, 48)
    assert volts == 45 and fraction == pytest.approx(min(57 / 102, 53 / 169))


# --- the batch-3 review (T6-I2, the T6 minors) --------------------------------------------------------------------


@pytest.mark.parametrize("call", [
    lambda: Nema(model="23HS22-2804S"),  # no size: the natural call
    lambda: Nema(17, model="23HS22-2804S"),
    lambda: data.nema(model="23HS22-2804S"),
])
def test_a_model_without_size_23_names_nema_23_with_that_model(call):
    """T6-I2: the refusal points at the model asked for, Nema(23, model=...), not at a NEMA 17 by length."""
    with pytest.raises(PartError) as exc:
        call()
    assert 'Nema(23, model="23HS22-2804S")' in exc.value.message, exc.value.message
    assert "Nema(17, length=" not in exc.value.message, exc.value.message


def test_an_unknown_model_on_another_size_lists_the_models_and_the_size_by_length():
    with pytest.raises(PartError) as exc:
        Nema(17, model="17HS4401")
    message = exc.value.message
    assert "23HS22-2804S" in message and "Nema(17, length=" in message and 'Nema(23, model="17HS4401")' not in message


def test_a_declared_nema_23_with_torque_only_names_the_models():
    """The torque-data refusal names the NEMA 23 models beside NEMA 17's table."""
    with pytest.raises(PartError) as exc:
        Nema(23, torque=1.26 * N * m)
    message = exc.value.message
    assert 'Nema(23, model="23HS22-2804S")' in message and "NEMA 17 at 34, 40, 48 and 60mm" in message, message


def test_the_part_line_reproduces_a_brake_of_your_own():
    """NemaSpec.part is the call that makes this spec: a model's own brake is the model's, one you give is said."""
    assert data.nema(23, model="PKP268D28M-L").part == 'Nema(23, model="PKP268D28M-L")'
    own = data.nema(23, model="23HS22-2804S", brake=1.5 * N * m)
    assert own.part == 'Nema(23, model="23HS22-2804S", brake=1.5*N*m)', own.part
    assert eval(own.part, {"Nema": Nema, "N": N, "m": m}).spec == own
    plain = data.nema(23, brake=2 * N * m)
    assert plain.part == "Nema(23, length=55*mm, brake=2*N*m)", plain.part


def test_the_catalog_line_gives_the_supplies_and_the_brake():
    extra = data.NEMA23_PKP268_BRAKE.extra()
    assert extra["torque.supplies()"] == "24/45/75V (M-2231-3.0's curves)" and extra["brake"] == "2.26N·m", extra
    assert data.NEMA23_M_2222.extra()["torque.supplies()"] == "24/45/75V", data.NEMA23_M_2222.extra()


def test_the_star_import_has_the_nema_23_models():
    """T6 concern: `from aicad.kits.mech import *` gives the six NEMA23_* model constants (the mech kit's catalogue,
    open core O5)."""
    import aicad.kits.mech as parts

    names = {"NEMA23_23HS22", "NEMA23_23HS30", "NEMA23_PKP268", "NEMA23_PKP268_BRAKE", "NEMA23_M_2222",
             "NEMA23_M_2231"}
    assert names <= set(parts.__all__), names - set(parts.__all__)


def test_the_roll_off_is_labelled_assumed_and_the_twin_note_says_it_is_scaled_by_holding():
    """ROLL_OFF's 2x is a judgement, not Gecko's: its source says so; the twin's curve is scaled by holding torque
    (the optimistic end), and its note says so."""
    assert dd.ROLL_OFF.value == 2.0 and dd.ROLL_OFF.source.note.startswith("assumed:")
    assert dd.ROLL_OFF.source.kind == "typical" and dd.ROLL_OFF.source.url == dd.GECKO.url
    assert "holding torque" in dd.TWIN.note and "optimistic" in dd.TWIN.note, dd.TWIN.note


def test_a_nema_23_of_your_own_screw_drops_the_catalogs_assumed_label():
    """B2 follow-up: dataclasses.replace(NEMA23, screw=M5), the way the catalog line says to make your own, prints its
    own screw, not the catalog M4's "assumed" label."""
    import dataclasses

    from aicad.catalog import M4, M5

    assert data.NEMA23.extra()["screw"].startswith("M4 (assumed:")
    assert dataclasses.replace(data.NEMA23, screw=M5).extra()["screw"] == "M5"
    assert dataclasses.replace(data.NEMA23, screw=M4).extra()["screw"].startswith("M4 (assumed:")


def test_a_model_on_a_size_that_is_no_number_is_refused_cleanly():
    """Batch 4 (B3 minor): an unhashable size raised a stray TypeError on the way to the refusal."""
    with pytest.raises(PartError) as exc:
        Nema([17], model="zzz")
    assert "the mech kit has models for NEMA 23 only" in exc.value.message, exc.value.message


# --- batch 7 (audit m5, m10; the fact-check) ------------------------------------------------------------------------


def test_a_negative_brake_is_refused_naming_the_field():
    """Audit m10: brake=-1*N*m printed "its brake's -1N·m"; 0 (no torque) is still taken."""
    with pytest.raises(PartError) as exc:
        Nema(23, model="23HS22-2804S", brake=-1 * N * m)
    assert "Nema brake -1N·m: a power-off brake's static torque is 0N·m or more" in exc.value.message, \
        exc.value.message
    assert "brake=1.5*N*m" in exc.value.message
    assert Nema(23, model="23HS22-2804S", brake=0 * N * m).spec.brake.value == 0


def test_the_pkp268d28aa_cites_the_listing_it_was_read_from():
    """Audit m5: the AA's 76mm and 494g·cm² are Proax's listing, not the M-L's datasheet."""
    aa, ml = dd.nema23_model("PKP268D28AA"), dd.nema23_model("PKP268D28M-L")
    assert aa.length.source is dd.ORIENTAL_PKP_AA and aa.torque.rotor.source is dd.ORIENTAL_PKP_AA
    assert "proax.ca" in dd.ORIENTAL_PKP_AA.url and ml.length.source is dd.ORIENTAL_PKP
    assert "PKP268D28AA" not in dd.ORIENTAL_PKP.title


def test_the_m2222s_24v_curve_at_300rpm_is_the_fact_checks_62():
    """The fact-check: 62N·cm (88oz-in) at 300rpm on 24V, not 68 (the curve reaches 68 near 245rpm)."""
    assert dd.M2222_CURVES[0][1][1] == (300, pytest.approx(62 / 100 / 1.02))
    assert "62" in dd.NOVANTA_23.note

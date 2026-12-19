"""Physical units (G2b Task 1, spec §3, §9.1): mass, time and their products beside lengths and angles; each named
dimension keeps its own unit, so every old quantity, message and key reads as before."""
import pytest

import aicad
from aicad import N, deg, g, kg, m, mm, mm2, mm3, rpm, s
from aicad.core.units import Hz, Quantity, UnitError, require


def test_the_spec_numbers():
    """Spec §9.1: 0.4*N*m / (6.37*mm) is about 62.8N, and 1.2*kg * 2000*mm/s**2 is 2.4N."""
    pull = 0.4 * N * m / (6.37 * mm)
    assert pull.dim == "force" and pull.value == pytest.approx(62.794, abs=1e-3) and str(pull).endswith("N")
    assert 1.2 * kg * 2000 * mm / s ** 2 == 2.4 * N


def test_named_dimensions_keep_their_own_unit():
    torque = 0.4 * N * m
    assert (torque.dim, torque.value, str(torque)) == ("torque", pytest.approx(0.4), "0.4N·m")
    assert torque.to_plain() == {"value": pytest.approx(0.4), "unit": "N*m"}
    assert (55 * N * mm).to(N * m) == pytest.approx(0.055)
    assert (200 * mm / s).dim == "speed" and str(2000 * mm / s ** 2) == "2000mm/s²"
    assert (1.2 * kg).dim == "mass" and (1.2 * kg).value == pytest.approx(1200)  # masses stay in grams
    assert (300 * rpm).dim == "angular speed" and (360 * deg) / (60 * s) == 1 * rpm
    assert (110 * Hz).dim == "frequency" and str(80 * N / mm) == "80N/mm"


def test_inertia_and_its_ratio():
    """The probe's gantry: 1.2kg on a 20T pulley (r 6.365mm) reflects 486g·cm², about 9 times a 54g·cm² rotor."""
    j = 1.2 * kg * (6.365 * mm) ** 2
    assert j.dim == "inertia" and j.to(g * (10 * mm) ** 2) == pytest.approx(486.16, abs=0.01)
    assert j / (54 * g * (10 * mm) ** 2) == pytest.approx(9.0, abs=0.01)


def test_a_belt_section_times_its_density_is_a_mass_per_metre():
    per_m = (1.38 * mm * 6 * mm) * (1.33 * g / (10 * mm) ** 3)
    assert per_m.dim == "linear density" and per_m.to(g / m) == pytest.approx(11.01, abs=0.01)


def test_a_product_with_no_name_is_a_compound():
    q = (3 * mm2) * (5 * N)
    assert q.dim == "L3 M1 T-2 A0" and str(q) == "1.5e+07g·mm³/s²" and q.to_plain()["unit"] == "g*mm3/s2"
    assert q / (3 * mm2) == 5 * N  # and back to a name
    assert Quantity(q.value, q.dim) == q  # a cache key (["quantity", value, dim]) rebuilds it


def test_old_dimensions_and_messages_are_unchanged():
    assert (3 * mm) * (4 * mm) == 12 * mm2 and str(12 * mm2) == "12mm²" and (24 * mm3) / (2 * mm) == 12 * mm2
    assert Quantity(1.24, "density").to_plain() == {"value": 1.24, "unit": "g/cm3"}
    with pytest.raises(UnitError, match=r"cannot multiply 3mm by 2deg \(only by plain numbers\)$"):
        (3 * mm) * (2 * deg)
    with pytest.raises(UnitError, match=r"2mm / 4mm² is a length⁻¹"):
        (2 * mm) / (4 * mm2)
    with pytest.raises(UnitError, match=r"cannot raise 30deg to a power"):
        (30 * deg) ** 2
    with pytest.raises(UnitError, match="cannot add 2N"):
        2 * N + 3 * mm
    for a, b in ((30 * deg, 2 * deg), (30 * deg, 2 * s), (2 * s, 30 * deg)):
        with pytest.raises(UnitError, match=rf"cannot multiply {a} by {b} \(only by plain numbers\)$"):
            a * b


def test_an_angle_still_divides_by_time_and_only_so():
    assert 30 * deg / (2 * s) == (30 * deg / (2 * s)) and (30 * deg / (2 * s)).dim == "angular speed"
    assert (30 * deg / (5 * s)) == 1 * rpm and 2 * (1 * rpm) * (30 * s) == 360 * deg
    assert ((1 * rpm) * (60 * s)).dim == "angle" and (60 * s * (1 * rpm)).to(deg) == pytest.approx(360)
    assert (360 * deg / (1 * rpm)) == 60 * s and (30 * deg) / 2 == 15 * deg and 2 * (30 * deg) == 60 * deg
    for a, b in ((30 * deg, 2 * Hz), (2 * s, 30 * deg), (3 * mm, 2 * deg)):
        with pytest.raises(UnitError, match=rf"cannot divide {a} and {b}"):
            a / b
    with pytest.raises(UnitError, match=r"cannot multiply 1rpm by 2rpm"):
        (1 * rpm) * (2 * rpm)


def test_a_compound_with_several_units_below_the_line_is_parenthesised():
    assert str(Quantity(2, "L-1 M1 T-1 A0")) == "2g/(mm·s)"
    assert Quantity(2, "L-1 M1 T-1 A0").to_plain()["unit"] == "g/(mm*s)"
    assert str(Quantity(2, "L1 M0 T-2 A-1")) == "2mm/(s²·deg)"
    assert str(Quantity(2, "L0 M0 T-1 A-1")) == "2/(s·deg)" and str(Quantity(2, "L0 M1 T-2 A0")) == "2g/s²"


def test_zero_and_mismatched_cases_are_aicad_errors():
    with pytest.raises(UnitError) as exc:
        (5 * mm).to(0 * mm)
    assert exc.value.code == "bad-arithmetic"
    with pytest.raises(UnitError, match="cannot express 5mm in 2N"):
        (5 * mm).to(2 * N)
    with pytest.raises(UnitError, match="cannot express 5mm in 3"):
        (5 * mm).to(3)
    with pytest.raises(UnitError) as exc:
        (0 * s) ** -1
    assert exc.value.code == "bad-arithmetic" and "too large" not in exc.value.message
    with pytest.raises(UnitError) as exc:
        (4 * N) / (0 * s)
    assert exc.value.code == "bad-arithmetic"
    with pytest.raises(UnitError, match=r"cannot raise 30deg to a power \(an angle"):
        (30 * deg) ** 2
    assert (3 * N) ** 0 == 1 and (4 * s) ** 1 == 4 * s and (2 * s) ** 2 == Quantity(4, "L0 M0 T2 A0")


def test_a_mismatch_is_still_unit_mismatch_naming_an_example():
    with pytest.raises(UnitError) as exc:
        require(3 * mm, "torque", "drives torque")
    assert exc.value.code == "unit-mismatch" and "like 0.4*N*m, got 3mm" in exc.value.message
    with pytest.raises(UnitError, match=r"expected an acceleration like 2000\*mm/s\*\*2"):
        require(2, "acceleration", "accel")


def test_exported():
    assert {"g", "kg", "s", "N", "m", "rpm", "Hz"} <= set(aicad.__all__)
    assert aicad.kg == 1000 * aicad.g and aicad.m == 1000 * aicad.mm


def test_a_current_in_amps():
    """W1 fix batch 5 (cable-probe b: `Cable(current=10.4)` took a bare number): `A`, a dimension of its own, kept
    apart from the others' arithmetic but for a product, a quotient and a power."""
    from aicad.core.units import A

    i = 2.8 * A
    assert i.dim == "current" and str(i) == "2.8A" and i.to_plain() == {"value": 2.8, "unit": "A"}
    assert i + 0.2 * A == 3 * A and (i * (2 * s)).dim == "L0 M0 T1 A0 I1" and str(i * (2 * s)) == "5.6s·A"
    assert i / (2 * A) == pytest.approx(1.4) and (i * i).to_plain()["unit"] == "A2"
    assert Quantity(4, "L4 M0 T0 A0") == Quantity(4, "L4 M0 T0 A0")  # a compound with no current reads as before
    with pytest.raises(UnitError, match=r"expected a current like 2.8\*A, got 2.8"):
        require(2.8, "current", "current")
    with pytest.raises(UnitError):
        i + 3 * mm
    assert "A" in aicad.__all__ and aicad.A == A

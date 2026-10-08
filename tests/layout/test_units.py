"""Quantities carry areas and volumes (L1 spec §1): length × length is an area, area × length a volume, area /
length a length; whole powers of a length up to 3; sqrt of an area and hypot of lengths are lengths; a dimension
aicad has no unit for (a length⁴) is refused naming what was computed; angles keep today's rules."""
import math

import pytest

import aicad
from aicad import deg, hypot, mm, mm2, mm3, sqrt
from aicad.core.units import Quantity, UnitError, require


def test_length_times_length_is_an_area():
    a = (3 * mm) * (4 * mm)
    assert a == 12 * mm2 and a.dim == "area" and str(a) == "12mm²" and a.to_plain() == {"value": 12.0, "unit": "mm2"}


def test_area_times_length_is_a_volume_and_area_over_length_a_length():
    assert (12 * mm2) * (2 * mm) == 24 * mm3
    assert (2 * mm) * (12 * mm2) == 24 * mm3
    assert (12 * mm2) / (4 * mm) == 3 * mm
    assert (24 * mm3) / (2 * mm) == 12 * mm2
    assert (24 * mm3) / (12 * mm2) == 2 * mm


def test_like_over_like_is_a_plain_number():
    assert (12 * mm2) / (4 * mm2) == 3
    assert (10 * mm) / (5 * mm) == 2


def test_whole_powers_of_a_length():
    assert (3 * mm) ** 2 == 9 * mm2
    assert (2 * mm) ** 3 == 8 * mm3
    assert (3 * mm) ** 1 == 3 * mm
    assert (3 * mm) ** 0 == 1


def test_sqrt_and_hypot():
    assert sqrt(9 * mm2) == 3 * mm
    assert hypot(3 * mm, 4 * mm) == 5 * mm
    assert hypot(1 * mm, 2 * mm, 2 * mm) == 3 * mm
    assert sqrt(16) == 4 and hypot(3, 4) == 5
    diagonal = sqrt((30 * mm) ** 2 + (40 * mm) ** 2)  # what a check() can now compute
    assert diagonal == 50 * mm and diagonal <= 51 * mm


@pytest.mark.parametrize("compute, words", [
    (lambda: (3 * mm2) * (4 * mm2), "3mm² * 4mm² is a length⁴"),
    (lambda: (2 * mm) ** 4, "2mm ** 4 is a length⁴"),
    (lambda: (2 * mm3) * (1 * mm), "2mm³ * 1mm is a length⁴"),
    (lambda: (2 * mm) / (4 * mm2), "2mm / 4mm² is a length⁻¹"),
    (lambda: (2 * mm) ** -1, "2mm ** -1 is a length⁻¹"),
])
def test_a_dimension_with_no_unit_is_refused_naming_what_was_computed(compute, words):
    with pytest.raises(UnitError) as info:
        compute()
    assert info.value.code == "unit-mismatch"
    assert words in str(info.value) and "lengths (mm), areas (mm2) and volumes (mm3)" in str(info.value)


def test_fractional_powers_point_at_sqrt():
    with pytest.raises(UnitError, match=r"only whole powers; use sqrt\(\)"):
        (9 * mm2) ** 0.5


@pytest.mark.parametrize("compute, words", [
    (lambda: sqrt(4 * mm), "sqrt takes an area like 9*mm2 or a plain number, got 4mm"),
    (lambda: hypot(3 * mm, 4), "hypot takes lengths (all of them) or plain numbers, got (3mm, 4)"),
    (lambda: hypot(), "hypot needs at least one value"),
])
def test_sqrt_and_hypot_refuse_what_is_not_theirs(compute, words):
    with pytest.raises(UnitError, match=words.replace("(", r"\(").replace(")", r"\)").replace("*", r"\*")):
        compute()


def test_a_negative_area_has_no_root():
    with pytest.raises(UnitError) as info:
        sqrt(-4 * mm2)
    assert info.value.code == "bad-arithmetic"


def test_angles_keep_todays_rules():
    with pytest.raises(UnitError, match=r"cannot multiply 3mm by 2deg \(only by plain numbers\)$"):
        (3 * mm) * (2 * deg)
    with pytest.raises(UnitError, match=r"cannot raise 30deg to a power"):
        (30 * deg) ** 2
    assert (30 * deg) * 2 == 60 * deg


def test_require_names_an_area_by_its_unit():
    with pytest.raises(UnitError, match=r"expected an area like 9\*mm2, got 3mm"):
        require(3 * mm, "area", "pad")


def test_exported_from_aicad():
    assert {"mm2", "sqrt", "hypot"} <= set(aicad.__all__)
    assert aicad.mm2 == Quantity(1.0, "area")


def test_a_zero_or_huge_power_is_refused_not_a_builtin_error():
    for compute in (lambda: (0 * mm) ** -1, lambda: (0 * mm2) ** -2):
        with pytest.raises(UnitError, match="is a length⁻") as info:
            compute()
        assert info.value.code == "unit-mismatch"
    with pytest.raises(UnitError, match=r"is a length⁵⁰⁰⁰") as info:
        (2 * mm) ** 5000
    assert info.value.code == "unit-mismatch"
    assert (0 * mm) ** 0 == 1
    with pytest.raises(UnitError) as info:
        (1e200 * mm) ** 2
    assert info.value.code == "bad-arithmetic" and "1e+200mm ** 2" in str(info.value)


def test_a_refused_dimension_says_what_to_do():
    with pytest.raises(UnitError, match=r"keep the power at 3 or less, or divide first"):
        (2 * mm) ** 4
    with pytest.raises(UnitError, match=r"keep the power at 3 or less, or divide first"):
        (2 * mm) / (4 * mm2)


def test_dividing_an_area_by_nothing_is_bad_arithmetic():
    for compute in (lambda: (12 * mm2) / (0 * mm), lambda: (12 * mm2) / (0 * mm2), lambda: (12 * mm2) / 0):
        with pytest.raises(UnitError) as info:
            compute()
        assert info.value.code == "bad-arithmetic"


def test_non_finite_or_whole_float_powers():
    for n in (math.inf, -math.inf, math.nan):
        with pytest.raises(UnitError, match="only whole powers"):
            (2 * mm) ** n
    assert (2 * mm) ** 3.0 == 8 * mm3


def test_areas_hash_and_compare_as_values():
    assert hash(12 * mm2) == hash(Quantity(12.0, "area")) and len({12 * mm2, (3 * mm) * (4 * mm)}) == 1
    assert 12 * mm2 != 12 * mm3
    assert sum([(1 * mm) * (2 * mm), (3 * mm) * (1 * mm)], 0 * mm2) == 5 * mm2


def test_hypot_of_one_value_is_that_length():
    assert hypot(3 * mm) == 3 * mm and hypot(-3 * mm) == 3 * mm and hypot(5) == 5

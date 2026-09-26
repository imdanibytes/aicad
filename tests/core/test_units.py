import pytest

from aicad.core.units import UnitError, cm, deg, inch, mm, require, to_mm


def test_lengths_convert_to_mm():
    assert to_mm(2 * cm, "x") == 20
    assert to_mm(1 * inch, "x") == pytest.approx(25.4)


def test_arithmetic_keeps_units():
    assert 2 * mm + 3 * mm == 5 * mm
    assert (10 * mm) / 4 == 2.5 * mm
    assert (10 * mm) / (5 * mm) == 2
    assert -(2 * mm) == -2 * mm
    assert 3 * mm > 2 * mm


def test_mixing_dimensions_raises():
    with pytest.raises(UnitError, match="cannot add 2mm"):
        2 * mm + 3 * deg
    with pytest.raises(UnitError):
        2 * mm + 3


def test_multiplying_two_lengths_raises():
    with pytest.raises(UnitError, match="only by plain numbers"):
        (2 * mm) * (3 * mm)


def test_bare_number_is_not_a_length():
    with pytest.raises(UnitError, match=r"wall: expected a length like 40\*mm, got 40"):
        require(40, "length", "wall")


def test_str_shows_unit():
    assert str(2.5 * mm) == "2.5mm"
    assert str(30 * deg) == "30deg"


def test_reflected_mixing_raises_unit_error():
    with pytest.raises(UnitError, match="cannot add"):
        3 + 2 * mm
    with pytest.raises(UnitError, match="cannot subtract"):
        3 - 2 * mm


def test_sum_needs_a_length_start():
    assert sum([1 * mm, 2 * mm], 0 * mm) == 3 * mm
    with pytest.raises(UnitError):
        sum([1 * mm, 2 * mm])


def test_wrong_dimension_is_shown_readably():
    with pytest.raises(UnitError, match=r"expected a length like 40\*mm, got 30deg"):
        require(30 * deg, "length", "wall")

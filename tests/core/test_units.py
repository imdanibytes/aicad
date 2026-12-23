import re

import pytest

from aicad.core.features import Box, Cylinder, Fillet, Holes, Shell
from aicad.core.units import Quantity, UnitError, cm, deg, inch, is_quantity, mm, positive, require, to_mm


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


def test_multiplying_two_lengths_is_an_area():
    # L1 (spec §1): the "no area quantities yet" refusal is gone
    assert (2 * mm) * (3 * mm) == Quantity(6.0, "area")
    with pytest.raises(UnitError, match="only by plain numbers"):
        (2 * mm) * (3 * deg)


def test_bare_number_is_not_a_length():
    with pytest.raises(UnitError, match=r"wall: expected a length like 40\*mm, got 40"):
        require(40, "length", "wall")


def test_a_face_given_as_a_length_is_named():
    box = Box(20 * mm, 20 * mm, 10 * mm)
    for given, name in ((box.top, "top"), (box.side["+u"], "right"), (box.face("+z"), "face(+z)")):
        with pytest.raises(UnitError) as exc:
            Shell(box.top, thickness=given)
        assert str(exc.value).endswith(name) and "object at" not in str(exc.value)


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


@pytest.mark.parametrize(
    "make, message",
    [
        (lambda: Shell(Box(10 * mm, 10 * mm, 10 * mm).top, -2 * mm), "Shell thickness: must be > 0, got -2mm"),
        (lambda: Box(10 * mm, 0 * mm, 10 * mm), "Box dy: must be > 0, got 0mm"),
        (lambda: Cylinder(-1 * mm, 10 * mm), "Cylinder r: must be > 0, got -1mm"),
        (lambda: Cylinder(1 * mm, 0 * mm), "Cylinder h: must be > 0, got 0mm"),
        (lambda: Holes(0 * mm), "Holes diameter: must be > 0, got 0mm"),
        (lambda: Fillet(-1 * mm, edges_of=Box(10 * mm, 10 * mm, 10 * mm).top), "Fillet r: must be > 0, got -1mm"),
    ],
)
def test_feature_sizes_must_be_positive(make, message):
    with pytest.raises(UnitError, match=f"^{re.escape(message)}$"):
        make()


def test_positive_still_requires_a_length():
    with pytest.raises(UnitError, match="Box dx: expected a length"):
        positive(5, "Box dx")
    assert positive(5 * mm, "Box dx") == 5.0


# --- arithmetic errors are aicad errors (final review item 4) ----------------------------------


@pytest.mark.parametrize("divide", [lambda: (10 * mm) / 0, lambda: (10 * mm) / 0.0, lambda: (10 * mm) / (0 * mm)])
def test_division_by_zero_is_a_bad_arithmetic_unit_error(divide):
    with pytest.raises(UnitError, match=r"^cannot divide 10mm by 0") as exc:
        divide()
    assert exc.value.code == "bad-arithmetic"


@pytest.mark.parametrize(
    "op",
    [
        lambda: (2 * mm) * "3",
        lambda: "3" * (2 * mm),
        lambda: (2 * mm) / "3",
        lambda: (2 * mm) * [1],
        lambda: (2 * mm) * None,
    ],
)
def test_non_numeric_operands_give_the_users_own_type_error(op):
    with pytest.raises(TypeError) as exc:
        op()
    # Python's own TypeError, raised in the caller's frame, not inside aicad.
    assert not isinstance(exc.value, UnitError)
    assert exc.traceback[-1].path == __import__("pathlib").Path(__file__)


def test_angle_grammar():
    with pytest.raises(UnitError, match=r"^swing: expected an angle like 30\*deg, got 5$"):
        require(5, "angle", "swing")


def test_mass_and_density_quantities():
    from aicad.core.units import Quantity

    mass = Quantity(12.5, "mass")
    assert str(mass) == "12.5g"
    assert mass.to_plain() == {"value": 12.5, "unit": "g"}
    density = Quantity(1.24, "density")
    assert str(density) == "1.24g/cm³"
    assert density.to_plain() == {"value": 1.24, "unit": "g/cm3"}


def test_abs_keeps_the_unit():
    # M2d round 1: `abs(a - b) <= tol` in a check() raised TypeError
    assert abs(3 * mm - 5 * mm) == 2 * mm
    assert abs(-30 * deg) == 30 * deg
    assert abs(10.15 * mm - 10 * mm) <= 0.2 * mm


# --- probe FINDINGS quick fix 4: the unit errors lead with the fix -------------------------------------------------------


def test_to_with_a_unit_name_as_text_says_to_pass_the_unit():
    """The probes: `UnitError: cannot express 45.9313mm in 'mm'` (2 calls): to() wants the unit mm, not the string."""
    with pytest.raises(UnitError) as exc:
        (45.9313 * mm).to("mm")
    message = exc.value.message
    assert message.startswith("to() takes a unit: pass mm, not the string \"mm\""), message
    assert "(45.9313mm).to(mm) is 45.9313" in message, message
    assert "'mm'" not in message, message


def test_adding_a_plain_number_names_the_expression_and_the_unit_to_give():
    """The CoreXY probe: `unit-mismatch: cannot add 0mm and 2.9085361479749637e-16`, naming no expression. An xyz
    point's coordinates are plain numbers in mm, so `x * mm + p.x` added a number to a length."""
    x, offset = 0, 2.9085361479749637e-16
    with pytest.raises(UnitError) as exc:
        x * mm + offset  # the line the message quotes
    message = exc.value.message
    assert message.startswith("cannot add 0mm and the plain number 2.90854e-16"), message
    assert "x * mm + offset" in message[:200], message
    assert "give it a unit (2.90854e-16 * mm)" in message[:200], message
    assert exc.value.source is not None and exc.value.source.endswith(f"{__file__}:{exc.tb.tb_lineno}"), \
        exc.value.source


def test_adding_two_dimensions_names_them():
    with pytest.raises(UnitError) as exc:
        2 * mm + 3 * deg
    assert "a length and an angle do not add" in exc.value.message, exc.value.message


def test_a_format_spec_formats_the_value_and_keeps_the_unit():
    """The depth probes' caliper: `f"{clamp:.0f}"` on a Quantity raised TypeError inside checks()."""
    from aicad import N, mm

    assert f"{6317.4 * N:.0f}" == "6317N"
    assert f"{2.5 * mm:.2f}" == "2.50mm"
    assert f"{2.5 * mm}" == str(2.5 * mm)


def test_is_quantity_takes_only_a_finite_quantity_of_its_dimension():
    assert is_quantity(3 * mm, "length") and is_quantity(-3 * mm, "length")
    assert not any(is_quantity(v, "length") for v in (3, None, 3 * deg, float("nan") * mm, float("inf") * mm))

"""ISO 2768-1 general tolerances and ISO 286 fits (M9 spec §11, plan Task 11): the catalog's cells against values
worked by hand from the standards' rules, and the dimension texts."""
import pytest

from aicad.core import iso286_tables as tab
from aicad.core.units import deg, mm
from aicad.core.iso286 import (
    ToleranceError,
    deviations_um,
    fit_text,
    general,
    general_angle,
    limits,
    parse_fit,
    tol_text,
)

# (class, nominal mm, upper µm, lower µm), each worked by hand from ISO 286-1's rules on its tables
HAND_WORKED = [
    ("H7", 8, 15, 0),        # spec §11
    ("g6", 8, -5, -14),      # spec §11: es -5, IT6 9
    ("H7", 20, 21, 0),       # spec §11
    ("k6", 20, 15, 2),       # ei +2, IT6 13
    ("p6", 25, 35, 22),      # ei +22, IT6 13
    ("h9", 10, 0, -36),
    ("f7", 8, -13, -28),
    ("H8", 30, 33, 0),       # 30 is in 18-30
    ("F8", 50, 64, 25),
    ("G7", 12, 24, 6),
    ("K7", 40, 7, -18),      # -ei(k) + Δ7 = -2 + 9
    ("M7", 16, 0, -18),      # -7 + 7
    ("N7", 8, -4, -19),      # -10 + 6
    ("P7", 30, -14, -35),    # -22 + 8
    ("P8", 30, -22, -55),    # above IT7: -ei, no Δ
    ("M6", 300, -9, -41),    # ISO 286-1 Table 3's special case (not -11)
    ("M6", 200, -8, -37),    # -17 + 9
    ("N9", 8, 0, -36),       # above IT8: 0 (a keyway's N9)
    ("N9", 2, -4, -29),      # up to 3mm: -4
    ("K7", 2, 0, -10),
    ("K8", 25, 10, -23),     # -2 + 12
    ("js6", 100, 11, -11),
    ("JS7", 25, 10.5, -10.5),
    ("m6", 8, 15, 6),
    ("n6", 10, 19, 10),
    ("k8", 8, 22, 0),        # k's ei is 0 above IT7
    ("H11", 450, 400, 0),
    ("h6", 3, 0, -6),        # 3 is in "up to 3"
    ("h6", 3.0000000001, 0, -6),
    ("h6", 3.001, 0, -8),
]


@pytest.mark.parametrize("fit,d,upper,lower", HAND_WORKED)
def test_hand_worked_fits(fit, d, upper, lower):
    assert deviations_um(fit, d) == (upper, lower)
    assert limits(fit, d) == pytest.approx((upper / 1000, lower / 1000), abs=1e-12)


def test_fit_texts():
    assert fit_text(8, "H7") == "⌀8 H7 (+0.015/0)"
    assert fit_text(8 * mm, "g6") == "⌀8 g6 (-0.005/-0.014)"
    assert fit_text(20, "H7") == "⌀20 H7 (+0.021/0)"
    assert fit_text(20, "k6") == "⌀20 k6 (+0.015/+0.002)"
    assert fit_text(25, "JS7") == "⌀25 JS7 (+0.0105/-0.0105)"
    assert fit_text(12.5, "H7") == "⌀12.5 H7 (+0.018/0)"
    assert fit_text(50, "h4") == "⌀50 h4 (0/-0.007)"  # IT4: a ground crank journal's (the engine's mains)
    assert fit_text(54, "H4") == "⌀54 H4 (+0.008/0)"


@pytest.mark.parametrize("fit,d", [("H7", 600), ("H7", 0), ("H7", -5), ("H12", 8), ("H3", 8), ("g4", 8), ("K9", 8), ("M9", 8),
                                   ("R7", 8), ("e8", 8), ("J7", 8)])
def test_outside_the_tables_is_a_gap(fit, d):
    with pytest.raises(ToleranceError) as err:
        limits(fit, d)
    assert err.value.code == "fit-not-in-table"
    assert str(err.value).startswith(f"fit not in the table: {fit} at ⌀")
    assert fit_text(d, fit, strict=False).endswith(f" {fit}")


@pytest.mark.parametrize("fit", ["H", "7", "HH7", "h 7", "H7x", "", None])
def test_malformed_fit(fit):
    with pytest.raises(ToleranceError) as err:
        parse_fit(fit)
    assert err.value.code == "bad-fit"
    if isinstance(fit, str):
        with pytest.raises(ToleranceError) as err:  # never printed as a gap: it is no class at all
            fit_text(8, fit, strict=False)
        assert err.value.code == "bad-fit"


def test_delta_is_the_grade_step():
    """ISO 286-1 Table 3's Δ is IT(n) - IT(n-1) at every size step (IT4 for Δ5)."""
    for grade, row in tab.DELTA.items():
        assert row[1:] == tuple(a - b for a, b in zip(tab.IT[grade], tab.IT[grade - 1]))[1:], grade
        assert row[0] == 0  # up to 3mm Δ is 0


def test_tables_have_one_cell_per_step():
    for table in (tab.IT, tab.SHAFT_ES, tab.SHAFT_EI, tab.DELTA):
        assert all(len(row) == len(tab.SIZE_RANGES) for row in table.values())
    assert all(len(row) == len(tab.LINEAR_RANGES) for row in tab.LINEAR.values())
    assert all(len(row) == len(tab.ANGULAR_RANGES) for row in tab.ANGULAR.values())


@pytest.mark.parametrize("cls,size,tol", [
    ("m", 0.5, 0.1), ("m", 3, 0.1), ("m", 3.01, 0.1), ("m", 6.5, 0.2), ("m", 30, 0.2), ("m", 30.5, 0.3),
    ("m", 400, 0.5), ("m", 4000, 2.0), ("f", 6, 0.05), ("f", 6.5, 0.1), ("f", 120, 0.15), ("f", 1500, 0.5),
    ("c", 2, 0.2), ("c", 50, 0.8), ("c", 1500, 3.0), ("v", 4, 0.5), ("v", 200, 2.5), ("v", 3000, 8.0),
    ("ISO 2768-m", 40, 0.3), ("ISO 2768-mK", 40, 0.3), ("ISO 2768-f", 40, 0.15), ("iso 2768-c", 40, 0.8),
])
def test_iso_2768_linear(cls, size, tol):
    assert general(cls, size) == tol
    assert general(cls, size * mm) == tol


@pytest.mark.parametrize("cls,size", [("v", 2), ("v", 0.5), ("f", 2500), ("m", 0.3), ("m", 5000)])
def test_iso_2768_linear_has_no_value(cls, size):
    assert general(cls, size) is None


@pytest.mark.parametrize("cls,leg,tol", [
    ("m", 5, 1.0), ("m", 10, 1.0), ("m", 11, 0.5), ("m", 100, 20 / 60), ("m", 200, 10 / 60), ("m", 500, 5 / 60),
    ("f", 30, 0.5), ("c", 5, 1.5), ("c", 300, 0.25), ("c", 500, 10 / 60), ("v", 100, 1.0), ("v", 1000, 20 / 60),
])
def test_iso_2768_angular(cls, leg, tol):
    assert general_angle(cls, leg) == pytest.approx(tol)


def test_iso_2768_unknown_class():
    for cls in ("x", "ISO 2768", "H7", ""):
        with pytest.raises(ToleranceError) as err:
            general(cls, 10)
        assert err.value.code == "unknown-tolerance-class"


def test_tol_text():
    assert tol_text(40, 0.05) == "40 ±0.05"
    assert tol_text(40 * mm, 0.05 * mm) == "40 ±0.05"
    assert tol_text(40, (0.1 * mm, 0 * mm)) == "40 +0.1/0"
    assert tol_text(40, (0.05, -0.05)) == "40 ±0.05"
    assert tol_text(12.5, (0, -0.02)) == "12.5 0/-0.02"
    assert tol_text(40.0000001, (0.2, 0.1)) == "40 +0.2/+0.1"
    with pytest.raises(ToleranceError):
        tol_text(40, (-0.1, 0.1))
    with pytest.raises(ToleranceError):
        tol_text(40, 5 * deg)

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
    # the whole system (tolerance values, spec §2.1): each worked by hand from ISO 286-1 Tables 1 and 2
    ("h4", 50, 0, -7),       # IT4 7: a ground journal
    ("H5", 54, 13, 0),
    ("e7", 26, -40, -61),    # es -40, IT7 21
    ("d8", 7, -40, -62),     # es -40, IT8 22
    ("s6", 10, 32, 23),      # ei +23 (6 to 10), IT6 9
    ("u6", 34, 76, 60),      # ei +60 (30 to 40, an intermediate step), IT6 16
    ("S7", 10, -17, -32),    # -ei(s) + Δ7 = -23 + 6
    ("U8", 34, -60, -99),    # above IT7: -ei(u)
    ("H7", 600, 70, 0),      # above 500mm: IT7 70
    ("N7", 600, -44, -114),  # above 500mm: no Δ, -ei(n) = -44
    ("M9", 8, -6, -42),      # M above IT8: -ei(m)
    ("K9", 2, 0, -25),       # K above IT8: 0 up to 3mm
    ("J7", 8, 8, -7),        # J tabulated: ES +8
    ("j6", 8, 7, -2),        # j tabulated: ei -2
    ("a11", 100, -380, -600),  # es -380 (80 to 100, an intermediate step), IT11 220
    ("ZC7", 100, -572, -607),  # -ei(zc) + Δ7 = -585 + (35 - 22)
    ("h01", 10, 0, -0.4),      # IT01 0.4 (6 to 10)
    ("H18", 3000, 33000, 0),
    ("k3", 20, 4, 0),        # k's ei is 0 at IT3 and finer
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


@pytest.mark.parametrize("fit,d,why", [
    ("H7", 3200, "over 0 up to 3150mm"), ("H7", 0, "over 0 up to 3150mm"), ("H7", -5, "over 0 up to 3150mm"),
    ("K9", 8, "K above IT8 up to 3mm only"), ("N9", 600, "N above IT8 up to 500mm only"),
    ("M10", 700, "M above IT8 up to 500mm only"), ("t6", 20, "gives t over 24 up to 3150mm only"),
    ("cd7", 12, "gives cd up to 10mm only"), ("x7", 600, "gives x up to 500mm only"),
    ("V7", 10, "gives v over 14 up to 500mm only"), ("H01", 600, "IT01 goes up to 500mm only"),
    ("a11", 1, "a is not used up to 1mm"), ("B11", 0.5, "B is not used up to 1mm"),
    ("H14", 0.5, "IT14 to IT18 are not used up to 1mm"), ("j6", 600, "j6 is tabulated up to 500mm only"),
    ("j8", 8, "j8 is tabulated up to 3mm only"), ("J9", 8, "J is tabulated at IT6 to IT8 only"),
    ("j4", 8, "j is tabulated at IT5 to IT8 only"), ("P2", 20, "no Δ finer than IT3"),
])
def test_outside_the_tables_is_a_gap(fit, d, why):
    with pytest.raises(ToleranceError) as err:
        limits(fit, d)
    assert err.value.code == "fit-not-in-table"
    assert str(err.value).startswith(f"fit not in the table: {fit} at ⌀")
    assert why in str(err.value)
    assert fit_text(d, fit, strict=False).endswith(f" {fit}")


@pytest.mark.parametrize("fit", ["H", "7", "HH7", "h 7", "H7x", "", None, "H19", "q7", "I7", "Js7", "H00",
                                 "h07"])
def test_malformed_fit(fit):
    with pytest.raises(ToleranceError) as err:
        parse_fit(fit)
    assert err.value.code == "bad-fit"
    if isinstance(fit, str):
        with pytest.raises(ToleranceError) as err:  # never printed as a gap: it is no class at all
            fit_text(8, fit, strict=False)
        assert err.value.code == "bad-fit"


def test_tables_have_one_cell_per_step():
    assert all(len(row) == len(tab.STEPS) for g, row in tab.IT.items() if g not in ("01", "0"))
    assert len(tab.IT["01"]) == len(tab.IT["0"]) == 13  # to 500mm only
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

"""HTD 8M belts (the engine's cam belt, 2026-11-22): `mech.Belt(..., profile="HTD 8M")`, its sprockets
(`htd8m_pulley`) and rollers (`htd8m_idler`), sourced (Misumi H8M, SDP/SI, Elatech); `belt_ok` reads the profile's own
rules: its 18-groove floor, its idlers' least diameters, its closed lengths sold, its 8mm tooth."""
import math

import pytest

from aicad import Assembly, build, mm
from aicad.errors import AicadError
from aicad.kits.mech.kernel.belts import solve_belt
from aicad.kernel.evaluate import evaluate
from aicad.kits import mech
from aicad.kits.mech import BeltError, Idler, Pulley


def _length(r1: float, r2: float, c: float) -> float:
    """A two-pulley loop's pitch length (the open-belt formula)."""
    d = r2 - r1
    return 2 * math.sqrt(c * c - d * d) + math.pi * (r1 + r2) + 2 * d * math.asin(d / c)


def centre_for(length: float, r1: float, r2: float) -> float:
    """The centre distance that makes a two-pulley loop `length` long (bisection)."""
    lo, hi = abs(r2 - r1) + 1e-6, length
    for _ in range(200):
        mid = (lo + hi) / 2
        lo, hi = (mid, hi) if _length(r1, r2, mid) < length else (lo, mid)
    return (lo + hi) / 2


SMALL, LARGE = mech.htd8m_pulley(21), mech.htd8m_pulley(42)
C640 = centre_for(640.0, SMALL.pd.value / 2, LARGE.pd.value / 2)


class Drive(Assembly):
    """A 21T crank sprocket under a 42T cam sprocket, a closed 640mm (80-tooth) HTD 8M loop round them."""

    centre = C640
    small = SMALL

    def build(self):
        self.crank = Pulley(spec=self.small)
        self.cam = Pulley(spec=LARGE).at(0 * mm, self.centre * mm, 0 * mm)
        self.belt = mech.Belt([(self.crank, "ccw"), (self.cam, "ccw")], closed=True, width=25 * mm,
                              profile="HTD 8M")

    def checks(self):
        yield from mech.belt_ok(self.belt)


def _rules(cls) -> dict:
    result = build(cls())
    return {c.name.split(": ")[-1]: c for c in result.checks if c.name.startswith("belt_ok")}


def test_the_profile_and_its_sprockets():
    belt = mech.htd8m_belt(25 * mm)
    assert belt.pitch.value == 8 and belt.thickness.value == 6.0 and belt.pitch_height.value == pytest.approx(4.066)
    assert belt.profile == "HTD 8M" and belt.min_grooves == 18 and 640 in belt.stock and 1200 in belt.stock
    assert SMALL.pd.value == pytest.approx(21 * 8 / math.pi) and SMALL.od.value == pytest.approx(SMALL.pd.value - 1.372)
    assert not SMALL.flanged and SMALL.face.value == pytest.approx(28.0)  # the belt + 3mm unflanged (Gates Table 23)
    assert mech.htd8m_idler(60 * mm).od.value == 60 and mech.belt_spec("GT2", 6 * mm) is mech.GT2_6
    with pytest.raises(AicadError, match="18 teeth or more"):
        mech.htd8m_pulley(16)
    with pytest.raises(AicadError, match="20, 25, 30, 40, 50, 85mm"):
        mech.htd8m_belt(22 * mm)


def test_a_closed_loop_on_two_sprockets_passes_its_profile_rules():
    built = evaluate(Drive())
    solved = solve_belt(built, built.part.belt)
    assert solved.length == pytest.approx(640.0, abs=1e-6)
    assert built.part.belt.material == "htd_belt"
    rules = _rules(Drive)
    for name in ("teeth", "wrap", "smallest", "idlers", "faces", "length"):
        assert rules[name].status == "pass" and rules[name].warns is None, (name, rules[name].message)
    assert "80 teeth" in rules["length"].message and "Misumi" in rules["length"].message
    assert "at least 18" in rules["smallest"].message
    assert rules["teeth"].measured == math.floor(solved.arc_deg(0) * 21 / 360 + 1e-9)


def test_a_loop_off_the_stock_lengths_fails():
    class Off(Drive):
        centre = C640 + 10.0  # 20mm longer: 660mm, no 8M loop (656 and 664 are 4mm off, past Table 11's 2 x 0.30)

    rules = _rules(Off)
    assert rules["length"].status == "fail" and "656mm and 664mm" in rules["length"].message


def test_a_small_back_roller_warns_with_the_profiles_figure():
    class Pressed(Drive):
        def build(self):
            self.crank = Pulley(spec=self.small)
            self.cam = Pulley(spec=LARGE).at(0 * mm, self.centre * mm, 0 * mm)
            self.roller = Idler(spec=mech.htd8m_idler(60 * mm)).at(68 * mm, self.centre / 2 * mm, 0 * mm)
            self.belt = mech.Belt([(self.crank, "ccw"), (self.roller, "cw"), (self.cam, "ccw")], closed=True,
                                  width=25 * mm, profile="HTD 8M")

    rules = _rules(Pressed)
    assert rules["idlers"].warns == "belt-idler" and "120mm" in rules["idlers"].message


def test_a_gt2_pulley_on_an_htd_belt_is_bad_belt():
    class Mixed(Drive):
        def build(self):
            self.crank = Pulley(20)
            self.cam = Pulley(spec=LARGE).at(0 * mm, 300 * mm, 0 * mm)
            self.belt = mech.Belt([(self.crank, "ccw"), (self.cam, "ccw")], closed=True, width=25 * mm,
                                  profile="HTD 8M")

    with pytest.raises(BeltError, match="a GT2 wrap on a HTD 8M belt"):
        evaluate(Mixed())

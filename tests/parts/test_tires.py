"""The tire example's `lib/tires.py`: reading a tire's size code, and cord plies' densities and cord shares."""
import math
from pathlib import Path

import pytest

from aicad import Box, Part, build, check, mass, mm
from aicad.errors import AicadError
from aicad.materials import density
from tests.helpers import example_lib

with example_lib(Path(__file__).parents[2] / "examples" / "tire"):  # the example's own lib
    from lib.tires import LOAD_INDEX, CordPly, PlyPart, cord_mass, tire_size


def test_a_metric_size_code():
    s = tire_size("205/55 R16 91H")
    assert (s.width.value, s.aspect, s.construction, s.rim_in, s.load_index, s.speed) == (205, 55, "R", 16, 91, "H")
    assert s.section_height.value == pytest.approx(112.75)
    assert s.rim_d.value == pytest.approx(406.4)
    assert s.overall_d.value == pytest.approx(631.9)
    assert s.max_load.value == 615_000 and s.max_speed_kmh == 210


def test_a_p_metric_code_without_a_service_description():
    s = tire_size("P215/65R15")
    assert (s.width.value, s.aspect, s.rim_in, s.load_index, s.speed, s.max_load) == (215, 65, 15, None, None, None)


@pytest.mark.parametrize("code, words", [("205/55", "cannot read"), ("205/55 R16 130H", "load index 130"),
                                         ("205/55 R16 91X", "speed symbol X"), (205, "a size code")])
def test_codes_it_cannot_read(code, words):
    with pytest.raises(AicadError) as err:
        tire_size(code)
    assert err.value.code == "bad-feature-args" and words in str(err.value)


def test_the_load_index_table_rises():
    loads = [LOAD_INDEX[i] for i in sorted(LOAD_INDEX)]
    assert loads == sorted(loads) and loads[0] == 250 and loads[-1] == 1060


BELT = CordPly("steel_belt", cord="steel", cord_area=4 * math.pi * 0.125 ** 2, ends=70.9, gauge=1.2,
               matrix="skim_compound")


def test_a_cord_ply_s_share_and_density():
    # 0.196mm2 a cord, 0.709 a mm across, in 1.2mm: 11.6% of it steel
    assert BELT.fraction == pytest.approx(0.196349 * 0.709 / 1.2, rel=1e-4)
    rho = BELT.fraction * density("steel") + (1 - BELT.fraction) * density("skim_compound")
    assert BELT.density.value == pytest.approx(rho)
    assert BELT.cord_mass_fraction == pytest.approx(BELT.fraction * density("steel") / rho)


@pytest.mark.parametrize("kw, words", [(dict(gauge=0), "gauge"), (dict(ends=-1), "ends"), (dict(rows=0), "rows"),
                                       (dict(cord_area=5.0), "more cord than fits")])
def test_a_ply_that_is_not_one(kw, words):
    args = dict(name="p", cord="steel", cord_area=0.2, ends=70, gauge=1.2, matrix="skim_compound") | kw
    with pytest.raises(AicadError) as err:
        CordPly(**args)
    assert words in str(err.value)


def test_a_ply_of_unknown_material_is_refused_when_weighed():
    ply = CordPly("p", cord="unobtainium", cord_area=0.2, ends=70, gauge=1.2, matrix="skim_compound")
    with pytest.raises(AicadError) as err:
        ply.density
    assert "unobtainium" in str(err.value)


class BeltStrip(PlyPart, Part):  # 100 x 10 x 1.2mm of belt
    process = "none"
    ply = BELT

    def build(self):
        self.body = Box(100 * mm, 10 * mm, 1.2 * mm)

    def checks(self):
        m = mass(self)
        yield check("it weighs 1.2cm3 of the ply", math.isclose(m.value, 1.2 * BELT.density.value, rel_tol=1e-6))
        yield check("its cords' share", math.isclose(cord_mass(self, m).value, m.value * BELT.cord_mass_fraction))


class Plain(Part):
    process = "none"
    material = "steel"

    def build(self):
        self.body = Box(10 * mm, 10 * mm, 10 * mm)

    def checks(self):
        yield check("no cord in a plain part", cord_mass(self, mass(self)).value == 0)


@pytest.mark.parametrize("part", [BeltStrip, Plain])
def test_a_ply_part_weighs_the_ply_and_splits_its_cords(part):
    result = build(part())
    assert result.ok and result.checks and all(c.passed for c in result.checks), result.checks

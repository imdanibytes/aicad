"""An extrusion in `holds` (R1 spec §2, §7): its catalog section, never a slice (a slice reads the centre bore as a
closed cell and its torsion stiffness orders of magnitude high), with EN AW-6063's E, G and yield (Hydro)."""
import pytest

from aicad import Assembly, Load, N, Support, build, holds, mm
from aicad.parts import Extrusion, frame_data as fd
from aicad.structure import data as sdata


class Post(Assembly):
    profile = "HFS5-2020"

    def build(self):
        self.beam = Extrusion(self.profile, length=300 * mm)

    def checks(self):
        yield holds(self.beam, loads=Load(self.beam.top, (10 * N, 0 * N, 0 * N), kind="short"),
                    supports=Support(self.beam.bottom, "fixed"))


@pytest.fixture(scope="module")
def post():
    return build(Post())


def test_holds_reads_the_catalog_section(post):
    [c] = post.checks
    assert c.passed, c.message
    record = " ".join(str(i.value) + " " + (i.source or "") for i in c.inputs)
    assert "J 742mm⁴ (catalog)" in record and "the maker's catalogue section" in record, record
    assert "A 183mm²" in record and "I1 7.42e+03mm⁴" in record
    assert "yield 130MPa (Hydro EN AW-6063 data sheet, maker)" in record


def test_the_cantilever_bends_as_its_catalog_section_says(post):
    """10N at the top of a 300mm 2020 post: F·L³/(3·E·I) with Hydro's E 69GPa and Misumi's 7,420mm⁴, 0.176mm (shear
    adds under 1%)."""
    [c] = post.checks
    expected = 10 * 300 ** 3 / (3 * 69000 * 7420)
    moved = float(c.message.split("moves its loads ")[1].split("mm")[0])
    assert moved == pytest.approx(expected, rel=0.01), c.message


def test_6063_is_a_metal_of_its_own_with_its_shear_modulus():
    m = sdata.material("aluminium_6063")
    assert (m.e.value, m.yield_.value, m.g.value) == (69000, 130, 26000) and m.g.source is fd.HYDRO
    assert sdata.material(fd.HFS5_2020.material).e is m.e  # each extrusion's effective material reads it

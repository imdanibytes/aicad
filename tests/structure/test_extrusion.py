"""An extrusion in `holds` (R1 spec §2, §7): its catalog section, never a slice (a slice reads the centre bore as a
closed cell and its torsion stiffness orders of magnitude high), with EN AW-6063's E, G and yield (Hydro)."""
import pytest

import subprocess
import sys
from unittest import mock

from aicad import Assembly, N, build, deg, mm
from aicad.kits.structure import Load, Support, holds_ok
from aicad.cards._core import Source, sourced
from aicad.core.units import Quantity
from aicad.kits.cnc import Extrusion
from aicad.kits.cnc import frame_data as fd
from aicad.strength import data as sdata


class Post(Assembly):
    profile = "HFS5-2020"

    def build(self):
        self.beam = Extrusion(self.profile, length=300 * mm)

    def checks(self):
        yield holds_ok(self.beam, loads=Load(self.beam.top, (10 * N, 0 * N, 0 * N), kind="short"),
                    supports=Support(self.beam.bottom, "fixed"))


@pytest.fixture(scope="module")
def post():
    return build(Post())


def test_holds_reads_the_catalog_section(post):
    [c] = post.checks
    assert c.passed, c.message
    record = " ".join(str(i.value) + " " + (i.source or "") for i in c.inputs)
    # batch 3 (T5-I1): the J's own source and rule, the section's maker named; no "(catalog)" beside a typical J
    # R3 Task 6: Misumi's J is the warping solve on its traced outline, labelled derived (was "J 742mm⁴ (an open
    # T-slot profile's torsion constant, typical, assumed: It about 0.1 of its smaller I)"). R3 final review: holds
    # takes its band's conservative end, the solve less the fixtures' 7% (was "J 811mm⁴ (a warping solve on Misumi's
    # traced outline (R3), typical, derived: sectionproperties' FE"); tip_ok keeps the band
    assert "J 754mm⁴ (a warping solve on Misumi's traced outline (R3), less the fixtures' 7%, typical, derived: " \
        "holds' J for a single-module profile: the solve x (1 − 0.07)" in record and "(catalog)" not in record, record
    assert "the maker's catalogue section: Misumi aluminium extrusions, 5 series (slot 6), maker" in record, record
    assert "A 183mm²" in record and "I1 7.42e+03mm⁴" in record
    assert "yield 130MPa (Hydro EN AW-6063 data sheet, maker)" in record


def test_the_cantilever_bends_as_its_catalog_section_says(post):
    """10N at the top of a 300mm 2020 post: F·L³/(3·E·I) with Hydro's E 69GPa and Misumi's 7,420mm⁴, 0.176mm (shear
    adds under 1%)."""
    [c] = post.checks
    expected = 10 * 300 ** 3 / (3 * 69000 * 7420)
    moved = float(c.message.split("the path's own give ")[1].split("mm")[0])
    assert moved == pytest.approx(expected, rel=0.01), c.message


def test_6063_is_a_metal_of_its_own_with_its_shear_modulus():
    m = sdata.material("aluminium_6063")
    assert (m.e.value, m.yield_.value, m.g.value) == (69000, 130, 26000) and m.g.source is fd.HYDRO
    assert sdata.material(fd.HFS5_2020.material).e is m.e  # each extrusion's effective material reads it


# --- the batch-3 review (T5-I1, the T5 minors) ------------------------------------------------------------------------

ITEM = Source("item Profile 8 40x40 (0.0.026.03)", "A 9.16cm², Ix = Iy 13.96cm⁴, It 1.88cm⁴, 2.47kg/m", "maker",
              url="https://www.item24.com/en-gb/directlink/pro/2603")


def _item(v, dim="length"):
    return sourced(Quantity(v, dim), ITEM)


ITEM_40 = fd.ExtrusionSpec("ITEM-8-4040", _item(40), _item(40), _item(40), _item(8), sourced(7 * mm, fd.SLOT_TYPICAL),
                           _item(916, "area"), _item(139600, "L4 M0 T0 A0"), _item(139600, "L4 M0 T0 A0"),
                           _item(18800, "L4 M0 T0 A0"), _item(2470, "linear density"), fd.M8)


class Mine(Post):
    def build(self):
        self.beam = Extrusion(spec=ITEM_40, length=300 * mm)


def test_a_profile_of_your_own_names_its_makers_j_and_section():
    """T5-I1: a spec with a maker's It (item's 1.88cm⁴) is labelled by its own source, not "typical, 0.1 of its
    smaller I"; its section by its own maker; it builds (its effective density is its own) and holds reads it with
    EN AW-6063's E (any extrusion's)."""
    result = build(Mine())
    assert result.ok, [d.message for d in result.diagnostics]
    [c] = result.checks
    record = " ".join(str(i.value) + " " + (i.source or "") for i in c.inputs)
    assert "J 1.88e+04mm⁴ (item Profile 8 40x40 (0.0.026.03), maker: A 9.16cm²" in record, record
    assert "0.1 of its smaller I" not in record and "typical" not in record.split("J 1.88e+04")[1].split(";")[0]
    assert "the maker's catalogue section: item Profile 8 40x40 (0.0.026.03), maker" in record, record
    moved = float(c.message.split("the path's own give ")[1].split("mm")[0])
    assert moved == pytest.approx(10 * 300 ** 3 / (3 * 69000 * 139600), rel=0.025), c.message  # shear adds 1.6%


def test_the_torsion_stress_says_its_wall_is_the_outline():
    """T5 judged: τ = T·t/J with t the outline's smaller side (an open profile's walls are thinner: about 2.3x
    conservative against Bosch's Wt): the record says so."""
    [c] = build(Post()).checks
    record = " ".join(i.source or "" for i in c.inputs)
    assert "T·t/J with t the outline's smaller side (conservative: an open profile's walls are thinner)" in record


class Turned(Assembly):
    """A 300mm HFS5-2040 cantilever, 10N at its free end along +x; upright (turned `turn` about z) or laid along +x
    (loaded down)."""
    turn = 0
    laid = False

    def build(self):
        if self.laid:
            self.beam = Extrusion("HFS5-2040", length=300 * mm).at(0 * mm, 0 * mm, 0 * mm, axis="+x")
        else:
            self.beam = Extrusion("HFS5-2040", length=300 * mm).at(0 * mm, 0 * mm, 0 * mm, turn=self.turn * deg)

    def checks(self):
        force = (0 * N, 0 * N, -10 * N) if self.laid else (10 * N, 0 * N, 0 * N)
        yield holds_ok(self.beam, loads=Load(self.beam.top, force, kind="short"),
                    supports=Support(self.beam.bottom, "fixed"))


@pytest.mark.parametrize("attrs, i", [
    ({"turn": 0}, 13580),   # its 20mm side along x: bent about its weak axis (Misumi's 1.358cm⁴)
    ({"turn": 90}, 51300),  # turned: its 40mm side along x, the strong axis (5.13cm⁴)
    ({"laid": True}, 51300),  # a beam along +x loaded down: its 40mm height vertical
])
def test_a_2040_bends_about_the_axis_its_placement_gives(attrs, i):
    """T5 minor: the catalog section's axes follow the part's placement: F·L³/(3EI) with the I its turn puts across
    the load (shear adds under 2%)."""
    [c] = build(type("T", (Turned,), attrs)()).checks
    moved = float(c.message.split("the path's own give ")[1].split("mm")[0])
    assert moved == pytest.approx(10 * 300 ** 3 / (3 * 69000 * i), rel=0.025), c.message


def test_hydros_shear_modulus_reaches_the_frame():
    """T5 minor: an extrusion's member takes Hydro's G (26GPa), not E/(2(1 + ν))."""
    from aicad.kernel import frame_model

    seen = []
    real = frame_model.build_member

    def spy(frame, b, e, attach, **kw):
        seen.append(kw.get("g"))
        return real(frame, b, e, attach, **kw)

    with mock.patch.object(frame_model, "build_member", spy):
        build(Post())
    assert seen == [26000], seen


def test_a_part_with_no_catalog_section_is_not_asked_through_its_getattr():
    """T5 minor: build_member checks the class for `catalog_section`, so a plain part's `__getattr__` (a record and a
    caller_source per member) is not run for it."""
    from aicad import Box, Part
    from aicad.core import part as part_module

    class Bar(Part):
        material = "aluminium_6061"

        def build(self):
            self.body = Box(10 * mm, 10 * mm, 100 * mm)
            self.port("top", self.body.top)
            self.port("bottom", self.body.bottom)

    class Holder(Assembly):
        def build(self):
            self.bar = Bar()

        def checks(self):
            yield holds_ok(self.bar, loads=Load(self.bar.top, (1 * N, 0 * N, 0 * N), kind="short"),
                        supports=Support(self.bar.bottom, "fixed"))

    asked = []
    real = part_module.Part.__getattr__

    def spy(self, name):
        asked.append(name)
        return real(self, name)

    with mock.patch.object(part_module.Part, "__getattr__", spy):
        result = build(Holder())
    assert result.checks[0].passed, result.checks[0].message
    assert "catalog_section" not in asked


def test_the_structure_data_does_not_load_the_parts():
    """T5 minor: `import aicad.strength.data` (EN AW-6063 is its own) does not import all of aicad.parts."""
    code = "import sys, aicad.strength.data; print('aicad.parts' in sys.modules)"
    out = subprocess.run([sys.executable, "-c", code], capture_output=True, text=True, check=True).stdout.strip()
    assert out == "False"
    assert sdata.material("extrusion_custom_item_8_4040").e is sdata.material("aluminium_6063").e


def test_only_the_extrusions_own_materials_read_as_6063():
    """Batch 4 (B3 minor): any name starting extrusion_ read as EN AW-6063, a project's own
    [materials.extrusion_foo] too; now the catalogue's profiles and a spec of your own (extrusion_custom_) only."""
    from aicad.strength import data as d

    assert d.material("extrusion_hfs5_2040").e.value == pytest.approx(69000)
    assert d.material("extrusion_custom_item_8_4040").yield_.value == pytest.approx(130)
    assert d.material("extrusion_foo") is None


class Overloaded(Post):
    def checks(self):
        yield holds_ok(self.beam, loads=Load(self.beam.top, (2000 * N, 0 * N, 0 * N), kind="short"),
                    supports=Support(self.beam.bottom, "fixed"))


def test_an_extrusions_allowable_names_its_alloy_and_its_maker():
    """Carry-over 13: it read "extrusion_hfs5_2020's typical yield": an effective-density key, and Hydro's maker value
    for EN AW-6063 T5 called typical."""
    [c] = build(Overloaded()).checks
    assert not c.passed, c.message
    assert "EN AW-6063 T5's yield 130MPa" in c.message and "typical yield" not in c.message, c.message
    assert "extrusion_hfs5_2020's" not in c.message, c.message

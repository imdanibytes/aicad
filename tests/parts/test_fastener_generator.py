"""The fastener generator (fasteners spec): any standard screw, nut or washer from its table (`aicad.fastener`), the
designations it reads, the catalog's screws made by it, and the `Screw`, `Nut` and `Washer` parts built for every head,
drive and style."""
import pytest

from aicad import (M3, M3_FLAT, M4, M8, UNC1_4_20, UNC6_32, Assembly, Box, Holes, Part, build, fastener, hole, mm,
                   relate)
from aicad.access import DriverTool, tool_for
from aicad.catalog import clearance_table, counterbore
from aicad.library.catalogue_search import lookup
from aicad.fastener import FastenerError
from aicad.parts import Nut, Pivot, Screw, ShoulderBolt, Washer, key_for, set_screw
from aicad.parts.bought import PartError
from aicad.parts.plastic_screw_data import PLASTIC_SCREWS
from aicad.profile import Profile


def _helical(result) -> bool:
    """Whether a built part has a thread's swept flanks."""
    from OCP.BRepAdaptor import BRepAdaptor_Surface
    from OCP.GeomAbs import GeomAbs_BSplineSurface

    from aicad.kernel.faces import faces_of

    return any(BRepAdaptor_Surface(f).GetType() == GeomAbs_BSplineSurface
               for f in faces_of(result.built.local_body.shape))


# --- the tables and the screws they make ----------------------------------------------------------------------------

def test_the_catalog_screws_are_the_generators():
    assert M8 == fastener.screw("ISO 4762 M8") and M3_FLAT == fastener.screw("ISO 10642 M3")
    assert (M3.head_d, M3.head_h, M3.nut_af, M3.nut_h) == (5.5 * mm, 3 * mm, 5.5 * mm, 2.4 * mm)
    assert (M3_FLAT.head_d, M3_FLAT.head_h) == (6.72 * mm, 1.86 * mm)
    assert (M8.standard, M8.drive, M8.form.key, M8.lengths[0], M8.lengths[-1]) == ("ISO 4762", "hex", 6, 12.0, 80.0)
    assert UNC1_4_20.standard == "ASME B18.3 SHCS" and UNC1_4_20.pitch == 25.4 / 20 * mm
    assert UNC6_32.head == "oval" and UNC6_32.drive == "cross" and clearance_table(UNC6_32)["normal"] == 3.9 * mm
    assert counterbore(M3)[0] == 6.0 * mm and "DIN 974-1" in counterbore(M3)[1]
    assert counterbore(M3_FLAT) is None


def test_any_size_its_standard_lists_is_made():
    b = fastener.screw("ISO 4762 M30")
    assert (b.name, b.d, b.head_d, b.form.key) == ("M30", 30 * mm, 45 * mm, 22)
    assert fastener.screw("ISO 4762 M8x1").pitch == 1 * mm and fastener.screw("ISO 4762 M8x1").name == "M8x1"
    assert fastener.nut("M20 flange nut").standard == "ISO 4161"
    assert fastener.washer("M30 spring").style == "spring"
    assert fastener.screw("#10-32 button").form.unit == "inch"


def test_a_size_pitch_or_length_its_standard_lacks_is_refused_naming_what_there_is():
    with pytest.raises(FastenerError, match=r"ISO 7380-1 .* lists M3, .*M16, not M20"):
        fastener.screw("ISO 7380-1 M20")
    with pytest.raises(FastenerError, match=r"M8's pitches \(ISO 261\) are 1.25mm, 1mm"):
        fastener.screw_of(fastener.family("ISO 4762"), "M8", 0.9)  # "M8x0.9" reads 0.9 as a length
    with pytest.raises(FastenerError, match=r"ISO 4762 M8 comes in 12, 16, .*80mm \(longer to order: 90, .*\), not 85mm"):
        fastener.parse("ISO 4762 M8x85")
    assert fastener.parse("ISO 4014 M8x130")[1] == 130 * mm  # past its range, on the series: sold to order


@pytest.mark.parametrize("text, standard, size, length", [
    ("ISO 4762 M8x30", "ISO 4762", "M8", 30), ("DIN 912 M8x1x30", "ISO 4762", "M8", 30),
    ("M6 x 16 button", "ISO 7380-1", "M6", 16), ("ASME B18.3 SHCS 1/4-20 x 3/4", "ASME B18.3 SHCS", "1/4", 19.05),
    ("1/4-20 x 3/4 SHCS", "ASME B18.3 SHCS", "1/4", 19.05), ("M8x40 hex", "ISO 4017", "M8", 40),
    ("M5 x 10 grub", "ISO 4029", "M5", 10)])
def test_a_designation_reads_as_its_standard_size_and_length(text, standard, size, length):
    spec, got = fastener.parse(text)
    assert (spec.standard, spec.form.size) == (standard, size) and abs(got.value - length) < 1e-6


@pytest.mark.parametrize("text, name", [
    ("M8 nyloc", "ISO 7040 M8"), ("ISO 4032 M30", "ISO 4032 M30"), ("1/4-20 jam nut", "ASME B18.2.2 jam 1/4-20"),
    ("M10 cap nut", "DIN 1587 M10"), ("M8 nut", "ISO 4032 M8"), ("#6-32 nut", "ASME B18.6.3 nut #6-32")])
def test_a_nut_by_its_words(text, name):
    assert fastener.nut(text).name == name


def test_keys_come_from_the_tables():
    assert [key_for(b).name for b in (M3, M3_FLAT, fastener.screw("ISO 4762 M6"), fastener.screw("ISO 10642 M6"))] \
        == ["KEY2.5", "KEY2", "KEY5", "KEY4"]
    assert key_for(set_screw(M3)).name == "KEY1.5"


def test_lookup_makes_a_fastener_no_row_holds():
    assert [i.name for i in lookup("m14 flange nut")] == ["ISO 4161 M14"]
    assert [i.name for i in lookup("ISO 4017 M10")] == ["ISO 4017 M10"]
    assert [i.name for i in lookup("m3")][:1] == ["M3"]  # a row the catalog holds stays itself


# --- the parts ------------------------------------------------------------------------------------------------------

SCREWS = ["ISO 4762", "ISO 10642", "ISO 7380-1", "ISO 7380-2", "ISO 4014", "ISO 4017", "ISO 4026", "ISO 4027",
          "ISO 4028", "ISO 4029", "ISO 7045", "ISO 7046-1", "ISO 14580", "ISO 1207"]


@pytest.mark.parametrize("standard", SCREWS)
def test_every_metric_screw_builds(standard):
    b = fastener.screw(f"{standard} M6")
    part = Screw(b, (b.lengths[len(b.lengths) // 2] if b.lengths else 12) * mm)
    r = build(part, Profile(process="none"))
    assert r.ok, [d.message for d in r.diagnostics if d.level == "error"]
    assert part.designation.startswith(f"{standard} M6 x ")


@pytest.mark.parametrize("name", ["ISO 4032 M8", "ISO 4035 M8", "ISO 7040 M8", "ISO 4161 M8", "DIN 1587 M8",
                                  "DIN 557 M8", "DIN 562 M8", "ASME B18.2.2 1/4-20", "ASME B18.16.6 1/4-20"])
def test_every_nut_builds(name):
    r = build(Nut(name), Profile(process="none"))
    assert r.ok, [d.message for d in r.diagnostics if d.level == "error"]


@pytest.mark.parametrize("name", ["ISO 7089 8", "ISO 7090 8", "ISO 7092 8", "ISO 7093-1 8", "DIN 127 B 8",
                                  "ASME B18.22.1 W 1/4"])
def test_every_washer_builds(name):
    r = build(Washer(name), Profile(process="none"))
    assert r.ok, [d.message for d in r.diagnostics if d.level == "error"]


def test_a_screw_with_its_thread_modelled_and_a_tapped_nut():
    for part in (Screw("ISO 4762 M6x20", thread=True), Screw("1/4-20 x 3/4 SHCS", thread=True),
                 Nut("ISO 4032 M8", thread=True)):
        r = build(part, Profile(process="none"))
        assert r.ok, [d.message for d in r.diagnostics if d.level == "error"]


@pytest.mark.parametrize("name", ["ISO 4032 M8", "ISO 4035 M10", "ISO 7040 M8", "ISO 4161 M8", "DIN 1587 M8",
                                  "DIN 562 M3", "1/4-20 nyloc", "ISO 4032 M1.6"])
def test_a_nut_with_its_thread_modelled_has_one(name):
    """#121: `thread=True` drilled a plain bore."""
    r = build(Nut(name, thread=True), Profile(process="none"))
    assert r.ok, [d.message for d in r.diagnostics if d.level == "error"]
    assert _helical(r)
    assert not _helical(build(Nut(name), Profile(process="none")))


@pytest.mark.parametrize("name", ["ISO 10642 M8x10", "ISO 10642 M10x12", "ISO 7046-1 M2.5x3", "#1-64 x 1/4 SHCS"])
def test_a_short_stock_screw_models_its_thread(name):
    """#126: a shank its head nearly fills left less than two pitches; #122: a #1 read as 1in."""
    r = build(Screw(name, thread=True), Profile(process="none"))
    assert r.ok, [d.message for d in r.diagnostics if d.level == "error"]
    assert _helical(r)


def test_a_shank_too_short_for_any_thread_is_refused_at_its_line():
    with pytest.raises(PartError, match="too short to model a thread on"):
        Screw("3/8-16 x 1/4 FHCS", thread=True)


def test_an_inch_socket_is_as_deep_as_its_table_says_in_mm():
    """#118: a column named like another table's count kept its inches as mm."""
    for name in ("#10-32 button", "1/4-20 SHCS", "1/4-20 FHCS"):
        form = fastener.screw(name).form
        assert form.unit == "inch" and 0.3 < form.depth / form.key < 1.2, (name, form.depth, form.key)


@pytest.mark.parametrize("text, named", [("ISO 14583 M4", "ISO 14583"), ("DIN 9999 M8x30", "DIN 9999"),
                                         ("ASME B18.99 1/4-20", "ASME B18.99")])
def test_a_standard_no_table_has_is_refused_not_read_as_a_cap_screw(text, named):
    with pytest.raises(FastenerError, match=f"no table of {named}"):
        fastener.screw(text)


def test_a_torx_head_takes_a_screwdriver_and_a_plastics_screw_has_one():
    """#278: any drive but a cross or a slot was given a hex key."""
    for screw in (*PLASTIC_SCREWS.values(), fastener.screw("ISO 14580 M4")):
        assert screw.drive == "hexalobular" and isinstance(tool_for(screw), DriverTool)


def test_a_shoulder_bolt_in_its_tapped_hole_is_no_overlap():
    """#280: it said nothing of its thread, so its engagement read as two parts in one place."""
    class Arm(Part):
        process, material = "cnc", "aluminium_6061"

        def build(self):
            self.body = Box(20 * mm, 20 * mm, 10 * mm)
            self.tap = Holes(hole.tapped(M4), until="all").through(self.body.top)

    class Pinned(Assembly):
        declared = False
        sunk = 0

        def build(self):
            self.arm = Arm()
            self.pin = ShoulderBolt("ISO 7379 5 M4", length=10 * mm).at(0 * mm, 0 * mm, (20 - self.sunk) * mm, axis="-z")
            if self.declared:
                relate(self.pin.thread, self.arm.tap, "thread")

    class Declared(Pinned):
        declared = True

    class Sunk(Pinned):  # its shoulder 2mm into the arm: a real clash
        sunk = 2

    def overlaps(part):
        return [d for d in build(part).diagnostics if d.code == "parts-overlap"]

    assert overlaps(Pinned()) == [] and overlaps(Declared()) == []
    assert overlaps(Sunk())


@pytest.mark.parametrize("text", ["M8 left", "M8 LH", "M8 left-hand", "M8 left hand"])
def test_a_left_hand_fastener_is_refused_not_made_right(text):
    with pytest.raises(FastenerError, match="left"):
        fastener.screw(f"ISO 4762 {text}")


def test_a_right_hand_fastener_is_the_plain_one():
    assert fastener.screw("ISO 4762 M8 right hand") == fastener.screw("ISO 4762 M8") == fastener.screw("ISO 4762 M8 RH")


@pytest.mark.parametrize("screw, nut", [("ISO 7380-2 M6", "ISO 7040"), ("1/4-20 SHCS", fastener.nut("1/4-20"))])
def test_a_pivot_of_a_screw_with_no_stock_lengths_asks_for_one(screw, nut):
    """#125: the longest of no lengths was a ValueError."""
    pair = dict(layers=((0.0, 5.0), (5.0, 10.0)), nut=nut)
    with pytest.raises(PartError, match="aicad has no stock lengths for"):
        Pivot(fastener.screw(screw), **pair)
    assert build(Pivot(fastener.screw(screw), length=25.4 * mm, **pair)).ok


def test_a_screw_by_a_designation_it_cannot_read_is_refused():
    with pytest.raises(PartError, match=r"Screw\('ISO 4762 M7'\)"):
        Screw("ISO 4762 M7", length=20 * mm)


@pytest.mark.parametrize("standard", ["ISO 4762", "ISO 7380-1", "ISO 14580", "ISO 1207", "ISO 7045"])
def test_a_screws_shank_is_its_d_from_under_its_head(standard):
    # the bearing face square to the shank: a shank drawn from the head's rim to the tip tapered (a cone 2x the volume)
    from math import pi

    from aicad.kernel.faces import volume

    b = fastener.screw(f"{standard} M6")
    r = build(Screw(b, 20 * mm), Profile(process="none"))
    head = pi * (b.head_d.value / 2) ** 2 * b.head_h.value
    assert volume(r.built.body.shape) < head + pi * 3 ** 2 * 20 + 1.0

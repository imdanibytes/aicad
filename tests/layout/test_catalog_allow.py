"""M2 hardware (L1 spec §8: ISO 4762 M2 and Ruthex's M2 heat-set insert, with sources) and `allow(code, on=<a Cut>)`,
which suppresses the diagnostics on the faces that cut made, a Tool's cut included (the probe's stuck point 7)."""
import inspect
from pathlib import Path

import pytest

import aicad
from aicad import M2, M2_HEATSET, Assembly, Box, Cut, Part, Tool, build, hole, lookup, mm
from aicad.cache import BuildCache
from aicad.catalog import counterbore
from aicad.profile import Profile, find_profile
from aicad.project import load_part_class

FDM = Profile(process="fdm")
GADGET = Path(__file__).parent.parent / "fixtures" / "projects" / "l1_gadget"


def test_m2_is_iso_4762_with_iso_273_clearances():
    assert (M2.d, M2.head_d, M2.head_h, M2.pitch) == (2 * mm, 3.8 * mm, 2.0 * mm, 0.4 * mm)
    assert (M2.nut_af, M2.nut_h, M2.head) == (4.0 * mm, 1.6 * mm, "socket")
    nominal = [hole.clearance(M2, fit).resolve("none", Profile()).segments[-1].d for fit in ("close", "normal", "loose")]
    assert nominal == pytest.approx([2.2, 2.4, 2.6])
    assert "ISO 4762" in M2.source and "ISO 273" in M2.source
    d, source = counterbore(M2)
    assert d == 4.4 * mm and "Machinery's Handbook" in source


def test_m2_heatset_is_ruthexs():
    assert (M2_HEATSET.bolt, M2_HEATSET.hole_d, M2_HEATSET.depth, M2_HEATSET.min_wall) == \
        (M2, 3.2 * mm, 4.0 * mm, 1.3 * mm)
    assert "Ruthex" in M2_HEATSET.source and "3djake" in M2_HEATSET.source
    spec = hole.insert(M2_HEATSET)
    assert spec.resolve("fdm", FDM).segments[-1].d == pytest.approx(3.4)  # + [fits] hole 0.2mm


def test_the_catalog_finds_them_and_aicad_exports_them():
    assert lookup("m2") == [M2, aicad.M2_5, M2_HEATSET, aicad.M2_5_HEATSET]
    assert lookup("M2_HEATSET") == [M2_HEATSET]
    assert {"M2", "M2_HEATSET"} <= set(aicad.__all__)


class Wall(Part):
    def build(self):
        self.body = Box(40 * mm, 4 * mm, 20 * mm)  # y -2..2, z 0..20


class Slot(Tool):
    def build(self):
        self.body = Box(10 * mm, 10 * mm, 4 * mm)  # through the wall: its top cuts a flat 10mm roof


def kit(allow_on):
    class Kit(Assembly):
        def build(self):
            self.wall = Wall()
            self.slot = Slot().at(0 * mm, 0 * mm, 8 * mm)
            self.usb = Cut(self.wall, by=self.slot)  # marker: the cut
            if allow_on is not None:
                self.allow("potential-overhang", on=allow_on(self), reason="a 10mm flat roof: a short bridge")

    return Kit


def roof(result):
    return [d for d in result.diagnostics if d.code == "potential-overhang" and d.path == "kit.wall"]


CUT_LINE = next(i for i, line in enumerate(inspect.getsource(inspect.getmodule(kit)).splitlines(), 1)
                if "# marker: the cut" in line)


def test_a_cut_faces_warning_is_flagged_by_the_cut_and_sourced_at_its_line():
    [d] = roof(build(kit(None)(), FDM))
    assert d.suppressed_reason is None
    assert d.source.endswith(f":{CUT_LINE}")


@pytest.mark.parametrize("allow_on", [lambda s: s.usb, lambda s: s.usb.cut_by("slot"), lambda s: s.usb.faces,
                                      lambda s: s.wall])
def test_an_allow_on_the_cut_suppresses_it(allow_on):
    result = build(kit(allow_on)(), FDM)
    [d] = roof(result)
    assert d.suppressed_reason == "a 10mm flat roof: a short bridge"
    assert not [x for x in result.diagnostics if x.code == "unused-allow"]


# The probe's own case (REPORT.md stuck point 7): gadget.Gadget cuts the base's end wall with a USB-C Plug (a Tool),
# printed flipped ([fdm] print_direction -z), and the opening's roof warns; each of these allows "suppressed nothing".
@pytest.fixture(scope="module")
def gadget():
    """The probe's Gadget class, its profile, the line of its `self.usb = Cut(self.base, by=self.plug)` and a cache
    the variants share (each is the same parts but for the allow)."""
    file = GADGET / "parts" / "gadget.py"
    line = file.read_text().splitlines().index("        self.usb = Cut(self.base, by=self.plug)") + 1
    return load_part_class("parts/gadget.py:Gadget", root=GADGET), find_profile(GADGET), line, BuildCache(None)


def plug_roof(result):
    return [d for d in result.diagnostics
            if d.code == "potential-overhang" and d.message.startswith("gadget.usb.cut_by[plug] ")]


@pytest.mark.parametrize("on", [None, lambda s: s.usb, lambda s: s.usb.faces, lambda s: s.usb.cut_by("plug")],
                         ids=["none", "usb", "usb.faces", "usb.cut_by(plug)"])
def test_the_probes_plug_opening_is_allowed_on_its_cut(gadget, on):
    Probe, profile, line, cache = gadget

    class Gadget(Probe):
        def build(self):
            super().build()
            if on is not None:
                self.allow("potential-overhang", on=on(self), reason="the plug opening's roof: a short bridge")

    result = build(Gadget(), profile, cache=cache)
    roofs = plug_roof(result)
    assert roofs, str(result)
    assert all(d.path == "gadget.base" and d.source.endswith(f"gadget.py:{line}") for d in roofs)
    expected = None if on is None else "the plug opening's roof: a short bridge"
    assert [d.suppressed_reason for d in roofs] == [expected] * len(roofs)
    assert not [d for d in result.diagnostics if d.code == "unused-allow"], str(result)

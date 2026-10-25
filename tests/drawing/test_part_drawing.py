"""M9 Task 4 (spec §2, §4) in the kernel: `part_drawing` of a made part: the title block's fields from the BOM, mass
and git, the default views and the plate rule, the refusal of a part that is not made, and determinism."""
from pathlib import Path

import pytest

from aicad import M3, Box, Holes, Part, build, hole, mm, xyz
from aicad.drawing.model import Arc, Symbol, Text
from aicad.errors import AicadError
from aicad.kernel.drawing import fields, find_made, mass_text, part_drawing
from aicad.kernel.fab_bom import bom_build
from aicad.kernel.fab_export import _version
from aicad.kernel.mass import mass_and_centre
from aicad.project import build_file

KIT = Path(__file__).parents[1] / "fixtures" / "f1_kit"


@pytest.fixture(scope="module")
def kit():
    return build_file("parts/kit.py", root=KIT)


def test_title_block_fields_of_the_kit_plate(kit):
    bom = bom_build(kit, kit.profile)
    node, parent, row = find_made(kit, "kit.plate", bom)
    assert parent is kit.built and row.id == "P01"
    got = fields(kit, node, row, bom, kit.profile)
    assert got["title"] == "plate" and got["number"] == "kit-P01" and got["part"] == "kit.plate"
    assert got["material"] == "6061" and got["process"] == "cnc" and got["tolerance"] == "ISO 2768-m"
    assert got["mass"] == mass_text(mass_and_centre([node], kit.profile)[0]) == "414 g"
    assert got["version"] == f"aicad {_version()}" and got["revision"]
    sh, _ = part_drawing(kit, "plate", kit.profile)  # a path under the root's name works too
    texts = {p.text for p in sh.frame if isinstance(p, Text)}
    assert {"plate", "kit-P01", "kit.plate", "6061", "cnc", "414 g", "ISO 2768-m", sh.scale, "A4", "1/1",
            "mm"} <= texts
    assert [p.name for p in sh.frame if isinstance(p, Symbol)] == ["first-angle"]
    sh3, _ = part_drawing(kit, "kit.plate", kit.profile, projection="third")
    assert [p.name for p in sh3.frame if isinstance(p, Symbol)] == ["third-angle"]
    assert sh3.view("top").origin[1] > sh3.view("front").origin[1]
    assert sh.view("top").origin[1] < sh.view("front").origin[1]


def test_the_default_views_and_their_annotations(kit):
    sh, notes = part_drawing(kit, "kit.plate", kit.profile)
    assert [v.key for v in sh.views] == ["front", "top", "right", "iso"]  # 16mm on 120 x 80 is no plate
    assert sh.view("iso").label == "Iso" and not [p for p in sh.view("iso").prims if getattr(p, "kind", 0) == "hidden"]
    top = sh.view("top")
    assert any(isinstance(p, Arc) and p.kind == "thread" for p in top.prims)  # the taps' 3/4 circles
    assert sum(getattr(p, "kind", None) == "centre" for p in top.prims) == 6  # three crosses
    assert notes == [] and sh.notes == ()


def test_a_non_made_part_is_refused_with_the_made_parts_listed(kit):
    for path in ("kit.rail", "kit", "kit.nothing"):
        with pytest.raises(AicadError) as e:
            part_drawing(kit, path, kit.profile)
        assert e.value.code == "bad-drawing-args"
        assert "the made parts: P01 kit.plate, P02 kit.bracket, P03 kit.cap" in str(e.value)


class Thin(Part):
    process = "cnc"
    material = "aluminium_6061"
    side = False

    def build(self):
        self.body = Box(150 * mm, 100 * mm, 8 * mm)
        self.holes = Holes(hole.clearance(M3), at=[xyz(x=0 * mm, y=0 * mm)]).through(self.body.top)
        if self.side:
            self.edge = Holes(hole.tapped(M3), 6 * mm, at=[xyz(y=0 * mm, z=0 * mm)]).through(self.body.right)


class ThinSide(Thin):
    side = True


def test_the_plate_rule():
    r = build(Thin(), checks=False)
    sh, notes = part_drawing(r, r.built.part.path, r.profile)
    assert [v.key for v in sh.views] == ["front", "top", "iso"] and "right left out" in notes[0]
    r = build(ThinSide(), checks=False)
    sh, notes = part_drawing(r, r.built.part.path, r.profile)
    assert [v.key for v in sh.views] == ["front", "top", "right", "iso"] and notes == []


def test_determinism(kit):
    a, _ = part_drawing(kit, "kit.plate", kit.profile)
    b, _ = part_drawing(kit, "kit.plate", kit.profile)
    assert a == b


def test_mass_text():
    assert mass_text(414.73) == "415 g" and mass_text(1234.5) == "1.23 kg" and mass_text(0.51234) == "0.512 g"

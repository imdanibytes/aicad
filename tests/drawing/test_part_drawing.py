"""M9 Task 4 (spec §2, §4) in the kernel: `part_drawing` of a made part: the title block's fields from the BOM, mass
and git, the default views and the plate rule, the refusal of a part that is not made, and determinism."""
from pathlib import Path

import pytest

from aicad import M3, Box, Holes, Part, build, hole, mm, xyz
from aicad.drawing.model import Arc, Symbol, Text
from aicad.errors import AicadError
from aicad.drawing.kernel.drawing import fields, find_made, mass_text, part_drawing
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
    assert got["title"] == "plate" and got["number"] == "kit-P01" and got["part"] == row.used_on == "plate"
    assert got["material"] == "6061" and got["process"] == "cnc" and got["tolerance"] == "ISO 2768-m"
    assert got["mass"] == mass_text(mass_and_centre([node], kit.profile)[0]) == "414 g"
    assert got["version"] == f"aicad {_version()}" and got["revision"]
    sh, _ = part_drawing(kit, "plate", kit.profile)  # a path under the root's name works too
    texts = {p.text for p in sh.frame if isinstance(p, Text)}
    assert {"plate", "kit-P01", "6061", "cnc", "414 g", "ISO 2768-m", sh.scale, sh.size, "1/1",
            "mm"} <= texts
    # spec §4's ladder: 1:1 first; with M9b's dimensions placed (spec §9: callouts kept over the view, the iso
    # drawn at 1:2 so it fits beside them) the 120mm plate's views fit A4 at full size
    assert (sh.size, sh.scale) == ("A4", "1:1")
    assert [p.name for p in sh.frame if isinstance(p, Symbol)] == ["first-angle"]
    sh3, _ = part_drawing(kit, "kit.plate", kit.profile, projection="third")
    assert [p.name for p in sh3.frame if isinstance(p, Symbol)] == ["third-angle"]
    assert sh3.view("top").origin[1] > sh3.view("front").origin[1]
    assert sh.view("top").origin[1] < sh.view("front").origin[1]


def test_the_default_views_and_their_annotations(kit):
    sh, notes = part_drawing(kit, "kit.plate", kit.profile)
    assert [v.key for v in sh.views] == ["front", "top", "right", "iso"]  # 16mm on 120 x 80 is no plate
    assert sh.view("iso").label == "Iso (1:2)" and not [p for p in sh.view("iso").prims if getattr(p, "kind", 0) == "hidden"]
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
    assert mass_text(999.7) == "1 kg" and mass_text(999.4) == "999 g" and mass_text(999_700) == "1000 kg"


def test_the_title_names_the_class_and_the_part_field_the_row(kit):
    from dataclasses import replace

    bom = bom_build(kit, kit.profile)
    node, _, row = find_made(kit, "kit.plate", bom)
    got = fields(kit, node, replace(row, designation="left"), bom, kit.profile)
    assert got["title"] == "left (plate)"
    two = replace(bom, members={**bom.members, row.id: ["kit.plate", "kit.other"]})
    assert fields(kit, node, replace(row, used_on="plate, other"), two, kit.profile)["part"] == "plate, other (x2)"


def test_the_revision_reads_the_project_root_never_the_cwd(tmp_path, monkeypatch):
    import subprocess

    from aicad.drawing.kernel.drawing import NO_ROOT, revision

    assert revision(None) == NO_ROOT
    repo = tmp_path / "repo"
    (repo / "proj").mkdir(parents=True)
    git = ["git", "-C", str(repo), "-c", "user.email=a@b", "-c", "user.name=a"]
    subprocess.run([*git, "init", "-q"], check=True)
    (repo / "proj" / "a.py").write_text("1")
    (repo / "other.txt").write_text("1")
    subprocess.run([*git, "add", "."], check=True)
    subprocess.run([*git, "commit", "-qm", "x"], check=True)
    assert not revision(repo / "proj").endswith("+dirty")
    (repo / "other.txt").write_text("2")  # a change outside the project root
    assert not revision(repo / "proj").endswith("+dirty")
    (repo / "proj" / "a.py").write_text("2")
    assert revision(repo / "proj").endswith("+dirty")
    monkeypatch.chdir(repo)
    r = build(Thin(), checks=False)
    bom = bom_build(r, r.profile)
    node, _, row = find_made(r, r.built.part.path, bom)
    assert r.root is None and fields(r, node, row, bom, r.profile)["revision"] == NO_ROOT


def test_back_without_a_side_view_is_free_and_named(kit):
    sh, notes = part_drawing(kit, "kit.plate", kit.profile, views=["front", "back"])
    back = sh.view("back")
    assert back.label == "Back" and any("back is out of projection" in n for n in notes)
    assert sh.view("front").label == ""
    sh2, _ = part_drawing(kit, "kit.plate", kit.profile, views=["front", "left", "back"])
    assert sh2.view("back").label == "" and sh2.view("back").origin[1] == sh2.view("front").origin[1]


def test_an_empty_or_shrinking_detail_is_refused(kit):
    from aicad.drawing.decl import Detail

    with pytest.raises(AicadError) as e:
        part_drawing(kit, "kit.plate", kit.profile, details=[Detail("B", (60, 79.5), 0.2, 5, "top")])
    assert e.value.code == "bad-drawing-args" and "holds no line" in str(e.value)
    with pytest.raises(AicadError) as e:
        part_drawing(kit, "kit.plate", kit.profile, scale="1:1", details=[Detail("B", (30, 40), 5, 1, "top")])
    assert e.value.code == "bad-drawing-args" and "not larger than the sheet's 1:1" in str(e.value)

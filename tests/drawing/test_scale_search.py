"""M9 fix batch 7 (the fix batch 5 + Task 14 review): the scale search looks up the list before it lowers the scale
(a crowded 50mm plate, `Trap`, takes 2:1 with nothing dropped, in under 5s), the assembly drawing has no DXF (refused
when asked for alone, the pack falls back), the reply names the stale files it removed, the index and the README name
the formats written, a clip mount is THRU by `mount_solid`'s own test, and the `[drawing]` values read in any case."""
import time
from dataclasses import replace
from pathlib import Path

import pytest

from aicad import Assembly, Box, Holes, Part, build, mm, xyz
from aicad.drawing import sheet as sheets
from aicad.errors import AicadError
from aicad.drawing.kernel.drawing import find_made, part_drawing
from aicad.drawing.kernel.drawing_export import index_md, write_assembly, write_drawings
from aicad.kernel.fab_bom import bom_build
from aicad.hole.kernel.fab_holes import hole_rows
from aicad.kernel.shop_frame import shop_frame
from aicad.kits.wiring import Clip
from aicad.profile import Profile
from aicad.replies import drawing_text


class Trap(Part):
    """Twelve plain holes of twelve sizes 8 to 9.4 and 7.2 to 7.8mm, 10mm apart on a 50 x 40 plate: at 1:1 their ids
    and callouts do not fit (the review's stress part)."""

    process = "cnc"
    material = "aluminium_6061"

    def build(self):
        self.body = Box(50 * mm, 40 * mm, 10 * mm)
        sizes = [8, 8.2, 8.4, 8.6, 8.8, 9, 9.2, 9.4, 7.8, 7.6, 7.4, 7.2]
        for i, d in enumerate(sizes):
            x, y = -15 + 10 * (i % 4), -10 + 10 * (i // 4)
            setattr(self, f"h{i}", Holes(d * mm, at=[xyz(x=x * mm, y=y * mm)]).through(self.body.top))


class Plate(Part):
    process = "cnc"
    material = "aluminium_6061"

    def build(self):
        self.body = Box(60 * mm, 40 * mm, 8 * mm)
        self.h = Holes(5 * mm, at=[xyz(x=-10 * mm, y=0 * mm), xyz(x=10 * mm, y=5 * mm)]).through(self.body.top)


class Kit(Assembly):
    def build(self):
        self.plate = Plate()
        self.lid = Plate().at(0 * mm, 0 * mm, 20 * mm)


# --- the scale search (MUST 3) ------------------------------------------------------------------------------------------


def test_the_trap_part_draws_at_2_1_with_nothing_dropped_in_under_5s():
    r = build(Trap(), checks=False)
    t = time.process_time()
    sheet, notes = part_drawing(r, "trap", r.profile)
    took = time.process_time() - t
    assert sheet.scale == "2:1" and not [n for n in notes if "not placed" in n]
    assert {x["placed"] for x in sheet.auto} <= {"drawn", "table"} and len(sheet.auto) >= 24
    assert took < 5.0, f"the Trap part took {took:.1f}s to draw"


def _size(w, h):
    def size_at(v):
        return (w * v, h * v)
    return size_at


def test_a_step_dropping_marks_looks_up_the_list_first():
    size_at = _size(60, 40)  # a 60mm part: the ladder has no enlargement, but 2:1 fits A4
    assert sheets.choose(size_at, largest=60, unplaced=lambda v: 3 if v < 1.5 else 0) == ("A4", False, (2, 1))
    # 2:1 drops too, 5:1 on A3 places all: the smallest clean scale up, on the smallest sheet holding it
    assert sheets.choose(size_at, largest=60, unplaced=lambda v: 0 if v > 4 else 2) == ("A3", False, (5, 1))


def test_a_larger_scale_is_kept_over_a_smaller_one_when_both_drop():
    size_at = _size(60, 40)
    # 1:1 drops 5, 2:1 drops 5, 1:2 drops 2: never 1:2 (a smaller scale dropping marks), the larger on a tie
    drops = {1.0: 5, 2.0: 5, 5.0: 6, 0.5: 2, 0.2: 1}
    assert sheets.choose(size_at, largest=60, unplaced=lambda v: drops.get(v, 9)) == ("A4", False, (2, 1))
    # a smaller scale placing every mark is still taken over a larger one dropping any
    drops = {1.0: 5, 2.0: 5, 5.0: 6, 0.5: 0}
    assert sheets.choose(size_at, largest=60, unplaced=lambda v: drops.get(v, 9)) == ("A4", False, (1, 2))


def test_the_second_pass_reuses_the_first_passs_clean_placements():
    from aicad.drawing.kernel import drawing as kdrawing

    got = {}
    compose = kdrawing.sheets.compose

    def spy(items, fields, **kw):
        got["items"] = items
        return compose(items, fields, **kw)

    r = build(Trap(), checks=False)
    kdrawing.sheets.compose = spy
    try:
        part_drawing(r, "trap", r.profile)
    finally:
        kdrawing.sheets.compose = compose
    first = sheets.Placements()
    second = sheets.Placements(table_on_cross=True, base=first)
    for it in got["items"]:
        a = sheets._placement(it, 2.0, first)
        if a is not None:
            assert not a.crossed and sheets._placement(it, 2.0, second) is a  # reused, not placed again


# --- the assembly drawing's formats (MUST 1) ----------------------------------------------------------------------------


def test_the_assembly_drawing_refuses_dxf_alone_and_the_profiles_falls_back(tmp_path):
    r = build(Kit(), checks=False)
    with pytest.raises(AicadError) as exc:
        write_assembly(r, r.profile, tmp_path, formats=["dxf"])
    assert exc.value.code == "bad-drawing-args" and "svg, pdf, png" in exc.value.message
    assert not list(tmp_path.iterdir())  # refused before anything was drawn
    row = write_assembly(r, Profile(drawing_formats=("dxf",)), tmp_path)
    assert [Path(f).name for f in row["files"]] == ["assembly.svg", "assembly.pdf", "assembly.png"]
    assert row["notes"][0] == "the [drawing] formats (dxf) name no assembly format: written as svg, pdf, png"
    row = write_assembly(r, r.profile, tmp_path, formats=["svg", "dxf"])  # dxf beside another: that one
    assert [Path(f).name for f in row["files"]] == ["assembly.svg"]


def test_the_pack_under_dxf_only_names_what_it_wrote(tmp_path):
    from aicad.kernel.fab_export import export_fab

    r = build(Kit(), level="heavy")
    out = export_fab(r, tmp_path, Profile(drawing_formats=("dxf",)))
    fab = Path(out["dir"])
    names = sorted(p.name for p in (fab / "drawings").iterdir())
    assert names == ["P01-plate.dxf", "assembly.pdf", "assembly.png", "assembly.svg", "drawings.md"]
    md = (fab / "drawings" / "drawings.md").read_text()
    assert "Written as DXF: the DXF holds its views at 1:1" in md and "The PDF, SVG and PNG" not in md
    assert "name no assembly format" in md
    readme = (fab / "README.md").read_text()
    assert "as DXF (the views at 1:1 in model mm, for CAM):" in readme and "SVG, PDF, PNG and DXF" not in readme
    assert "| `drawings/assembly.pdf` |" in readme and "`assembly.svg`" in readme


def test_the_index_names_the_formats_written():
    rows = [{"id": "P01", "number": "k-P01", "designation": "plate", "sheet": "A4", "scale": "1:1",
             "files": ["/x/P01-plate.svg", "/x/P01-plate.pdf"], "notes": [], "diagnostics": []}]
    text = index_md("k", rows, None, "none")
    assert "Written as SVG and PDF: the SVG and PDF are the sheet." in text and "DXF" not in text


# --- the reply (7) ------------------------------------------------------------------------------------------------------


def test_the_reply_names_the_stale_files_a_format_change_removed(tmp_path):
    r = build(Plate(), checks=False)
    write_drawings(r, r.profile, tmp_path, formats=["svg", "pdf"])
    (row,) = write_drawings(r, r.profile, tmp_path, formats=["svg"])
    assert row["removed"] == [str((tmp_path / "P01-plate.pdf").resolve())]
    lines = drawing_text({"drawings": [row]})
    assert f"  removed: {(tmp_path / 'P01-plate.pdf').resolve()} (a format not written now)" in lines
    (row,) = write_drawings(r, r.profile, tmp_path, formats=["svg"])
    assert row["removed"] == []


# --- a clip mount's THRU (5) --------------------------------------------------------------------------------------------


class Thin(Part):
    process = "cnc"
    material = "aluminium_6061"

    def build(self):
        self.body = Box(80 * mm, 60 * mm, 3 * mm)


class ThinHosted(Assembly):
    def build(self):
        self.plate = Thin()
        self.c = Clip("HT_MB4A", on=self.plate, face="+z", at=xyz(x=10 * mm, y=5 * mm), along="x", fix="screw")


@pytest.mark.parametrize("bottom, thru", [(0.0, True), (0.5, False)])
def test_a_mount_is_thru_when_its_cylinder_reaches_the_walls_back(bottom, thru):
    """The hole table's THRU is `mount_solid`'s test (the plan's cylinder's bottom at or past -wall), not the hole's
    depth against the wall: a cylinder starting under the face and reaching the back is THRU though shorter."""
    from aicad.kits.wiring.kernel.clip_bodies import plan_of_mount, seat_of
    from aicad.kits.wiring.clip_rules import Cyl

    r = build(ThinHosted(), checks=False)
    bom = bom_build(r, r.profile)
    node, parent, _ = find_made(r, "plate", bom)
    clip = parent.part.c
    plan = plan_of_mount(parent, clip)
    wall = seat_of(parent, clip).wall
    cyl = next(s for s in plan.shapes if hasattr(s, "d"))
    shapes = tuple(Cyl(cyl.d, -1.0, -wall + bottom) if s is cyl else s for s in plan.shapes)
    parent.__dict__["_mounts"][id(clip)] = replace(plan, shapes=shapes)
    rows, _ = hole_rows(node, shop_frame(node, r.profile), r.profile, {}, assembly=parent)
    (row,) = rows
    assert (row.depth == "thru") is thru and (row.call.depth is None) is thru


# --- the [drawing] profile (6) ------------------------------------------------------------------------------------------


def test_a_bad_profile_heads_the_drawing_refusal(tmp_path, capsys):
    from aicad.cli import main

    (tmp_path / "parts").mkdir()
    (tmp_path / "parts" / "p.py").write_text("from aicad import Box, Part, mm\n\n\nclass P(Part):\n"
                                             "    process = 'cnc'\n\n    def build(self):\n"
                                             "        self.body = Box(10 * mm, 10 * mm, 10 * mm)\n\n\n"
                                             "__main_part__ = P\n")
    (tmp_path / "project.toml").write_text('[drawing]\nprojection = "second"\n')
    assert main(["drawing", str(tmp_path / "parts" / "p.py")]) != 0
    out = capsys.readouterr().out
    assert out.startswith("error: bad-profile: nothing to draw: the build stopped at drawing.projection"), out
    assert "needs-body" not in out

"""F1 Task 10 (spec §6): export --format fab writes the whole pack from a checked build, refuses what it must with
the fix, and every file is reproducible and indexed. Also the review leftovers: the profile's `[cnc] shop = "self"`
makes no printed part machined, one path -> BOM row map serves every writer, alike parts share one file and one hole
table, a cut row with no stock length and a clip screw's "length to suit" are GAPS lines."""
import json
import re
import shutil
from pathlib import Path

import pytest

from aicad import Assembly, Box, Holes, Part, Pose, M5, build, build_order, hole, mm, xyz
from aicad.kernel.export import export
from aicad.project import build_file

KIT = Path(__file__).parent / "fixtures" / "f1_kit"  # a project: project.toml, parts/kit.py (a small machine)
FILES = ["README.md", "GAPS.md", "bom.csv", "bom.md", "bom.json", "kit.step", "holes.md", "cuts.tsv", "cuts.md",
         "build-order.md", "explode-iso.png"]
DRAWINGS = [f"drawings/{stem}.{ext}" for stem in ("P01-plate", "P02-bracket", "P03-cap")
            for ext in ("svg", "pdf", "png", "dxf")] + [f"drawings/assembly.{ext}" for ext in ("svg", "pdf", "png")] + [
    "drawings/drawings.md"]  # M9c: the DXFs, the assembly sheet and the index


def _kit(tmp, toml: str = ""):
    root = Path(shutil.copytree(KIT, tmp / "kit"))
    if toml:
        (root / "project.toml").write_text((root / "project.toml").read_text() + toml)
    return root


@pytest.fixture(scope="module")
def pack(tmp_path_factory):
    root = _kit(tmp_path_factory.mktemp("k"))
    result = build_file("parts/kit.py", root=root, level="heavy")
    assert result.ok, [c.message for c in result.checks if not c.passed]
    reply = export(result, "fab", out_dir=root / "out")
    assert "error" not in reply, reply
    return root / "out" / "fab", reply, result


def test_every_file_is_written_and_indexed(pack):
    out, reply, _ = pack
    for name in FILES:
        assert (out / name).is_file(), name
    readme = (out / "README.md").read_text()
    for name in FILES[1:] + ["parts/", "holes/", "drawings/"]:
        assert f"`{name}`" in readme, name
    for name in DRAWINGS:  # M9: a drawing per made row, the printed bracket's too
        assert (out / name).is_file(), name
    assert reply["counts"]["drawings"] == 3 and reply["counts"]["assembly_sheets"] == 1
    assert "`drawings/drawings.md`" in readme and "`drawings/assembly.pdf`" in readme
    index = (out / "drawings" / "drawings.md").read_text()
    for row in ("| P01 | `kit-P01` | plate | A4 | 1:1 | `P01-plate.svg`, `P01-plate.pdf`, `P01-plate.png`, "
                "`P01-plate.dxf` | 0 | 0 |", "`kit-ASM` kit assembly: 1 sheet"):
        assert row in index, index
    assert "no cables in this model: no cable block in cuts" in readme
    assert "checks passed" in readme and "aicad " in readme
    assert reply["format"] == "fab" and reply["dir"] == str(out)
    assert {Path(f["path"]).relative_to(out).as_posix() for f in reply["files"]} >= {*FILES, *DRAWINGS, "parts/P01-plate.step"}


def test_the_cam_index_names_each_made_parts_files(pack):
    """Fab gaps 2026-11-08: cam.md and cam.csv, a row per made part: the files a CAM program takes, each one in the
    pack, the machined plate's setups and threads from its hole table, the printed part's STL."""
    import csv as csv_

    out, _, _ = pack
    rows = list(csv_.DictReader((out / "cam.csv").open()))
    bom = json.loads((out / "bom.json").read_text())["rows"]
    assert [r["id"] for r in rows] == [r["id"] for r in bom if r["kind"] == "made"]
    for r in rows:
        for cell in ("model", "2d", "holes"):
            for f in filter(None, r[cell].split(", ")):
                assert (out / f).is_file(), (r["id"], f)
        assert r["model"], r
    plate = next(r for r in rows if r["designation"] == "plate")
    assert plate["model"] == "parts/P01-plate.step" and plate["holes"] == "holes/P01-plate.csv"
    assert "drawings/P01-plate.dxf" in plate["2d"] and plate["setups"]
    assert any(r["model"].endswith(".stl") for r in rows)
    text = (out / "cam.md").read_text()
    assert "aicad writes no toolpaths" in text and "`cam.md`" in (out / "README.md").read_text()


def test_the_bom_has_every_kind_and_every_row_a_source(pack):
    out, _, _ = pack
    rows = json.loads((out / "bom.json").read_text())["rows"]
    assert {r["kind"] for r in rows} == {"made", "bought", "fastener", "stock"}
    assert all(r["source"] for r in rows), [r for r in rows if not r["source"]]


def test_every_part_file_named_by_its_bom_id(pack):
    out, _, _ = pack
    rows = json.loads((out / "bom.json").read_text())["rows"]
    for r in rows:
        if r["kind"] == "made":
            assert (out / r["file"]).is_file(), r
            assert r["file"].startswith(f"parts/{r['id']}-"), r


def test_the_build_order_is_numbered_and_every_step_verified(pack):
    out, _, _ = pack
    text = (out / "build-order.md").read_text()
    steps = [x for x in text.splitlines() if x[:3].strip().rstrip(".").isdigit()]
    assert len(steps) == 5 and all(x.rstrip().endswith("verified") for x in steps), text
    assert [x.split(".")[0] for x in steps] == ["1", "2", "3", "4", "5"]
    assert "the inserts first" in text  # the fixture's step_note
    assert "P02 bracket" in text and "screws 2 x F" in text, text  # a step names its part's and its screws' BOM ids


def test_gaps_lists_every_gap_and_every_allowed_warning_with_its_reason(pack):
    out, reply, result = pack
    gaps = (out / "GAPS.md").read_text()
    allowed = [d for d in result.diagnostics if d.suppressed_reason]
    assert allowed, "the fixture allows a warning"
    for d in allowed:
        assert d.code in gaps and d.suppressed_reason in gaps, d.code
    assert reply["gaps"], reply
    for g in reply["gaps"]:
        assert g["what"] in gaps and g["fill"] in gaps


def test_a_second_export_writes_identical_bytes(pack, tmp_path):
    out, _, result = pack
    export(result, "fab", out_dir=tmp_path)
    mine = sorted(p.relative_to(out) for p in out.rglob("*") if p.is_file())
    assert mine == sorted(p.relative_to(tmp_path / "fab") for p in (tmp_path / "fab").rglob("*") if p.is_file())
    for rel in mine:
        assert (tmp_path / "fab" / rel).read_bytes() == (out / rel).read_bytes(), rel


def test_a_failed_export_leaves_the_old_pack_and_no_temporary_directory(pack, tmp_path, monkeypatch):
    _, _, result = pack
    export(result, "fab", out_dir=tmp_path)
    before = (tmp_path / "fab" / "bom.csv").read_bytes()

    def boom(*a, **k):
        raise RuntimeError("the writer died")

    monkeypatch.setattr("aicad.kernel.xcaf.write_xcaf", boom)
    with pytest.raises(RuntimeError):
        export(result, "fab", out_dir=tmp_path)
    assert (tmp_path / "fab" / "bom.csv").read_bytes() == before
    assert [p.name for p in tmp_path.iterdir()] == ["fab"]


@pytest.mark.parametrize("kw, words", [({"part": "plate"}, "--part"), ({"each": True}, "--each")])
def test_the_pack_refuses_part_and_each_with_the_fix(pack, kw, words, tmp_path):
    _, _, result = pack
    out = export(result, "fab", out_dir=tmp_path, **kw)
    assert out["error"]["code"] == "bad-export-args", out
    assert words in out["error"]["message"] and "aicad export FILE --format fab" in out["error"]["message"]
    assert not (tmp_path / "fab").exists()


def test_the_pack_refuses_a_build_without_checks(tmp_path):
    root = _kit(tmp_path)
    result = build_file("parts/kit.py", root=root, checks=False)
    out = export(result, "fab", out_dir=tmp_path / "o")
    assert out["error"]["code"] == "bad-export-args" and "--no-checks" in out["error"]["message"], out


def test_the_pack_refuses_a_build_below_heavy_that_skipped_the_build_order(tmp_path):
    root = _kit(tmp_path)
    result = build_file("parts/kit.py", root=root)
    out = export(result, "fab", out_dir=tmp_path / "o")
    assert out["error"]["code"] == "bad-export-args" and 'level="heavy"' in out["error"]["message"], out
    assert "ran its checks at fast" in out["error"]["message"], out


def test_a_fast_build_whose_build_orders_are_current_above_it_writes_the_pack(tmp_path):
    """Check levels: a programmatic fast build after a heavy one holds every build_order as a current result above
    its level: the pack reads its plans from them (no refusal that the build ran none)."""
    from aicad.cache import BuildCache

    root = _kit(tmp_path)
    cache = BuildCache(root / ".aicad" / "cache")

    def made(level):  # one line builds both: the root's check keys hold the line that made it
        return build_file("parts/kit.py", root=root, cache=cache, level=level)

    assert made("heavy").ok
    fast = made("fast")
    assert fast.level == "fast" and not any(c.name.startswith("build_order") for c in fast.checks)
    assert {a.state for a in fast.above if a.name == "build_order"} == {"current"}
    out = export(fast, "fab", out_dir=tmp_path / "o")
    assert "error" not in out, out
    assert "step" in (tmp_path / "o" / "fab" / "build-order.md").read_text()


def test_the_pack_refuses_a_failing_build_naming_the_first_failure(tmp_path):
    root = _kit(tmp_path)
    kit = root / "parts" / "kit.py"
    kit.write_text(kit.read_text().replace("M5, 16 * mm", "M5, 4 * mm"))
    result = build_file("parts/kit.py", root=root, level="heavy")
    assert not result.ok
    out = export(result, "fab", out_dir=tmp_path / "o")
    assert out["error"]["code"] == "export-blocked" and "screw_fits" in out["error"]["message"], out
    assert not (tmp_path / "o" / "fab").exists()


def test_a_failing_build_order_blocks_with_its_own_message(tmp_path):
    from tests.test_build_order import Bench

    class Bad(Bench):
        def checks(self):
            yield build_order(self, order=[self.lid, self.bracket])

    result = build(Bad(), level="heavy")
    [broken] = [c for c in result.checks if not c.passed]
    out = export(result, "fab", out_dir=tmp_path)
    assert out["error"]["code"] == "export-blocked", out
    assert broken.message in out["error"]["message"] and "order= entry 2, bracket after lid" in out["error"]["message"], out
    assert not (tmp_path / "fab").exists()


def test_the_cli_writes_it(pack, tmp_path, capsys):
    from aicad.cli import main
    root = pack[0].parent.parent
    assert main(["export", str(root / "parts" / "kit.py"), "--format", "fab", "--out", str(tmp_path)]) == 0
    assert (tmp_path / "fab" / "bom.csv").is_file()
    assert "fab/: " in capsys.readouterr().out


def test_mcp_and_actions_take_the_format():
    import typing

    from aicad import actions, mcp_server
    assert "fab" in typing.get_args(mcp_server._ExportFormat)
    assert "fab" in (actions.__doc__ or "")
    assert actions.run_level("export", {"format": "FAB"}) == "heavy"
    assert actions.run_level("export", {"format": "step"}) == "fast"
    assert actions.run_level("build", {"format": "fab"}) == "edit"


# --- the review leftovers ------------------------------------------------------------------------------------


def test_the_profile_shop_self_does_not_machine_a_printed_part(tmp_path):
    """`[cnc] shop = "self"` reads "self" for every part: the printed bracket still gets its STL and 3MF and no hole
    table or STEP, the cnc plate and cap their STEP and tables."""
    root = _kit(tmp_path, '\n[cnc]\nshop = "self"\n')
    result = build_file("parts/kit.py", root=root, level="heavy")
    assert result.ok, [c.message for c in result.checks if not c.passed]
    out = export(result, "fab", out_dir=root / "out")
    assert "error" not in out, out
    pack = root / "out" / "fab"
    assert sorted(p.name for p in (pack / "parts").iterdir()) == ["P01-plate.step", "P02-bracket.3mf",
                                                                    "P02-bracket.stl", "P03-cap.step"]
    assert sorted(p.name for p in (pack / "holes").iterdir()) == ["P01-plate.csv", "P03-cap.csv"]
    assert "P02" not in (pack / "holes.md").read_text()


def test_machined_is_the_process_or_a_non_printed_parts_own_shop_self():
    from aicad.process import machined
    from aicad.profile import Profile

    class Body(Part):
        def build(self):
            self.body = Box(10 * mm, 10 * mm, 10 * mm)

    class Cnc(Body):
        process = "cnc"

    class Printed(Body):
        process = "fdm"
        shop = "self"  # a printed part is never machined

    class Spoil(Body):
        process = "none"
        shop = "self"

    class Plain(Body):
        process = "none"

    profile = Profile(sections={"cnc": {"shop": "self"}})
    assert [machined(c(), profile) for c in (Cnc, Printed, Spoil, Plain)] == [True, False, True, False]


class Foot(Part):
    process = "cnc"
    material = "aluminium_6061"

    def build(self):
        self.body = Box(30 * mm, 20 * mm, 8 * mm)
        self.holes = Holes(hole.clearance(M5), at=[xyz(x=0 * mm, y=0 * mm)]).through(self.body.top)


class Slab(Part):
    process = "cnc"
    material = "aluminium_6061"

    def build(self):
        self.body = Box(120 * mm, 40 * mm, 6 * mm).at(0 * mm, 0 * mm, -6 * mm)


class Table(Assembly):
    def build(self):
        self.base = Slab()
        self.feet = Foot().at_each([Pose(x * mm, y * mm, 0 * mm) for x in (-40, 40) for y in (-25, 25)])
        self.cap_a = Foot().at(0 * mm, 70 * mm, 0 * mm)
        self.cap_b = Foot().at(0 * mm, -70 * mm, 0 * mm)

    def checks(self):
        yield build_order(self)


@pytest.fixture(scope="module")
def table(tmp_path_factory):
    result = build(Table(), level="heavy")
    assert result.ok, [c.message for c in result.checks if not c.passed]
    out = tmp_path_factory.mktemp("t")
    reply = export(result, "fab", out_dir=out)
    assert "error" not in reply, reply
    return out / "fab", result


def test_alike_parts_share_one_file_and_one_hole_table_that_names_them(table):
    out, _ = table
    rows = json.loads((out / "bom.json").read_text())["rows"]
    [foot] = [r for r in rows if r["kind"] == "made" and r["designation"].startswith("feet")]
    assert foot["qty"] == 6 and foot["used_on"].count("cap_") == 2, foot  # four feet and the two caps are one body
    assert len([p for p in (out / "parts").iterdir() if foot["id"] in p.name]) == 1
    tables = [p.name for p in (out / "holes").iterdir() if foot["id"] in p.name]
    assert len(tables) == 1, tables
    md = (out / "holes.md").read_text()
    assert md.count("## " + foot["id"]) == 1
    heading = next(x for x in md.splitlines() if x.startswith("## " + foot["id"]))
    assert "one table for 6 alike parts" in heading and "cap_a" in heading and "cap_b" in heading, heading


def test_one_map_names_a_part_in_every_file(table):
    """The STEP's products, the build steps, the file names and the hole tables use the BOM's ids."""
    from aicad.kernel.xcaf import read_back

    out, result = table
    rows = json.loads((out / "bom.json").read_text())["rows"]
    ids = {r["id"]: r for r in rows}
    tree = read_back(out / "table.step")
    products = {n.product for n in tree.walk() if not n.assembly and n is not tree}
    assert products == {f"{r['id']} {r['designation']}" for r in rows if r["kind"] == "made"}, products
    steps = (out / "build-order.md").read_text()
    for r in rows:
        if r["kind"] == "made":
            assert (out / r["file"]).is_file()
            if (out / "holes" / (Path(r["file"]).stem + ".csv")).exists():
                assert r["id"] in (out / "holes.md").read_text()
    named = [re.match(r"\d+\. (\S+)", x).group(1) for x in steps.splitlines() if re.match(r"\d+\. ", x)]
    assert named and all(n in ids for n in named), named


def test_a_cut_row_with_no_stock_length_is_a_gaps_line(pack):
    out, _, _ = pack
    cuts, gaps = (out / "cuts.md").read_text(), (out / "GAPS.md").read_text()
    assert "not in the spec" not in cuts and "not in the spec" not in (out / "cuts.tsv").read_text()
    assert "gap: see GAPS.md" in cuts
    assert "MGN12 rail 200mm: the stock length it is cut from is not in its spec" in gaps


def test_a_clip_screws_length_to_suit_is_a_gaps_line_with_its_fix(tmp_path):
    from tests.test_screws import Clipped

    result = build(Clipped(), level="heavy")
    assert result.ok, [c.message for c in result.checks if not c.passed]
    out = export(result, "fab", out_dir=tmp_path)
    assert "error" not in out, out
    gaps = (tmp_path / "fab" / "GAPS.md").read_text()
    assert "length to suit" in gaps and "ClipSpec(base=" in gaps, gaps
    assert "reach and build_order do not see clip screws yet" not in gaps, gaps  # fab gaps 2026-11-07: reached


def test_a_clip_screws_gap_names_the_clips_spec(tmp_path):
    """F1 Task 11 (the router's pack against the plan's test): the gap said "its clip's base thickness" and never
    which clip, so a reader could not tell which `ClipSpec(base=)` fills it."""
    from tests.test_screws import Clipped

    result = build(Clipped(), level="heavy")
    out = export(result, "fab", out_dir=tmp_path)
    assert "error" not in out, out
    gaps = (tmp_path / "fab" / "GAPS.md").read_text()
    assert "(HT_MB4A): length to suit, HT_MB4A's base thickness at its hole is unpublished" in gaps, gaps
    assert "ClipSpec(base=<its thickness at the hole>) on HT_MB4A" in gaps, gaps


def test_every_gap_a_writer_returns_reaches_gaps_md(pack):
    from aicad.kernel.fab_bom import bom_build
    from aicad.kernel.fab_cuts import cut_rows

    out, _, result = pack
    gaps = (out / "GAPS.md").read_text()
    made = list(bom_build(result, result.profile).gaps) + list(cut_rows(result, {}, result.profile)[2])
    assert made, "the kit has a gap"
    for g in made:
        assert g.what in gaps and g.fill in gaps, g


# --- review fixes: pack-code allows, joined `for` ids, atomic swap, cables README, warning count ---------------------


class _Plate(Part):
    process = "cnc"
    material = "aluminium_6061"

    def build(self):
        self.body = Box(80 * mm, 60 * mm, 12 * mm)


def _sneaky(*allows):
    from aicad import Cut, Cylinder, Tool

    class Drill(Tool):
        approach = "+z"

        def build(self):
            self.base = Cylinder(2 * mm, 20 * mm)

    class Sneaky(Assembly):
        def build(self):
            self.plate = _Plate()
            self.drill = Drill().at(25 * mm, 0 * mm, 6 * mm)
            self.bore = Cut(self.plate, by=self.drill)
            for code in allows:
                self.allow(code, reason=f"because {code}")

        def checks(self):
            yield build_order(self)

    return Sneaky()


def test_the_pack_reports_an_unused_pack_code_allow_and_not_a_used_one(tmp_path):
    result = build(_sneaky("unlisted-hole", "fab-rail-end"), level="heavy")
    assert not [d for d in result.diagnostics if d.code == "unused-allow"], "the build leaves a pack code unjudged"
    reply = export(result, "fab", out_dir=tmp_path)
    assert "error" not in reply, reply
    unused = [d for d in reply["diagnostics"] if d["code"] == "unused-allow"]
    assert len(unused) == 1 and "fab-rail-end" in unused[0]["message"], unused
    assert not any("unlisted-hole" in d["message"] for d in reply["diagnostics"])
    gaps = (tmp_path / "fab" / "GAPS.md").read_text()
    assert "because unlisted-hole" in gaps and reply["warnings"] == 0


def test_an_unallowed_unlisted_hole_counts_as_one_warning_and_a_gap(tmp_path):
    reply = export(build(_sneaky(), level="heavy"), "fab", out_dir=tmp_path)
    assert [g["where"] for g in reply["gaps"] if "Holes(" in g["what"]] and reply["warnings"] == 1, reply


def test_the_for_column_joins_the_ids_of_every_alike_instance():
    """#181: a hole is the same hole in every alike part by its place in the part: its Holes below the part (each
    instance's path is its own), a clip's by its mouth, however many clips each instance holds."""
    from types import SimpleNamespace as N

    from aicad.catalog import M3
    from aicad.hole.kernel.fab_holes import screw_hole_ids
    from aicad.kernel.fab_screws import ScrewRow, designation_of

    def screw(length, *holes):
        return ScrewRow(M3, length, M3.head, "a", "b", 1, None, None, "derived", "", (), holes=holes)

    def clip(length, host, name, x):
        return ScrewRow(M3, length, M3.head, name, host, 1, None, None, "clip", "", (),
                        N(host=host, point=(x, 0.0, 0.0)))

    rows = [screw(6.0, ("a.x[0]", "a.x[0].h", None, 0), ("a.y", "a.y.h", None, 0)),
            screw(8.0, ("a.x[1]", "a.x[1].h", None, 0), ("a.x[1]", "a.x[1].h", None, 1))]
    clips = [clip(10.0, "a.x[0]", "a.c0", 5.0), clip(12.0, "a.x[1]", "a.c1", 5.0), clip(12.0, "a.x[1]", "a.c2", 9.0)]
    ids = {designation_of(r): f"F{int(r.length)}" for r in [*rows, *clips]}
    got = screw_hole_ids(rows, clips, ids, [["a.x[0]", "a.x[1]"], ["a.y"]])
    assert got[("a.x[0]", "a.x[0].h", None, 0)] == "F6, F8" and got[("a.x[0]", "a.x[0].h", None, 1)] == "F8"
    assert got[("a.x[0]", "a.c0")] == "F10, F12" and got[("a.y", "a.y.h", None, 0)] == "F6"


def test_the_swap_renames_the_old_pack_aside_and_a_failed_swap_restores_it(pack, tmp_path, monkeypatch):
    import os

    _, _, result = pack
    export(result, "fab", out_dir=tmp_path)
    before = (tmp_path / "fab" / "bom.csv").read_bytes()
    real = os.replace

    def flaky(src, dst, *a, **k):  # the second replace (new pack into place) fails
        if Path(dst) == tmp_path / "fab" and Path(src).name.startswith(".fab-") and "old" not in Path(src).name:
            raise OSError("no space")
        return real(src, dst, *a, **k)

    monkeypatch.setattr("aicad.kernel.fab_export.os.replace", flaky)
    with pytest.raises(OSError):
        export(result, "fab", out_dir=tmp_path)
    assert (tmp_path / "fab" / "bom.csv").read_bytes() == before
    assert [p.name for p in tmp_path.iterdir()] == ["fab"]
    monkeypatch.undo()
    export(result, "fab", out_dir=tmp_path)
    assert [p.name for p in tmp_path.iterdir()] == ["fab"]


def test_the_readme_claims_a_cable_cut_list_only_when_there_is_one(pack, tmp_path, monkeypatch):
    _, _, result = pack
    monkeypatch.setattr("aicad.kits.wiring.kernel.fab_harness.HarnessPack.cut_list", lambda *a: "")
    export(result, "fab", out_dir=tmp_path)
    assert "no cables in this model" in (tmp_path / "fab" / "README.md").read_text()


def test_a_model_with_no_machined_part_says_it_has_no_hole_tables(tmp_path):
    """F1 Task 11 (the plotter's pack): the README listed `holes/` and its tables where no part is machined and no
    `holes/` is written; it now says there are none."""

    class Printed(Part):
        process = "fdm"
        material = "petg"

        def build(self):
            self.body = Box(20 * mm, 20 * mm, 5 * mm)

    class Kit(Assembly):
        def build(self):
            self.a = Printed()
            self.b = Printed().at(0 * mm, 0 * mm, 5 * mm)

    result = build(Kit(), level="heavy")
    out = export(result, "fab", out_dir=tmp_path)
    assert "error" not in out, out
    readme = (tmp_path / "fab" / "README.md").read_text()
    assert not (tmp_path / "fab" / "holes").exists()
    assert "`holes/`" not in readme.split("no hole tables")[0] and "no machined part in this model" in readme, readme


# --- review T11 m4-m7: a step's screws summed by id, its fitted parts said once, one form of where, shared names ---


def _plan_of(*steps):
    from aicad.kernel.build_order import Plan, Step

    return Plan("kit", tuple(Step(*s, words=f"{s[0]}: its screws") for s in steps), True, False, 1.0, 1)


def test_a_steps_screws_are_summed_by_fastener_id(monkeypatch):
    """Review T11 m4: a plate on four carriages printed "screws 4 x F04, 4 x F04, 4 x F04, 4 x F04"."""
    from types import SimpleNamespace

    from aicad.kernel import fab_export

    joints = tuple((f"kit.plate|kit.carriages[{i}]|M3", 4) for i in range(4)) + (("kit.riser|kit.plate|M4", 2),)
    monkeypatch.setattr(fab_export, "_screw_ids", lambda bom: {
        **{j: ["F04"] for j, _ in joints[:4]}, joints[4][0]: ["F07"]})
    plan = _plan_of(("plate", "as placed", joints, "", ("bed",), (), (), "-z"))
    text = fab_export.build_order_md([plan], SimpleNamespace(row_of={}), "kit")
    assert "screws 16 x F04, 2 x F07;" in text, text


def test_fitted_is_said_only_where_it_is_not_the_steps_before(monkeypatch):
    """Review T11 m5: "fitted:" repeated the whole prefix every step; the head says the rule once, and a step whose
    fitted parts are not the steps before it (never, from the plan; a record read back may differ) still says so."""
    from types import SimpleNamespace

    from aicad.kernel import fab_export

    monkeypatch.setattr(fab_export, "_screw_ids", lambda bom: {})
    plan = _plan_of(("base", "as placed", (), "", (), (), (), "-z"),
                    ("lid", "as placed", (), "", ("base",), (), ("knob",), "-z"),
                    ("shelf", "as placed", (), "", ("base", "lid", "knob"), (), (), "-z"),
                    ("odd", "as placed", (), "", ("base",), (), (), "-z"))
    text = fab_export.build_order_md([plan], SimpleNamespace(row_of={}), "kit")
    steps = [x for x in text.splitlines() if re.match(r"\d+\. ", x)]
    assert [("fitted:" in x) for x in steps] == [False, False, False, True], text
    assert "fitted: base)" in steps[3], text
    assert "with the parts of the steps before it in its section fitted" in text, text


def test_gaps_where_is_one_form_from_the_root():
    """Review T11 m6: a stock gap said `router.x.rails[0]`, a clip gap `x.beam_clip`; both are from the root now, a
    joint's both ends, the root itself by its name, and allowed warnings' paths likewise."""
    from types import SimpleNamespace

    from aicad.fab.gaps import FabGap, gaps_md

    gaps = [FabGap("router.x.rails[0]", "stock", "a"), FabGap("x.beam_clip", "clip", "b"),
            FabGap("router.x.left–router.x.bed", "length", "c")]
    allowed = [SimpleNamespace(code="c", path="router", suppressed_reason="r"),
               SimpleNamespace(code="c", path="router.x", suppressed_reason="r")]
    text = gaps_md(gaps, allowed, "router")
    assert "| x.rails[0] |" in text and "| x.beam_clip |" in text and "| x.left–x.bed |" in text, text
    assert "| c | router, x | r |" in text and "router.x" not in text, text


def test_the_pack_writes_gaps_from_the_root(pack):
    out, _, _ = pack
    gaps = (out / "GAPS.md").read_text()
    wheres = [x.split("|")[1].strip() for x in gaps.splitlines() if x.startswith("| ") and "---" not in x][1:]
    assert not [w for w in wheres if w.startswith("kit.")], gaps


def test_the_readme_and_help_say_alike_rows_can_share_a_product_name(pack):
    """Review T11 m7: X's and Y's CF9_4X05 cables are two products named "C11 ...", the three leads "C08"."""
    from aicad.help.fab import fab_text

    out, _, _ = pack
    assert "separate products of one name" in (out / "README.md").read_text()
    text = " ".join(fab_text().split())
    assert "separate products sharing one name" in text and "X's and Y's CF9_4X05" in text, text


# --- the final review's fixes: fab-screw-length through the allows, every owed order, clip screws in GAPS ---------

def _short_tap(*allows):
    from tests.test_screws import Block
    from tests.test_screws import Plate as Clamped

    class Shallow(Block):
        depth = 4.0  # no stock M5 fits past the 6mm plate into a 4mm blind tap

        def build(self):
            super().build()
            self.allow("cnc-tap-depth", reason="short on purpose")

    class Joint(Assembly):
        def build(self):
            self.block = Shallow()
            self.plate = Clamped()
            for code in allows:
                self.allow(code, reason=f"because {code}")

    return Joint()


def _build_warnings(result) -> int:
    return sum(1 for d in result.diagnostics if d.level == "warning" and d.suppressed_reason is None)


def test_a_screw_no_stock_length_fits_is_an_unallowed_warning_and_a_gap(tmp_path):
    result = build(_short_tap(), level="heavy")
    assert result.ok, [c.message for c in result.checks if not c.passed]
    reply = export(result, "fab", out_dir=tmp_path)
    assert "error" not in reply, reply
    found = [g for g in reply["gaps"] if "no stock length fits M5" in g["what"]]
    assert len(found) == 1 and "allow('fab-screw-length'" in found[0]["fill"], reply["gaps"]
    assert reply["warnings"] == _build_warnings(result) + 1, reply


def test_an_allowed_fab_screw_length_is_listed_as_allowed_and_no_warning(tmp_path):
    result = build(_short_tap("fab-screw-length"), level="heavy")
    reply = export(result, "fab", out_dir=tmp_path)
    assert "error" not in reply, reply
    assert not [g for g in reply["gaps"] if "no stock length fits" in g["what"]], reply["gaps"]
    gaps = (tmp_path / "fab" / "GAPS.md").read_text()
    assert "| fab-screw-length | block | because fab-screw-length |" in gaps, gaps
    assert not [d for d in reply["diagnostics"] if d["code"] == "unused-allow"], reply["diagnostics"]
    assert reply["warnings"] == _build_warnings(result), reply


def test_a_short_screw_is_an_info_the_pack_reports_and_not_a_gap(tmp_path):
    from tests.test_screws import Block
    from tests.test_screws import Plate as Clamped

    class Eight(Block):
        depth = 8.0

        def build(self):
            super().build()
            self.allow("cnc-tap-depth", reason="short on purpose")

    class Joint(Assembly):
        def build(self):
            self.block = Eight()
            self.plate = Clamped()

    result = build(Joint(), level="heavy")
    reply = export(result, "fab", out_dir=tmp_path)
    assert "error" not in reply, reply
    infos = [d for d in reply["diagnostics"] if d["code"] == "fab-screw-length"]
    assert len(infos) == 1 and infos[0]["level"] == "info" and "is short" in infos[0]["message"], reply["diagnostics"]
    assert not [g for g in reply["gaps"] if "short" in g["what"]], reply["gaps"]



def test_a_clip_screw_with_a_stock_length_is_reached_not_a_gaps_line(tmp_path):
    """Fab gaps 2026-11-07 (was spec §5's "reach and build_order do not see a clip's screws"): its key is cut against
    the finished machine (`kernel.mount_reach`); reached, it is no gap, and its host's step says so."""
    from tests.test_screws import _one_clip

    result = build(_one_clip()(), level="heavy")
    assert result.ok, [c.message for c in result.checks if not c.passed]
    reply = export(result, "fab", out_dir=tmp_path)
    assert "error" not in reply, reply
    assert not [g for g in reply["gaps"] if "screw of a" in g["what"]], reply["gaps"]


def test_the_cables_fitted_last_are_numbered_steps_with_their_ends_and_route():
    """Fab gaps 2026-11-07: the cables were one "then fitted last" line; each is now a step after the parts', from its
    first end to its second through the clips it rides, its green-yellow core's ends where it has one."""
    from types import SimpleNamespace as NS

    from aicad.kits.wiring.kernel.fab_harness import steps
    from aicad.kernel.build_order import Plan

    def port(owner, name):
        return NS(owner=NS(path=f"kit.{owner}"), name=name)

    cable = NS(path="kit.feed", _ends=(port("psu", "dc_out"), port("board", "dc_in")), _via=(NS(path="kit.clip_a"),),
               _pe=None)
    cord = NS(path="kit.cord", _ends=(port("box", "t1"), port("psu", "ac_in")), _via=(),
              _pe=(port("stud", "pe"), port("psu", "fg")))
    root = NS(part=NS(path="kit"), children={"feed": NS(part=cable, children={}),
                                             "cord": NS(part=cord, children={})})
    plan = Plan("kit", (), True, False, 1.0, 1, last=("feed", "cord"))
    lines = steps([plan], {"kit.feed": NS(id="C09")}, root, 5)
    text = "\n".join(lines)
    assert "5. C09 feed (from psu.dc_out to board.dc_in; through clip_a)" in text, text
    assert "6. cord (from box.t1 to psu.ac_in; its green-yellow core from stud.pe to psu.fg)" in text, text

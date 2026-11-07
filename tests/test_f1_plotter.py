"""F1 Task 11 (spec §8, Decision 3): the plotter writes its pack with no declarations: printed parts as STL and 3MF
in their print pose, no hole tables (no machined part), the default build orders, its belts bought by length in the
cut list's stock block, and the XCAF tree with every instance. One pack per module (about 4 minutes on a 4-CPU
cloud box)."""
import json
import re
import shutil
import struct
from pathlib import Path

import numpy as np
import pytest

from aicad.kernel.export import export
from aicad.project import build_file

PLOTTER = Path(__file__).parent.parent / "examples" / "plotter"
IGNORE = shutil.ignore_patterns("out", ".aicad", "__pycache__")


@pytest.fixture(scope="module")
def pack(tmp_path_factory):
    root = Path(shutil.copytree(PLOTTER, tmp_path_factory.mktemp("p") / "plotter", ignore=IGNORE))
    result = build_file("parts/plotter.py", root=root, deferred=True)
    assert result.ok, [c.message for c in result.checks if not c.passed]
    reply = export(result, "fab", out_dir=root / "out")
    assert "error" not in reply, reply
    return root / "out" / "fab", reply, result


def _rows(pack):
    return json.loads((pack[0] / "bom.json").read_text())["rows"]


def _nodes(node):
    yield node
    for child in node.children.values():
        yield from _nodes(child)


def _stl_box(path: Path):
    """The (min, max) corners of a binary STL's vertices."""
    data = path.read_bytes()
    (n,) = struct.unpack_from("<I", data, 80)
    tris = np.frombuffer(data, dtype=np.dtype([("n", "<3f4"), ("v", "<9f4"), ("a", "<u2")]), count=n, offset=84)
    pts = tris["v"].reshape(-1, 3)
    return pts.min(axis=0), pts.max(axis=0)


def test_every_printed_part_has_its_stl_and_3mf_in_print_pose(pack):
    from OCP.Bnd import Bnd_Box
    from OCP.BRepBndLib import BRepBndLib

    from aicad.kernel.export import print_pose
    from aicad.process import print_direction_of

    out, _, result = pack
    by_path = {n.part.path: n for n in _nodes(result.built)}
    printed = [r for r in _rows(pack) if r["kind"] == "made" and r["process"] == "fdm"]
    assert len(printed) == 22, [r["designation"] for r in _rows(pack) if r["kind"] == "made"]
    assert not [r for r in _rows(pack) if r["kind"] == "made" and r["process"] != "fdm"]
    root = result.built.part.path
    for r in printed:
        stl = out / r["file"]
        assert stl.suffix == ".stl" and stl.is_file() and stl.with_suffix(".3mf").is_file(), r
        node = by_path[f"{root}.{r['used_on'].split(', ')[0]}"]
        box = Bnd_Box()
        BRepBndLib.AddOptimal_s(print_pose(node.local_body.shape, print_direction_of(node.part, result.profile).value),
                                box, False, False)
        a, b = box.CornerMin(), box.CornerMax()
        size = np.array([b.X() - a.X(), b.Y() - a.Y(), b.Z() - a.Z()])
        lo, hi = _stl_box(stl)
        assert abs(lo[2]) < 0.05 and abs(a.Z()) < 1e-6, (r["id"], lo, a.Z())  # on the bed
        assert np.allclose(hi - lo, size, atol=0.2), (r["id"], hi - lo, size)  # the mesh within its deflection


def test_the_pack_buys_the_supply_and_writes_its_power_table(pack):
    """W3 Task 12: the BOM gains the LRS-50-12 and the pack gains power.tsv, the supply with its draw."""
    out, _, _ = pack
    assert any("LRS-50-12" in r["designation"] for r in _rows(pack)), [r["designation"] for r in _rows(pack)]
    text = (out / "power.tsv").read_text()
    # W3 fix batch 16 (the final review's I1), re-pinned from 2.85A: the walk carries the 1.25A the board's drivers
    # set (not the 17HS19's 2A winding) and the servo's regulator whole: 0.67 x 2 x 1.25A + 0.25A = 1.93A
    assert "psu\tdc_out\t12V\t4.2A" in text and "\t1.93A\t46% (20% margin: passes" in text, text
    # W3 fix batch 15 (review M2): the servo's stall against the board's 500mA regulator, a gap the pack names
    gaps = (out / "GAPS.md").read_text()
    assert "not checked: its 5V servo regulator (IC5, an LM317M, 500mA) against the SG90's stall" in gaps, gaps
    # W3 fix batch 16 (I3): the draws not read from their makers, each a line: the board's assumed shares, the servo's
    assert "1.93A from its share of its feeds, assumed, not its maker's" in gaps, gaps
    assert "0.25A from its draw, typical, not its maker's" in gaps, gaps


def test_no_hole_tables_and_the_readme_says_so(pack):
    out, reply, _ = pack
    assert not (out / "holes").exists()
    assert "No machined part has a hole table." in (out / "holes.md").read_text()
    assert "no machined part in this model: no hole tables, and no `holes/`" in (out / "README.md").read_text()
    assert not [f for f in reply["files"] if "/holes/" in f["path"]]


def test_the_build_order_is_the_default_and_every_step_verified(pack):
    text = (pack[0] / "build-order.md").read_text()
    parts = re.split(r"^## \S+: cables \(", text, flags=re.MULTILINE)[0]  # the cable steps after: routed, not states
    steps = [x for x in parts.splitlines() if re.match(r"\d+\. ", x)]
    assert steps and all(x.rstrip().endswith("verified") for x in steps)
    assert re.search(r"^## \S+: cables \(", text, re.MULTILINE), text
    sections = re.findall(r"^## (\S+) \(", text, re.MULTILINE)
    assert sections == ["x", "y", "plotter"], sections
    assert text.count("Default order: no build_order is declared in this model.") == len(sections), text
    assert "then fitted last (cables, belts)" in text


def test_the_belts_are_bought_by_length_in_the_cut_lists_stock_block(pack):
    out = pack[0]
    belts = [r for r in _rows(pack) if r["designation"].startswith("GT2_6 belt")]
    assert len(belts) == 2 and all(r["kind"] == "stock" for r in belts), belts
    assert {r["used_on"] for r in belts} == {"x.belt", "y.belt"}, belts
    block = (out / "cuts.md").read_text().split("## Bought by length", 1)[1].split("\n## ", 1)[0]
    for r in belts:
        assert f"| {r['id']} | {r['designation']} |" in block, (r, block)
    assert not [r for r in _rows(pack) if r["kind"] == "bought" and r["designation"] == "GT2_6"]


def test_the_assembly_step_reads_back_with_every_instance(pack):
    from aicad.kernel.xcaf import read_back

    out, _, result = pack
    tree = read_back(out / f"{result.built.part.path}.step")
    got = {n.name for n in tree.walk() if not n.name.endswith(" (own body)")} - {tree.name}
    want = {n.part.path for n in _nodes(result.built)
            if n is not result.built and n.part.kind != "tool" and (n.children or n.local_body is not None)}
    assert got == want, (sorted(want - got), sorted(got - want))
    belts = {n.name: n.product for n in tree.walk() if n.name.endswith(".belt")}
    assert len(set(belts.values())) == 2, belts  # two lengths, two products (never one band drawn twice)

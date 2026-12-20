"""The solid-wood dining table example (`examples/table`): it builds clean, every check passing and no warning; its
top moves through the `[wood]` year against everything that holds it; a flatsawn top, which moves twice as far, fails
(the buttons' tongues lose their bite at the driest); the fab pack writes the cut list and the build order glues the
base up on the bench."""
import shutil
from pathlib import Path

import pytest

from aicad import build_file
from tests.examples.golden import golden_test

TABLE = Path(__file__).parents[2] / "examples" / "table"
IGNORE = shutil.ignore_patterns("out", ".aicad", "__pycache__")


@pytest.fixture(scope="module")
def root(tmp_path_factory):
    return Path(shutil.copytree(TABLE, tmp_path_factory.mktemp("t") / "table", ignore=IGNORE))


@pytest.fixture(scope="module")
def result(root):
    return build_file("parts/table.py", root=root)


def test_it_builds_clean(result):
    assert result.built is not None
    bad = [c for c in result.checks if not c.passed]
    assert not bad, [c.message for c in bad]
    loud = [d for d in result.diagnostics if d.level in ("error", "warning")]
    assert not loud, [(d.code, d.message[:200]) for d in loud]
    names = [c.name for c in result.checks]
    assert len(names) == 11 and sum(n.startswith("wood tenons[") for n in names) == 8
    stock = {d.path.rsplit(".", 1)[-1]: d.message for d in result.diagnostics if d.code == "wood-stock"}
    assert "12/4" in stock["legs[0]"] and "5/4" in stock["apron_s"]


def test_the_top_moves_freely(result):
    [move] = [c for c in result.checks if c.name == "wood movement: top"]
    assert move.passed, move.message
    # round two: in its thickness from its underside on the aprons, the aprons and breadboards moving too
    assert "25mm thick along z, it moves 0.54mm in its thickness, from the face it rests on (apron_n" in move.message
    assert "about its glued joints (apron_n, apron_s, apron_e, apron_w); its pins (end_e, end_w)" in move.message
    tenons = [c for c in result.checks if c.name.startswith("wood tenons[")]
    assert len(tenons) == 8
    assert all("its tenon moves 0.84mm across its 75mm glued width" in c.message for c in tenons)
    stock = {d.path.rsplit(".", 1)[-1]: d.message for d in result.diagnostics if d.code == "wood-stock"}
    assert "its 25mm thickness 0.54mm; no cup (quartersawn)" in stock["top"], stock["top"]


def test_a_breadboard_tight_to_the_shoulder_is_blocked(root, tmp_path):
    """Round two: a breadboard moves across its own grain about its pegs, so its 13mm inside them swells into the
    top's shoulder; the table stands it off by that swell and a margin."""
    tight = Path(shutil.copytree(root, tmp_path / "tight", ignore=IGNORE))
    src = tight / "parts" / "table.py"
    text = src.read_text()
    gap = "gap = wood.seasonal(WOOD, Top.peg_x, sawn=Breadboard.sawn).swell + MARGIN"
    assert gap in text
    src.write_text(text.replace(gap, "gap = 0 * mm"))
    r = build_file("parts/table.py", root=tight)
    bad = [c for c in r.checks if not c.passed]
    assert len(bad) == 1 and "top runs into end_e along x (along top's grain)" in bad[0].message, \
        [c.message for c in bad]


def test_a_flatsawn_top_loses_its_buttons(root, tmp_path):
    flat = Path(shutil.copytree(root, tmp_path / "flat", ignore=IGNORE))
    src = flat / "parts" / "table.py"
    text = src.read_text()
    assert 'grain, sawn, boards = "x", "quarter", 5' in text
    src.write_text(text.replace('grain, sawn, boards = "x", "quarter", 5', 'grain, sawn, boards = "x", "flat", 5'))
    r = build_file("parts/table.py", root=flat)
    bad = [c for c in r.checks if not c.passed]
    assert len(bad) == 1 and "buttons_n[0-4]" in bad[0].message and "3mm" in bad[0].message, \
        [c.message for c in bad]


def test_the_fab_pack_has_the_cut_list(root):
    from aicad.cli import main

    assert main(["export", "parts/table.py", "--root", str(root), "--format", "fab", "--no-skills"]) == 0
    pack = next((root / "out").glob("**/wood.md")).parent
    wood = (pack / "wood.md").read_text()
    assert "| 12/4 |" in wood and "Boards to buy" in wood and "Seasonal movement" in wood
    cut = (pack / "wood" / "cutlist.csv").read_text().splitlines()
    assert cut[0].startswith("id,part,qty,wood") and len(cut) > 5
    bom = next(pack.glob("**/bom.csv")).read_text()
    assert "grain along" in bom and "(wood.md)" in bom
    order = (pack / "build-order.md").read_text()
    assert "glued up on the bench first" in order


def test_the_buttons_are_screwed_to_the_top(result):
    """Hardware spec §3: each button's #8 pan head wood screw comes up through its shank hole into a pilot in the top,
    found, its length by rule C (19mm through the button, 12.75 into the top) and in the BOM; nothing screws a button
    to its apron, so the top still slides."""
    from aicad.kernel.connections import Graph
    from aicad.kernel.fab_bom import bom_build

    bom = bom_build(result, result.profile)
    [row] = [r for r in bom.rows if "wood screw" in r.designation]
    assert row.designation == "ASME B18.6.1 #8 pan head wood screw x 1-1/4in (31.75mm)" and row.qty == 14, row
    assert row.source == "derived: grip 19 + engagement 12.75 (rule C)", row.source
    assert not bom.diagnostics, [d.message for d in bom.diagnostics]
    screws = Graph(result.built).all_screws
    assert len(screws) == 14 and {s.b for s in screws} == {"top"} and all(s.axis[2] > 0.999 for s in screws)


# the example's golden (tests/examples/golden.py)
test_unchanged = golden_test("table/parts/table.py")

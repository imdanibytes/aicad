"""The sheet-metal PC case example (`examples/pc_case`): it builds clean, every check passing and no warning; the
chassis and the cover lay flat to the sizes the hand formula gives (DIN 6935's K at r = t); the fab pack writes each
blank's DXF and SVG and the bend table, and the BOM's blank reads the flat."""
import shutil
from pathlib import Path

import pytest

from aicad import build_file
from aicad.kits.sheet.kernel.sheet_lints import flat_of
from aicad.profile import load_profile
from aicad.kits.sheet.sheet_rules import developed, din_k_factor
from tests.examples.golden import golden_test

CASE = Path(__file__).parents[2] / "examples" / "pc_case"
IGNORE = shutil.ignore_patterns("out", ".aicad", "__pycache__")
BEND = developed(90, 1, 1, din_k_factor(1, 1))


@pytest.fixture(scope="module")
def root(tmp_path_factory):
    return Path(shutil.copytree(CASE, tmp_path_factory.mktemp("c") / "pc_case", ignore=IGNORE))


@pytest.fixture(scope="module")
def result(root):
    return build_file("parts/pc_case.py", root=root)


def test_it_builds_clean(result):
    assert result.built is not None
    bad = [c for c in result.checks if not c.passed]
    assert not bad, [c.message for c in bad]
    loud = [d for d in result.diagnostics if d.level in ("error", "warning")]
    assert not loud, [(d.code, d.message[:200]) for d in loud]
    assert len(result.checks) == 8


def test_the_blanks_lay_flat_to_the_hand_formula(result, root):
    profile = load_profile(root / "project.toml")
    chassis = flat_of(result.built.children["chassis"], profile)
    # the base 316 x 236; side lips of 15 - r - t (their outside height); panels of 76 - r - t, and their return
    # lips' 10mm legs (their length past the bend)
    assert chassis.size[0] == pytest.approx(316 + 2 * (13 + BEND), abs=1e-3)
    assert chassis.size[1] == pytest.approx(236 + 2 * (74 + BEND + 10 + BEND), abs=1e-3)
    assert len(chassis.bends) == 6 and len(chassis.forms) == 9
    cover = flat_of(result.built.children["cover"], profile)
    assert len(cover.bends) == 2 and len(cover.forms) == 31
    assert cover.size[1] == pytest.approx(240, abs=1e-3)
    assert chassis.overlap == 0 and cover.overlap == 0


def test_the_fab_pack_has_the_blanks(root):
    from aicad.cli import main

    assert main(["export", "parts/pc_case.py", "--root", str(root), "--format", "fab", "--no-skills"]) == 0
    pack = next((root / "out").glob("**/sheet.md")).parent
    for part in ("chassis", "cover"):
        assert list((pack / "sheet").glob(f"*{part}*.dxf")) and list((pack / "sheet").glob(f"*{part}*.svg"))
    table = (pack / "sheet.md").read_text()
    assert "0.325" in table and "pc_case.chassis.intake" in table
    bom = next(pack.glob("**/bom.csv")).read_text()
    assert "flat from 1mm sheet, 6 bends" in bom
    # hardware spec §5: the PEM hardware and the eight screws found by the fab pack (the cover's into the nuts, the
    # board's into the standoffs), each with its length by rule C
    rows = {line.split(",")[1]: line for line in bom.splitlines()[1:]}
    assert rows["PEM CLS-M3-1 self-clinching nut"].split(",")[2] == "4"
    assert rows["PEM TSO-M3-8 self-clinching standoff"].split(",")[2] == "4"
    # ISO 4762's M3 starts at 5mm: the cover's screws, an M3x4 by rule C, are the board's M3x5
    assert rows["ISO 4762 M3x5"].split(",")[2] == "8" and "cover–nut_left_1" in rows["ISO 4762 M3x5"]
    assert "board–standoff_1" in rows["ISO 4762 M3x5"]
    order = (pack / "build-order.md").read_text()
    assert "1. P01 chassis (no screw holds it; along -z; with nut_left_1, nut_left_2, nut_right_1" in order
    assert "P02 cover (its 4 M3 (2.5mm hex key) into nut_left_1.thread" in order


def test_the_clinch_hardware_sits_in_its_holes_and_its_sheet_passes(result, root):
    from aicad.parts import clinch

    assert not [d for d in result.diagnostics if d.code == "sheet-clinch"]
    built = result.built.children
    assert sum(name.startswith("nut_") for name in built) == 4 and sum(name.startswith("standoff_") for name in built) == 4
    # the CLS-M3-1's 1mm lip is its 1.0mm least; its hole 6mm under the lip's top edge, over its 4.8mm
    assert clinch("CLS-M3-1").min_sheet.value <= 1.0 and clinch("TSO-M3-8").min_sheet.value < 1.0
    assert clinch("SO-M3-8").min_sheet.value > 1.0  # why the board stands on TSOs


# the example's golden (tests/examples/golden.py)
test_unchanged = golden_test("pc_case/parts/pc_case.py")

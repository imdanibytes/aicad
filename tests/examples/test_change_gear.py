"""The milled gear (`examples/change_gear`): FreeCAD's G-code for it makes it, clear of everything, and the files are written."""
import shutil
from pathlib import Path

import pytest

from aicad import build_file
from aicad.kernel.export import export
from tests.examples.golden import golden_test

ROOT = Path(__file__).parents[2] / "examples" / "change_gear"
IGNORE = shutil.ignore_patterns("out", ".aicad", "__pycache__")


@pytest.mark.slow
@pytest.mark.skipif(shutil.which("freecadcmd") is None, reason="FreeCAD is not installed")
def test_its_gcode_makes_it(tmp_path):
    root = Path(shutil.copytree(ROOT, tmp_path / "change_gear", ignore=IGNORE))
    result = build_file("parts/change_gear.py", root=root, level="heavy")
    assert result.built is not None
    assert [c.message for c in result.checks if not c.passed] == []
    assert len(result.checks) == 8
    out = export(result, "gcode", out_dir=tmp_path / "out")
    assert "error" not in out, out
    assert sorted(p.name for p in (tmp_path / "out").rglob("*") if p.is_file()) == ["SETUPS.md", "op10.nc", "op20.nc"]


# the example's golden (tests/examples/golden.py), at medium: its route, without the G-code
test_unchanged = golden_test("change_gear/parts/change_gear.py")

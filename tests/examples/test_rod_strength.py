"""The engine's connecting rod under its sims (`examples/engine/parts/rod_strength.py`): its model held to its recorded
result, and its stress solve, whose mesh is a machine's own, to its answer."""
import shutil
from pathlib import Path

import pytest

from aicad import build_file
from tests.examples.golden import IGNORE, golden_test

ENGINE = Path(__file__).parents[2] / "examples" / "engine"

test_unchanged = golden_test("engine/parts/rod_strength.py")


@pytest.mark.slow
def test_the_forged_rod_tires_before_an_endless_life(tmp_path):
    root = Path(shutil.copytree(ENGINE, tmp_path / "engine", ignore=IGNORE))
    [got] = [c for c in build_file("parts/rod_strength.py", root=root, level="heavy", only=["strong_ok"]).checks
             if c.name.startswith("strong_ok")]
    print(got.measured, got.code, got.message)
    assert got.status == "fail"

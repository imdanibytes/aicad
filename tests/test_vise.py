"""The cast-iron vise example (`examples/vise`): it builds clean, every check passing and every warning allowed with
its reason; its cast parts read no casting lint (drafted, filleted, machined where marked); the moving jaw slides its
whole range. The fab pack's castings and build order are `aicad export --format fab`'s (not run here: minutes)."""
import shutil
from pathlib import Path

import pytest

from aicad import build_file

VISE = Path(__file__).parent.parent / "examples" / "vise"
IGNORE = shutil.ignore_patterns("out", ".aicad", "__pycache__")

pytestmark = pytest.mark.slow


@pytest.fixture(scope="module")
def result(tmp_path_factory):
    root = Path(shutil.copytree(VISE, tmp_path_factory.mktemp("v") / "vise", ignore=IGNORE))
    return build_file("parts/vise.py", root=root)


def test_it_builds_clean(result):
    assert result.built is not None
    bad = [c for c in result.checks if not c.passed]
    assert not bad, [c.message for c in bad]
    loud = [d for d in result.diagnostics if d.level in ("error", "warning") and d.suppressed_reason is None]
    assert not loud, [(d.code, d.message[:200]) for d in loud]


def test_its_castings_read_no_casting_lint(result):
    assert not [d for d in result.diagnostics if d.code.startswith("cast-")]
    processes = {n.part.path: n.part.process for n in result.built.children.values()}
    assert processes["vise.body"] is None and processes["vise.jaw"] is None  # the project's: cast


def test_the_jaw_slides_its_range(result):
    [turns] = [c for c in result.checks if c.name.startswith("turns")]
    assert turns.passed, turns.message

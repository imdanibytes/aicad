"""The welded and machined bearing stand (`examples/bearing_stand`): its route proves out at heavy, and no warning is left without a reason."""
import shutil
from pathlib import Path

import pytest

from aicad import build_file
from tests.examples.golden import golden_test

ROOT = Path(__file__).parents[2] / "examples" / "bearing_stand"
IGNORE = shutil.ignore_patterns("out", ".aicad", "__pycache__")

pytestmark = pytest.mark.slow


def test_its_route_proves_out(tmp_path):
    root = Path(shutil.copytree(ROOT, tmp_path / "bearing_stand", ignore=IGNORE))
    result = build_file("parts/bearing_stand.py", root=root, level="heavy")
    assert result.built is not None
    assert not [c.message for c in result.checks if not c.passed]
    said = " ".join(c.message for c in result.checks)
    for part in ("the cheeks can be welded", "the rib can be welded", "every face is made", "op10 holds", "op20 holds"):
        assert part in said
    loud = [d for d in result.diagnostics if d.level in ("error", "warning") and d.suppressed_reason is None]
    assert not loud, [(d.code, d.message[:200]) for d in loud]


# the example's golden (tests/examples/golden.py)
test_unchanged = golden_test("bearing_stand/parts/bearing_stand.py")

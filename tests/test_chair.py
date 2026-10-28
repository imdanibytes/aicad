"""The folding camp chair example (`examples/chair`): it builds with every check passing and no warning; the fold
sweeps every pair of links clear over its whole range; the open chair stands under its three load cases, held by
the stop under the seat; and it builds folded."""
import shutil
from pathlib import Path

import pytest

from aicad import build_file

CHAIR = Path(__file__).parent.parent / "examples" / "chair"
IGNORE = shutil.ignore_patterns("out", ".aicad", "__pycache__")

pytestmark = pytest.mark.slow


@pytest.fixture(scope="module")
def root(tmp_path_factory):
    return Path(shutil.copytree(CHAIR, tmp_path_factory.mktemp("c") / "chair", ignore=IGNORE))


@pytest.fixture(scope="module")
def result(root):
    return build_file("parts/chair.py", root=root)


def test_it_builds_clean(result):
    assert result.built is not None
    bad = [c for c in result.checks if not c.passed]
    assert not bad, [c.message for c in bad]
    loud = [d for d in result.diagnostics if d.level in ("error", "warning") and d.suppressed_reason is None]
    assert not loud, [(d.code, d.message[:200]) for d in loud]


def test_the_fold_sweeps_clear(result):
    sweep = next(c for c in result.checks if c.name == "turns(fold)")
    assert "fold at 0deg to fold at 86.6226deg" in sweep.message, sweep.message
    closest = float(sweep.message.split("closest ")[1].split(", ")[1].split("mm")[0])
    assert closest >= 10, sweep.message


def test_the_stop_holds_it_open_under_each_load(result):
    stops = [c for c in result.checks if ": stop " in c.name]
    assert len(stops) == 3 and all(c.passed and "bears" in c.message for c in stops)
    held = [c for c in result.checks if c.name.endswith(": held")]
    assert [c.name.split(":")[0] for c in held] == ["seat 1300N", "seat 1300N and back 450N", "front edge 1300N"]


def test_it_builds_folded(root):
    folded = build_file("parts/chair.py", root=root, overrides={"fold": "86.6deg"}, skip=["turns"])
    assert folded.built is not None
    assert all(c.passed for c in folded.checks), [c.message for c in folded.checks if not c.passed]

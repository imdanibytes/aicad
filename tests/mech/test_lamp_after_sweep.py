"""The lamp after-probe's sweep (`docs/superpowers/practice/depth-after-findings/FINDINGS.md` items 1 and 2), on its
model as the probe left it (`tests/fixtures/lamp_after`).

- **Speed** (item 1): `turns_ok(self, [lower, upper])`, two nested linkages, nine shoulder bolts, two springs re-solved
  at each pose and a flex, took 12-15 minutes on the probe's 4-CPU box. A layered linkage's rigid pair is proved apart
  over an interval by its faces' boxes, which keep their place along the pins (`sweep_bounds.planar_gap`); a pair
  carried alike along a line is never bisected (`sweep_bounds.together`); a cable's piece read where it lay alike
  against the same part is not measured again (`_Pieces._turned`). The sweep says what it said, in a fraction of the
  time.
- **A lone sweep carries its riders** (item 2): `turns_ok(self, lower)` alone moves the upper arm grounded on the
  lower's elbow block, and its spring, with the elbow, at their built coordinates (`sweep_build.carried`), where it
  left them where built and found a false clash.
"""
import shutil
import time
from pathlib import Path

import pytest

from aicad.checks import RigidSweep
from aicad.kits import mech

REPO = Path(__file__).resolve().parents[2]
LAMP = REPO / "tests" / "fixtures" / "lamp_after"
BUDGET = 600.0  # s, in-process with one check worker: 2x what this box (4 CPUs) took after the speed pass


@pytest.fixture(scope="module")
def lamp_root(tmp_path_factory):
    return Path(shutil.copytree(LAMP, tmp_path_factory.mktemp("lamp") / "lamp",
                                ignore=shutil.ignore_patterns("out", ".aicad", "__pycache__")))


@pytest.fixture(scope="module")
def lamp(lamp_root):
    from aicad import build_file

    return build_file("parts/lamp.py", root=lamp_root, checks=False).built.part


def _declared(lamp, motions):
    from aicad.checks import _CHECKING

    token = _CHECKING.set(lamp)
    try:
        return mech.turns_ok(lamp, motions)
    finally:
        _CHECKING.reset(token)


def test_a_lone_sweep_of_the_lower_arm_carries_the_upper_arm(lamp):
    sweep = _declared(lamp, lamp.lower_lk)
    assert isinstance(sweep, RigidSweep) and sweep.name == "turns(lower arm)"
    label, moves = sweep.steps[0]
    assert "lower arm at -75deg" in label and "upper arm at 0deg" in label, label
    moved = {getattr(u, "name", None) for u, _ in moves}
    # the upper arm's links and the head ride the elbow block: moved with it, not left where built
    assert {"upper_main", "upper_rod", "bracket", "elbow"} <= moved, moved
    paired = {(a.name, b.name) for a, b in sweep.pairs}
    assert any("upper_main" in p and "lower_main" in p for p in paired)  # swept against the lower arm
    assert not any("upper_main" in p and "bracket" in p for p in paired)  # the upper arm's own: not this sweep's
    assert {b.name for b in sweep.belts} >= {"lower_spring", "upper_spring"}  # re-solved with their ends


def test_a_lone_sweep_with_nothing_riding_on_it_is_as_before(lamp):
    sweep = _declared(lamp, lamp.upper_lk)  # the head rides the bracket, but the upper arm carries it already
    assert sweep.name == "turns(upper arm)" and sweep.steps[0][0] == "upper arm at -60deg"


@pytest.mark.slow
def test_the_lamps_both_arm_sweep(lamp_root, monkeypatch):
    from aicad import build_file

    monkeypatch.setenv("AICAD_CHECK_WORKERS", "1")
    start = time.process_time()
    # check levels: the certified sweep, over its lines
    [c] = build_file("parts/lamp.py", root=lamp_root, only=["sweep both arms"], level="heavy").checks
    took = time.process_time() - start
    assert c.name == "sweep both arms"
    assert c.passed, c.message
    assert "13 lines" in c.message, c.message
    assert took < BUDGET, took

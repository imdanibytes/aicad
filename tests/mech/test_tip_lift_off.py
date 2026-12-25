"""R2 fix B2 (fix-B-rereview m3): a guide group whose every block carries its radial load one way lifts off its rails
together for one of the load's two signs (a linear check does not tell them apart), so those blocks' radial rows
read reverse-radial's own band, 0.5 to 1.0·k (`GUIDE_REVERSE`, other makers), not the push-pull mean ½(1 + r)·k the
blocks of a couple share (the R2 research's k̄). Pinned on synthetic solves and on one stage pushed off its rails."""
import re
import shutil
from pathlib import Path
from types import SimpleNamespace

import numpy as np
import pytest

from aicad import build_file
from aicad.kits.structure.kernel import stiffness_measured as tip
from aicad.kits.structure.kernel import stiffness_loops
from aicad.strength import springs as sp

ROUTER = Path(__file__).parents[2] / "examples" / "router"
IGNORE = shutil.ignore_patterns("out", ".aicad", "__pycache__")


def _springs(groups):
    """Guide springs (a term per group) and one drive spring between them."""
    out = []
    for g, n in enumerate(groups):
        out += [stiffness_loops.PoseSpring(0, 1, (), None, f"g{g}", extra={"carriage": f"c{g}{i}"}) for i in range(n)]
    out.append(stiffness_loops.PoseSpring(0, 1, (), None, "drive", extra={"drive": None}))
    return out


def _sol(radial):
    return SimpleNamespace(modes=[None], spring_forces=[[np.array([0.0, f, 0, 0, 0, 0]) for f in radial]])


def test_a_group_pushed_or_pulled_one_way_on_every_block_lifts_off():
    springs = _springs([2, 2])
    sol = _sol([5.0, 9.0, -3.0, 4.0, 100.0])  # g0 one way, g1 a couple; the drive is not a guide
    assert tip._lifted(springs, sol, 0, ["soft"] * 5) == [0, 1]
    assert tip._lifted(springs, _sol([-5.0, -9.0, 3.0, -4.0, 0.0]), 0, ["centre"] * 5) == [0, 1]
    assert tip._lifted(springs, sol, 0, ["stiff"] * 5) == []  # 1.0·k either way
    assert tip._lifted(springs, sol, 0, ["rigid"] * 5) == []
    assert tip._lifted(springs, sol, 0, ["pinned"] * 5) == [0, 1]
    assert tip._lifted(springs, _sol([5.0, 1e-9, 0.0, 0.0, 1.0]), 0, ["soft"] * 5) == [0, 1]  # rounding not a sign
    free = SimpleNamespace(modes=[np.zeros((2, 6))], spring_forces=sol.spring_forces)
    assert tip._lifted(springs, free, 0, ["soft"] * 5) == []


def test_a_lifted_blocks_radial_row_reads_reverse_radials_own_end():
    k = (0.0, 100.0, 70.0, 1.0, 2.0, 3.0)
    assert tip._reverse(k, "soft") == pytest.approx((0.0, 100.0 * 0.5 / 0.75, 70.0, 1.0, 2.0, 3.0))
    assert tip._reverse(k, "pinned") == pytest.approx(tip._reverse(k, "soft"))
    assert tip._reverse(k, "centre") == pytest.approx((0.0, 100.0 * 0.7 / 0.85, 70.0, 1.0, 2.0, 3.0))
    assert tip._reverse(k, "stiff") == pytest.approx(k)
    assert sp.GUIDE_REVERSE == (0.5, 0.7, 1.0) and sp.PUSH_PULL == pytest.approx((0.75, 0.85, 1.0))


STAGE = '''
from aicad import *
from aicad.kits import cnc, mech
from lib.stage import Stage


class TipStage(Stage):
    """One axis: its plate's nut seat against its bed, along x, y and z over its stroke."""

    def checks(self):
        yield cnc.tip_ok(self.plate.flange_seat, self.bed, load=30 * N, within=0.01 * mm, by=[self.slide])


__main_part__ = TipStage
'''


def _build(tmp_path_factory, tag):
    root = Path(shutil.copytree(ROUTER, tmp_path_factory.mktemp(tag) / "router", ignore=IGNORE))
    (root / "parts" / "tipstage.py").write_text(STAGE)
    [c] = [c for c in build_file("parts/tipstage.py", root=root, only=["tip_ok"]).checks]
    return c


@pytest.fixture(scope="module")
def both(tmp_path_factory):
    lifted = _build(tmp_path_factory, "lift")
    mp = pytest.MonkeyPatch()
    mp.setattr(tip, "_lifted", lambda *a, **k: [])
    try:
        mean = _build(tmp_path_factory, "mean")
    finally:
        mp.undo()
    return lifted, mean


def _guide(c, label):
    [value] = [i.value for i in c.inputs if i.name == f"along {label}: plate on bed's rails"]
    return tuple(float(x) for x in re.match(r"([\d.e+-]+)µm–([\d.e+-]+)µm", value).groups())


def test_a_stage_pushed_off_its_rails_reads_its_blocks_at_reverse_radial(both):
    """Along z the nut seat pushes the plate square off its four blocks: each block one way, so the soft end reads
    reverse-radial's 0.5·k on their radial rows (was the mean's 0.75·k); the stiff end is the same. Along x and y the
    blocks share couples (pushed and pulled): the mean stays."""
    lifted, mean = both
    lo, hi = _guide(lifted, "z")
    lo0, hi0 = _guide(mean, "z")
    assert lo == pytest.approx(lo0, rel=1e-3) and hi > 1.2 * hi0, (lo, hi, lo0, hi0)
    for label in ("x", "y"):
        assert _guide(lifted, label) == pytest.approx(_guide(mean, label), rel=1e-3)

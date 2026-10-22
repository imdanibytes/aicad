"""R2 fix batch A2 (fix-A-rereview I3, the controller's decision): `tip_ok`'s free motions told from soft ones by a
spectral gap on a reference scaled to the frame. Where there is no clear gap, `tip_ok` fails `ill-conditioned` at its
line, naming the members and a fix, rather than guess or raise a raw numpy error. The weak router, whose softest real
mode sat 1.57x over the old reference's cut, now stands 412x over the new one, with its free motions 3.8e5 below its
real ones."""
import shutil
from pathlib import Path

import numpy as np
import pytest

import aicad.structure.frame as fr
from aicad import build_file
from tests.mech.test_r2_tip_loop import IGNORE, ROUTER, STAGE


def _tip(result):
    [c] = [c for c in result.checks if c.name.startswith("tip_ok")]
    return c


def test_a_loop_with_no_clear_gap_fails_ill_conditioned_naming_its_members(tmp_path, monkeypatch):
    """The undriven stage (a free slide: its free motion's eigenvalue at rounding) with the gap made unreachable
    (`FREE_GAP` 1e30, so no run under the cut is set apart): a coded failure naming members and a fix."""
    root = Path(shutil.copytree(ROUTER, tmp_path / "router", ignore=IGNORE))
    (root / "parts" / "tipstage.py").write_text(STAGE)
    monkeypatch.setattr(fr, "FREE_GAP", 1e30)
    c = _tip(build_file("parts/tipstage.py:Undriven", root=root, only=["tip_ok"]))
    assert c.status == "fail" and c.code == "ill-conditioned", c.message
    assert "can't tell a free motion from a soft one" in c.message and "stiffer section" in c.message, c.message
    assert "they bend " in c.message and "they bend its members" not in c.message, c.message
    assert c.source and "tipstage.py:" in c.source, c.source  # at the user's line: the check's declaration


@pytest.fixture(scope="module")
def weak_margins(tmp_path_factory):
    """Every reference the weak router's `tip_ok` classifies: (free count, the free run's top, the next mode), each
    over the largest; and every drive test on free motions: work over its limit."""
    refs, drives = [], []
    real_free, real_verdict = fr._free_motions, fr._Free.verdict

    def free_motions(K):
        d = np.sqrt(np.maximum(np.abs(np.diag(K)), 1e-300))
        w = np.linalg.eigvalsh(K / d[:, None] / d[None, :])
        rel = w / w[-1]
        got = real_free(K)
        b = got.Q.shape[1]
        refs.append((b, max(float(rel[b - 1]), fr.ROUNDED) if b else 0.0, float(rel[b])))
        return got

    def verdict(self, Fr, size, at=None):  # R2 fix A3: (work over DRIVEN, work over the load's own drive limit);
        # R2 fix A4: per unit of the free motion at the loaded nodes (`_Free.scale`), (work over DRIVEN so, the reach
        # over REACH_CAP)
        if self.Q.shape[1]:
            work, bound, s = self.work(Fr), self.bound(Fr), self.scale(Fr, size, at)
            drives.append((work / (fr.DRIVEN * size), work / (max(fr.DRIVEN, fr.FREE_LEAK * bound) * size),
                           work / (fr.DRIVEN * s * size), bound / (fr.REACH_CAP * size)))
        return real_verdict(self, Fr, size, at)

    mp = pytest.MonkeyPatch()
    mp.setattr(fr, "_free_motions", free_motions)
    mp.setattr(fr._Free, "verdict", verdict)
    try:
        root = Path(shutil.copytree(ROUTER, tmp_path_factory.mktemp("w") / "router", ignore=IGNORE))
        c = _tip(build_file("variants/weak_router.py", root=root, only=["tip_ok"]))
    finally:
        mp.undo()
    return c, np.array(refs), np.array(drives)


def test_the_weak_routers_real_modes_stand_well_over_the_cut_and_its_free_ones_well_under(weak_margins):
    """Measured: its softest real mode 4.1e-11 of its stiffest (412x the cut; the old reference's 1.57x), its free
    motions at rounding (2.2e-16), 3.8e5 below the next mode (the gap needs 1e3)."""
    c, refs, _ = weak_margins
    assert c.code != "ill-conditioned", c.message
    assert refs[:, 2].min() >= 100 * fr.FREE_CUT
    free = refs[refs[:, 0] > 0]
    assert len(free) and (free[:, 2] / free[:, 1]).min() >= 100 * fr.FREE_GAP


def test_the_weak_routers_loads_are_far_from_the_drive_limit_either_way(weak_margins):
    """Measured (R2 fix A3, each load against its own reach): an undriven load's work on a free motion at most 0.044 of
    `DRIVEN`, a driven one's at least 12700x its limit (`FREE_LEAK` times its own reach, or `DRIVEN`): rounding never
    makes a mechanism, nor hides one, and no load sits where aicad can't tell. R2 fix A4, re-measured at 30ff991c
    (batch D's per-direction solves and plates): per unit of the free motion at the tip, an undriven load's work at
    most 0.0018 of `DRIVEN` (0.0008 on the whole motion), its reach at most 4.4e-7 (0.044 of `REACH_CAP`); a driven
    one at least 18800x its limit."""
    _, _, drives = weak_margins
    under = drives[drives[:, 0] <= 1]
    over = drives[drives[:, 0] > 1]
    assert len(under) and len(over)
    assert under[:, 0].max() <= 0.05 and over[:, 1].min() >= 100
    # R2 fix A4: per unit of the free motion at the tip, the undriven loads still under 0.05 of DRIVEN, and their
    # reach under half REACH_CAP (none refused as capped)
    assert under[:, 2].max() <= 0.05 and under[:, 3].max() <= 0.5

"""R3 Task 1 on the router (spec §6; the small frames are in `tests/structure/test_kinematic.py`): the router's
`tip_ok` loop is classified as before the kinematic reference, with its margins grown."""
import shutil
from pathlib import Path

import numpy as np
import pytest

import aicad.strength.frame as fr
import aicad.strength.frame_linear as frame_linear

ROUTER = Path(__file__).parents[2] / "examples" / "router"
IGNORE = shutil.ignore_patterns("out", ".aicad", "__pycache__")


@pytest.fixture(scope="module")
def router(tmp_path_factory):
    """The router's two `tip_ok` checks, every reference classification (free count, the free run's top, the next
    mode, over the largest) and every drive verdict on free motions (the verdict, its work and reach per unit of the
    free motion at the loaded nodes, over the load) recorded."""
    from aicad import build_file

    refs, drives = [], []
    real_free, real_verdict = fr._free_motions, fr._Free.verdict

    def free_motions(K):
        d = fr.jacobi_scale(K)
        rel = np.linalg.eigvalsh(K / d[:, None] / d[None, :])
        rel = rel / rel[-1]
        got = real_free(K)
        b = got.Q.shape[1]
        refs.append((b, max(float(rel[b - 1]), fr.ROUNDED) if b else 0.0, float(rel[b])))
        return got

    def verdict(self, Fr, size, at=None):
        got = real_verdict(self, Fr, size, at)
        if self.Q.shape[1]:
            s = self.scale(Fr, size, at)
            drives.append((got == "driven", self.work(Fr) / (size * s), self.bound(Fr) / size))
        return got

    mp_ = pytest.MonkeyPatch()
    for _module in (fr, frame_linear):  # solve reads it in frame, Linear in frame_linear
        mp_.setattr(_module, "_free_motions", free_motions)
    mp_.setattr(fr._Free, "verdict", verdict)
    try:
        root = Path(shutil.copytree(ROUTER, tmp_path_factory.mktemp("k") / "router", ignore=IGNORE))
        got = build_file("parts/router.py", root=root, only=["tip_ok"])
    finally:
        mp_.undo()
    return [c for c in got.checks if c.name.startswith("tip_ok")], np.array(refs), np.array(drives)


def test_the_routers_loop_is_classified_as_before(router):
    """Measured on master (07c99c7) before the kinematic reference: 18 classifications, 0 or 1 free motion each; 36
    driven loads (work at least 0.011 of themselves per unit of the free motion at the tip) and 18 undriven (at most
    4.0e-10); both checks straddle. Now the same counts and verdicts, with the margins grown: its softest real mode
    over 1e3·`FREE_CUT` and its gaps over 1e3·`FREE_GAP` (the study's C2: 2.8e-8, 9e7), every load's reach under 1e-8
    of itself (R2's up to 4.4e-8)."""
    checks, refs, drives = router
    assert [(c.name, c.status, c.warns) for c in checks] == [("tip_ok wood", "pass", "stiffness-straddles"),
                                                            ("tip_ok aluminium", "pass", "stiffness-straddles")]
    assert len(refs) == 18 and set(refs[:, 0].astype(int)) == {0, 1}
    assert refs[:, 2].min() >= 1e3 * fr.FREE_CUT
    free = refs[refs[:, 0] > 0]
    assert (free[:, 2] / free[:, 1]).min() >= 1e3 * fr.FREE_GAP
    driven, undriven = drives[drives[:, 0] > 0], drives[drives[:, 0] == 0]
    assert len(driven) == 36 and len(undriven) == 18
    assert driven[:, 1].min() >= 0.01 and undriven[:, 1].max() <= 1e-3 * fr.DRIVEN
    assert drives[:, 2].max() <= 1e-8

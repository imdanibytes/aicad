"""R2 fix batch A (Task 6's Critical and Important 1, Task 7's Important 2): `tip_ok`'s mechanisms. A slide with no
drive is `bad-load` naming its drive however its rails are turned (turned 30°, the soft end and the pinned bound read
a finite 2.35e12µm and the stiff end only "rounding holds it" before the fix); a sound stage reads the same turned; a
pose that is a mechanism at a band end makes that end a mechanism, named with its pose, never dropped from the band;
one driven load marks only its own direction free."""
import shutil
from pathlib import Path

import pytest

from aicad import build_file
from aicad.kits.structure.kernel import stiffness_measured as tip
from aicad.kits.structure.kernel.stiffness_measured import TipReading, band_of, free_at
from tests.mech.test_tip_loop import IGNORE, ROUTER, STAGE

TURNED = STAGE.replace("__main_part__ = TipStage", '''

class TurnedUndriven(Assembly):
    """The undriven stage turned 30° about z, so its rails run off the world axes."""

    def build(self):
        self.stage = Undriven().at(0 * mm, 0 * mm, 0 * mm, turn=30 * deg)


class TurnedStage(Assembly):
    """The driven stage turned 30° about z."""

    def build(self):
        self.stage = TipStage().at(0 * mm, 0 * mm, 0 * mm, turn=30 * deg)


__main_part__ = TipStage''')


@pytest.fixture(scope="module")
def project(tmp_path_factory):
    root = Path(shutil.copytree(ROUTER, tmp_path_factory.mktemp("t") / "router", ignore=IGNORE))
    (root / "parts" / "tipstage.py").write_text(TURNED)
    return root


def _tip(result):
    [c] = [c for c in result.checks if c.name.startswith("tip_ok")]
    return c


def test_a_turned_slide_with_no_drive_is_bad_load_naming_its_drive(project):
    result = build_file("parts/tipstage.py:TurnedUndriven", root=project, only=["tip_ok"])
    c = _tip(result)
    assert c.status == "fail" and c.code == "bad-load", c.message
    assert "plate slides along its rails with nothing holding it: declare its drive (mech.BallScrewPair" in \
        c.message, c.message
    assert "e12" not in c.message and "e+12" not in c.message


def test_a_turned_stage_reads_what_the_stage_reads(project, monkeypatch):
    """Every pose, band end and direction: the same reading to 1e-6 (the Task 6 review's Evidence 3, kept), and the
    same free readings (none on a driven stage)."""
    got = []
    real = tip.solve_loop
    monkeypatch.setattr(tip, "solve_loop", lambda node, loop, decl: got.append(real(node, loop, decl)) or got[-1])
    build_file("parts/tipstage.py", root=project, only=["tip_ok"])
    build_file("parts/tipstage.py:TurnedStage", root=project, only=["tip_ok"])
    plain, turned = got
    assert len(plain) == len(turned) == 3 * 5 * 3 and not any(r.free for r in plain + turned)
    for a, b in zip(plain, turned):
        assert (a.pose, a.end, a.direction) == (b.pose, b.end, b.direction)
        assert b.delta == pytest.approx(a.delta, rel=1e-6, abs=1e-12)


def test_a_mechanism_pose_makes_its_band_end_a_mechanism_never_dropped():
    """Pose 1 free at the soft end, poses 0 and 2 finite: the soft end is a mechanism (so the verdict straddles at
    best), named by its pose; the stiff end stands."""
    readings = [TipReading(p, e, 0, delta=1e-3 * (p + 1)) for p in range(3) for e in ("stiff", "soft")]
    readings[3] = TipReading(1, "soft", 0, free="a mechanism: base moves freely")
    assert band_of(readings, 0, "soft") is None
    assert free_at(readings, 0, "soft").pose == 1
    assert band_of(readings, 0, "stiff") == (3e-3, 2) and free_at(readings, 0, "stiff") is None
    assert band_of(readings, 1, "stiff") is None and free_at(readings, 1, "stiff") is None  # no such direction


def test_one_driven_load_marks_only_its_own_direction_free(project, monkeypatch):
    """The undriven stage: x drives the slide, y and z do not, so only x is free (before the fix, all three were)."""
    got = []
    real = tip.solve_loop
    monkeypatch.setattr(tip, "solve_loop", lambda node, loop, decl: got.append(real(node, loop, decl)) or got[-1])
    build_file("parts/tipstage.py:Undriven", root=project, only=["tip_ok"])
    [readings] = got
    assert all(r.free for r in readings if r.direction == 0 and r.end in ("stiff", "centre", "soft"))
    assert not any(r.free for r in readings if r.direction in (1, 2) and r.end in ("stiff", "centre", "soft"))

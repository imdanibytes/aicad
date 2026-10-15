"""R2 fix D (Task 7 I3, I4; fix-A-report's concern): on one stage, `tip_ok`'s first mode lumps each moving part's mass
where it stands at the pose, so a stage built elsewhere along its stroke reads the same first modes at the same
poses; a block with a stated light preload carrying more than 2.8·P0 across its rail warns `preload-exceeded` from
tip_ok; and each direction is read on its own at a pose where another direction's load drives a free motion."""
import shutil
from pathlib import Path

import pytest

from aicad import build_file
from aicad.kernel import tip
from tests.mech.test_r2_tip_loop import IGNORE, ROUTER, STAGE

FIXES = STAGE.replace("__main_part__ = TipStage", '''

class Placed(Stage):
    """The stage built at mid-stroke, read at two poses of its own."""

    def checks(self):
        yield mech.tip_ok(self.plate.flange_seat, self.bed, load=30 * N, within=0.01 * mm,
                          at=[self.slide.to(-100 * mm), self.slide.to(100 * mm)])


class Moved(Placed):
    """The same stage built 100mm along its stroke: the same machine at the same poses."""

    pos: Length = 100 * mm


class Preloaded(Assembly):
    """Undriven's plate on four MGN12H at Hiwin's Z1 (light preload, P0 0.02·C), loaded square to its rails only."""

    def build(self):
        self.bed = Bed(x0=-225 * mm, x1=254 * mm, rail_len=450 * mm)
        self.rails = Rail("MGN12", 450 * mm).at_each([Pose(-225 * mm, y, 0 * mm) for y in (46 * mm, -46 * mm)])
        self.carriages = Carriage("MGN12H", preload="Z1").at_each([Pose(sx * 50 * mm, sy * 46 * mm, 0 * mm)
                                                                   for sy in (-1, 1) for sx in (-1, 1)])
        self.plate = Plate(length=150 * mm, width=145 * mm, cs=100 * mm)

    def checks(self):
        yield mech.tip_ok(self.plate.flange_seat, self.bed, load=(0 * N, 0 * N, 1000 * N), within=1 * mm)


__main_part__ = TipStage''')


@pytest.fixture(scope="module")
def project(tmp_path_factory):
    root = Path(shutil.copytree(ROUTER, tmp_path_factory.mktemp("f") / "router", ignore=IGNORE))
    (root / "parts" / "tipfixes.py").write_text(FIXES)
    return root


def _tip(result):
    [c] = [c for c in result.checks if c.name.startswith("tip_ok")]
    return c


def _hz(c) -> dict:
    import re

    return {d: float(h) for d, h in re.findall(r"first mode along (\w) ≤ ([\d.e+]+)Hz", c.message)}


def test_the_first_mode_reads_the_masses_where_the_parts_stand_at_the_pose(project):
    """Built at 0 or at 100mm, the plate, its carriages and its nut stand at the same places at -100 and +100mm, and
    so do the frame's nodes: the bands and the first modes agree (with the masses where they were built
    the first mode along x read 432 against 217Hz; and a slide in both `at=` poses was counted twice, moving the
    nut twice its travel: x read 1.2 against 3.69µm at +100mm)."""
    placed = _tip(build_file("parts/tipfixes.py:Placed", root=project, only=["tip_ok"]))
    moved = _tip(build_file("parts/tipfixes.py:Moved", root=project, only=["tip_ok"]))
    a, b = _hz(placed), _hz(moved)
    assert a and a.keys() == b.keys(), (placed.message, moved.message)
    for d in a:
        assert b[d] == pytest.approx(a[d], rel=1e-3), (d, a, b)
    heads = [[line for line in c.message.splitlines() if " N/µm (" in line] for c in (placed, moved)]
    assert heads[0] == heads[1] and len(heads[0]) == 6, heads  # each direction's head and its outer bounds


def test_a_light_preload_carried_past_its_limit_warns_from_tip_ok(project):
    """1000N square to the rails on four blocks: about 250N each, over 2.8 x Z1's 0.02·C."""
    c = _tip(build_file("parts/tipfixes.py:Preloaded", root=project, only=["tip_ok"]))
    assert c.passed and c.warns == "preload-exceeded", c.message
    assert "N across its rail, past THK's 2.8 x its preload" in c.message, c.message


def test_each_direction_reads_on_its_own_where_another_drives_a_free_motion(project, monkeypatch):
    """The undriven stage: x's load drives the plate along its rails at every pose and end; y's and z's still solve
    at that pose, their terms and first mode read (fix-A-report: solve_pose was None for all three)."""
    got = []
    real = tip.solve_loop
    monkeypatch.setattr(tip, "solve_loop", lambda node, loop, decl: got.append((node, loop, decl)) or real(node, loop,
                                                                                                           decl))
    build_file("parts/tipfixes.py:Undriven", root=project, only=["tip_ok"])
    [(node, loop, decl)] = got
    sol = tip.solve_pose(node, loop, decl, 0)
    assert not tip.solved(sol, 0) and tip.solved(sol, 1) and tip.solved(sol, 2)
    assert abs(float(sol.u[1][loop.tip][1])) > 0


def test_a_load_aicad_cant_tell_drives_a_free_motion_is_refused_in_the_tips_terms(tmp_path, monkeypatch):
    """fix-A3-rereview I2: the undriven stage with `FREE_LEAK` raised so far that x's clear drive of the free slide
    falls in the grey band: refused `ill-conditioned` naming the tip's load along x and the plate sliding along its
    rails, with its drive to declare, never a frame node."""
    from aicad.structure import frame

    root = Path(shutil.copytree(ROUTER, tmp_path / "router", ignore=IGNORE))  # its own: no cached verdict replayed
    (root / "parts" / "tipfixes.py").write_text(FIXES)
    monkeypatch.setattr(frame, "FREE_LEAK", 1e30)
    c = _tip(build_file("parts/tipfixes.py:Undriven", root=root, only=["tip_ok"]))
    assert c.status == "fail" and c.code == "ill-conditioned", c.message
    assert ": along x at as built: can't tell whether the tip's 30N along x drives a free motion (ill-conditioned): " \
           "plate slides along its rails; " in c.message, c.message
    assert "declare its drive (mech.BallScrewPair" in c.message and "frame node" not in c.message

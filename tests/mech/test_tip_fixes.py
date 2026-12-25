"""R2 fix D (Task 7 I3, I4; fix-A-report's concern): on one stage, `tip_ok`'s first mode lumps each moving part's mass
where it stands at the pose, so a stage built elsewhere along its stroke reads the same first modes at the same
poses; a block with a stated light preload carrying more than 2.8·P0 across its rail warns `preload-exceeded` from
tip_ok; and each direction is read on its own at a pose where another direction's load drives a free motion."""
import shutil
from pathlib import Path

import pytest

from aicad import build_file
from aicad.kits.structure.kernel import stiffness_measured as tip
from aicad.kits.structure.kernel import stiffness_loops
from tests.mech.test_tip_loop import IGNORE, ROUTER, STAGE

FIXES = STAGE.replace("__main_part__ = TipStage", '''

class Placed(Stage):
    """The stage built at mid-stroke, read at two poses of its own."""

    def checks(self):
        yield cnc.tip_ok(self.plate.flange_seat, self.bed, load=30 * N, within=0.01 * mm,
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
        yield cnc.tip_ok(self.plate.flange_seat, self.bed, load=(0 * N, 0 * N, 1000 * N), within=1 * mm)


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

    # R3 Task 7: each direction's first mode as a band, (lumped, Dunkerley, Rayleigh) (was Rayleigh's alone)
    blocks = re.split(r"\n(?=(?:straddles|passes even at the soft end|fails even at the stiff end): along )", c.message)
    out = {}
    for block in blocks:
        way = re.search(r": along (\w) at ", block)
        got = re.search(r"first mode ([\d.e+]+)Hz \(lumped; Dunkerley ([\d.e+]+) ≤ f ≤ Rayleigh ([\d.e+]+)\)", block)
        if way and got:
            for i, what in enumerate(("lumped", "dunkerley", "rayleigh")):
                out[f"{way[1]} {what}"] = float(got[i + 1])
    return out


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
    assert not stiffness_loops.solved(sol, 0) and stiffness_loops.solved(sol, 1) and stiffness_loops.solved(sol, 2)
    assert abs(float(sol.u[1][loop.tip][1])) > 0


@pytest.fixture(scope="module")
def too_soft(tmp_path_factory):
    """The undriven stage with aicad's `TOO_SOFT` at 1, so every held solve is too soft to read (R3: R2 forced its
    grey band here, `FREE_LEAK` at 1e30 or `REACH_CAP` at 1e-300, retired with it)."""
    from aicad.strength import frame

    root = Path(shutil.copytree(ROUTER, tmp_path_factory.mktemp("s") / "router", ignore=IGNORE))
    (root / "parts" / "tipfixes.py").write_text(FIXES)
    mp = pytest.MonkeyPatch()
    mp.setattr(frame, "TOO_SOFT", 1.0)
    try:
        return _tip(build_file("parts/tipfixes.py:Undriven", root=root, only=["tip_ok"]))
    finally:
        mp.undo()


def test_a_loop_too_soft_to_read_is_refused_in_the_tips_terms(too_soft):
    """fix-A3-rereview I2: a refusal in the tip's terms at the check's line, never a frame node. R3 restated (spec §6:
    R2's "can't tell whether the tip's 30N along x drives a free motion" is retired with the grey band): the loop
    too soft to read is refused `ill-conditioned`, naming the members the load bends on the true stiffness and the
    fix."""
    c = too_soft
    assert c.status == "fail" and c.code == "ill-conditioned", c.message
    assert "too soft to read (ill-conditioned): " in c.message and "the load bends " in c.message, c.message
    assert "stiffen them (a stiffer section) or shorten them, or hold the part they carry" in c.message
    assert "frame node" not in c.message and c.source and "tipfixes.py:" in c.source, c.source


def test_the_too_soft_refusal_never_says_to_square_the_load(too_soft):
    """A4's capped refusal never offered squaring a load that already did no work on its free motion. R3 restated
    (spec §6: the capped refusal is retired): the too-soft refusal, about the loop's stiffness, never offers squaring
    the load either."""
    m = too_soft.message
    assert "square it" not in m and "square to it" not in m and "can't tell whether" not in m, m


def _rod_axis(built_at: float, name: str = "carriage"):
    """A1's carriage in slide bores on two 8mm steel rods between end blocks on a base (`test_sliding.Axis`), built
    at `built_at` along the rods, read at -60 and 0mm with 30N down on its top; the carriage's attribute `name`."""
    from aicad import Assembly, Datum, N, Pose, mm
    from aicad.kits import cnc, mech
    from aicad.kits.mech import Rod
    from tests.structure.test_sliding import Base, End, Floating, SlidCarriage

    class PenCarriage(SlidCarriage):  # a pen's frame port on its top
        def build(self):
            super().build()
            self.pen_at = Datum.frame(at=(0 * mm, 0 * mm, 50 * mm), normal="+z")
            self.port("pen", self.pen_at)

    class RodAxis(Assembly):
        def build(self):
            self.base = Base()
            self.left = End().at(-105 * mm, 0 * mm, 0 * mm)
            self.right = Floating().at(105 * mm, 0 * mm, 0 * mm)
            self.rods = Rod(8 * mm, length=226 * mm).at(0 * mm, 0 * mm, 0 * mm, axis="+x").at_each(
                [Pose(-113 * mm, y, 25 * mm) for y in (-15 * mm, 15 * mm)])
            setattr(self, name, PenCarriage().at(built_at * mm, 0 * mm, 0 * mm))
            self.slide = mech.Slide(getattr(self, name), along="+x", range=(-60 * mm, 60 * mm), at=built_at * mm,
                                    rides=[self.rods])

        def checks(self):
            yield cnc.tip_ok(getattr(self, name).pen, self.base, load=(0 * N, 0 * N, -30 * N), within=1 * mm,
                              at=[self.slide.to(-60 * mm), self.slide.to(0 * mm)])

    return RodAxis


@pytest.mark.parametrize("name", ["carriage", "zcar"])
def test_a_sliding_joint_is_re_placed_at_each_pose(monkeypatch, name):
    """T6 I4 (the review's I3): the carriage's bores ride the rods wherever it stands, so its load enters each rod
    there: 60mm toward an end block the rods bend less than at mid-span, and the carriage built at either place reads
    the same at both (tied once where it was built, every pose read the rods at the built station). The rods are
    members now (steel, sliced), not bought blocks. By role, never by name (fix-D-rereview I1): the bore's side holds
    its point, whatever sorts first; a carriage named `zcar` (after "rods[0]") read 82.4µm at -60mm built at 0, and
    118.9µm at 0 built at -60, with the rod held where it was built."""
    from aicad import build
    from aicad.profile import Profile

    got = []
    real = tip.solve_loop
    monkeypatch.setattr(tip, "solve_loop", lambda node, loop, decl: got.append(real(node, loop, decl)) or got[-1])
    for at in (0.0, -60.0):
        [c] = [c for c in build(_rod_axis(at, name)(), Profile(process="fdm", material="petg")).checks
               if c.name.startswith("tip_ok")]
        assert c.status == "pass" or c.warns, c.message
        assert "rods[0]: steel" in str([i.value for i in c.inputs]), [i.value for i in c.inputs][:4]
    mid, moved = ({r.pose: r.delta for r in readings if r.end == "centre"} for readings in got)
    assert mid[0] < 0.9 * mid[1], mid  # pose 0 at -60mm, pose 1 at mid-span
    assert moved == pytest.approx(mid, rel=1e-3), (mid, moved)
    # the re-review's 27.2 and 59.1µm; R3 Task 5: 27.34 and 59.39, the end blocks' slices (solid, not rectangles)
    # solved where Roark's equivalent rectangle read them 1.17 to 1.40x stiff (study A2's known miss)
    assert mid == pytest.approx({0: 0.02734, 1: 0.05939}, rel=5e-3), mid


def test_a_belt_driven_slide_on_the_loop_is_refused_naming_r3(tmp_path):
    """T6 I5 (spec §4 "Errors"): the plotter axis's carriage, on LM8UU on its rods and clamped to its GT2 belt: tip_ok
    refuses it naming §10 and a check that works today, never "declare its drive (mech.BallScrewPair ...)" as if it
    had none."""
    source = Path(__file__).parents[2] / "examples" / "plotter_axis"
    root = Path(shutil.copytree(source, tmp_path / "axis", ignore=IGNORE))
    (root / "parts" / "tipaxis.py").write_text(
        "from aicad import *\nfrom aicad.kits import cnc, mech\nfrom parts.axis import PlotterAxis\n\n\n"
        "class TipAxis(PlotterAxis):\n    def checks(self):\n"
        "        yield cnc.tip_ok(self.servo.shaft, self.base, load=10 * N, within=0.5 * mm, by=[self.slide()])"
        "\n\n\n__main_part__ = TipAxis\n")
    c = _tip(build_file("parts/tipaxis.py", root=root, only=["tip_ok"]))
    assert c.status == "fail" and c.code == "bad-load", c.message
    assert "tip_ok: carriage is driven by the belt belt: " in c.message and "R2 spec §10" in c.message, c.message
    assert "holds_ok(...)" in c.message and "declare its drive" not in c.message

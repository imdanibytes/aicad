"""R2 Task 6 (spec §4): `tip_ok`'s loop, model and solves. The loop is the blocks of the connection graph between the
tip and the work (dangling branches left out); a stage's tip moves through its guides and its drive; a slide with no
drive is a loop that does not hold (`bad-load`, naming the drive to declare); the router's loop over its 9 poses
reads a band at each end, X and Y straddling the stated 0.1mm at 30N and Z passing, as the hand budget expects; a
missing target is refused naming the research's derived cases."""
import shutil
from collections import Counter
from pathlib import Path

import pytest

from aicad import N, build_file, mm
from aicad.core.graph import ModelError
from aicad.structure.kernel.stiffness_loops import blocks_between
from tests.helpers import counted

ROUTER = Path(__file__).parents[2] / "examples" / "router"
IGNORE = shutil.ignore_patterns("out", ".aicad", "__pycache__")


def _adj(edges):
    out: dict = {}
    for a, b in edges:
        out.setdefault(a, set()).add(b)
        out.setdefault(b, set()).add(a)
    return out


def test_the_loop_is_the_blocks_between_the_tip_and_the_work():
    """A cycle tip–a–work–b–tip with a dangling chain off a (a drag chain, its tray) and a bridge to a second cycle
    past the work: the loop is the first cycle; the dangling branch and the far cycle are not on it."""
    adj = _adj([("tip", "a"), ("a", "work"), ("work", "b"), ("b", "tip"), ("a", "chain"), ("chain", "tray"),
                ("work", "c"), ("c", "d"), ("d", "e"), ("e", "c")])
    assert blocks_between(adj, "tip", "work") == {"tip", "a", "work", "b"}
    # a cut vertex between two blocks on the way: both blocks
    adj = _adj([("tip", "a"), ("a", "m"), ("m", "tip"), ("m", "b"), ("b", "work"), ("work", "m")])
    assert blocks_between(adj, "tip", "work") == {"tip", "a", "m", "b", "work"}
    assert blocks_between(_adj([("tip", "a"), ("work", "b")]), "tip", "work") == set()


def test_a_missing_target_is_refused_naming_the_derived_cases():
    from aicad.kits import cnc, mech
    from aicad.kits.mech import Carriage

    block = Carriage("MGN12H")
    with pytest.raises(ModelError) as exc:
        cnc.tip_ok(block.rail, block, load=30 * N)
    assert "wood ±0.1mm at 25N is 0.25 N/µm" in exc.value.message and "0.6 N/µm" in exc.value.message
    with pytest.raises(ModelError, match="not both"):
        cnc.tip_ok(block.rail, block, load=30 * N, within=0.1 * mm, k=300 * N / mm)
    with pytest.raises(ModelError, match="a tool's tip port"):
        cnc.tip_ok(block.top, block, load=30 * N, within=0.1 * mm)  # a face port
    with pytest.raises(ModelError, match="a Cut from cutting_force"):
        cnc.tip_ok(block.rail, block, load=30 * mm, within=0.1 * mm)


STAGE = '''
from aicad import *
from aicad.kits import cnc, mech
from aicad.kits.mech import Carriage, Rail, MGN12
from lib.stage import Bed, Plate, Stage


class TipStage(Stage):
    """One axis: its plate's nut seat against its bed, along x, y and z over its stroke."""

    def checks(self):
        yield cnc.tip_ok(self.plate.flange_seat, self.bed, load=30 * N, within=0.01 * mm, by=[self.slide])


class Undriven(Assembly):
    """A plate on four carriages on two rails on a bed, and no drive."""

    def build(self):
        self.bed = Bed(x0=-225 * mm, x1=254 * mm, rail_len=450 * mm)
        xs = [h - 225 * mm for h in MGN12.holes(450 * mm)]
        self.rails = Rail("MGN12", 450 * mm).at_each([Pose(-225 * mm, y, 0 * mm) for y in (46 * mm, -46 * mm)])
        self.carriages = Carriage("MGN12H").at_each([Pose(sx * 50 * mm, sy * 46 * mm, 0 * mm)
                                                     for sy in (-1, 1) for sx in (-1, 1)])
        self.plate = Plate(length=150 * mm, width=145 * mm, cs=100 * mm)

    def checks(self):
        yield cnc.tip_ok(self.plate.flange_seat, self.bed, load=30 * N, within=0.01 * mm)


__main_part__ = TipStage
'''


@pytest.fixture(scope="module")
def project(tmp_path_factory):
    root = Path(shutil.copytree(ROUTER, tmp_path_factory.mktemp("t") / "router", ignore=IGNORE))
    (root / "parts" / "tipstage.py").write_text(STAGE)
    return root


@pytest.fixture(scope="module")
def stage(project):
    return build_file("parts/tipstage.py", root=project, only=["tip_ok"])


def _tip(result):
    [c] = [c for c in result.checks if c.name.startswith("tip_ok")]
    return c


def _input(check, name):
    [i] = [i for i in check.inputs if i.name == name]
    return i.value


def test_a_stages_tip_moves_through_its_guides_and_its_drive(stage):
    c = _tip(stage)
    assert c.status == "pass" or c.warns == "stiffness-straddles", c.message
    loop = _input(c, "loop").split(", ")
    assert {"plate", "bed", "rails[0]", "rails[1]"} <= set(loop) and "motor" not in loop and "screw" not in loop
    assert _input(c, "poses").count(";") == 2  # its slide at its two ends and its middle
    along_x = _input(c, "along x")
    assert "N/µm" in along_x and "against 3 N/µm" in along_x, along_x


def test_a_slide_with_no_drive_is_a_loop_that_does_not_hold(project):
    result = build_file("parts/tipstage.py:Undriven", root=project, only=["tip_ok"])
    c = _tip(result)
    assert c.status == "fail" and c.code == "bad-load", c.message
    assert "plate slides along its rails with nothing holding it: declare its drive (mech.BallScrewPair" in \
        c.message, c.message


TIP = '''
from aicad import *
from aicad.kits import cnc, mech
from aicad.kits.cnc import C3D_201, EndMillSpec
from parts.router import Router


class TipRouter(Router):
    end_mill: EndMillSpec = C3D_201  # the #201, 45.5mm out, whatever the example's own

    def checks(self):
        x, y, z = self.x.travel, self.y.travel, self.x.ztravel
        yield cnc.tip_ok(self.x.cutter.tip, self.y.spoil, load=30 * N, within=0.1 * mm, by=[x, y, z])


__main_part__ = TipRouter
'''


STEPS = Counter()  # the router's check, in the solver's own steps: what it costs, whatever machine runs it


@pytest.fixture(scope="module")
def router(project):
    from aicad.structure import frame_linear
    from aicad.structure.kernel import stiffness_measured

    (project / "parts" / "tiprouter.py").write_text(TIP)

    def verdict(*args, _real=stiffness_measured.solve_loop, **kwargs):
        before = STEPS["solve"]
        out = _real(*args, **kwargs)
        STEPS["verdict"] += STEPS["solve"] - before
        return out

    with pytest.MonkeyPatch.context() as patch:
        counted(patch, STEPS, frame_linear.Linear, "__init__", "members", "solve")
        counted(patch, STEPS, frame_linear, "_free_motions")
        patch.setattr(stiffness_measured, "solve_loop", verdict)
        return build_file("parts/tiprouter.py", root=project, only=["tip_ok"])


def test_the_routers_loop_leaves_its_dangling_branches_out(router):
    c = _tip(router)
    loop = set(_input(c, "loop").split(", "))
    assert {"x.z.cutter", "x.z.spindle", "x.z.plate", "x.z.bed", "x.plate", "x.bed", "left", "x.mplate", "base",
            "y.bed", "y.plate", "y.spoil"} <= loop
    assert not loop & {"x.chain", "x.riser", "x.mast", "tray", "board", "sp_cable", "x.sp_clip", "feet[0]",
                       "x.screw", "x.motor", "y.bk"}
    assert "y.spoil: the work: rigid, not priced" in _input(c, "omitted")
    # fab gaps 2026-11-08: the nose read from the DC52's shaft, the collet omitted apart (was "x.z.spindle's nose: no
    # stiffness given")
    assert "x.z.spindle's collet: no source rates it" in _input(c, "omitted")
    assert "x.z.spindle's nose" not in _input(c, "omitted")


def test_the_router_straddles_along_x_and_y_and_passes_along_z_over_nine_poses(router):
    """The hand budget's verdicts at 0.1mm and 30N (the feasibility study §4): X 32.7–140.1µm and Y 35.8–106.9µm
    straddle, Z passes; the model's own band lands near them. (R2 fix D: Z's soft end crossed the 100µm too, 23.6 to
    101µm, once its feet's brackets and its spindle's mount were sliced, the base at its stiff end settling it. R3
    Task 4: its five flat plates superelements, the base's band narrows to the plate's own, and Z passes again, 36.1
    to 71.5µm; X (58.5–213µm) and Y (42.6–183µm) straddle, the #201 settling each alone. Was
    `..._straddles_along_x_y_and_z_...`, Z deciding on the base. Fab gaps 2026-11-08: the spindle's nose read from its
    shaft, X (89.5–514µm) straddles with no three terms settling it, the nose first.)"""
    c = _tip(router)
    assert c.passed and c.warns == "stiffness-straddles", c.message
    assert _input(c, "poses").count(";") == 8  # 3 x 3, Z at its lowest only
    assert c.message.startswith("tip_ok straddles: along x at ") and "straddles: along y at " in c.message
    assert "passes even at the soft end: along z at " in c.message, c.message
    x = c.message[:c.message.index("straddles: along y at ")]
    assert "  decides: no set of up to three settles it (" in x and "  1. its nose from its shaft: " in x, x


def test_the_routers_model_is_reduced_once_and_solved_a_cholesky_an_end(router):
    """The frame (the dear step) is reduced once for every pose and band end; the verdict is one Cholesky a pose and
    band end (9 x 5, and one more where a joint lifts off), its free motions classified once a pose and zero pattern;
    the search for what settles a straddle shares its solves between directions. Counted, not timed: in CPU seconds
    (30 allowed) it passed or failed by which machine CI gave it, 21s here and 48s there for these same steps."""
    assert _tip(router).passed
    assert STEPS["__init__"] == 1, STEPS
    assert 45 <= STEPS["verdict"] <= 50, STEPS  # 47 when written
    assert STEPS["_free_motions"] <= 2 * 9, STEPS
    assert STEPS["members"] <= 10, STEPS  # 8: each mix of the members' ends once, not once a pose
    assert STEPS["solve"] <= 200, STEPS  # 179

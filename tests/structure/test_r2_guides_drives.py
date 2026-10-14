"""R2 Task 2 (spec §1, §5, §11.1): the catalogue's guides and drives as springs with bands (an MGN12H's roll and the
2 x 2 pitch, the SFU1204's series against the research's, the coupler reflected through its lead, Hiwin's worked
example and fixed–fixed), and `holds` through them on one router stage: a load across the rails and normal to them
is no longer a mechanism, a load along them runs through the drive into the BK10 and is rated, every block is rated
against its C0; a load whose drive is off the path is `load-not-carried`, never a 0mm pass; `carry` keeps a split
load's moment; `Carriage(preload=)`."""
import math
import shutil
from pathlib import Path
from types import SimpleNamespace

import numpy as np
import pytest

from aicad import build_file
from aicad.parts import Carriage
from aicad.parts.data import MGN12H
from aicad.parts.screw_data import BF10, BK10, SFU1204
from aicad.structure import springs as sp
from aicad.structure.frame import Frame, Linear, Spring, Tie

ROUTER = Path(__file__).parents[2] / "examples" / "router"
IGNORE = shutil.ignore_patterns("out", ".aicad", "__pycache__")
SLIT_25 = SimpleNamespace(stiffness=SimpleNamespace(value=380.0))  # Misumi's 25mm slit, N·m/rad
JAW_BLUE = SimpleNamespace(stiffness=SimpleNamespace(value=16.0))


def test_an_mgn12hs_roll_is_k_r2():
    """The research's estimate: 63 N/µm x (M0X/C0)², 2.66 x 10³ N·m/rad; 188µm at 50N 100mm off a single rail."""
    band = sp.guide(MGN12H)
    assert band.centre[3] == pytest.approx(63e3 * (38.2e3 / 5880) ** 2, rel=1e-9)
    assert band.stiff[3] / 1e6 == pytest.approx(2.66, abs=0.005)
    assert 50 * 100 / band.stiff[3] * 100 == pytest.approx(0.188, abs=0.001)
    assert band.centre[1] == band.stiff[1] == band.soft[1] == 63e3  # radial: Hiwin's, one value
    assert (band.soft[2], band.centre[2], band.stiff[2]) == pytest.approx((0.5 * 63e3, 0.7 * 63e3, 63e3))
    assert band.centre[0] == 0.0  # along the rail: free, the drive's
    assert band.kind == "unverified" and "other makers: unverified" in band.model


def _pitch(moments: bool) -> float:
    """2 x 2 MGN12H Z0 blocks 50mm apart along their rails, 92mm across, under a rigid plate, the tip 145mm out from
    the blocks along z (normal to the plate), 50N along the rails: the tip's motion (mm)."""
    f = Frame()
    plate = f.node((0, 0, 0))
    ground = f.node((0, 0, 0))
    tip = f.node((0, 0, 145.0))
    f.ties.append(Tie(plate, tip, arm=True))
    band = sp.guide(MGN12H)
    rows = ((1.0, 0, 0), (0, 0, 1.0), (0, -1.0, 0))  # along x, radial z, lateral
    for x in (-25.0, 25.0):
        for y in (-46.0, 46.0):
            a, b = f.node((x, y, 0)), f.node((x, y, 0))
            f.ties += [Tie(ground, a, arm=True), Tie(plate, b, arm=True)]
            k = list(band.centre)
            if not moments:
                k[3] = k[4] = k[5] = 0.0
            f.springs.append(Spring(a, b, tuple(k), rows))
    # the drive holds it along x at the plate (a stiff spring there, so the pitch is the blocks' alone)
    f.springs.append(Spring(ground, plate, (1e12, 0, 0, 0, 0, 0)))
    got = Linear(f, {ground: range(6)}).solve([{tip: np.array([50.0, 0, 0, 0, 0, 0])}])
    return float(got.u[0][tip][0]) - 50.0 / 1e12


def test_two_by_two_blocks_pitch_as_the_research_says():
    """6.7µm on radial springs only; 5.2 to 5.9µm with each block's pitch spring (k·L²/12 over 32.4 to 45.4mm)."""
    assert _pitch(False) * 1000 == pytest.approx(50 * 145 ** 2 / (4 * 63e3 * 25 ** 2) * 1000, rel=1e-6)
    assert _pitch(False) * 1000 == pytest.approx(6.67, abs=0.01)
    assert 5.2 < _pitch(True) * 1000 < 5.9


def test_the_nut_by_hiwins_m39_each_makers_k_at_its_own_c():
    stiff, soft, words = sp.nut(SFU1204, 30.0)
    assert soft / 1000 == pytest.approx(0.8 * 182.4 * (30 / (0.28 * 5590)) ** (1 / 3), rel=2e-3)  # Hiwin's 12-4B1
    assert stiff / 1000 == pytest.approx(0.8 * 255 * (30 / (0.28 * 5800)) ** (1 / 3), rel=1e-9)  # TBI's at 5.8kN
    assert soft / 1000 == pytest.approx(39.05, abs=0.01) and stiff / 1000 == pytest.approx(53.93, abs=0.01)
    assert "Hiwin M39" in words


def test_the_sfu1204_drive_sums_as_the_research_says():
    """400mm from its BK10 at 50N: about 17 N/µm, about 12 with a blue jaw coupler (the research's 15 to 20)."""
    slit = sp.drive(SFU1204, BK10, SLIT_25, 400.0, 50.0)
    jaw = sp.drive(SFU1204, BK10, JAW_BLUE, 400.0, 50.0)
    assert 15.0 < slit.soft[0] / 1000 < slit.stiff[0] / 1000 < 17.5
    assert 10.5 < jaw.soft[0] / 1000 < jaw.stiff[0] / 1000 < 12.5
    assert slit.kind == "derived" and "BK10 65N/µm (THK)" in slit.model


def test_a_coupler_reflects_through_its_lead():
    """Misumi's 170 N·m/rad slit on a 4mm lead is 420 N/µm; the router's 25mm 380 is 938."""
    assert sp.reflected(170e3, 4.0) / 1000 == pytest.approx(419.6, abs=0.5)
    assert sp.reflected(380e3, 4.0) / 1000 == pytest.approx(937.5, abs=0.5)


def test_hiwins_worked_example_and_fixed_fixed():
    """Hiwin's Ø40 x 10: Ks 20.5, Kn 46, Kb 105 kgf/µm give 12.35 (12.5 by the sum: Hiwin rounds); fixed–fixed's Ks
    82 gives 23, 45% less lost motion. A fixed–fixed screw at mid-span is four times a fixed–supported one at its
    length (THK eq. 39)."""
    assert sp.series(20.5, 46, 105) == pytest.approx(12.35, rel=0.015)
    assert sp.series(82, 46, 105) == pytest.approx(23.0, rel=0.01)
    assert 1 - sp.series(20.5, 46, 105) / sp.series(82, 46, 105) == pytest.approx(0.45, abs=0.02)
    assert sp.screw_shaft(SFU1204, 200.0, length=400.0) == pytest.approx(4 * sp.screw_shaft(SFU1204, 400.0))


def test_a_drive_band_ends_bound_its_centre_and_the_motor_adds_in_series():
    band = sp.drive(SFU1204, BK10, SLIT_25, 357.5, 30.0)
    assert band.soft[0] < band.centre[0] < band.stiff[0]
    held = sp.drive(SFU1204, BK10, SLIT_25, 357.5, 30.0, holding=63e3)  # a 1.26 N·m NEMA 23's 63 N·m/rad
    assert held.stiff[0] < band.stiff[0] and "holding 63N·m/rad (given)" in held.model


def test_preload_exceeded_only_where_a_preload_is_stated():
    assert not sp.preload_exceeded(MGN12H, "Z0", 1e4)
    assert not sp.preload_exceeded(MGN12H, "unbranded", 1e4)
    assert not sp.preload_exceeded(MGN12H, "Z1", 2.8 * 0.02 * 3720 - 1)
    assert sp.preload_exceeded(MGN12H, "Z1", 2.8 * 0.02 * 3720 + 1)
    softened = sp.clearance_softened(sp.guide(MGN12H, "Z1"))
    assert softened.soft[1] == pytest.approx(81e3 / 4.5) and softened.stiff[1] == 81e3


def test_a_carriage_takes_its_preload_class_or_unbranded():
    assert Carriage("MGN12H").preload == "Z0"
    assert Carriage("MGN12H", preload="Z1").preload == "Z1"
    assert Carriage("MGN12H", preload="unbranded").preload == "unbranded"
    with pytest.raises(Exception, match="one of Z0, Z1, unbranded"):
        Carriage("MGN12H", preload="ZA")
    assert "unbranded: no measured data" in sp.guide(MGN12H, "unbranded").model


def test_carry_keeps_a_split_loads_moment():
    """A load reaching two holders keeps, at each share, the moment of its force about where it enters."""
    from aicad.kernel.loads import Force, carry

    link = lambda p: SimpleNamespace(screws=[SimpleNamespace(point=np.array(p, float))], contacts=[], touch=None,  # noqa: E731
                                     slides=[], jointed=None)
    links = {frozenset(("tool", "a")): link((0, -50, 0)), frozenset(("tool", "b")): link((0, 50, 0))}
    part = SimpleNamespace()
    g = SimpleNamespace(kids={n: SimpleNamespace(part=part) for n in ("tool", "a", "b")},
                        neighbours=lambda n: {"tool": ["a", "b"], "a": ["tool"], "b": ["tool"]}[n],
                        link=lambda x, y: links[frozenset((x, y))], __dict__={})
    force = Force("tool", np.array([0, 0, -143.5]), np.array([0.0, 30.0, 0.0]), np.zeros(3), "short", "cut", "cut")
    got = carry(g, force, {"a", "b"})
    total_f = sum(c.force for c in got)
    total_m = sum(c.moment + np.cross(c.point, c.force) for c in got)
    assert np.allclose(total_f, force.force)
    assert np.allclose(total_m, np.cross(force.point, force.force))  # 4.3 N·m about x, kept
    assert np.linalg.norm(total_m) / 1000 == pytest.approx(4.305, abs=1e-3)


STAGE = '''
from aicad import *
from lib.stage import Stage


class OneStage(Stage):
    """One axis held at its motor plate, loaded at its nut's seat on the plate."""

    def checks(self):
        for f in ((30 * N, 0 * N, 0 * N), (0 * N, 30 * N, 0 * N), (0 * N, 0 * N, 30 * N)):
            yield holds(self.plate, self.carriages, self.rails, self.bed, supports=[Support(self.mplate)],
                        loads=[Load(self.plate.flange_seat, force=f, kind="short")])
        # its bed off the path: nothing on it holds the plate along its rails
        yield holds(self.plate, self.carriages, self.rails, supports=[Support(self.bed)],
                    loads=[Load(self.plate.flange_seat, force=(30 * N, 0 * N, 0 * N), kind="short")])


__main_part__ = OneStage
'''


@pytest.fixture(scope="module")
def stage(tmp_path_factory):
    root = Path(shutil.copytree(ROUTER, tmp_path_factory.mktemp("s") / "router", ignore=IGNORE))
    (root / "parts" / "one.py").write_text(STAGE)
    return build_file("parts/one.py", root=root)


def _holds(stage):
    return [c for c in stage.checks if c.name.startswith("holds")]


def test_a_stage_is_no_longer_a_mechanism_in_any_direction(stage):
    along, across, normal, _ = _holds(stage)
    for c in (along, across, normal):
        assert c.passed, c.message
        assert "4 guides, 1 drives" in c.message, c.message
        assert c.measured.value > 1e-4, c.message  # a number, not a vacuous 0mm
    assert "free to" not in along.message + across.message + normal.message


def test_a_load_along_the_rails_runs_through_the_drive_into_the_bk10_and_is_rated(stage):
    along = _holds(stage)[0]
    [rigid] = [i for i in along.inputs if "'s drive (SFU1204" in i.name and "rigid" in i.name]
    assert "30N along it into its BK10, against its permissible axial load 3100N (THK)" in rigid.value, rigid.value
    # the drive's give: about 2µm (15 N/µm), the frame's beside it
    assert 0.0015 < along.measured.value < 0.006, along.measured


def test_every_block_is_rated_against_its_c0(stage):
    across = _holds(stage)[1]
    rated = [i for i in across.inputs if " on rails[" in i.name and "rigid" in i.name]
    assert len(rated) == 4
    assert all("against C0 5880N" in i.value and "f_s 3 (Hiwin)" in i.value for i in rated)


def test_a_load_whose_drive_is_off_the_path_is_not_carried(stage):
    off = _holds(stage)[3]
    assert off.passed and off.warns == "load-not-carried", off.message
    assert "slide along x on their rails, and no drive on the path holds them along it" in off.message, off.message

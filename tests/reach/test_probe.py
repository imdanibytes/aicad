"""reach on the D1 probe's stage (D1 Task 7, spec §9.2): its motor plate's four motor screws, drilled as a front and
a back pair; the front pair reachable with the carriage lowered and blocked by the carriage raised; the back pair
blocked by the frame's spine at any travel (6.5mm behind them: a Ø20 hand zone does not fit; conservative)."""
import json
import shutil
from pathlib import Path

import pytest

from aicad.cli import main

PROBE = Path(__file__).parents[2] / "docs" / "superpowers" / "practice" / "d1-probe" / "project"
STAGE = '''"""The D1 probe's stage, its motor screws drilled as a front and a back pair, swept by reach."""
from aicad import M3, Assembly, Box, Holes, Length, Pose, hole, mm, reach, xyz
from aicad.kits import mech
from parts.bought import Coupler, LeadScrew, Motor, Rod
from parts.carriage import Carriage
from parts.dims import (COUPLER_BOTTOM, FRAME_W, MOTOR, PLATE_BOTTOM, PLATE_T, PLATE_TOP, ROD_BOTTOM, ROD_D, ROD_L,
                        ROD_X, SCREW_BOTTOM, SPINE_T, SPINE_Y0)
from parts.frame import Frame
from parts.motor_plate import MotorPlate

LOWEST, STROKE = 22 * mm, 70 * mm


class SplitPlate(MotorPlate):
    def build(self):
        y0, y1 = -22 * mm, SPINE_Y0 + SPINE_T
        self.plate = Box(FRAME_W, y1 - y0, PLATE_T).at(0 * mm, (y0 + y1) / 2, 0 * mm)
        self.pilot = Holes(MOTOR.pilot_hole(), at=[xyz(x=0 * mm, y=0 * mm)]).through(self.plate.top)
        seat = hole.clearance(M3, seat="counterbore")
        self.front_screws = Holes(seat, at=[xyz(x=u, y=v) for u, v in MOTOR.pattern() if v.value < 0]).through(
            self.plate.bottom)
        self.back_screws = Holes(seat, at=[xyz(x=u, y=v) for u, v in MOTOR.pattern() if v.value > 0]).through(
            self.plate.bottom)
        self.rod_holes = Holes(hole.bore(ROD_D, fit="slide"),
                               at=[xyz(x=sx * ROD_X, y=0 * mm) for sx in (-1, 1)]).through(self.plate.top)


class ReachStage(Assembly):
    travel: Length = 0 * mm

    def build(self):
        self.frame = Frame()
        self.plate = SplitPlate().at(0 * mm, 0 * mm, PLATE_BOTTOM)
        self.motor = Motor().at(0 * mm, 0 * mm, PLATE_TOP)
        self.coupler = Coupler().at(0 * mm, 0 * mm, COUPLER_BOTTOM)
        self.screw = LeadScrew().at(0 * mm, 0 * mm, SCREW_BOTTOM)
        self.rods = Rod(length=ROD_L).at_each([Pose(sx * ROD_X, 0 * mm, ROD_BOTTOM) for sx in (-1, 1)])
        self.carriage = Carriage().at(0 * mm, 0 * mm, LOWEST + self.travel)

    def checks(self):
        slide = mech.Slide(self.carriage, along="+z", range=(0 * mm, STROKE), at=self.travel,
                           rides=[self.rods, self.screw])
        yield reach(self.plate.front_screws, at=slide.to(0 * mm), name="front, lowered")
        yield reach(self.plate.front_screws, at=slide.to(STROKE), name="front, raised")
        yield reach(self.plate.back_screws, name="back")


__main_part__ = ReachStage
'''


def _build(tmp_path_factory, *overrides):
    root = Path(shutil.copytree(PROBE, tmp_path_factory.mktemp("d1") / "project",
                                ignore=shutil.ignore_patterns("out", ".aicad", "__pycache__")))
    (root / "parts" / "reach_stage.py").write_text(STAGE)
    import contextlib
    import io

    out = io.StringIO()
    with contextlib.redirect_stdout(out):
        main(["build", "parts/reach_stage.py", "--root", str(root), "--json", "--level", "heavy", *overrides])
    return {c["name"]: c for c in json.loads(out.getvalue())["checks"]}


@pytest.fixture(scope="module")
def checks(tmp_path_factory):
    return _build(tmp_path_factory)


@pytest.fixture(scope="module")
def built_raised(tmp_path_factory):
    """The stage built with its carriage raised (travel 70mm): slide.to(0mm) moves it 70mm down, out of the way."""
    return _build(tmp_path_factory, "-o", "travel=70mm")


def test_the_front_motor_screws_are_reachable_with_the_carriage_lowered(checks):
    assert checks["front, lowered"]["status"] == "pass", checks["front, lowered"]["message"]


def test_the_raised_carriage_blocks_them(checks):
    raised = checks["front, raised"]
    assert raised["status"] == "fail" and raised["code"] == "tool-blocked", raised
    assert "blocked at carriage at 70mm by carriage" in raised["message"], raised["message"]
    assert "the key" in raised["message"]


def test_the_back_screws_meet_the_spine(checks):
    back = checks["back"]
    assert back["status"] == "fail" and "by frame" in back["message"] and "the hand" in back["message"], back


def test_moved_out_of_the_way_the_carriage_built_raised_frees_them(built_raised):
    """The same two positions from a carriage built raised: the move to 0mm takes it out of the key's way (a part
    moved out of collision), the move to 70mm is no move and it blocks (D1 Task 6's frame fix, the other way)."""
    assert built_raised["front, lowered"]["status"] == "pass", built_raised["front, lowered"]["message"]
    raised = built_raised["front, raised"]
    assert raised["status"] == "fail" and "blocked at carriage at 70mm by carriage" in raised["message"], raised

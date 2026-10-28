"""The folding camp chair example (`examples/chair`): it builds with every check passing and no warning; the fold
sweeps every pair of links clear over its whole range; the open chair stands under its four load cases with its own
weight, held by the stop under the seat, each side read on its own, the canvases' pull, the cross rails, buckling and
the pins' tabs and tube walls checked (EN 1993-1-8 Tables 3.3, 3.4, 3.9); the strut is synthesised, a stop and a clip hold
each end of the fold, and it folds under 180mm; and it builds folded."""
import shutil
from pathlib import Path

import pytest

from aicad import build_file

CHAIR = Path(__file__).parent.parent / "examples" / "chair"
IGNORE = shutil.ignore_patterns("out", ".aicad", "__pycache__")

pytestmark = pytest.mark.slow


@pytest.fixture(scope="module")
def root(tmp_path_factory):
    return Path(shutil.copytree(CHAIR, tmp_path_factory.mktemp("c") / "chair", ignore=IGNORE))


@pytest.fixture(scope="module")
def result(root):
    return build_file("parts/chair.py", root=root)


def test_it_builds_clean(result):
    assert result.built is not None
    bad = [c for c in result.checks if not c.passed]
    assert not bad, [c.message for c in bad]
    loud = [d for d in result.diagnostics if d.level in ("error", "warning") and d.suppressed_reason is None]
    assert not loud, [(d.code, d.message[:200]) for d in loud]


def test_the_fold_sweeps_clear(result):
    sweep = next(c for c in result.checks if c.name == "turns(fold)")
    assert "fold at 0deg to fold at 86.6226deg" in sweep.message, sweep.message
    closest = float(sweep.message.split("closest ")[1].split(", ")[1].split("mm")[0])
    assert closest >= 10, sweep.message


def test_the_stop_holds_it_open_under_each_load(result):
    stops = [c for c in result.checks if ": stop " in c.name]
    assert len(stops) == 4 and all(c.passed and "bears" in c.message for c in stops)
    held = [c for c in result.checks if c.name.endswith(": held")]
    assert [c.name.split(":")[0] for c in held] == ["seat 1300N", "seat 1300N and back 450N", "front edge 1300N",
                                                    "front edge 1300N off the middle"]
    assert all("and its own weight" in c.message for c in held), [c.message for c in held]


def test_the_load_cases_read_the_canvas_the_sides_and_the_new_failure_modes(result):
    by = {c.name: c for c in result.checks}
    for case in ("seat 1300N", "seat 1300N and back 450N", "front edge 1300N", "front edge 1300N off the middle"):
        for what in ("seat canvas", "members", "cross rails", "buckling", "pins"):
            assert by[f"{case}: {what}"].passed, by[f"{case}: {what}"].message
    # the seat canvas is sleeved round the seat's back and front rails: it pulls them together, H = M0 / sag, and
    # bends them across between their ends (the front rail's 7/8 x .120in: 3/4 x .049 read 560MPa under the edge load)
    assert "between seat.back and seat.front" in by["seat 1300N: seat canvas"].message
    assert "pulls them together 1.51kN" in by["seat 1300N: seat canvas"].message
    rails = by["front edge 1300N: cross rails"]
    assert "seat.front of seat" in rails.message and "a 22.225 x 3.048mm tube" in rails.message, rails.message
    # the pins read each tab along its pin's force: the seat's tab, 24mm wide, 12mm round its 8.4mm hole, a = 12 - 4.2
    # = 7.8mm ahead of it as Table 3.9's pin plate (16mm wide it left 8mm, under Table 3.3's 10.08mm; 20.4mm left a =
    # 6.0mm, under Table 3.9's)
    pins = by["seat 1300N: pins"]
    assert "the tab seat.tab_r (5mm, Ø8.4mm hole): e1 12.0mm along the force, e2 12.0mm across" in pins.message, \
        pins.message
    assert "a pin plate's a 7.8mm ahead of the hole" in pins.message, pins.message
    # the worst case: pin b's 3.77kN off the middle, a >= 3770 / (2 x 5 x 250) + 2 x 8.4 / 3 = 7.108mm: 7.108 / 7.8;
    # the front frame's tab is 24mm wide too (20mm left a = 5.8mm and e1 10mm, under Table 3.3's 10.08mm)
    edge = by["front edge 1300N off the middle: pins"]
    assert "3.77kN a side" in edge.message and float(edge.measured) == pytest.approx(7.108 / 7.8, abs=2e-3), \
        edge.message
    assert "the tab front.tab_l (5mm, Ø8.4mm hole): e1 12.0mm along the force" in edge.message, edge.message
    tabs = [d for d in result.diagnostics if d.code == "hole-edge" and ".seat.tab_" in d.path]
    assert len(tabs) == 2 and all(d.suppressed_reason for d in tabs), [d.message for d in tabs]
    # off the middle the sides part: the stop bears more on the side the load leans to
    note = by["front edge 1300N off the middle: stop rear legs under the seat"].message
    assert "on the -y side" in note and "on the +y side" in note, note


def test_it_builds_folded(root):
    folded = build_file("parts/chair.py", root=root, overrides={"fold": "86.6deg"}, skip=["turns"])
    assert folded.built is not None
    assert all(c.passed for c in folded.checks), [c.message for c in folded.checks if not c.passed]


def test_the_strut_is_synthesised_and_moves_well(result):
    import sys

    sys.path.insert(0, str(CHAIR / "parts"))
    import chair

    assert chair.C == chair.STRUT.best.a1 and chair.D == chair.STRUT.best.b1
    assert chair.STRUT.best.transmission > 30.5  # the hand script's, which this replaces
    angle = next(c for c in result.checks if c.name == "transmission(fold) at d")
    assert angle.passed and angle.measured.value == pytest.approx(chair.STRUT.best.transmission, abs=1.0)


def test_the_stop_and_the_clip_hold_each_end(result):
    held = {c.name: c for c in result.checks if c.name.startswith(("open stop", "fold clip"))}
    assert len(held) == 6 and all(c.passed for c in held.values()), [c.message for c in held.values()]
    assert "open stop (stop at fold 0deg): clear from 3 to 86.62deg" in held


def test_it_folds_under_180mm(result):
    fold = next(c for c in result.checks if c.name == "folds(fold)")
    assert fold.passed and float(fold.message.split(": ")[1].split(" thick")[0]) < 180, fold.message

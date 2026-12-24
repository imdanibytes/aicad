"""`RigidSweep.turning` (one motion state, W2 spec §2.3) in the kernel: on a built tied sweep (a block slid along +x at
40/90 mm per degree of an arm's swing), each unit's rate (`kernel.measure.sweep._turning_stroke`: w times its box's
farthest corner from its own axis, plus s) is never below the speed its box's corners actually move between the sweep's
poses, and a held unit's is 0. The bisection finding a touch between two clear samples is `tests/mech/
test_tied_sweep.py`'s."""
import numpy as np
import pytest

from aicad import build
from aicad.kits import mech
from tests.mech import tied_rig as T


@pytest.fixture(scope="module")
def swept():
    from aicad.kernel.measure import step_moves
    from aicad.kernel.measure.sweep import _turning_stroke
    from aicad.kernel.units import rel

    result = build(T.SlideOnSwing())
    node = result.built
    rig = node.part
    decl = mech.turns_ok(rig, rig.swing)
    units: dict = {}
    stroke, rates = _turning_stroke(node, decl, units)
    poses = [step_moves(node, decl, decl.between(t)[1]) for t in np.linspace(0.0, 1.0, 201)]
    return node, decl, units, stroke, rates, poses, rel


def _corners(node, decl, units, part):
    from aicad.kernel.measure.base import unit_of
    from aicad.kernel.measure.distance import placed_unit
    from aicad.kernel.measure.sweep import _corners as corners

    return [np.array(c) for c in corners(placed_unit(units, unit_of(node, part, decl)).box_at(None))]


def _moved(trsf, p):
    if trsf is None:
        return p
    m = np.array([[trsf.Value(i, j) for j in (1, 2, 3, 4)] for i in (1, 2, 3)])
    return m[:, :3] @ p + m[:, 3]


def test_each_units_rate_bounds_its_corners_speed(swept):
    node, decl, units, stroke, rates, poses, rel = swept
    rig = node.part
    dt = 1.0 / (len(poses) - 1)
    for part in (rig.arm, rig.block):
        key = rel(node, part)
        assert rates[key] > 0.0
        fastest = 0.0
        for a, b in zip(poses, poses[1:]):
            for c in _corners(node, decl, units, part):
                fastest = max(fastest, float(np.linalg.norm(_moved(b.get(key), c) - _moved(a.get(key), c))) / dt)
        assert fastest <= rates[key] * (1 + 1e-9), (key, fastest, rates[key])
        assert fastest >= 0.5 * rates[key]  # and not loose: the corners do move near it
    assert stroke == pytest.approx(max(rates.values()))


def test_the_arms_rate_is_its_reach_times_its_turn(swept):
    node, decl, units, _, rates, _, rel = swept
    reach = max(float(np.hypot(c[0], c[1])) for c in _corners(node, decl, units, node.part.arm))  # the post's axis: z
    assert rates[rel(node, node.part.arm)] == pytest.approx(reach * np.pi / 2)
    assert rates[rel(node, node.part.block)] == pytest.approx(40.0)


# --- every unit's rate against its corners' speed, over a family's line ----------------------------------------------
# The cam pair (`cam_rig.Pair`) with its exhaust cam at -1 and 2 times the crank (the planar family's conversion of each
# cam's turn about its own axis to one about the crank's, its offset in its shift), and a cam square to its crank
# (`tied_rig.CamAcross`, the turning branch): each unit's rate is never below the speed its box's corners move between
# 721 poses of the line, and the tied valves' not loose (their corners reach 0.9 of it; a cam's planar rate is read
# about the crank's axis, its offset added, and a linkage's rod's over the whole range: sound, not tight).


def _pair(ratio):
    from tests.mech import cam_rig as R

    return type("P", (R.Pair,), {"exhaust_ratio": ratio})(), "cycle"


def _across():
    return T.CamAcross(), "cams"


@pytest.mark.parametrize("rig, branch", [(lambda: _pair(-1.0), "planar"), (lambda: _pair(2.0), "planar"),
                                         (_across, "turning")], ids=["pair-ratio-1", "pair-ratio2", "cam-across"])
def test_each_units_rate_bounds_its_corners_speed_over_a_family(rig, branch):
    from aicad.kernel.measure import step_moves
    from aicad.kernel.measure.sweep import _planar_stroke, _turning_stroke
    from aicad.kernel.units import rel

    asm, attr = rig()
    node = build(asm).built
    decl = mech.turns_ok(node.part, getattr(node.part, attr))
    assert getattr(decl, branch) is not None
    units: dict = {}
    stroke, rates = (_planar_stroke if branch == "planar" else _turning_stroke)(node, decl, units)
    poses = [step_moves(node, decl, decl.between(t)[1]) for t in np.linspace(0.0, 1.0, 721)]
    dt = 1.0 / (len(poses) - 1)
    parts = {rel(node, p): p for pair in decl.pairs for p in pair}
    checked = 0
    for key, rate in rates.items():
        if rate == 0.0 or key not in parts:
            continue
        corners = _corners(node, decl, units, parts[key])
        fastest = max(float(np.linalg.norm(_moved(b.get(key), c) - _moved(a.get(key), c))) / dt
                      for a, b in zip(poses, poses[1:]) for c in corners)
        assert fastest <= rate * (1 + 1e-9), (key, fastest, rate)
        checked += 1
        if "valve" in key:
            assert fastest >= 0.9 * rate, (key, fastest, rate)
    assert checked >= 6 and stroke == pytest.approx(max(rates.values()))

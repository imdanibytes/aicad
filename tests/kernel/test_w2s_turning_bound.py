"""`RigidSweep.turning` (one motion state, W2 spec §2.3) in the kernel: on a built tied sweep (a block slid along +x at
40/90 mm per degree of an arm's swing), each unit's rate (`kernel.measure.sweep._turning_stroke`: w times its box's
farthest corner from its own axis, plus s) is never below the speed its box's corners actually move between the sweep's
poses, and a held unit's is 0. The bisection finding a touch between two clear samples is `tests/mech/
test_w2s_tied_sweep.py`'s."""
import numpy as np
import pytest

from aicad import build
from aicad.kits import mech
from tests.mech import tied_rig as T


@pytest.fixture(scope="module")
def swept():
    from aicad.kernel.measure import _step_moves
    from aicad.kernel.measure.sweep import _turning_stroke
    from aicad.kernel.units import rel

    result = build(T.SlideOnSwing())
    node = result.built
    rig = node.part
    decl = mech.turns_ok(rig, rig.swing)
    units: dict = {}
    stroke, rates = _turning_stroke(node, decl, units)
    poses = [_step_moves(node, decl, decl.between(t)[1]) for t in np.linspace(0.0, 1.0, 201)]
    return node, decl, units, stroke, rates, poses, rel


def _corners(node, decl, units, part):
    from aicad.kernel.measure.base import _unit_of
    from aicad.kernel.measure.distance import _unit
    from aicad.kernel.measure.sweep import _corners as corners

    return [np.array(c) for c in corners(_unit(units, _unit_of(node, part, decl)).box_at(None))]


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

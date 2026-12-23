"""Fuzz the constraints' own acceleration (`SpatialSystem._bias`): for bodies placed, turned and moving anyhow, joined by
every kind of joint, driven and tied, it is the rate of the constraints' rates along the motion."""
from dataclasses import replace

import numpy as np
import pytest
from hypothesis import given
from hypothesis import strategies as st

from aicad.mechanism.spatial import KINDS, JointTie, MotionState, SpatialBody, SpatialJoint, SpatialSystem, turned


@given(seed=st.integers(0, 2**32 - 1), kinds=st.lists(st.sampled_from(sorted(KINDS)), max_size=5))
def test_the_bias_is_the_rate_of_the_constraints_rates(seed, kinds):
    rng = np.random.default_rng(seed)
    n = 3

    def frame():
        return rng.uniform(-1, 1, 3), turned(rng.uniform(-2, 2, 3))

    joints = []
    for i, kind in enumerate([*kinds, "revolute", "prismatic", "cylindrical"]):
        a, b = rng.choice(n + 1, 2, replace=False)
        drive = (lambda t: (0.0, 0.0, 0.0)) if i >= len(kinds) else None
        joints.append(SpatialJoint(f"j{i}", kind, *(None if e == n else int(e) for e in (a, b)), *frame(), *frame(),
                                   drive=drive))
    ties = [JointTie(len(kinds), len(kinds) + 1, 0.7)]
    system = SpatialSystem([SpatialBody(f"b{i}", 1.0, np.eye(3)) for i in range(n)], joints, ties=ties)
    s = MotionState(rng.uniform(-1, 1, (n, 3)), turned(rng.uniform(-2, 2, (n, 3))), rng.uniform(-1, 1, (n, 3)),
                    rng.uniform(-1, 1, (n, 3)))
    u = np.concatenate([s.v, s.w], axis=1).ravel()
    h = 1e-5
    ahead, behind = (system.jacobian(replace(s, x=s.x + k * s.v, r=turned(k * s.w) @ s.r)) @ u for k in (h, -h))
    assert system._bias(s) == pytest.approx((ahead - behind) / (2 * h), abs=1e-7)

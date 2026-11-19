"""Chained operations (milestone 0 only tested each op in isolation).
Each step must keep every face tagged, move no tag to a new plane, and change
volume in the expected direction; key references must resolve afterwards."""
import random

import pytest

from aicad.kernel.faces import edges_of_keys, is_valid
from aicad.kernel.ops import cylinder, fuse
from aicad.kernel.blend_ops import fillet, shell
from aicad.kernel.op_guards import box, cut
from aicad.refs.tags import Tag, between
from tests.kernel.invariants import assert_all_faces_tagged, assert_planes_preserved, assert_volume


def step(before, after, direction):
    assert is_valid(after.shape)
    assert_all_faces_tagged(after)
    assert_planes_preserved(before, after)
    assert_volume(before, after, direction)
    return after


def chain_fillet_then_shell(w, d, h, r, t):
    t = min(t, r * 0.8)  # a shell thicker than the fillet radius cannot offset it (see test_failures)
    base = box("base", w, d, h)
    rounded = step(base, fillet(base, edges_of_keys(base.ref("base", "top")), r, "round"), "down")
    hollow = step(rounded, shell(rounded, rounded.ref("base", "bottom"), t, "shell"), "down")
    assert len(hollow.ref("shell", "inner", Tag("base", "top"))) == 1
    assert len(hollow.ref("shell", "inner", Tag("round", "faces"))) == 4


def chain_cut_then_fillet(w, d, h, r, t):
    base = box("base", w, d, h)
    holed = step(base, cut(base, cylinder("hole", r, h + 2, at=(w / 2, d / 2, -1)), "hole"), "down")
    rounded = step(holed, fillet(holed, edges_of_keys(holed.ref("base", "top")), t / 2, "round"), "down")
    assert len(rounded.ref("base", "top")) == 1
    assert len(rounded.ref("hole", "side")) == 1


def chain_fuse_then_shell(w, d, h, r, t):
    a = box("a", w, d, h)
    joined = step(a, fuse(a, box("b", w, d, h / 2, at=(w, 0, 0)), "join"), "up")
    hollow = step(joined, shell(joined, joined.ref("a", "top"), t, "shell"), "down")
    assert len(hollow.ref("shell", "inner", Tag("a", "front"))) == 1
    assert len(hollow.ref("shell", "inner", Tag("b", "front"))) == 1
    step_blend = hollow.ref("shell", "inner", between(Tag("a", "right"), Tag("b", "top")))
    assert len(step_blend) == 1


def chain_cut_then_shell(w, d, h, r, t):
    base = box("base", w, d, h)
    holed = step(base, cut(base, cylinder("hole", r, h + 2, at=(w / 2, d / 2, -1)), "hole"), "down")
    hollow = step(holed, shell(holed, holed.ref("base", "top"), t, "shell"), "down")
    assert len(hollow.ref("shell", "inner", Tag("hole", "side"))) == 1


CHAINS = {
    "fillet_then_shell": chain_fillet_then_shell,
    "cut_then_fillet": chain_cut_then_fillet,
    "fuse_then_shell": chain_fuse_then_shell,
    "cut_then_shell": chain_cut_then_shell,
}


@pytest.mark.parametrize("name", CHAINS)
def test_chain_default_dims(name):
    CHAINS[name](40, 30, 20, 3, 2)


@pytest.mark.parametrize("name", CHAINS)
@pytest.mark.parametrize("seed", range(10))
def test_chain_sweep(name, seed):
    rng = random.Random(f"{name}-{seed}")
    w, d, h = (rng.uniform(15, 60) for _ in range(3))
    smallest = min(w, d, h)
    CHAINS[name](w, d, h, r=rng.uniform(1, smallest / 6), t=rng.uniform(0.8, smallest / 10))

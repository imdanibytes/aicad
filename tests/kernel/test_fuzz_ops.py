"""Property-based fuzzing: random sequences of tagged ops on random sizes.

A step may legitimately fail with KernelOpError (e.g. a fillet too big for
its edge) — that step is skipped. It must never raise anything else, and
every successful step must keep the solid valid, every face tagged, every
surviving tag on its original plane, and move volume the right way."""
import os
import sys

import pytest
from hypothesis import given
from hypothesis import strategies as st

from aicad.kernel.faces import bounds, edges_of_keys, is_planar, is_valid
from aicad.kernel.ops import box, cut, cylinder, fillet, fuse, shell
from aicad.kernel.tagged import KernelOpError
from tests.kernel.invariants import (
    assert_all_faces_tagged, assert_planes_preserved, assert_single_solid, assert_volume,
)

size = st.floats(10, 60)
frac = st.floats(0.2, 0.8)
op_choice = st.sampled_from(["hole", "boss", "fillet", "shell"])


def planar_tags(part):
    """Tags whose faces are all planar, sorted for determinism."""
    tags = [t for t in part.table.all_tags() if all(is_planar(k.face) for k in part.table.faces_with(t))]
    return sorted(tags, key=str)


@st.composite
def programs(draw):
    base = (draw(size), draw(size), draw(size))
    steps = draw(st.lists(st.tuples(op_choice, frac, frac, st.floats(0.5, 4), st.integers(0, 1000)), max_size=5))
    return base, steps


def apply(part, i, op, u, v, amount, pick):
    x0, y0, z0, x1, y1, z1 = bounds(part.shape)
    name = f"{op}{i}"
    if op == "hole":
        at = (x0 + u * (x1 - x0), y0 + v * (y1 - y0), z0 - 1)
        return cut(part, cylinder(name, amount, z1 - z0 + 2, at=at), name), "down"
    if op == "boss":
        at = (x0 + u * (x1 - x0), y0 + v * (y1 - y0), z1)
        return fuse(part, box(name, 5 + amount * 2, 5 + amount * 2, 5 + amount, at=at), name), "up"
    tags = planar_tags(part)
    if not tags:
        return None, None
    tag = tags[pick % len(tags)]
    faces = part.ref(tag.feature, tag.role, tag.source)
    if op == "fillet":
        return fillet(part, edges_of_keys(faces), amount / 2, name), "changed"  # concave edges add material
    return shell(part, faces, amount / 2, name), "down"


def run_program(program):
    """Apply a fuzz program step by step, checking invariants after each step."""
    (w, d, h), steps = program
    part = box("base", w, d, h)
    for i, (op, u, v, amount, pick) in enumerate(steps):
        try:
            after, direction = apply(part, i, op, u, v, amount, pick)
        except KernelOpError:
            continue
        if after is None:
            continue
        assert is_valid(after.shape), f"step {i} {op} produced an invalid solid"
        assert_single_solid(after)
        assert_all_faces_tagged(after)
        assert_planes_preserved(part, after)
        assert_volume(part, after, direction)
        part = after


# Minimal programs the fuzzer found; each once broke an invariant.
REGRESSIONS = {
    "shell_returns_invalid_solid": ((10.0, 10.0, 10.0), [("hole", 0.5, 0.75, 1.0, 0), ("shell", 0.5, 0.5, 2.0, 1)]),
    "second_hole_is_a_no_op": ((10.0, 10.0, 10.0), [("hole", 0.5, 0.5, 1.0, 0), ("hole", 0.5, 0.5, 1.0, 0)]),
    "fillet_into_fillet_untagged": (
        (10.0, 10.0, 10.0),
        [("hole", 0.5, 0.5, 1.0, 0), ("fillet", 0.5, 0.5, 1.0, 0), ("fillet", 0.5, 0.5, 0.5, 27)],
    ),
    "concave_fillet_adds_volume": (
        (10.0, 10.0, 10.0),
        [("hole", 0.5, 0.5, 1.0, 0), ("shell", 0.5, 0.5, 1.0, 0), ("fillet", 0.5, 0.5, 0.5, 27)],
    ),
    "second_shell_inside_out": (
        (10.0, 10.0, 10.0),
        [("shell", 0.5, 0.5, 2.0, 0), ("shell", 0.5, 0.5, 0.5, 533), ("hole", 0.5, 0.5, 1.0, 0)],
    ),
    "raw_occt_error_from_shell_history": (
        (10.0, 33.0, 10.0),
        [("hole", 0.5, 0.5, 1.0, 0), ("boss", 0.5, 0.25, 1.0, 0), ("fillet", 0.5, 0.5, 2.0, 117), ("shell", 0.5, 0.5, 1.0, 0)],
    ),
}


@pytest.mark.parametrize("name", REGRESSIONS)
def test_fuzz_regression(name):
    run_program(REGRESSIONS[name])


@given(programs())
def test_random_op_sequences_keep_invariants(program):
    if os.environ.get("AICAD_FUZZ_TRACE"):  # a segfault can't be shrunk: log each program first
        print("PROGRAM", repr(program), file=sys.stderr, flush=True)
    run_program(program)

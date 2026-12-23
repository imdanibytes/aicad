"""Fuzz W2's animated sections (#51): a body's side of a section plane is never misjudged (one judged wholly kept or
wholly removed lies wholly there); a cut scene of the sliding rig at any pose and any plane draws nothing on the
removed side; and the cut cache an animation shares across its frames never changes a scene (a frame drawn with
the cache is the frame drawn fresh). `ci` profile in the suite; `--hypothesis-profile=fuzz` for more."""
import numpy as np
import pytest
from hypothesis import given
from hypothesis import strategies as st

from aicad import build
from aicad.kernel import render_scene as RS
from aicad.kernel.animate import frame_bodies
from aicad.kernel.measure.at_pose import HeldBodies
from aicad.mechanism import motion_named
from tests.kernel.test_animate_section import Rig

coord = st.floats(-100, 100, allow_nan=False)


@given(lo=st.tuples(coord, coord, coord), size=st.tuples(*[st.floats(0, 50)] * 3), axis=st.integers(0, 2),
       offset=coord, plus=st.booleans())
def test_a_side_is_never_misjudged(lo, size, axis, offset, plus):
    box = (*lo, *(a + s for a, s in zip(lo, size)))
    side = RS._side_of(box, axis, offset, plus)
    a, b = box[axis], box[axis + 3]
    on_removed = (lambda v: v > offset) if plus else (lambda v: v < offset)
    if side == "kept":
        assert not on_removed(a) and not on_removed(b)
    elif side == "removed":
        assert on_removed(a) and on_removed(b)
    else:
        assert a - 1e-6 <= offset <= b + 1e-6


@pytest.fixture(scope="module")
def posed():
    result = build(Rig())
    motion = motion_named(result.built.part, "travel", what="test", code="x")
    held = HeldBodies(result.built)
    return {t: frame_bodies(result.built, [motion], t, held) for t in (0.0, 0.3, 0.5, 0.8, 1.0)}


@given(t=st.sampled_from((0.0, 0.3, 0.5, 0.8, 1.0)), axis=st.integers(0, 2), offset=st.floats(-45, 45),
       plus=st.booleans())
def test_a_cut_scene_keeps_its_side_and_the_cache_changes_nothing(posed, t, axis, offset, plus):
    bodies = posed[t]
    shared: dict = {}
    for other in (0.0, 1.0):  # the cache warmed by other frames, as an animation's is
        RS._scene(posed[other], set(), (axis, offset, plus), False, cuts=shared)
    cached = RS._scene(bodies, set(), (axis, offset, plus), False, cuts=shared)
    fresh = RS._scene(bodies, set(), (axis, offset, plus), False)
    assert np.array_equal(cached.vertices, fresh.vertices) and np.array_equal(cached.triangles, fresh.triangles)
    v = fresh.vertices[:, axis]
    tol = 1e-6 * max(1.0, abs(offset))
    assert ((v <= offset + tol).all() if plus else (v >= offset - tol).all())

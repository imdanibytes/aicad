"""Fuzzing W1's cable body (W1 spec §10.2, the kernel): the sweep is checked, not trusted (OCCT-049).

- On random tangent paths (solved spans at random ends and radii) the body is one pipe per piece, every face tagged
  by its span, its volume πr²·L within 1% (`VOLUME_TOL`), never refused.
- On paths with a kink (spans that can't turn drawn as their chords, end to end at random angles), the same: the
  guard sweeps each piece on its own, so no pipe stops at a joint.
"""
import math
from types import SimpleNamespace

import pytest
from hypothesis import assume, given
from hypothesis import strategies as st

from aicad.kits.wiring.kernel.solve import DRAW_TOL, VOLUME_TOL, Free, SolvedCable, cable_shape
from aicad.kernel.faces import FaceKey, faces_of, volume
from aicad.kits.wiring.cable_catalogue import CABLES
from aicad.kits.wiring.path import PathLine, Way, span
from tests.parts.test_fuzz_path import directions  # one strategy, shared (W1 fixes, task 8 minor 9)

coords = st.floats(-200, 200, allow_nan=False)
points = st.tuples(coords, coords, coords)


def _cable(name: str):
    return SimpleNamespace(spec=CABLES[name], path="fuzz.cable", source=None)


def _free(i, pieces, a, b, radius=35.0, found=None):
    return Free(i, f"s{i}", f"s{i + 1}", ("port", None), ("port", None), a, b, radius, False, found, tuple(pieces))


def _check(solved):
    shape, tags, pipes = cable_shape(solved)
    r = solved.cable.spec.od.value / 2
    total = sum(p.length for f in solved.free for p in f.pieces)
    # W1 fix (OCCT-051): a piece under the drawing floor is left out of the body
    assert len(pipes) == sum(1 for f in solved.free for p in f.pieces if p.length >= DRAW_TOL)
    assert volume(shape) == pytest.approx(math.pi * r * r * total, rel=VOLUME_TOL)
    assert set(tags.values()) <= {f"span{f.index}" for f in solved.free}
    assert len(tags) == len(faces_of(shape))
    drawn = [tag for tag, piece in solved.pieces() if piece.length >= DRAW_TOL]  # the pipes cable_shape draws
    for tag, pipe in zip(drawn, pipes, strict=True):  # each pipe's faces tagged by its own span (task 8 minor 8)
        assert all(tags[FaceKey(f)] == tag for f in faces_of(pipe))


@given(st.lists(st.tuples(points, directions()), min_size=2, max_size=4), st.floats(15, 60),
       st.sampled_from(["CF9_3X014", "CF10_4X05C", "CF10_4G15C"]))
def test_a_tangent_path_sweeps_whole(stops, radius, name):
    ways = [Way(p, d) for p, d in stops]
    spans = [span(a, b, radius) for a, b in zip(ways, ways[1:])]
    assume(all(s is not None and s.length > 1 for s in spans))
    frees = [_free(i, s.pieces, a, b, radius, s) for i, (s, a, b) in enumerate(zip(spans, ways, ways[1:]))]
    _check(SolvedCable(_cable(name), tuple(frees)))


@given(st.lists(points, min_size=3, max_size=6, unique=True), st.sampled_from(["CF9_3X014", "CF10_4G15C"]))
def test_a_kinked_path_sweeps_whole(corners, name):
    """Each span that can't turn is its chord: kinks at every corner, at whatever angle."""
    assume(all(math.dist(a, b) > 1 for a, b in zip(corners, corners[1:])))
    frees = [_free(i, [PathLine(a, b)], Way(a, (1.0, 0.0, 0.0)), Way(b, (1.0, 0.0, 0.0)))
             for i, (a, b) in enumerate(zip(corners, corners[1:]))]
    _check(SolvedCable(_cable(name), tuple(frees)))

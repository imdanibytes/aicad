"""Fuzzing W2's proposals' arithmetic (spec §13.2, pure): a span split by its proposed clips has every piece within
its limit, with the fewest clips that do it, evenly spaced."""
import pytest
from hypothesis import given
from hypothesis import strategies as st

from aicad.cables import clip_rules as clr


@given(st.floats(1, 5000), st.floats(50, 610))
def test_every_piece_is_within_its_limit_with_the_fewest_clips(length, limit):
    places = clr.split_at(length, limit)
    edges = [0.0, *places, length]
    pieces = [b - a for a, b in zip(edges, edges[1:])]
    assert all(p <= limit + 1e-6 for p in pieces) and len(places) == clr.proposal_count(length, limit)
    if places:
        assert length / len(places) > limit - 1e-6  # one clip fewer would leave a piece over the limit
        assert max(pieces) - min(pieces) < 1e-6  # evenly

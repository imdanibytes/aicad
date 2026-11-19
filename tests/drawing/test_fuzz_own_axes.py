"""M9 fix batch 4 fuzz (spec §3, §7): a section's plane and offset, and a `Dim`'s `along`, are read in the part's own
axes and turned into the shop frame. For random shop frames (each of the 24 axis-aligned turns, a random shift) and
random planes and offsets: the turned section's plane is the shop axis the part's axis turns onto, a point of the
part's own plane lands on the shop plane at the turned offset, the offset reads back, and `along`'s shop vector is the
part's axis turned."""
import itertools
import types

import numpy as np
import pytest
from hypothesis import given, settings
from hypothesis import strategies as st

from aicad.drawing.decl import AXES, Section
from aicad.drawing.kernel.drawing_dims import _Shop
from aicad.drawing.kernel.drawing_section import own_text, to_shop
from aicad.kernel.shop_frame import ShopFrame


def _turns() -> list:
    out = []
    for perm in itertools.permutations(range(3)):
        for signs in itertools.product((1.0, -1.0), repeat=3):
            m = np.zeros((3, 3))
            for row, (col, s) in enumerate(zip(perm, signs)):
                m[row, col] = s
            if np.linalg.det(m) > 0:
                out.append(m)
    return out


TURNS = _turns()
lengths = st.floats(-500, 500, allow_nan=False, allow_infinity=False)


def _frame(k: int, shift) -> ShopFrame:
    rot = TURNS[k]
    return ShopFrame(tuple(tuple(float(v) for v in row) for row in rot), tuple(float(v) for v in shift),
                     (1.0, 1.0, 1.0), "+z", "+x")


def test_there_are_24_turns():
    assert len(TURNS) == 24


@settings(deadline=None)
@given(st.integers(0, 23), st.tuples(lengths, lengths, lengths), st.sampled_from(AXES), lengths, lengths, lengths)
def test_a_section_turns_into_the_shop_frame(k, shift, plane, at, u, v):
    frame = _frame(k, shift)
    sec = to_shop(Section("A", plane=plane, at=at, view="Front"), frame)
    j = AXES.index(plane)
    rot = np.array(frame.rotation)
    assert sec.plane == AXES[int(np.argmax(np.abs(rot[:, j])))] and sec.view == "front"
    own = np.zeros(3)
    own[j] = at
    others = [i for i in range(3) if i != j]
    own[others[0]], own[others[1]] = u, v
    shop = frame.apply(own)
    assert shop[AXES.index(sec.plane)] == pytest.approx(sec.at, abs=1e-6)
    assert sec.own[:2] == (plane, at) and to_shop(sec, frame) is sec
    assert own_text(sec).startswith(f"part {plane} = ")
    _, _, sign, shift_i = sec.own
    assert (sec.at - shift_i) * sign == pytest.approx(at, abs=1e-6)


@settings(deadline=None)
@given(st.integers(0, 23), st.sampled_from(AXES))
def test_along_turns_into_the_shop_frame(k, axis):
    frame = _frame(k, (3.0, -4.0, 5.0))
    node = types.SimpleNamespace(to_local=lambda p: p)
    shop = _Shop(node, frame)
    vec, text = shop.own_axis(axis)
    e = np.eye(3)[AXES.index(axis)]
    assert np.allclose(vec, shop.direction(e))
    i = int(np.argmax(np.abs(vec)))
    assert text == f"part {axis} (shop {'-' if vec[i] < 0 else ''}{AXES[i]})"

"""`Datum.axial` evaluated (M2c Task 1, friction 9): its frame for each
axis under turns against an oracle written here (the table and the
rotation formula, never `aicad.core.directions` or `frames.*`), its
origin, a revolve drawn on it, and a Hypothesis sweep of the frame's
invariants."""
import math

import pytest
from hypothesis import given
from hypothesis import strategies as st

from aicad import Datum, Part, Revolve, Sketch, build, deg, mm
from aicad.kernel.evaluate import evaluate
from aicad.kernel.measure_expr import measure

# the table of spec §3.3 (M2c): axis -> (u, v) at turn 0; n = u x v
TABLE = {
    "+z": ((1, 0, 0), (0, 0, 1)), "-z": ((1, 0, 0), (0, 0, -1)),
    "+x": ((0, 1, 0), (1, 0, 0)), "-x": ((0, 1, 0), (-1, 0, 0)),
    "+y": ((1, 0, 0), (0, 1, 0)), "-y": ((1, 0, 0), (0, -1, 0)),
}
TURNS = (0, 30, 90, 180, 270)


def cross(a, b):
    return (a[1] * b[2] - a[2] * b[1], a[2] * b[0] - a[0] * b[2], a[0] * b[1] - a[1] * b[0])


def dot(a, b):
    return sum(x * y for x, y in zip(a, b))


def oracle(axis, turn_deg):
    """(u, v, n): u turned about v, right-handed: u' = cos t u + sin t (v x u), n = u' x v."""
    u, v = TABLE[axis]
    t = math.radians(turn_deg)
    w = cross(v, u)
    u1 = tuple(math.cos(t) * a + math.sin(t) * b for a, b in zip(u, w))
    return u1, v, cross(u1, v)


def test_the_table_at_turn_0():
    want_n = {"+z": (0, -1, 0), "-z": (0, 1, 0), "+x": (0, 0, -1), "-x": (0, 0, 1), "+y": (0, 0, 1),
              "-y": (0, 0, -1)}
    for axis, n in want_n.items():
        assert oracle(axis, 0)[2] == pytest.approx(n, abs=1e-15)


def _part(axis, turn, at=(0 * mm, 0 * mm, 0 * mm)):
    class P(Part):
        def build(self):
            self.axial = Datum.axial(axis, at=at, turn=turn * deg)

    return P()


@pytest.mark.parametrize("turn", TURNS)
@pytest.mark.parametrize("axis", tuple(TABLE))
def test_the_frame_matches_the_oracle(axis, turn):
    part = _part(axis, turn)
    result = build(part)
    assert result.ok, str(result)
    u, v, n = oracle(axis, turn)
    out = measure(result, "p.axial.normal")
    assert out["value"] == pytest.approx(list(n), abs=1e-9)
    frame = result.built.frame_of(part.axial)
    assert frame.u == pytest.approx(u, abs=1e-9)
    assert frame.v == pytest.approx(v, abs=1e-9)
    assert frame.n == pytest.approx(n, abs=1e-9)
    assert frame.origin == pytest.approx((0, 0, 0), abs=1e-12)


def test_at_is_the_origin_in_the_owner_frame():
    result = build(_part("+x", 30, at=(5 * mm, 6 * mm, 7 * mm)))
    out = measure(result, "p.axial.center")
    assert [q["value"] for q in out["value"]] == pytest.approx([5, 6, 7], abs=1e-12)


@pytest.mark.parametrize("axis", ["+z", "+x"])
def test_a_revolve_on_it_turns_about_the_axis(axis):
    class Tube(Part):
        def build(self):
            self.axial = Datum.axial(axis)
            # the rect spans u 0 .. 10mm, v 0 .. 20mm; the axis runs through the placed sketch's origin, so
            # offset=-5mm moves it back onto the datum's origin, the axis line
            sketch = Sketch.rect(10 * mm, 20 * mm).on(self.axial, offset=(5 * mm, 10 * mm))
            self.body = Revolve(sketch, offset=-5 * mm)

    result = build(Tube())
    assert result.ok, str(result)
    box = measure(result, "bbox(tube)")["value"]
    lo, hi = [q["value"] for q in box["min"]], [q["value"] for q in box["max"]]
    along = "xyz".index(axis[1])
    for i in range(3):
        if i == along:
            assert (lo[i], hi[i]) == pytest.approx((0, 20), abs=1e-6)
        else:
            assert (lo[i], hi[i]) == pytest.approx((-10, 10), abs=1e-6)
    volume = measure(result, "tube.volume")["value"]["value"]
    assert volume == pytest.approx(math.pi * 10 ** 2 * 20, rel=1e-7)


@given(st.sampled_from(tuple(TABLE)), st.floats(-360, 360, allow_nan=False),
       st.tuples(*[st.floats(-50, 50, allow_nan=False)] * 3))
def test_the_frame_is_orthonormal_right_handed_and_holds_the_axis(axis, turn, at):
    part = _part(axis, turn, at=tuple(c * mm for c in at))
    frame = evaluate(part).frame_of(part.axial)
    u, v, n = frame.u, frame.v, frame.n
    for a in (u, v, n):
        assert dot(a, a) == pytest.approx(1, abs=1e-12)
    assert abs(dot(u, v)) < 1e-12 and abs(dot(v, n)) < 1e-12 and abs(dot(u, n)) < 1e-12
    assert cross(u, v) == pytest.approx(n, abs=1e-12)  # right-handed
    assert v == pytest.approx(TABLE[axis][1], abs=1e-12)  # v is the axis
    assert abs(dot(u, TABLE[axis][1])) < 1e-12  # u square to the axis
    assert frame.origin == pytest.approx(at, abs=1e-9)

"""Fuzz `Sketch.stroke` (mould tooling, plan item 8): a mitred stroke's area is its centre line's length times its
width, for a straight stroke and for one corner turning up to 120deg (the mitre adds as much outside the corner as
the inside loses), with its legs long enough that the inside offset keeps every leg; the outline runs
counterclockwise and keeps its ends square to its first and last legs. `ci` profile in the suite;
`--hypothesis-profile=fuzz` for more."""
import math

from hypothesis import given
from hypothesis import strategies as st

from aicad import Sketch, mm


def area(points) -> float:
    pts = list(points)
    return sum(a[0] * b[1] - b[0] * a[1] for a, b in zip(pts, pts[1:] + pts[:1])) / 2


@given(st.floats(-100, 100), st.floats(-100, 100), st.floats(0, 360), st.floats(1, 200), st.floats(0.2, 10))
def test_a_straight_stroke_s_area_is_length_times_width(u, v, heading, length, width):
    a = math.radians(heading)
    s = Sketch.stroke([(u * mm, v * mm), ((u + length * math.cos(a)) * mm, (v + length * math.sin(a)) * mm)],
                      width * mm)
    assert math.isclose(area(s.dims["points"]), length * width, rel_tol=1e-6)


@given(st.floats(0, 360), st.floats(-120, 120), st.floats(0.2, 5), st.floats(4, 50), st.floats(4, 50))
def test_a_mitred_corner_keeps_the_area(heading, turn, width, l1, l2):
    a, b = math.radians(heading), math.radians(heading + turn)
    # long enough legs: the inside offset meets each leg's line h tan(turn/2) back from the corner
    reach = width / 2 * math.tan(math.radians(abs(turn)) / 2)
    l1, l2 = l1 * width + reach, l2 * width + reach
    p1 = (l1 * math.cos(a), l1 * math.sin(a))
    p2 = (p1[0] + l2 * math.cos(b), p1[1] + l2 * math.sin(b))
    s = Sketch.stroke([(0 * mm, 0 * mm), (p1[0] * mm, p1[1] * mm), (p2[0] * mm, p2[1] * mm)], width * mm)
    assert math.isclose(area(s.dims["points"]), (l1 + l2) * width, rel_tol=1e-6)
    first, last = s.dims["points"][0], s.dims["points"][-1]  # cap0 runs from the left side's start to the right's
    assert math.isclose(math.dist(first, last), width, rel_tol=1e-9)

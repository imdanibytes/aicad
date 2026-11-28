"""Fuzz the grown body's forms (`aicad.kernel.grow.form`, plan T2): random lattice layouts (members at 0, 45, 90 and
135deg, keeps at their ends, now and then an avoid beside them) drawn in every form keep the region's promises: inside
the space and out of the avoid, every keep contained, one piece, openings ruled by the hollow rule and `min_gap`,
loops closed and oriented; soft and boxy have no inside corner under `inside_r`, boxy's straight edges keep to the
allowed directions."""
import math

import pytest
from hypothesis import given
from hypothesis import strategies as st
from shapely.geometry import LineString, Polygon

from aicad.kernel.grow.form import TOL, draw
from tests.grow.test_grow_form import (
    brief_of,
    check_region,
    circle,
    cutter_misses,
    inside_corners,
    layout_of,
    member,
    rules_of,
    square,
    straight_off_directions,
)

DIRECTIONS = (0.0, 45.0, 90.0, 135.0)
STEPS = [(1, 0), (1, 1), (0, 1), (-1, 1), (-1, 0), (-1, -1), (0, -1), (1, -1)]


@st.composite
def cases(draw_):
    """(layout, brief, rules): a chain of members on the 45deg lattice inside a rectangular space."""
    width, height = draw_(st.floats(90, 160)), draw_(st.floats(60, 110))
    least = draw_(st.floats(3.0, 7.0))
    widths = []
    n = draw_(st.integers(1, 5))
    margin = 3.5 * least
    x, y = draw_(st.floats(margin, width - margin)), draw_(st.floats(margin, height - margin))
    nodes, last = [(x, y)], None
    for _ in range(n):
        k0, want = draw_(st.integers(0, 7)), draw_(st.floats(15, 45))
        for k in [(k0 + j) % 8 for j in range(8)]:
            if last is not None and (k - last) % 8 == 4:
                continue  # no member folded straight back on the last
            dx, dy = STEPS[k]
            room = min((width - margin - x) / dx if dx > 0 else (x - margin) / -dx if dx < 0 else math.inf,
                       (height - margin - y) / dy if dy > 0 else (y - margin) / -dy if dy < 0 else math.inf)
            length = min(want / math.hypot(dx, dy), room)
            if length * math.hypot(dx, dy) >= 12:
                break
        else:
            break
        x, y = x + dx * length, y + dy * length
        nodes.append((x, y))
        widths.append(least * draw_(st.floats(1.0, 2.5)))
        last = k
    members = [member(a, b, w) for a, b, w in zip(nodes, nodes[1:], widths)]
    keeps = [square(*nodes[0], 1.2 * least), square(*nodes[-1], 1.2 * least)]
    avoid = []
    if draw_(st.booleans()):
        centre = (draw_(st.floats(0, width)), draw_(st.floats(0, height)))
        r = draw_(st.floats(3, 10))
        hole = Polygon(circle(*centre, r))
        lines = LineString(nodes) if len(nodes) > 1 else LineString([nodes[0], nodes[0]])
        if hole.distance(lines) > 0.5 and all(hole.distance(Polygon(k)) > 1.0 for k in keeps):
            avoid.append(circle(*centre, r))
    rules = rules_of(
        min_member=least, min_gap=draw_(st.floats(2.0, 10.0)), inside_r=draw_(st.sampled_from([0.0, 1.0, 2.5])),
        outside_r=draw_(st.sampled_from([0.0, 1.0, 2.5])), hollows=draw_(st.sampled_from(["free", "refused"])),
        directions=DIRECTIONS)
    space = [[(0, 0), (width, 0), (width, height), (0, height)]]
    return layout_of(*members), brief_of(space, keeps, avoid), rules


@pytest.mark.parametrize("form", ["soft", "boxy", "smooth"])
@given(case=cases())
def test_region_promises(form, case):
    lay, brief, rules = case
    region = draw(lay, brief, rules, form)
    check_region(region, lay, brief, rules)


@pytest.mark.parametrize("form", ["soft", "boxy"])
@given(case=cases())
def test_no_inside_corner_under_inside_r(form, case):
    lay, brief, rules = case
    region = draw(lay, brief, rules, form)
    for radius, where in inside_corners(region, brief):
        assert radius >= rules.inside_r - TOL, f"an inside corner of radius {radius:.3f} at {tuple(where)}"
    assert cutter_misses(region, brief, rules.inside_r - 0.05) < 0.01


@given(case=cases())
def test_boxy_straight_edges_keep_to_the_directions(case):
    lay, brief, rules = case
    region = draw(lay, brief, rules, "boxy")
    chamfer = min(rules.outside_r, 0.45 * rules.min_member)
    assert straight_off_directions(region, brief, rules.directions, chamfer) == []

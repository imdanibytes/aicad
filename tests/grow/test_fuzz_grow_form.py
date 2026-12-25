"""Fuzz the grown body's forms (`aicad.kits.grown.kernel.form`, plan T2): random lattice layouts (members at 0, 45, 90 and
135deg, keeps at their ends, now and then an avoid beside them) drawn in every form keep the region's promises: inside
the space and out of the avoid, every keep contained, one piece, openings ruled by the hollow rule and `min_gap`,
loops closed and oriented; soft and boxy have no inside corner under `inside_r`, boxy's straight edges keep to the
allowed directions. Random trusses (panels with diagonals, so closed openings; their chords now and then on the
space's edge; an avoid now and then grazing a member) keep the same promises and these: every member at least its
width at mid-span, every opening and open slot at least `min_gap` across, every load and support point in the
body; smooth has soft's openings."""
import math

import pytest
import shapely
from hypothesis import example, given
from hypothesis import strategies as st
from shapely.geometry import LineString, Polygon

from aicad.kits.grown.kernel.form import TOL, draw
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


SPACE = [[(0, 0), (90.0, 0), (90.0, 60.0), (0, 60.0)]]
# found by the fuzz profile (seed 1): an easing arc solved near parallel to its neighbour (`form._swung`), of radius
# 20813mm over 13mm, or the long way round a circle of 425mm; sampled at 0.01mm it asked numpy for 419 GiB or ran
# for hours (the full suite's hang). Each is drawn and checked in every form, here and in `test_fuzz_grow_feature`.
HUGE_ARC_CASES = [
    (layout_of(member((11.0, 11.0), (26.0, 11.0), 7.212890625), member((26.0, 11.0), (41.0, 11.0), 3.0),
               member((41.0, 11.0), (56.0, 11.0), 3.0), member((56.0, 11.0), (71.0, 11.0), 3.0)),
     brief_of(SPACE, [square(11.0, 11.0, 3.6), square(71.0, 11.0, 3.6)]),
     rules_of(min_member=3.0, min_gap=2.0, inside_r=2.5, outside_r=0.0, hollows="free", directions=DIRECTIONS)),
    (layout_of(member((19.0, 11.0), (10.5, 19.5), 3.1875), member((10.5, 19.5), (25.5, 19.5), 6.0)),
     brief_of(SPACE, [square(19.0, 11.0, 3.6), square(25.5, 19.5, 3.6)]),
     rules_of(min_member=3.0, min_gap=4.0, inside_r=0.0, outside_r=1.0, hollows="free", directions=DIRECTIONS)),
    # found by CI shard 2: `_swung` slid a neighbour arc's start 1e-12mm past its end, wrapping it around 2pi
    (layout_of(member((36.6875, 61.453125), (36.6875, 22.28515625), 13.5302734375),
               member((36.6875, 22.28515625), (22.28515625, 22.28515625), 9.55078125),
               member((22.28515625, 22.28515625), (38.97950541207614, 38.97950541207614), 12.734375)),
     brief_of([[(0, 0), (90.0, 0), (90.0, 84.0), (0, 84.0)]],
              [square(36.6875, 61.453125, 7.640625), square(38.97950541207614, 38.97950541207614, 7.640625)]),
     rules_of(min_member=6.3671875, min_gap=6.0, inside_r=2.5, outside_r=0.0, hollows="free", directions=DIRECTIONS)),
    # found by CI shard 4 (PR #40): smooth arc grazes ~0.002mm inside the 96-gon avoid polygon, within TOL (0.05mm)
    (layout_of(member((31.0, 21.0), (51.50609665440987, 41.50609665440987), 3.75),
               member((51.50609665440987, 41.50609665440987), (36.00609665440987, 41.50609665440987), 3.75),
               member((36.00609665440987, 41.50609665440987), (19.006096654409873, 41.50609665440987), 7.96875),
               member((19.006096654409873, 41.50609665440987), (19.006096654409873, 25.506096654409873), 3.75),
               member((19.006096654409873, 25.506096654409873), (19.006096654409873, 13.125), 3.75)),
     brief_of(SPACE, [square(31.0, 21.0, 4.5), square(19.006096654409873, 13.125, 4.5)], [circle(16.0, 55.0, 10.0)]),
     rules_of(min_member=3.75, min_gap=10.0, inside_r=2.5, outside_r=2.5, hollows="refused", directions=DIRECTIONS)),
]


@pytest.mark.parametrize("form", ["soft", "boxy"])
@given(case=cases())
@example(case=HUGE_ARC_CASES[0])
@example(case=HUGE_ARC_CASES[1])
@example(case=HUGE_ARC_CASES[2])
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


@st.composite
def trusses(draw_):
    """(layout, brief, rules): a truss of nx x ny panels, each with one diagonal, its outer chords on the space's
    edge or inside it, supports at two bottom nodes (in keeps), a load at a top node, now and then an avoid grazing a
    member's side."""
    nx, ny = draw_(st.integers(1, 3)), draw_(st.integers(1, 2))
    px, py = draw_(st.floats(22, 40)), draw_(st.floats(22, 40))
    least = draw_(st.floats(3.0, 5.0))
    on_edge = draw_(st.booleans())
    pad = 0.0 if on_edge else draw_(st.floats(2 * least, 12))
    x0 = y0 = pad
    node = {(i, j): (x0 + i * px, y0 + j * py) for i in range(nx + 1) for j in range(ny + 1)}
    pairs = [((i, j), (i + 1, j)) for i in range(nx) for j in range(ny + 1)]
    pairs += [((i, j), (i, j + 1)) for i in range(nx + 1) for j in range(ny)]
    for i in range(nx):
        for j in range(ny):
            pairs.append(((i, j), (i + 1, j + 1)) if draw_(st.booleans()) else ((i + 1, j), (i, j + 1)))
    members = [member(node[a], node[b], least * draw_(st.floats(1.0, 1.8)), draw_(st.floats(-3000, 3000)))
               for a, b in pairs]
    width, height = 2 * pad + nx * px, 2 * pad + ny * py
    space = [[(0, 0), (width, 0), (width, height), (0, height)]]
    left, right = node[(0, 0)], node[(nx, 0)]
    keeps = [list(Polygon(square(*q, 1.2 * least)).intersection(Polygon(space[0])).exterior.coords)[:-1]
             for q in (left, right)]
    top = node[(draw_(st.integers(0, nx)), ny)]
    avoid = []
    if draw_(st.booleans()):
        m = members[draw_(st.integers(0, len(members) - 1))]
        a, b = (complex(*m.a), complex(*m.b))
        d = (b - a) / abs(b - a)
        side = 1j * d * (1 if draw_(st.booleans()) else -1)
        r = draw_(st.floats(3, 8))
        centre = (a + b) / 2 + side * (r + m.width / 2 * draw_(st.floats(0.2, 0.9)))
        hole = Polygon(circle(centre.real, centre.imag, r))
        lines = [LineString([p.a, p.b]) for p in members]
        if (all(hole.distance(ln) > 0.2 for ln in lines) and all(hole.distance(Polygon(k)) > 1.0 for k in keeps)
                and Polygon(space[0]).buffer(-(2 * least + 1)).contains(hole)
                and hole.distance(shapely.Point(top)) > 2 * least):
            avoid.append(circle(centre.real, centre.imag, r))
    hollows = draw_(st.sampled_from(["free", "refused", "cost"]))
    rules = rules_of(min_member=least, min_gap=draw_(st.floats(2.0, 8.0)), inside_r=draw_(st.sampled_from([0.0, 1.0])),
                     outside_r=draw_(st.sampled_from([0.0, 1.0])), hollows=hollows,
                     hollow_cost=draw_(st.floats(0, 600)) if hollows == "cost" else 0.0)
    brief = brief_of(space, keeps, avoid, cases=(((top, (0.0, -1000.0)),),),
                     supports=((left, "uv"), (right, "v")))
    return layout_of(*members), brief, rules


@pytest.mark.parametrize("form", ["soft", "boxy", "smooth"])
@given(case=trusses())
def test_truss_promises(form, case):
    lay, brief, rules = case
    region = draw(lay, brief, rules, form)
    check_region(region, lay, brief, rules)


@given(case=trusses())
def test_smooth_has_soft_s_openings(case):
    lay, brief, rules = case
    assert len(draw(lay, brief, rules, "smooth").holes) == len(draw(lay, brief, rules, "soft").holes)

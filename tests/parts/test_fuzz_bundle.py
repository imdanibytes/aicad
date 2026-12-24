"""Fuzzing W2's bundles (spec §13.2, pure).

- Glenair's D is at least the largest member's d, d itself for one cable, and never shrinks as a cable joins or any
  member thickens.
- The radius: laid at the stiffest member's k·d + D/2, every member turns at R ≥ k·d + d/2 wherever it lies in the
  bundle (up to (D - d)/2 off its axis, on the inside of the turn).
- Never short: a member's lane is up to δ = (D - d)/2 off the bundle's axis; on a span two clips share, laid on the
  axis at R, it lies on the bundle's outside of a turn at R + δ. Its real lane, solved there (its ends δ out from
  each arc's centre, or shifted either way across: a member crossing the bundle), is never longer than the axis by
  more than its lane bound δ·(2 + Σθ), Σθ the axis's arcs (`clip_rules.span_lane`; the final review's Important 1:
  the old bound of 2δ was short by (π - 2)·δ on a U-turn), while the span keeps its word (W1 Decision 33)."""
import math

import pytest
from hypothesis import assume, given
from hypothesis import strategies as st

from aicad.kits.wiring import rules as cr
from aicad.kits.wiring import clip_rules as clr
from aicad.kits.wiring.path import Way, span

ods = st.lists(st.floats(2, 20), min_size=1, max_size=14)


@given(ods, st.floats(2, 20), st.integers(0, 13), st.floats(0, 5))
def test_glenairs_d_never_shrinks(ds, more, which, thicker):
    d = clr.bundle_d(ds)
    assert d >= max(ds) - 1e-9
    if len(ds) == 1:
        assert d == pytest.approx(ds[0])
    assert clr.bundle_d([*ds, more]) >= d - 1e-9
    grown = list(ds)
    grown[which % len(ds)] += thicker
    assert clr.bundle_d(grown) >= d - 1e-9


@given(st.lists(st.tuples(st.floats(3, 12), st.floats(2, 15)), min_size=2, max_size=8))
def test_every_member_turns_at_its_own_radius(members):
    D = clr.bundle_d([d for _, d in members])
    R = max(cr.free_radius(k, d, D) for k, d in members)
    for k, d in members:
        assert R - (D - d) / 2 >= cr.free_radius(k, d) - 1e-9


coords = st.floats(-200, 200)
angles = st.floats(0, 2 * math.pi)


def _word(found) -> tuple:
    from aicad.kits.wiring.path import PathArc

    return tuple(1 if p.tangent[0] * (p.centre[1] - p.start[1]) - p.tangent[1] * (p.centre[0] - p.start[0]) > 0
                 else -1 for p in found.pieces if isinstance(p, PathArc) and p.angle > 1e-3)


def _out(way: Way, arc, lane: float) -> Way:
    """`way`'s point moved `lane` out from `arc`'s centre (to the outside of the turn), its direction kept."""
    v = (way.point[0] - arc.centre[0], way.point[1] - arc.centre[1])
    n = math.hypot(*v)
    return Way((way.point[0] + lane * v[0] / n, way.point[1] + lane * v[1] / n, 0.0), way.direction)


@given(coords, coords, angles, coords, coords, angles, st.floats(5, 50), st.floats(2, 15), st.floats(0, 10),
       st.booleans(), st.floats(-1, 1), st.floats(-1, 1))
def test_a_members_lane_is_within_its_bound(ax, ay, aa, bx, by, ba, radius, d, lane, outside, sa, sb):
    """In a plane, a member of `d` in a bundle of D = d + 2·lane, its lane solved at R + lane: its ends `lane` out
    from the arcs they leave and meet (the outer lane round each turn), or each shifted across the axis by up to
    `lane` either way (`sa`, `sb`: crossing the bundle), never longer than the axis by more than its cut carries
    (`clip_rules.span_lane`, both ends in a clip the bundle shares)."""
    from aicad.kits.wiring.path import PathArc

    ua, ub = (math.cos(aa), math.sin(aa)), (math.cos(ba), math.sin(ba))
    a, b = Way((ax, ay, 0.0), (*ua, 0.0)), Way((bx, by, 0.0), (*ub, 0.0))
    axis = span(a, b, radius)
    assume(axis is not None)
    a2 = Way((ax - sa * lane * ua[1], ay + sa * lane * ua[0], 0.0), a.direction)
    b2 = Way((bx - sb * lane * ub[1], by + sb * lane * ub[0], 0.0), b.direction)
    arcs = [p for p in axis.pieces if isinstance(p, PathArc)]
    if outside and arcs:
        a2 = _out(a, arcs[0], lane) if math.dist(arcs[0].start, a.point) < 1e-6 else a2
        b2 = _out(b, arcs[-1], lane) if math.dist(arcs[-1].end, b.point) < 1e-6 else b2
    own = span(a2, b2, radius + lane)
    assume(own is not None and _word(axis) == _word(own))
    D = d + 2 * lane
    assert own.length <= axis.length + clr.span_lane(d, (D, D), D, sum(axis.turns)) + 1e-6

"""Fuzz the grown body's layout (grown bodies plan T1): over random rectangles with a hole to avoid, one or two load
cases and two pinned supports, every layout holds equilibrium to 1e-6 of the load, keeps each member in the space and
out of avoid (to the chord allowance, `SAGITTA` x the spacing, that lets a member follow a curved boundary), along an
allowed direction when the rules give some, at least `min_member` wide, and is the same on a second run. A load no
member can carry raises a ValueError naming its point. Briefs may hold a keep (a rigid block a load may sit in),
signed contacts among the supports (whose reactions must then only push), and up to three cases; one test runs
them through member adding (`DIRECT_LIMIT` lowered) and checks it against the direct optimum. `ci` profile in the
suite; `--hypothesis-profile=fuzz` for more."""
import math
from unittest import mock

import pytest
from hypothesis import assume, given
from hypothesis import strategies as st
from shapely.geometry import LineString, Point, Polygon

from aicad.core.grow_types import GrowRules
from aicad.kits.grown.grown_types import Brief2D
from aicad.kits.grown.kernel import layout as grow_layout
from aicad.kits.grown.kernel.layout import SAGITTA, layout

DIRECTIONS = (0.0, 45.0, 90.0, 135.0)


@st.composite
def briefs(draw):
    w, h = draw(st.floats(20, 80)), draw(st.floats(20, 80))
    outer = ((0.0, 0.0), (w, 0.0), (w, h), (0.0, h))
    hw, hh = draw(st.floats(0.1, 0.35)) * w, draw(st.floats(0.1, 0.35)) * h
    cu, cv = draw(st.floats(0.35, 0.65)) * w, draw(st.floats(0.35, 0.65)) * h
    u0, u1, v0, v1 = cu - hw / 2, cu + hw / 2, cv - hh / 2, cv + hh / 2
    hole = ((u0, v0), (u1, v0), (u1, v1), (u0, v1))
    domain = Polygon(outer).difference(Polygon(hole))

    def point():
        p = (draw(st.floats(0, 1)) * w, draw(st.floats(0, 1)) * h)
        assume(domain.covers(Point(p)))
        return p

    supports = ((point(), "uv"), (point(), draw(st.sampled_from(("uv", "u", "v")))))
    if draw(st.booleans()):   # a third support, a signed contact
        supports += ((point(), draw(st.sampled_from(("u+", "u-", "v+", "v-", "u+v", "uv-")))),)
    cases = []
    for _ in range(draw(st.integers(1, 3))):
        a = draw(st.floats(0, 2 * math.pi))
        f = draw(st.floats(10, 5000))
        cases.append(((point(), (f * math.cos(a), f * math.sin(a))),))
    pts = [p for p, _ in supports] + [c[0][0] for c in cases]
    assume(all(math.dist(p, q) > 1.0 for i, p in enumerate(pts) for q in pts[i + 1:]))
    keep = ()
    if draw(st.booleans()):   # a keep: a block round one of the points, clear of the hole
        cu, cv = draw(st.sampled_from(pts))
        k = draw(st.floats(0.04, 0.12)) * min(w, h)
        block = Polygon([(cu - k, cv - k), (cu + k, cv - k), (cu + k, cv + k), (cu - k, cv + k)])
        block = block.intersection(Polygon(outer))
        if block.area > 0 and block.distance(Polygon(hole)) > 0.5:
            keep = (tuple(block.exterior.coords)[:-1],)
    return Brief2D(space=(outer,), keep=keep, avoid=(hole,), cases=tuple(cases), supports=supports,
                   thickness=draw(st.floats(1, 20)), margin=draw(st.floats(1, 4)))


@st.composite
def rules(draw):
    return GrowRules(min_member=draw(st.floats(0.1, 5)), min_gap=1.0, inside_r=0.0, outside_r=0.0,
                     directions=draw(st.sampled_from((None, DIRECTIONS))),
                     sizes=draw(st.sampled_from((None, (2.0, 4.0, 8.0, 16.0, 1000.0)))),
                     tension=draw(st.floats(50, 500)), compression=draw(st.floats(50, 1000)),
                     modulus=draw(st.floats(5_000, 210_000)))


def spacing(brief):
    (w, h) = brief.space[0][2]
    return max(w, h) / 6


def lay(brief, rule):
    try:
        return layout(brief, rule, spacing=spacing(brief))
    except ValueError as e:
        assert "(" in str(e)   # names the point
        return None


def check_layout(brief, rule, out):
    """Equilibrium (members and reactions), members in the space, out of avoid and out of every keep's inside, along
    the allowed directions, at least min_member wide, on the sizes; the signed contacts' reactions only push."""
    load = max(math.hypot(*f) for case in brief.cases for _, f in case)
    assert out.residual < 1e-6 * load
    allowance = SAGITTA * spacing(brief) + 1e-6
    space = Polygon(brief.space[0]).buffer(allowance)
    hole = Polygon(brief.avoid[0]).buffer(-allowance)
    keeps = [Polygon(k).buffer(-1e-6) for k in brief.keep]
    for m in out.members:
        seg = LineString([m.a, m.b])
        assert space.covers(seg)
        assert not seg.intersects(hole)
        assert not any(k.contains(seg) for k in keeps)   # a member may start inside a keep, never lie in it
        assert m.width >= rule.min_member
        assert len(m.forces) == len(brief.cases)
        if rule.directions:
            ang = math.degrees(math.atan2(m.b[1] - m.a[1], m.b[0] - m.a[0])) % 180
            assert min(abs((ang - d + 90) % 180 - 90) for d in rule.directions) <= 1.0 + 1e-9
        if rule.sizes:
            assert m.width in rule.sizes
    assert math.isclose(out.volume, sum(math.dist(m.a, m.b) * m.width * brief.thickness for m in out.members),
                        rel_tol=1e-12)
    assert len(out.reactions) == len(brief.supports)
    for c, case in enumerate(brief.cases):
        for axis in (0, 1):
            total = sum(f[axis] for _, f in case) + sum(r[c][axis] for r in out.reactions)
            assert abs(total) < 1e-6 * load * (len(out.members) + 1)
    for (_, fixes), r in zip(brief.supports, out.reactions):   # the briefs' supports never share a point
        for axis, name in enumerate("uv"):
            if name + "+" in fixes:
                assert all(case[axis] >= -1e-6 * load for case in r)
            if name + "-" in fixes:
                assert all(case[axis] <= 1e-6 * load for case in r)
            if name not in fixes:
                assert all(case[axis] == 0.0 for case in r)


@given(briefs(), rules())
def test_layouts_hold_equilibrium_and_respect_the_brief(brief, rule):
    out = lay(brief, rule)
    if out is None:
        return
    check_layout(brief, rule, out)


@given(briefs(), st.sampled_from((None, DIRECTIONS)))
def test_member_adding_meets_the_direct_optimum(brief, directions):
    """With `DIRECT_LIMIT` lowered, every brief goes through member adding (several cases: each case's optimum
    first, then the joint one): its layout keeps every promise, and its plastic volume (sum L x the worst case's
    force / allowable, read back from the members) is the direct one's within member adding's tolerance and the
    clean-up's allowance (`DROP_COST`: both are cleaned, each within it of its optimum). The sized volume is not
    compared: where several member sets share the optimum, min_member and buckling price their small members
    differently."""
    rule = GrowRules(min_member=1e-3, min_gap=1.0, inside_r=0.0, outside_r=0.0, directions=directions,
                     modulus=1e12)
    direct = lay(brief, rule)
    if direct is None:
        return
    with mock.patch.object(grow_layout, "DIRECT_LIMIT", 30):
        adding = lay(brief, rule)
    assert adding is not None
    check_layout(brief, rule, adding)
    assert plastic(adding, rule) == pytest.approx(plastic(direct, rule),
                                                  rel=grow_layout.DROP_COST + 5 * grow_layout.ADD_TOL)


def plastic(out, rule) -> float:
    return sum(math.dist(m.a, m.b) * max(max(f, 0) / rule.tension + max(-f, 0) / rule.compression for f in m.forces)
               for m in out.members)


@given(briefs(), rules())
def test_the_same_brief_gives_the_same_layout(brief, rule):
    assert lay(brief, rule) == lay(brief, rule)


@given(briefs())
def test_a_load_pointing_off_every_allowed_direction_is_named(brief):
    """Members only along u (to the rules' 1deg): a load with a v component at a node without a support cannot be
    carried, unless a support lies close enough to its level that a chain of members within 1deg of u reaches it."""
    (p, f), = brief.cases[0]
    assume(abs(f[1]) > 1e-3 * math.hypot(*f))
    rule = GrowRules(min_member=1.0, min_gap=1.0, inside_r=0.0, outside_r=0.0, directions=(0.0,))
    one = Brief2D(space=brief.space, keep=(), avoid=brief.avoid, cases=brief.cases[:1], supports=brief.supports,
                  thickness=brief.thickness, margin=brief.margin)
    try:
        layout(one, rule, spacing=spacing(one))
    except ValueError as e:
        assert f"({p[0]:g}, {p[1]:g})" in str(e)
    else:
        (w, h) = brief.space[0][2]
        reach = 2 * (w + h) * math.tan(math.radians(1.0))
        assert any(abs(q[1] - p[1]) <= reach for q, _ in brief.supports)

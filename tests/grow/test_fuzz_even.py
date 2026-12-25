"""Fuzz evening (grown bodies spec §5c item 2, `aicad.kits.grown.kernel.even`): random cap-like arches (a random underside
between two kept columns, now and then a nodule on it; a bore avoided; a bearing load, now and then tilted, which
breaks the mirror; random tension and compression allowables) evened for a few rounds. Evening never moves the fixed
geometry (every input vertex on a keep, the avoid or the space's limit is on the output's outline, every keep whole),
returns one valid polygon inside the space, never raises the peak stress on the free edges (re-solved the same way),
and keeps a mirror-symmetric input symmetric (to 0.3% of its area). `ci` profile in the suite;
`--hypothesis-profile=fuzz` for more."""
import math

import numpy as np
from hypothesis import event, given
from hypothesis import strategies as st
from shapely.geometry import Point, Polygon
from shapely.ops import unary_union

from aicad.core.grow_types import GrowRules
from aicad.kits.grown.kernel import plane_fe as fe
from aicad.kits.grown.kernel.even import ON, evening
from tests.grow.test_even import BORE, COLUMN, arch, arch_brief, mirror

H = 2.0          # a coarse mesh: the properties hold at any size


def brief_space():
    return arch_brief().space[0]


def _depth(x: float) -> float:
    """The highest the underside may be at x: a member's width under the bore."""
    return -math.sqrt(max(BORE * BORE - x * x, 0.0)) - 7.0


@st.composite
def cases(draw):
    symmetric = draw(st.booleans())
    n = draw(st.integers(1, 3))
    xs = sorted(draw(st.lists(st.floats(-29.0, -3.0), min_size=n, max_size=n, unique=True)))
    left = [(x, draw(st.floats(-39.5, min(-31.0, _depth(x))))) for x in xs]
    if symmetric:
        right = [(-x, y) for x, y in reversed(left)]
    else:
        rx = sorted(draw(st.lists(st.floats(3.0, 29.0), min_size=n, max_size=n, unique=True)))
        right = [(x, draw(st.floats(-39.5, min(-31.0, _depth(x))))) for x in rx]
    under = left + ([(0.0, draw(st.floats(-39.5, -35.5)))] if draw(st.booleans()) else []) + right
    nodule = None
    if draw(st.booleans()):
        i = draw(st.integers(0, len(under) - 2))
        t = draw(st.floats(0.2, 0.8))
        a, b = np.asarray(under[i]), np.asarray(under[i + 1])
        nodule = (tuple(a + t * (b - a)), draw(st.floats(1.0, 3.0)))
    tension = draw(st.floats(100.0, 300.0))
    rules = GrowRules(min_member=draw(st.floats(3.0, 6.0)), min_gap=4.0, inside_r=1.0, outside_r=1.0,
                      tension=tension, compression=tension * draw(st.floats(1.0, 3.0)), modulus=110_000.0)
    tilt = 0.0 if symmetric or draw(st.booleans()) else draw(st.floats(-20.0, 20.0))
    body = arch(under, nodule).intersection(Polygon(brief_space()))
    return body, arch_brief(tilt=tilt), rules, symmetric and nodule is None


@given(cases())
def test_evening_keeps_its_promises(case):
    body, brief, rules, mirrored = case
    if not isinstance(body, Polygon) or not body.is_valid:
        return
    out = evening(body, brief, rules, h=H, max_iter=3)
    event(f"rounds kept: {out.kept}; mirrored: {mirrored}")
    p = out.polygon
    assert isinstance(p, Polygon) and p.is_valid
    # the fixed geometry stays
    fixed = unary_union([Polygon(k) for k in brief.keep] + [Polygon(a) for a in brief.avoid]).boundary.union(
        Polygon(brief.space[0]).boundary)
    on = [Point(q) for r in (body.exterior, *body.interiors) for q in r.coords if fixed.distance(Point(q)) <= ON / 2]
    assert max(p.boundary.distance(q) for q in on) < 1e-9
    for k in brief.keep:
        assert p.buffer(1e-6).contains(Polygon(k))
    assert Polygon(brief.space[0]).buffer(1e-6).contains(p)
    assert p.intersection(Polygon(brief.avoid[0])).area < 1e-9
    # the peak never rises
    before = fe.solve(body, brief, rules, h=H).peak()
    after = fe.solve(p, brief, rules, h=H).peak()
    assert after <= before * (1 + 1e-12)
    assert out.peak_after == after and out.peak_before == before
    # a symmetric brief keeps a symmetric body symmetric
    if mirrored:
        assert p.symmetric_difference(mirror(p)).area <= 0.003 * p.area
    assert all(abs(x) <= 48 + 1e-9 for x, _ in p.exterior.coords) and COLUMN < 48

"""Property-based fuzz of `mech.Linkage` and `mech.stands_ok` (the folding chair): random Grashof crank-rockers, built
at a random crank angle, solved over the crank's turn.

The oracles:

- an analytic one: a crank-rocker's rocker pin is where the coupler's circle about the crank pin meets the rocker's
  circle about its ground pin, on the side it starts on (a crank-rocker's coupler and rocker never line up, so it
  keeps to that side): the solve's `d` is that point at every angle, and every pin stays closed;
- metamorphic ones: a link's `planar` move from its build pose lands its points on its solved pose; solving an angle
  straight away and by way of others gives the same pose; the plane's origin and normal change nothing in it;
- `stands` is linear and in equilibrium: twice the loads is twice every force, and each link's forces and moments
  sum to nothing.

`ci` runs a few examples of each; the `fuzz` profile runs `FUZZ_EXAMPLES` (`AICAD_FUZZ_LINKAGE` overrides it):

    uv run pytest -q -p no:randomly tests/mech/test_fuzz_linkage.py --hypothesis-profile=fuzz
"""
import math
import os

import pytest
from hypothesis import Phase, assume, given, settings
from hypothesis import strategies as st

from aicad import Box, N, Part, deg, mm
from aicad.kits.mech.linkage import LinkageError
from aicad.kits import mech

FUZZ = settings.default.max_examples >= 1000
FUZZ_EXAMPLES = int(os.environ.get("AICAD_FUZZ_LINKAGE", "300"))


def examples(ci: int) -> settings:
    return settings(max_examples=FUZZ_EXAMPLES if FUZZ else ci, deadline=None,
                    phases=[p for p in Phase if p is not Phase.explain])


class Block(Part):
    def build(self):
        self.body = Box(10 * mm, 10 * mm, 10 * mm)


def _meet(c, b, rc, rb, side):
    """Where the circle `rc` about `c` meets the circle `rb` about `b`, on `side` (+1 or -1) of b to c."""
    dx, dy = c[0] - b[0], c[1] - b[1]
    d = math.hypot(dx, dy)
    x = (rb * rb - rc * rc + d * d) / (2 * d)
    h = math.sqrt(max(rb * rb - x * x, 0.0))
    ex, ey = dx / d, dy / d
    return (b[0] + x * ex - side * h * ey, b[1] + x * ey + side * h * ex)


@st.composite
def crank_rockers(draw):
    """`(ground, crank, coupler, rocker, start deg, side)`: a Grashof crank-rocker, the crank the shortest link with
    a 15% margin on s + l <= p + q, so the crank turns all the way round with no toggle."""
    g = draw(st.floats(100, 300))
    a = draw(st.floats(15, 0.35 * g))
    b = draw(st.floats(g * 0.6, g * 1.6))
    c = draw(st.floats(g * 0.6, g * 1.6))
    lengths = sorted((g, a, b, c))
    assume(lengths[0] == a and lengths[0] + lengths[3] <= 0.85 * (lengths[1] + lengths[2]))
    return g, a, b, c, draw(st.floats(-180, 180)), draw(st.sampled_from((1, -1)))


def _build(g, a, b, c, start, side, **kw):
    ground, crank, coupler, rocker = Block(), Block(), Block(), Block()
    A, B = (0.0, 0.0), (g, 0.0)
    C = (a * math.cos(math.radians(start)), a * math.sin(math.radians(start)))
    D = _meet(C, B, b, c, side)
    lk = mech.Linkage(ground, [mech.LinkPin("a", ground, A, crank, A), mech.LinkPin("c", crank, C, coupler, C),
                               mech.LinkPin("d", coupler, D, rocker, D), mech.LinkPin("b", rocker, B, ground, B)],
                      drive="a", range=(-170 * deg, 170 * deg), **kw)
    return lk, (ground, crank, coupler, rocker), (A, B, C, D)


@given(st.floats(-12, -6), st.sampled_from((1, -1)))
def test_a_linkage_built_a_hair_off_its_toggle_is_refused(exponent, side):
    """Its coupler and rocker in line but for `10^exponent` mm: the Jacobian's conditioning is under `SINGULAR`, where
    rounding alone turns the pins (#142: a second `SINGULAR` further down the module let these through)."""
    ground, crank, coupler, rocker = Block(), Block(), Block(), Block()
    A, B, C, D = (0.0, 0.0), (200.0, 0.0), (0.0, 50.0), (100.0, 25.0 + side * 10 ** exponent)
    with pytest.raises(LinkageError, match="toggle"):
        mech.Linkage(ground, [mech.LinkPin("a", ground, A, crank, A), mech.LinkPin("c", crank, C, coupler, C),
                              mech.LinkPin("d", coupler, D, rocker, D), mech.LinkPin("b", rocker, B, ground, B)],
                     drive="a", range=(-5 * deg, 5 * deg))


@examples(25)
@given(crank_rockers(), st.lists(st.floats(-170, 170), min_size=1, max_size=4))
def test_the_rocker_pin_is_where_the_circles_meet(four, angles):
    g, a, b, c, start, side = four
    lk, (_, crank, coupler, rocker), (A, B, C, D) = _build(*four)
    for t in angles:
        ct = lk.point(crank, C, t)
        want_c = (a * math.cos(math.radians(start + t)), a * math.sin(math.radians(start + t)))
        assert math.dist(ct, want_c) < 1e-6
        want_d = _meet(want_c, B, b, c, side)
        assert math.dist(lk.point(rocker, D, t), want_d) < 1e-5 * g
        for pin in lk.pins:
            assert math.dist(lk.point(pin.a, pin.pa, t), lk.point(pin.b, pin.pb, t)) < 1e-6


@examples(25)
@given(crank_rockers(), st.floats(-170, 170), st.floats(-170, 170), st.floats(-60, 60), st.floats(-60, 60))
def test_planar_lands_a_link_on_its_pose(four, at, angle, pu, pv):
    lk, links, _ = _build(*four, at=at * deg, normal="+x", origin=(5, -7, 11))
    for link in links[1:]:
        m = lk.planar(link, angle)
        built = lk.world(*lk.point(link, (pu, pv), at))
        rel = [p - o for p, o in zip(built, m.origin)]
        t = math.radians(m.turn)
        k = m.normal
        dot = sum(x * y for x, y in zip(k, rel))
        cross = (k[1] * rel[2] - k[2] * rel[1], k[2] * rel[0] - k[0] * rel[2], k[0] * rel[1] - k[1] * rel[0])
        turned = [rel[i] * math.cos(t) + cross[i] * math.sin(t) + k[i] * dot * (1 - math.cos(t)) for i in range(3)]
        moved = [o + r + s for o, r, s in zip(m.origin, turned, m.shift)]
        assert math.dist(moved, lk.world(*lk.point(link, (pu, pv), angle))) < 1e-6


@examples(25)
@given(crank_rockers(), st.floats(-170, 170), st.lists(st.floats(-170, 170), max_size=3))
def test_a_pose_is_the_same_however_it_is_reached(four, angle, via):
    straight, links_s, _ = _build(*four)
    winding, links_w, _ = _build(*four, normal="-y", origin=(100, 0, -50))
    for t in via:
        winding.solve(t)
    for ls, lw in zip(links_s, links_w):
        a, b = straight.pose(ls, angle), winding.pose(lw, angle)
        assert math.dist(a[:2], b[:2]) < 1e-6 and abs(a[2] - b[2]) < 1e-6


@examples(25)
@given(st.floats(200, 2000), st.floats(150, 420), st.floats(-600, 600), st.floats(0.1, 4))
def test_stands_is_linear_and_in_equilibrium(down, x, push, k):
    from aicad.kits.mech.stands import _Pose, _up

    f, r, s, kk = Block(), Block(), Block(), Block()
    pa, pb, pc, pd = (235.7, 245.7), (118.9, 460.8), (304.5, 273.6), (172.4, 446.4)
    lk = mech.Linkage(f, [mech.LinkPin("a", f, pa, r, pa), mech.LinkPin("b", f, pb, s, pb), mech.LinkPin("c", r, pc, kk, pc),
                          mech.LinkPin("d", kk, pd, s, pd)], drive="a", range=(0 * deg, 86 * deg), normal="-y")
    feet = [(f, (430.0, 0.0)), (r, (-40.0, 0.0))]
    stops = [mech.Stop(r, (420, 418), s, (0, 1))]

    def solve(scale):
        loads = [mech.Push(s, (x, 446), (0 * N, -down * scale * N)), mech.Push(f, (30, 760), (push * scale * N,
                                                                                            0 * N))]
        pose = _Pose(lk, 0.0, loads, feet, stops, _up(lk, None), None)
        got, miss = pose.solve()
        rows, rhs = pose.system()
        return got, miss, max(abs(v) for v in rhs)

    one, miss1, size = solve(1.0)
    more, miss_k, _ = solve(k)
    assert miss1 <= 1e-6 * size and miss_k <= 1e-6 * size * k
    for a, b in zip(one, more):
        assert abs(b - k * a) <= 1e-6 * max(1.0, abs(k * a)) + 1e-6 * size * k

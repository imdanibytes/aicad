"""Property-based fuzz of a slide driving a `mech.Linkage` (#34.2, W2 spec §2.6): random rockers worked by a cylinder,
its barrel on a trunnion at the origin, the pivot `D` off at a random bearing, the rocker `a` long (never near `D`, so
the eye never passes the trunnion), its eye built at a random angle about the pivot, the ram driven through a range
kept short of the two toggles (the eye in line with the rocker, nearest and farthest from the trunnion).

The oracles:

- an analytic one: at drive `s` the rod's point lies on the barrel's line (its offset square to it nil) `d0 + s` from
  the trunnion, the rod keeps its turn on the barrel, the eye stands `a` from the pivot (the rocker's length kept) and
  `d0 + s` from the trunnion, and every row of the solve closes within `TOL`;
- a metamorphic one: a pose solved straight away and by way of others is the same;
- the sweep's rate bound (`Linkage.rates`) at least the rocker's exact turn rate (dψ/dr, from the triangle of the
  trunnion, pivot and eye) over a range ending a hair short of a toggle, or the range refused as too near it.

`ci` runs a few examples of each; the `fuzz` profile runs `FUZZ_EXAMPLES` (`AICAD_FUZZ_SLIDE_DRIVE` overrides it):

    uv run pytest -q -p no:randomly tests/mech/test_w2s_fuzz_slide_drive.py --hypothesis-profile=fuzz
"""
import math
import os

from hypothesis import Phase, assume, given, settings
from hypothesis import strategies as st

from aicad import Box, Part, mm
from aicad.kits import mech
from aicad.kits.mech.linkage import TOL

FUZZ = settings.default.max_examples >= 1000
FUZZ_EXAMPLES = int(os.environ.get("AICAD_FUZZ_SLIDE_DRIVE", "300"))
MARGIN = 0.12  # of the rocker's length: the range ends this far short of each toggle


def examples(ci: int) -> settings:
    return settings(max_examples=FUZZ_EXAMPLES if FUZZ else ci, deadline=None,
                    phases=[p for p in Phase if p is not Phase.explain])


class Block(Part):
    def build(self):
        self.body = Box(10 * mm, 10 * mm, 10 * mm)


@st.composite
def rockers(draw):
    """`(D, beta, a, gamma)`: the pivot `D` from the trunnion at bearing `beta` (deg), the rocker `a` long (0.3 to 0.8
    or 1.25 to 2.5 of D), its eye at `gamma` (deg) about the pivot as built, kept clear of the toggles."""
    d = draw(st.floats(20, 600))
    k = draw(st.one_of(st.floats(0.3, 0.8), st.floats(1.25, 2.5)))
    beta, gamma = draw(st.floats(-180, 180)), draw(st.floats(-180, 180))
    a = k * d
    lo, hi = _ends(d, a)
    assume(lo < _d0(d, beta, a, gamma) < hi)
    return d, beta, a, gamma


def _ends(d: float, a: float) -> tuple:
    """The eye's reach from the trunnion, `MARGIN` of the rocker short of each toggle."""
    return abs(d - a) + MARGIN * a, d + a - MARGIN * a


def _pivot(d, beta) -> tuple:
    return d * math.cos(math.radians(beta)), d * math.sin(math.radians(beta))


def _eye(d, beta, a, gamma) -> tuple:
    c = _pivot(d, beta)
    return c[0] + a * math.cos(math.radians(gamma)), c[1] + a * math.sin(math.radians(gamma))


def _d0(d, beta, a, gamma) -> float:
    return math.hypot(*_eye(d, beta, a, gamma))


def _build(d, beta, a, gamma):
    f, barrel, rod, rocker = Block(), Block(), Block(), Block()
    c, e = _pivot(d, beta), _eye(d, beta, a, gamma)
    d0 = math.hypot(*e)
    lo, hi = _ends(d, a)
    lk = mech.Linkage(f, [mech.LinkPin("trunnion", f, (0, 0), barrel, (0, 0)),
                          mech.LinkPin("eye", rod, e, rocker, e),
                          mech.LinkPin("pivot", f, c, rocker, c)],
                      slides=[mech.LinkSlide("ram", rod, e, barrel, (0, 0), along=(e[0] / d0, e[1] / d0))],
                      drive="ram", range=((lo - d0) * mm, (hi - d0) * mm))
    return lk, (f, barrel, rod, rocker), (c, e, d0)


@examples(25)
@given(rockers(), st.lists(st.floats(0, 1), min_size=1, max_size=4))
def test_the_ram_stands_on_its_line_and_the_links_keep_their_lengths(rk, fractions):
    d, beta, a, gamma = rk
    lk, (f, barrel, rod, rocker), (c, e, d0) = _build(*rk)
    scale = max(1.0, d + a)
    for x in fractions:
        s = lk.lo + (lk.hi - lk.lo) * x
        poses = lk.solve(s)
        q = [v for k in lk.links if k is not f for v in poses[id(k)]]
        assert max(abs(r) for r in lk._residual(q, round(s, 9), lk._offset)) < TOL
        assert abs(lk.travel("ram", s) - (d0 + s)) < 1e-6 * scale
        eye = lk.point(rod, e, s)
        u, v, turn = lk.pose(barrel, s)
        line = (math.cos(math.radians(turn)) * e[0] - math.sin(math.radians(turn)) * e[1],
                math.sin(math.radians(turn)) * e[0] + math.cos(math.radians(turn)) * e[1])
        assert abs(eye[0] * line[1] - eye[1] * line[0]) / d0 < 1e-6 * scale  # on the barrel's line
        assert abs(lk.pose(rod, s)[2] - turn) < 1e-6  # the rod keeps its turn on the barrel
        assert abs(math.hypot(*eye) - (d0 + s)) < 1e-6 * scale
        assert abs(math.dist(lk.point(rocker, e, s), c) - a) < 1e-6 * scale  # the rocker's length kept
        assert math.dist(lk.point(rocker, e, s), eye) < 1e-6 * scale


@examples(25)
@given(rockers(), st.floats(0, 1), st.lists(st.floats(0, 1), max_size=3))
def test_a_pose_is_the_same_however_it_is_reached(rk, x, via):
    straight, links_s, _ = _build(*rk)
    winding, links_w, _ = _build(*rk)
    for y in via:
        winding.solve(winding.lo + (winding.hi - winding.lo) * y)
    s = straight.lo + (straight.hi - straight.lo) * x
    scale = max(1.0, rk[0] + rk[2])
    for ls, lw in zip(links_s, links_w):
        p, q = straight.pose(ls, s), winding.pose(lw, s)
        assert math.dist(p[:2], q[:2]) < 1e-6 * scale and abs(p[2] - q[2]) < 1e-6


def _rocker_rate(d: float, a: float, r: float) -> float:
    """The rocker's exact turn per mm of ram (rad/mm) with the eye `r` from the trunnion: the angle ψ at the pivot
    between the trunnion and the eye has cos ψ = (D² + a² - r²) / 2Da, so dψ/dr = r / (D a sin ψ)."""
    c = (d * d + a * a - r * r) / (2 * d * a)
    return r / (d * a * math.sqrt(max(0.0, 1 - c * c)))


@examples(25)
@given(rockers(), st.floats(1, 5), st.booleans(), st.lists(st.floats(0, 1), min_size=1, max_size=6))
def test_the_rate_bound_holds_up_to_a_dead_centre(rk, digits, far, fractions):
    """`Linkage.rates` (the certified sweep's bisection bound) is at least the rocker's exact turn rate everywhere in a
    range that ends `10^-digits` of the rocker short of a toggle (the eye in line with the rocker), or refuses the range
    as too near it: a chord read 64 times across the range alone fell 6x short at 99.99 of a 100mm dead centre."""
    d, beta, a, gamma = rk
    lk, (f, barrel, rod, rocker), (c, e, d0) = _build(*rk)
    lo, hi = _ends(d, a)
    near = 10 ** -digits * a
    end = (d + a - near) if far else (abs(d - a) + near)  # the toggle at the far or the near end of the ram
    rng = ((lo - d0) * mm, (end - d0) * mm) if far else ((end - d0) * mm, (hi - d0) * mm)
    lk = mech.Linkage(lk.ground, lk.pins, slides=lk.slides, drive="ram", range=rng)
    try:
        w = lk.rates()[id(rocker)][0] / (lk.hi - lk.lo)  # rad per mm
    except mech.LinkageError as err:
        assert "too near a toggle" in str(err), err
        return
    for x in (0.0, 1.0, *fractions):
        s = lk.lo + (lk.hi - lk.lo) * x
        assert w >= _rocker_rate(d, a, d0 + s) * (1 - 1e-9), (s, w, _rocker_rate(d, a, d0 + s))

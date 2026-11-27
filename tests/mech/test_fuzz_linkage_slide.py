"""Property-based fuzz of `mech.LinkSlide` in `mech.Linkage` (the engine's slider-cranks): random cranks, rods and
bore offsets, the crank driven up to two turns either way.

The oracles:

- an analytic one: the piston pin stands at x = r cos(t) + sqrt(l^2 - (r sin(t) - e)^2) along the bore, the line
  v = e (a rod longer than crank plus offset with a margin never stands square to the bore, so the crank turns all
  the way round with no toggle, at the dead centres too), the piston never turns, and every pin and the slide stay
  closed within `TOL` scaled;
- a metamorphic one: a pose solved straight away and by way of others is the same, and a turn of the crank later
  is the same pose again.

`ci` runs a few examples of each; the `fuzz` profile runs `FUZZ_EXAMPLES` (`AICAD_FUZZ_LINKAGE_SLIDE` overrides it):

    uv run pytest -q -p no:randomly tests/mech/test_fuzz_linkage_slide.py --hypothesis-profile=fuzz
"""
import math
import os

from hypothesis import Phase, given, settings
from hypothesis import strategies as st

from aicad import Box, Part, deg, mm
from aicad.kits import mech
from aicad.kits.mech.linkage import TOL

FUZZ = settings.default.max_examples >= 1000
FUZZ_EXAMPLES = int(os.environ.get("AICAD_FUZZ_LINKAGE_SLIDE", "300"))


def examples(ci: int) -> settings:
    return settings(max_examples=FUZZ_EXAMPLES if FUZZ else ci, deadline=None,
                    phases=[p for p in Phase if p is not Phase.explain])


class Block(Part):
    def build(self):
        self.body = Box(10 * mm, 10 * mm, 10 * mm)


@st.composite
def slider_cranks(draw):
    """`(r, l, e, at)`: a crank `r`, a rod `l` longer than r + |e| by at least 15% of r, a bore offset `e`, the
    crank built at `at` deg (its frame turned there at drive 0)."""
    r = draw(st.floats(5, 200))
    e = draw(st.floats(-0.8, 0.8)) * r
    l = r + abs(e) + draw(st.floats(0.15, 6)) * r
    return r, l, e, draw(st.floats(-180, 180))


def x_closed(r, l, e, theta) -> float:
    t = math.radians(theta)
    return r * math.cos(t) + math.sqrt(l * l - (r * math.sin(t) - e) ** 2)


def _build(r, l, e, at):
    """The slider-crank with the crank's frame built at `at`: the crank pin at (r, 0) of its own frame, so drive t
    puts it at angle at + t."""
    g, crank, rod, piston = Block(), Block(), Block(), Block()
    x0 = x_closed(r, l, e, at)
    c = (r * math.cos(math.radians(at)), r * math.sin(math.radians(at)))
    lk = mech.Linkage(g, [mech.LinkPin("main", g, (0, 0), crank, (0, 0)),
                          mech.LinkPin("big end", crank, (r, 0), rod, (0, 0)),
                          mech.LinkPin("gudgeon", rod, (x0 - c[0], e - c[1]), piston, (0, 0))],
                      slides=[mech.LinkSlide("bore", piston, (0, 0), g, (0, e), along=(1, 0))],
                      drive="main", range=(-720 * deg, 720 * deg),
                      guess={crank: (0, 0, at * deg), rod: (c[0], c[1], 0 * deg), piston: (x0, e, 0 * deg)})
    return lk, (g, crank, rod, piston)


@examples(25)
@given(slider_cranks(), st.lists(st.floats(-720, 720), min_size=1, max_size=4))
def test_the_piston_is_where_the_closed_form_puts_it(sc, angles):
    r, l, e, at = sc
    lk, (g, crank, rod, piston) = _build(*sc)
    scale = max(1.0, l)
    for t in angles:
        poses = lk.solve(t)
        q = [c for k in lk.links if k is not g for c in poses[id(k)]]
        # the solve keys a pose by its angle to 1e-9deg: its closure is read there
        assert max(abs(x) for x in lk._residual(q, round(t, 9), lk._offset)) < TOL
        assert abs(lk.travel("bore", t) - x_closed(r, l, e, at + t)) < 1e-6 * scale
        u, v, turn = lk.pose(piston, t)
        assert abs(v - e) < 1e-6 * scale and abs(turn) < 1e-6


@examples(25)
@given(slider_cranks(), st.floats(-360, 360), st.lists(st.floats(-720, 720), max_size=3))
def test_a_pose_is_the_same_however_it_is_reached_and_a_turn_later(sc, angle, via):
    straight, links_s = _build(*sc)
    winding, links_w = _build(*sc)
    for t in via:
        winding.solve(t)
    for ls, lw in zip(links_s, links_w):
        a, b = straight.pose(ls, angle), winding.pose(lw, angle)
        assert math.dist(a[:2], b[:2]) < 1e-6 * max(1.0, sc[1]) and abs(a[2] - b[2]) < 1e-6
        later = straight.pose(ls, angle + 360)
        turned = 360 if ls is links_s[1] else 0  # the crank has turned once more; the rest stand as they did
        assert math.dist(a[:2], later[:2]) < 1e-6 * max(1.0, sc[1]) and abs(later[2] - a[2] - turned) < 1e-6

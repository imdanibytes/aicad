"""Fuzz flanged sections (grown bodies spec §5d, `aicad.kits.grown.kernel.flange`):

- a random region (a plate with notches and an opening) with random keeps, at a random rim: the pockets lie inside
  it, at least the rim from every edge, off every keep, their corners rounded to the pockets' radius;
- moving, turning or mirroring the region and its keeps moves, turns or mirrors the pockets (equivariance), and a
  mirror-symmetric region has mirror-symmetric pockets;
- the flanged body is never heavier than the flat one, and as heavy where the web is the full thickness;
- a random I-section cantilever's edge stress at mid-span is beam theory's M c / I within 5%.

`ci` profile in the suite; `--hypothesis-profile=fuzz` for more."""
import math

import numpy as np
import pytest
from hypothesis import given
from hypothesis import strategies as st
from shapely import affinity
from shapely.geometry import Polygon, box
from shapely.ops import unary_union

from aicad.core.grow_types import GrowRules
from aicad.kits.grown.grown_types import Brief2D, Flanged
from aicad.kits.grown.kernel import flange

RULES = GrowRules(min_member=3.0, min_gap=3.0, inside_r=1.5, outside_r=1.0, tension=250.0, compression=250.0,
                  modulus=200_000.0)


def rect(u0, v0, u1, v1):
    return ((u0, v0), (u1, v0), (u1, v1), (u0, v1))


@st.composite
def plates(draw, symmetric=False):
    """`(region, keeps)`: a plate up to 200 x 80 with notches cut from its top edge, an opening, and keeps at its
    ends; `symmetric` mirrors every feature about u = 0."""
    w, h = draw(st.floats(60, 200)), draw(st.floats(25, 80))
    cuts = []
    for _ in range(draw(st.integers(0, 2))):
        u, cw, ch = draw(st.floats(-w / 2 + 15, w / 2 - 15)), draw(st.floats(5, 20)), draw(st.floats(3, h / 3))
        cuts.append(box(u - cw / 2, h / 2 - ch, u + cw / 2, h / 2 + 1))
    if draw(st.booleans()):
        r = draw(st.floats(3, h / 5))
        u = 0.0 if symmetric else draw(st.floats(-w / 4, w / 4))
        cuts.append(Polygon([(u + r * math.cos(t), r * math.sin(t)) for t in np.linspace(0, 2 * math.pi, 96,
                                                                                         endpoint=False)]))
    if symmetric:
        cuts += [affinity.scale(c, -1, 1, origin=(0, 0)) for c in cuts]
    region = box(-w / 2, -h / 2, w / 2, h / 2).difference(unary_union(cuts)) if cuts else box(-w / 2, -h / 2, w / 2,
                                                                                               h / 2)
    k = draw(st.floats(8, 20))
    keeps = (rect(-w / 2, -h / 2, -w / 2 + k, h / 2 - h / 3), rect(w / 2 - k, -h / 2, w / 2, h / 2 - h / 3))
    if not isinstance(region, Polygon):
        region = max(region.geoms, key=lambda p: p.area)
    return region, keeps


def brief_of(keeps, t=20.0) -> Brief2D:
    return Brief2D(space=(), keep=tuple(keeps), avoid=(), cases=(), supports=(), thickness=t)


rims = st.floats(3.0, 10.0)


@given(plates(), rims)
def test_the_pockets_keep_their_rims_and_keeps(plate, rim):
    region, keeps = plate
    pocket = flange.pockets(region, brief_of(keeps), RULES, Flanged(4.0, rim))
    if pocket.is_empty:
        return
    assert region.buffer(1e-6).contains(pocket)
    assert region.boundary.distance(pocket) >= rim - 1e-3
    for k in keeps:
        assert Polygon(k).intersection(pocket).area <= 1e-6 * pocket.area
    r = flange.radius(RULES, brief_of(keeps), Flanged(4.0, rim))
    assert pocket.buffer(-r, quad_segs=64).buffer(r, quad_segs=64).symmetric_difference(pocket).area <= \
        2e-3 * pocket.area


def _mapped(g, angle, shift, mirror):
    if mirror:
        g = affinity.scale(g, -1, 1, origin=(0, 0))
    return affinity.translate(affinity.rotate(g, angle, origin=(0, 0)), *shift)


@given(plates(), rims, st.floats(-180, 180), st.tuples(st.floats(-100, 100), st.floats(-100, 100)), st.booleans())
def test_the_pockets_move_turn_and_mirror_with_the_region(plate, rim, angle, shift, mirror):
    region, keeps = plate
    f = Flanged(4.0, rim)
    pocket = flange.pockets(region, brief_of(keeps), RULES, f)
    moved = [tuple(_mapped(Polygon(k), angle, shift, mirror).exterior.coords)[:-1] for k in keeps]
    there = flange.pockets(_mapped(region, angle, shift, mirror), brief_of(moved), RULES, f)
    if pocket.is_empty:
        assert there.area <= 1e-3 * region.area
        return
    assert _mapped(pocket, angle, shift, mirror).symmetric_difference(there).area <= 2e-3 * pocket.area


@given(plates(symmetric=True), rims)
def test_a_symmetric_region_has_symmetric_pockets(plate, rim):
    region, keeps = plate
    pocket = flange.pockets(region, brief_of(keeps), RULES, Flanged(4.0, rim))
    if pocket.is_empty:
        return
    assert affinity.scale(pocket, -1, 1, origin=(0, 0)).symmetric_difference(pocket).area <= 2e-3 * pocket.area


@given(plates(), rims, st.floats(3.0, 16.0))
def test_a_flanged_body_is_never_heavier_than_the_flat_one(plate, rim, web):
    region, keeps = plate
    brief = brief_of(keeps)
    pocket = flange.pockets(region, brief, RULES, Flanged(web, rim))
    flat = region.area * brief.thickness
    assert flange.volume(region, pocket, brief, Flanged(web, rim)) <= flat + 1e-6
    assert flange.volume(region, pocket, brief, Flanged(brief.thickness, rim)) == pytest.approx(flat)


@given(st.floats(150, 400), st.floats(25, 60), st.floats(8, 30), st.floats(0.15, 0.6), st.floats(0.08, 0.25))
def test_an_i_section_cantilever_reads_beam_theory(length, depth, t, web_frac, rim_frac):
    web, rim = max(1.0, web_frac * t), rim_frac * depth
    f = Flanged(web, rim)
    brief = Brief2D(space=(rect(0, -depth / 2, length, depth / 2),),
                    keep=(rect(0, -depth / 2, 10, depth / 2), rect(length - 10, -depth / 2, length, depth / 2)),
                    avoid=(), cases=((((length - 5, 0.0), (0.0, -1000.0)),),),
                    supports=(((5.0, -depth / 3), "uv"), ((5.0, depth / 3), "uv")), thickness=t)
    region = box(0, -depth / 2, length, depth / 2)
    if flange.pockets(region, brief, RULES, f).is_empty:
        return
    sol = flange.solve(region, brief, RULES, f)
    x0 = length / 2
    inertia = (t * depth ** 3 - (t - web) * (depth - 2 * rim) ** 3) / 12
    beam = 1000.0 * (length - 5 - x0) * (depth / 2) / inertia
    e = sol.edges[0]
    for v, sign in ((depth / 2, 1), (-depth / 2, -1)):
        k = int(np.argmin(np.hypot(e.points[:, 0] - x0, e.points[:, 1] - v)))
        assert e.sigma[0][k] == pytest.approx(sign * beam, rel=0.05)

"""Even stress on the outline (grown bodies spec §5c item 2, `aicad.kits.grown.kernel.even`): a cap-like arch between two
rigid columns under a downward bearing load, drawn with a kinked underside and an artificial nodule on one side, is
evened: the nodule recedes, the kinks fill, the stress along the underside comes within +-10% of its mean, the peak
falls, the bore, the columns and the space's limit stay where they were, and the arch stays mirror-symmetric."""
import math

import numpy as np
import pytest
from shapely.geometry import Point, Polygon
from shapely.ops import unary_union

from aicad.core.grow_types import GrowRules
from aicad.kits.grown.grown_types import Brief2D
from aicad.kits.grown.kernel import plane_fe as fe
from aicad.kits.grown.kernel.even import ON, even, evening

IRON = GrowRules(min_member=6.0, min_gap=6.0, inside_r=3.0, outside_r=3.0, tension=250.0, compression=800.0,
                 modulus=110_000.0)
BORE = 28.0
COLUMN = 32.0          # the columns' inner faces at u = +-COLUMN, their feet at v = -30


def rect(u0, v0, u1, v1):
    return ((u0, v0), (u1, v0), (u1, v1), (u0, v1))


def circle(r, n):
    return tuple((r * math.cos(2 * math.pi * k / n), r * math.sin(2 * math.pi * k / n)) for k in range(n))


def arch_brief(total=20300.0, tilt=0.0, rules_sym=True) -> Brief2D:
    """A 96 x 40 space under a joint face, a R28 bore avoided, two 16 wide columns kept (each bolted at its top,
    "uv"), and a bearing's load spread cosine-wise over the bore's lower half (13 points), downward (turned by
    `tilt` degrees: a tilt breaks the mirror)."""
    phis = [math.radians(-90 + 15 * k) for k in range(13)]
    k = total / sum(math.cos(p) ** 2 for p in phis)
    c, s = math.cos(math.radians(tilt)), math.sin(math.radians(tilt))
    loads = []
    for p in phis:
        f = (k * math.cos(p) * math.sin(p), -k * math.cos(p) ** 2)
        loads.append(((BORE * math.sin(p), -BORE * math.cos(p)), (c * f[0] - s * f[1], s * f[0] + c * f[1])))
    return Brief2D(space=(rect(-48, -40, 48, 0),), keep=(rect(-48, -30, -COLUMN, 0), rect(COLUMN, -30, 48, 0)),
                   avoid=(circle(BORE, 192),), cases=(tuple(loads),),
                   supports=(((-40, -2), "uv"), ((40, -2), "uv")), thickness=20.0, margin=3.0)


def arch(underside, nodule=None) -> Polygon:
    """The section: the columns and the arch under the bore down to `underside` (points from the left column's foot
    to the right's), with a round `nodule` ((u, v), r) added."""
    lower = Polygon([(-COLUMN, 0), (-COLUMN, -30), *underside, (COLUMN, -30), (COLUMN, 0)])
    parts = [Polygon(rect(-48, -30, -COLUMN, 0)), Polygon(rect(COLUMN, -30, 48, 0)), lower]
    if nodule:
        parts.append(Point(nodule[0]).buffer(nodule[1], quad_segs=32))
    return unary_union(parts).difference(Polygon(circle(BORE, 192)))


KINKED = [(-14.0, -37.0), (14.0, -37.0)]
NODULE = ((-23.0, -33.5), 3.0)


def underside_samples(sol, h):
    """The free edge samples on the underside (below the bore's lowest point less a little), clear of the columns'
    feet by three edge sizes."""
    e = sol.edges[0]
    on = e.free & (e.points[:, 1] < -BORE - 0.5) & (np.abs(e.points[:, 0]) < COLUMN - 3 * h)
    return e.points[on], e.utilisation[0][on]


def mirror(p: Polygon) -> Polygon:
    return Polygon([(-x, y) for x, y in p.exterior.coords], [[(-x, y) for x, y in r.coords] for r in p.interiors])


@pytest.fixture(scope="module")
def evened():
    brief = arch_brief()
    body = arch(KINKED, NODULE)
    return body, brief, evening(body, brief, IRON)


def test_the_arch_is_evened(evened):
    """The underside's stress within +-10% of its mean after (it is 2x its mean at a kink before); the peak falls."""
    body, brief, out = evened
    h = fe.default_h(body)
    _, before = underside_samples(fe.solve(body, brief, IRON, h=h), h)
    sol = fe.solve(out.polygon, brief, IRON, h=h)
    pts, after = underside_samples(sol, h)
    assert len(pts) > 40
    assert before.max() / before.mean() > 1.3 or before.min() / before.mean() < 0.7
    assert np.abs(after / after.mean() - 1).max() <= 0.10
    assert out.peak_after < 0.8 * out.peak_before
    assert sol.peak() == pytest.approx(out.peak_after, rel=1e-12)
    assert out.unevenness_after < 0.2 * out.unevenness_before


def test_the_nodule_recedes_and_the_kinks_fill(evened):
    """The nodule's tip is well outside the evened body, and the underside is one smooth sag: its height falls to a
    single lowest point and rises again (no bump), with no turn sharper than a few degrees between samples."""
    body, _, out = evened
    tip = Point(NODULE[0][0], NODULE[0][1] - NODULE[1])
    assert body.distance(tip) < 1e-6                      # the tip is on the input body
    assert out.polygon.distance(tip) > 1.0
    ring = np.asarray(out.polygon.exterior.coords)[:-1]
    under = ring[(ring[:, 1] < -BORE - 0.5) & (np.abs(ring[:, 0]) < COLUMN - 4)]
    under = under[np.argsort(under[:, 0])]
    dy = np.diff(under[:, 1])
    sign = np.sign(dy[np.abs(dy) > 1e-6])
    assert np.count_nonzero(np.diff(sign)) == 1          # down, then up: one lowest point
    t = np.diff(under, axis=0)
    ang = np.degrees(np.abs(np.diff(np.unwrap(np.arctan2(t[:, 1], t[:, 0])))))
    assert ang.max() < 8.0


def test_the_fixed_geometry_stays(evened):
    """The bore, the columns and the space's limit are where they were: each input vertex on them is a point of the
    evened outline, and the columns are whole."""
    body, brief, out = evened
    fixed = unary_union([Polygon(k) for k in brief.keep] + [Polygon(a) for a in brief.avoid]).boundary.union(
        Polygon(brief.space[0]).boundary)
    pts = [Point(p) for r in (body.exterior, *body.interiors) for p in r.coords]
    on = [p for p in pts if fixed.distance(p) <= ON / 2]
    assert len(on) > 100
    assert max(out.polygon.boundary.distance(p) for p in on) < 1e-9
    for k in brief.keep:
        assert out.polygon.buffer(1e-6).contains(Polygon(k))
    assert out.polygon.is_valid


def test_the_arch_stays_symmetric(evened):
    """The input's nodule is on one side only; the brief is mirror-symmetric, so the evened arch is (to 0.2% of its
    area)."""
    body, _, out = evened
    p = out.polygon
    assert p.symmetric_difference(mirror(p)).area < 0.002 * p.area
    assert body.symmetric_difference(mirror(body)).area > 0.01 * body.area


def test_evening_is_deterministic(evened):
    body, brief, out = evened
    again = even(body, brief, IRON, max_iter=out.rounds)
    assert again.equals_exact(out.polygon, 0.0)


def test_a_section_with_no_free_edge_is_returned_as_it_is():
    """A section whose every edge is the space's limit, a keep or an avoid has nothing to even."""
    brief = arch_brief()
    body = Polygon(rect(-48, -40, 48, 0)).difference(Polygon(circle(BORE, 192)))
    out = evening(body, brief, IRON)
    assert out.polygon.equals_exact(fe.as_region(body), 0.0)
    assert out.kept == 0

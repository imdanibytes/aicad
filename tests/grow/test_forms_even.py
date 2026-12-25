"""The forms drawn from the evened outline (grown bodies spec §5c item 3) and holes as interfaces (§5b item 4),
`aicad.kits.grown.kernel.forms_even` and `grown_ok`'s plane-stress read (`aicad.kits.grown.kernel.check_plane`).

- A stated hole's bore and ring come out as exact circles through every form, evened or not: its bore one loop of
  arcs on the hole's circle, its ring whole round it, read round and at its wall.
- A mirror-symmetric brief (the cap-like arch of `test_even`) gives a mirror-symmetric body through every form.
- The engine's main bearing cap (its brief as grown, 50 deep): its evened soft body has every loaded free edge's
  stress concentration at most 1.3 and its solved stress within the margin the brief asks, where the body drawn
  without evening has neither.
- Soft from the evened outline is tangent-continuous lines and arcs on its free runs."""
import dataclasses
import math

import numpy as np
import pytest
from shapely.geometry import Point, Polygon

from aicad.core.grow_types import GrowRules
from aicad.kits.grown.grown_types import Brief2D
from aicad.kits.grown.kernel import check_plane, form
from aicad.kits.grown.kernel.draft_outline import _ends
from aicad.kits.grown.kernel.layout import layout
from tests.grow.test_even import IRON, arch_brief

FORMS = ("soft", "boxy", "smooth")
STEEL = GrowRules(min_member=3.0, min_gap=3.0, inside_r=1.5, outside_r=1.0, tension=250.0, compression=250.0,
                  modulus=200_000.0)
HOLE = ((50.0, 0.0), 5.0, 8.0)   # centre, bore radius, ring's outer radius
GREY = GrowRules(min_member=4.0, min_gap=4.0, inside_r=3.0, outside_r=1.5, tension=165.0, compression=554.4,
                 modulus=103_000.0)
# the engine's main cap's bearing load (examples/engine: main 3 at its worst crank angle), spread cosine-wise over the
# bore's lower half at r27: (point, force)
CAP_LOADS = (((-26.59, -4.689), (-1287.468, -227.015)), ((-23.383, -13.5), (-3259.983, -1882.152)),
             ((-17.355, -20.683), (-3707.116, -4417.969)), ((-9.235, -25.372), (-2419.648, -6647.929)),
             ((0.0, -27.0), (0.0, -7528.609)), ((9.235, -25.372), (2419.648, -6647.929)),
             ((17.355, -20.683), (3707.116, -4417.969)), ((23.383, -13.5), (3259.983, -1882.152)),
             ((26.59, -4.689), (1287.468, -227.015)))


def rect(u0, v0, u1, v1):
    return ((u0, v0), (u1, v0), (u1, v1), (u0, v1))


def circle(c, r, n=96):
    return tuple((c[0] + r * math.cos(2 * math.pi * k / n), c[1] + r * math.sin(2 * math.pi * k / n))
                 for k in range(n))


def ring(c, r_in, r_out, n=96):
    """A whole ring as one loop: its outer circle counter-clockwise, then its inner one back (joined at +u)."""
    outer = [(c[0] + r_out * math.cos(2 * math.pi * k / n), c[1] + r_out * math.sin(2 * math.pi * k / n))
             for k in range(n + 1)]
    inner = [(c[0] + r_in * math.cos(2 * math.pi * k / n), c[1] + r_in * math.sin(2 * math.pi * k / n))
             for k in range(n, -1, -1)]
    return tuple(outer + inner)


def holed_brief() -> Brief2D:
    """A 100 x 40 plate held by a boss at its left end, a pad at its right end loaded down and along, and a stated
    hole half way (a whole ring kept, its bore avoided)."""
    c, rb, ro = HOLE
    return Brief2D(space=(rect(0, -20, 100, 20),), keep=(rect(0, -20, 10, 20), rect(88, -6, 100, 6), ring(c, rb, ro)),
                   avoid=(circle(c, rb),), cases=((((94.0, 0.0), (300.0, -1500.0)),),),
                   supports=(((5.0, -15.0), "uv"), ((5.0, 15.0), "uv")), thickness=10.0, margin=2.0, holes=(HOLE,))


def main_cap_brief() -> Brief2D:
    """The engine's main bearing cap as grown: a 96 x 50 space under the joint face, the R26 bore avoided, two
    19.5 wide bolt columns kept, sitting in the block's register (its floor and sides one-sided, the joint face
    clamped down), the bearing's load on the bore."""
    supports = (((38.0, -50.0), "v+"), ((-38.0, -50.0), "v+"), ((48.0, -25.0), "u-"), ((-48.0, -25.0), "u+"),
                ((28.5, 0.0), "v-"), ((48.0, 0.0), "v-"), ((-28.5, 0.0), "v-"), ((-48.0, 0.0), "v-"))
    return Brief2D(space=(rect(-48, -50, 48, 0),), keep=(rect(28.5, -50, 48, 0), rect(-48, -50, -28.5, 0)),
                   avoid=(circle((0.0, 0.0), 26.0, 360),), cases=(CAP_LOADS,), supports=supports, thickness=20.0,
                   margin=3.0)


@pytest.fixture(scope="module")
def main_cap():
    brief = main_cap_brief()
    return brief, layout(brief, GREY)


@pytest.fixture(scope="module")
def holed():
    brief = holed_brief()
    return brief, layout(brief, STEEL)


@pytest.fixture(scope="module")
def cap():
    brief = arch_brief()
    return brief, layout(brief, IRON)


@pytest.mark.parametrize("even", (False, True))
@pytest.mark.parametrize("name", FORMS)
def test_a_stated_hole_stays_a_round_hole(holed, name, even):
    brief, lay = holed
    region = form.draw(lay, brief, STEEL, name, even=even)
    (c, rb, ro) = HOLE
    bores = [loop for loop in region.holes
             if all(s[0] == "arc" and math.dist(s[3], c) < 1e-12 for s in loop.segments)
             and all(abs(math.dist(s[1], c) - rb) < 1e-9 and abs(math.dist(s[2], c) - rb) < 1e-9
                     for s in loop.segments)]
    assert len(bores) == 1, [[s[0] for s in loop.segments] for loop in region.holes]
    drawn = form.region_polygon(region, 0.02)
    annulus = Point(c).buffer(ro - 0.02, quad_segs=64).difference(Point(c).buffer(rb + 0.02, quad_segs=64))
    assert drawn.contains(annulus)
    read = check_plane.read(drawn, brief, STEEL)
    [hole] = read.holes
    assert hole.roundness <= check_plane.ROUND
    assert hole.measured >= ro - rb - check_plane.WALL_TOL


@pytest.mark.parametrize("name", FORMS)
def test_a_symmetric_brief_gives_a_symmetric_body_through_every_form(cap, name):
    brief, lay = cap
    region = form.draw(lay, brief, IRON, name)
    drawn = form.region_polygon(region, 0.02)
    error, broken = check_plane.symmetry_error(drawn, brief, IRON)
    assert error <= check_plane.SYMMETRY, (error, broken)
    mirrored = Polygon([(-x, y) for x, y in drawn.exterior.coords],
                       [[(-x, y) for x, y in r.coords] for r in drawn.interiors])
    assert mirrored.symmetric_difference(drawn).area <= 0.005 * drawn.area


def test_the_evened_main_cap_has_no_edge_concentration_over_1_3(main_cap):
    brief, lay = main_cap
    read = check_plane.read(form.region_polygon(form.draw(lay, brief, GREY, "soft"), 0.05), brief, GREY)
    judged = [e for e in read.edges if e.judged]
    assert judged
    assert max(e.kt for e in judged) <= GREY.edge_kt, [(e.at, round(e.kt, 3)) for e in judged]
    assert read.margin >= brief.margin, read.margin
    assert not check_plane.failures(read, brief, GREY)
    plain = check_plane.read(form.region_polygon(form.draw(lay, brief, GREY, "soft", even=False), 0.05), brief, GREY)
    fails = check_plane.failures(plain, brief, GREY)
    assert any("margin" in f for f in fails) and any("concentrates" in f for f in fails), fails


def test_soft_from_the_evened_outline_is_tangent_continuous(cap):
    """Every join between two segments not on the brief's own outline (the space, an avoid or a keep) turns under
    a degree: lines and arcs meet tangent."""
    brief, lay = cap
    region = form.draw(lay, brief, IRON, "soft")
    fixed = form._allowed(brief).boundary.union(Polygon(brief.keep[0]).exterior).union(Polygon(brief.keep[1]).exterior)
    assert all(s[0] in ("line", "arc") for loop in region.outer for s in loop.segments)
    kinks = []
    for loop in (*region.outer, *region.holes):
        segs = loop.segments
        for a, b in zip(segs, segs[1:] + segs[:1]):
            p = np.asarray(a[2])
            if fixed.distance(Point(p)) <= 0.05:
                continue
            ta, tb = _ends(a)[3], _ends(b)[2]
            turn = math.degrees(math.atan2(ta[0] * tb[1] - ta[1] * tb[0], float(ta @ tb)))
            if abs(turn) > 1.0:
                kinks.append((tuple(np.round(p, 2)), round(turn, 2)))
    assert not kinks, kinks


def test_the_evened_main_cap_draws_the_same_under_another_machines_last_bits(main_cap, monkeypatch):
    """#64: the evened outline's last bits move with the platform's BLAS (the solve's), about 1e-12mm; the soft body
    drawn from it must move by as little, not by a micron (the booleans' crumbs, two vertices 1e-5mm apart whose edge
    the noise turns, swung the fit's points by 1e-3mm and the cap's read web buckling by 8e-5 on GitHub's runners)."""
    from aicad.kits.grown.kernel import even as grow_even

    brief, lay = main_cap
    exact = form.draw(lay, brief, GREY, "soft")
    evening = grow_even.evening
    rng = np.random.default_rng(64)

    def shaken(*args, **kwargs):
        got = evening(*args, **kwargs)
        p = got.polygon

        def jog(ring):
            pts = np.asarray(ring.coords)
            moved = pts + rng.uniform(-1e-12, 1e-12, pts.shape)
            moved[-1] = moved[0]
            return moved

        return dataclasses.replace(got, polygon=Polygon(jog(p.exterior), [jog(r) for r in p.interiors]))

    monkeypatch.setattr(grow_even, "evening", shaken)
    moved = form.draw(lay, brief, GREY, "soft")
    a, b = form.region_polygon(exact, 0.02), form.region_polygon(moved, 0.02)
    assert a.hausdorff_distance(b) <= 1e-8, a.hausdorff_distance(b)


def test_ring_collapses_tied_crumb_clusters_symmetrically():
    """#64: equal-bend crumb clusters (mirror seams from `_symmetric`, `_HAIR` steps, or corners with crumbs beside
    them) must collapse continuously by bend weight rather than breaking ties on float noise."""
    poly = np.array([
        [10.0, 0.0],
        [10.0, -38.0],
        [0.044679560494, -38.607977363896],
        [0.000004779100, -38.608642795275],
        [0.000000000000, -38.608642724091],
        [-0.000004779100, -38.608642795275],
        [-0.044679560494, -38.607977363896],
        [-10.0, -38.0],
        [-10.0, 0.0],
        [10.0, 0.0],
    ])
    r = form._ring(poly)
    mid = r[np.argmin(r[:, 1])]
    assert abs(mid[0]) < 1e-12

    mirrored = poly.copy()
    mirrored[:, 0] = -mirrored[:, 0]
    mirrored = np.vstack([mirrored[:-1][::-1], mirrored[:-1][-1:]])
    rm = form._ring(mirrored)
    assert np.linalg.norm(mid - rm[np.argmin(rm[:, 1])]) < 1e-12

    rolled = np.roll(poly[:-1], -4, axis=0)
    rolled = np.vstack([rolled, rolled[:1]])
    rr = form._ring(rolled)
    assert np.linalg.norm(mid - rr[np.argmin(rr[:, 1])]) < 1e-12

    z0 = np.array([[0.0, 0.0], [5.0, 0.0], [5.0, 1e-5], [10.0, 1e-5], [10.0, 10.0], [0.0, 10.0], [0.0, 0.0]])
    z1 = z0.copy()
    z1[1, 1] += 1e-12
    z1[2, 1] -= 1e-12
    rz0, rz1 = form._ring(z0), form._ring(z1)
    assert np.max(np.abs(rz0 - rz1)) < 1e-10

    for c in (
        np.array([[0.0, 0.0], [10.0, 0.0], [10.0, 1e-5], [10.0, 10.0], [0.0, 10.0], [0.0, 0.0]]),
        np.array([[0.0, 0.0], [9.99999, 0.0], [10.0, 0.0], [10.0, 1e-5], [10.0, 10.0], [0.0, 10.0], [0.0, 0.0]]),
    ):
        rc = form._ring(c)
        assert [tuple(pt) for pt in rc] == [(0.0, 0.0), (10.0, 0.0), (10.0, 10.0), (0.0, 10.0)]

    pad = np.array([
        [205.0, -58.0], [205.0, -70.0], [180.52564427499442, -70.0],
        [180.52564430496372, -70.00000969074442], [180.500804513692, -70.00016332982776],
        [175.0, -75.0], [175.0, -58.0], [205.0, -58.0],
    ])
    rp = form._ring(pad)
    pad_pt = [pt for pt in rp if 180.51 < pt[0] < 180.54][0]
    assert pad_pt[1] == -70.0


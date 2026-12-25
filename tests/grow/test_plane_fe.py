"""The plane-stress solve of a grown body's section (grown bodies spec §5c item 1, `aicad.kits.grown.kernel.plane_fe`):
patch tests (uniform stress exact, by edge tractions on a free mesh and by rigid grips at nu = 0), a plate with a
central hole against Howland's finite-width Kt (Peterson's chart 4.1 fit) within 5%, a shouldered flat bar against
Peterson's shoulder-fillet fit within 5%, one-sided contacts, orthotropy, keeps, the mesh's promises and determinism.

The shoulder: Peterson's fit for a stepped flat bar in tension (Pilkey and Pilkey, Peterson's Stress Concentration
Factors, 3rd ed., chart 3.1, 0.1 <= h/r <= 2) is met within 2% at r/d = 0.2 and 0.25 (h/r = 1), the cases tested.
At sharper fillets (r/d 0.05 to 0.1, h/r 1 to 2) the converged solve reads 5 to 7% above it (mesh-converged: halving
the mesh moves it under 0.5%); Peterson's shoulder-fillet curves come from photoelastic tests and are known to
underestimate (Tipton, Sorem and Schmidt, "Shoulder-fillet stresses finesse", Machine Design 2009: by up to 24%), so
those are not asserted against it."""
import math

import numpy as np
import pytest
import scipy.sparse.linalg as spla
from shapely.geometry import Point, Polygon, box
from shapely.ops import unary_union

from aicad.core.grow_types import GrowRules
from aicad.kits.grown.grown_types import Brief2D, GrowError
from aicad.kits.grown.kernel import plane_fe as fe

STEEL = GrowRules(min_member=1.0, min_gap=1.0, inside_r=0.0, outside_r=0.0, tension=100.0, compression=100.0,
                  modulus=200_000.0)


def rect(u0, v0, u1, v1):
    return ((u0, v0), (u1, v0), (u1, v1), (u0, v1))


def gripped(length, width, *, keeps=None, force=1000.0):
    """A bar from -length/2 to length/2, a rigid grip of 10 at each end: the left held (its centre both ways, a
    point above it along u), the right pulled along +u by `force` at its centre."""
    g = 10.0
    keeps = keeps or (rect(-length / 2, -width / 2, -length / 2 + g, width / 2),
                      rect(length / 2 - g, -width / 2, length / 2, width / 2))
    return Brief2D(space=(rect(-length / 2, -width / 2, length / 2, width / 2),), keep=keeps, avoid=(),
                   cases=((((length / 2 - g / 2, 0.0), (force, 0.0)),),),
                   supports=(((-length / 2 + g / 2, 0.0), "uv"), ((-length / 2 + g / 2, width / 4), "u")),
                   thickness=1.0, margin=1.0)


def test_patch_uniform_traction_is_exact():
    """A free mesh of an irregular quadrilateral-ended plate under equal and opposite uniform tractions on its two
    ends, held by three freedoms only: every element's stress is the traction, to round-off."""
    region = Polygon([(0, 0), (30, 0), (30, 12), (0, 12), (0, 7)])
    m = fe.mesh(region, 1.3)
    D = fe.material(STEEL)
    K = fe.stiffness(m, D, 2.0).tolil()
    p = 50.0
    f = fe.edge_loads(m, 0, lambda x: np.isclose(x[:, 0], 30), (p * 2.0, 0)) + \
        fe.edge_loads(m, 0, lambda x: np.isclose(x[:, 0], 0), (-p * 2.0, 0))
    a = int(np.argmin(np.hypot(*m.nodes.T)))
    b = int(np.argmin(np.hypot(m.nodes[:, 0] - 30, m.nodes[:, 1])))
    fixed = [2 * a, 2 * a + 1, 2 * b + 1]
    free = np.setdiff1d(np.arange(2 * len(m.nodes)), fixed)
    u = np.zeros(2 * len(m.nodes))
    u[free] = spla.spsolve(K.tocsr()[free][:, free].tocsc(), f.ravel()[free])
    s = fe.element_stress(m, D, u.reshape(-1, 2))
    assert np.abs(s[..., 0] - p).max() < 1e-8 * p
    assert np.abs(s[..., 1:]).max() < 1e-8 * p


def test_patch_rigid_grips_at_nu_zero():
    """Rigid grips (keeps) on a bar at nu = 0 pull it evenly: the stress is force over area everywhere, every edge
    sample reads it, and the reactions balance the load."""
    brief = gripped(80.0, 20.0)
    s = fe.solve(box(-40, -10, 40, 10), brief, STEEL, h=2.0, nu=0.0)
    case = s.cases[0]
    bar = (s.tied[s.mesh.elements] < 0).any(axis=1)       # the elements inside a grip move rigidly: unstressed
    assert bar.sum() > 200
    assert np.abs(case.element_stress[bar][..., 0] - 50.0).max() < 1e-7 * 50
    assert np.abs(case.element_stress[bar][..., 1:]).max() < 1e-7 * 50
    e = s.edges[0]
    top = e.free & np.isclose(np.abs(e.points[:, 1]), 10)
    assert top.sum() > 20
    assert np.allclose(e.sigma[0][top], 50.0, rtol=1e-7)
    assert np.allclose(e.utilisation[0][top], 0.5, rtol=1e-7)
    assert case.reactions[0][0] == pytest.approx(-1000.0, rel=1e-9)
    assert abs(case.reactions[0][1]) < 1e-6 and abs(case.reactions[1][0]) < 1e-6


def howland(d_over_w: float) -> float:
    """Kt on the net section of a finite-width strip with a central hole in tension (Howland; Peterson's chart 4.1
    fit, Pilkey and Pilkey eq. 4.1)."""
    r = 1 - d_over_w
    return 2.0 + 0.284 * r - 0.600 * r ** 2 + 1.32 * r ** 3


@pytest.mark.parametrize("width,d", [(50.0, 10.0), (40.0, 20.0)])
def test_plate_with_a_hole_against_howland(width, d):
    """A strip four widths long with a central hole, pulled through rigid grips: the hole's edge stress over the net
    section's mean stress within 5% (it is within 1.5%) of Howland's; and at d / W = 0.2 the gross Kt is near the
    infinite plate's 3 (Howland's 3.15 at this width)."""
    length = 4 * width
    plate = box(-length / 2, -width / 2, length / 2, width / 2).difference(Point(0, 0).buffer(d / 2, quad_segs=128))
    s = fe.solve(plate, gripped(length, width), STEEL, h=1.0)
    hole = s.edges[1]
    peak = hole.sigma[0][hole.free].max()
    kt = peak / (1000.0 / (width - d))
    assert kt == pytest.approx(howland(d / width), rel=0.015)
    assert abs(kt - howland(d / width)) / howland(d / width) < 0.05
    if d / width == 0.2:
        assert 3.0 < kt * width / (width - d) < 3.25
    side = np.abs(hole.points[:, 1]) < 0.2 * d          # where the hole crosses the load's line: compression
    assert hole.sigma[0][side].min() < -0.5 * 1000.0 / width


def peterson_shoulder(D, d, r):
    """Peterson's fit for a stepped flat bar with opposite shoulder fillets in tension, 0.1 <= h/r <= 2 (Pilkey and
    Pilkey chart 3.1): Kt over the narrow section's stress."""
    hr = (D - d) / 2 / r
    c1 = 1.006 + 1.008 * math.sqrt(hr) - 0.044 * hr
    c2 = -0.115 - 0.584 * math.sqrt(hr) + 0.315 * hr
    c3 = 0.245 - 1.006 * math.sqrt(hr) - 0.257 * hr
    c4 = -0.135 + 0.582 * math.sqrt(hr) - 0.017 * hr
    x = (D - d) / D
    return c1 + c2 * x + c3 * x ** 2 + c4 * x ** 3


def shouldered(D, d, r):
    L1 = L2 = 3 * D
    parts = [box(-L1, -D / 2, 0, D / 2), box(0, -d / 2, L2, d / 2)]
    for s in (1, -1):
        lo, hi = sorted((s * d / 2, s * (d / 2 + r)))
        parts.append(box(0, lo, r, hi).difference(Point(r, s * (d / 2 + r)).buffer(r, quad_segs=128)))
    grip = D / 2
    brief = Brief2D(space=(rect(-L1, -D / 2, L2, D / 2),),
                    keep=(rect(-L1, -D / 2, -L1 + grip, D / 2), rect(L2 - grip, -d / 2, L2, d / 2)), avoid=(),
                    cases=((((L2 - grip / 2, 0.0), (1000.0, 0.0)),),),
                    supports=(((-L1 + grip / 2, 0.0), "uv"), ((-L1 + grip / 2, 5.0), "u")), thickness=1.0,
                    margin=1.0)
    return unary_union(parts), brief


@pytest.mark.parametrize("D,d,r", [(28.0, 20.0, 4.0), (30.0, 20.0, 5.0)])
def test_shoulder_fillet_against_peterson(D, d, r):
    """The fillet's peak edge stress over the narrow section's stress within 5% of Peterson's (see the module's
    docstring for the sharper fillets); the peak lies on the fillet."""
    body, brief = shouldered(D, d, r)
    s = fe.solve(body, brief, STEEL, h=r / 6)
    e = s.edges[0]
    near = e.free & (np.abs(e.points[:, 0]) < 3 * r)
    kt = e.sigma[0][near].max() / (1000.0 / d)
    assert abs(kt / peterson_shoulder(D, d, r) - 1) < 0.05
    at = e.points[near][np.argmax(e.sigma[0][near])]
    assert 0 < at[0] < r and d / 2 <= abs(at[1]) <= d / 2 + r


def test_signed_contacts_only_push():
    """A block on a seat ("v+" contacts under it) pressed down sits on both; lifted, the seat lets go and a pin
    above ("uv") takes it all; a contact never pulls."""
    body = box(0, 0, 40, 10)

    def brief(fy):
        return Brief2D(space=(rect(0, 0, 40, 10),), keep=(), avoid=(), cases=((((20.0, 10.0), (0.0, fy)),),),
                       supports=(((5.0, 0.0), "v+"), ((35.0, 0.0), "v+"), ((20.0, 10.0), "u")), thickness=5.0,
                       margin=1.0)

    down = fe.solve(body, brief(-1000.0), STEEL, h=2.0).cases[0]
    assert down.reactions[0][1] == pytest.approx(500.0, rel=1e-6)
    assert down.reactions[1][1] == pytest.approx(500.0, rel=1e-6)
    with pytest.raises(GrowError, match="not held"):
        fe.solve(body, brief(1000.0), STEEL, h=2.0)
    pinned = Brief2D(space=(rect(0, 0, 40, 10),), keep=(), avoid=(), cases=((((20.0, 0.0), (0.0, 1000.0)),),),
                     supports=(((5.0, 0.0), "v+"), ((35.0, 0.0), "v+"), ((20.0, 10.0), "uv")), thickness=5.0,
                     margin=1.0)
    up = fe.solve(body, pinned, STEEL, h=2.0).cases[0]
    assert up.reactions[0][1] == 0.0 and up.reactions[1][1] == 0.0
    assert up.reactions[2][1] == pytest.approx(-1000.0, rel=1e-6)


def test_orthotropy_reads_each_direction():
    """A bar of a material stiff along u (E1) and soft across (E2, from `across`), pulled through rigid grips at
    nu = 0, stretches by F L / (E A) at the modulus along its own axis; the edge reads utilisation from the
    allowable along the edge (the across allowable for the bar along v)."""
    wood = GrowRules(min_member=1.0, min_gap=1.0, inside_r=0.0, outside_r=0.0, tension=80.0, compression=40.0,
                     modulus=12_000.0, along=0.0, across=(3.0, 6.0, 400.0))
    for along, E, allow in ((0.0, 12_000.0, 80.0), (90.0, 400.0, 3.0)):
        rules = GrowRules(**{**wood.__dict__, "along": along})
        s = fe.solve(box(-40, -10, 40, 10), gripped(80.0, 20.0), rules, h=2.0, nu=0.0)
        u = s.cases[0].displacement
        stretch = u[np.isclose(s.mesh.nodes[:, 0], 35)][:, 0].mean() - u[np.isclose(s.mesh.nodes[:, 0], -35)][:, 0].mean()
        assert stretch == pytest.approx(1000.0 * 60.0 / (E * 20.0), rel=1e-6)
        e = s.edges[0]
        top = e.free & np.isclose(e.points[:, 1], 10)
        assert np.allclose(e.utilisation[0][top], 50.0 / allow, rtol=1e-6)
    D = fe.material(GrowRules(**{**wood.__dict__, "along": 30.0}))
    assert np.allclose(D, D.T)
    assert np.all(np.linalg.eigvalsh(D) > 0)


def test_a_body_not_held_is_named():
    brief = Brief2D(space=(rect(0, 0, 40, 10),), keep=(), avoid=(), cases=((((40.0, 5.0), (0.0, 100.0)),),),
                    supports=(((0.0, 5.0), "uv"),), thickness=1.0, margin=1.0)
    with pytest.raises(GrowError, match="not held"):
        fe.solve(box(0, 0, 40, 10), brief, STEEL, h=2.0)


def test_a_load_off_the_body_is_named():
    brief = Brief2D(space=(rect(0, 0, 80, 10),), keep=(), avoid=(), cases=((((70.0, 5.0), (0.0, 100.0)),),),
                    supports=(((0.0, 5.0), "uv"), ((0.0, 0.0), "u")), thickness=1.0, margin=1.0)
    with pytest.raises(GrowError, match=r"\(70, 5\)"):
        fe.solve(box(0, 0, 40, 10), brief, STEEL, h=2.0)


def test_the_mesh_keeps_its_promises():
    """Every element turns counter-clockwise; the mesh covers the region; its loops follow the region's outline (the
    outline counter-clockwise, the hole clockwise); a keep's edge inside the region is a line of the mesh (no element
    straddles it); the edge is finer than the inside."""
    region = box(0, 0, 60, 30).difference(Point(30, 15).buffer(6, quad_segs=64))
    keep = box(0, 0, 12, 30)
    m = fe.mesh(region, 1.0, keeps=[keep])
    X = m.nodes[m.elements[:, :3]]
    ar = (X[:, 1, 0] - X[:, 0, 0]) * (X[:, 2, 1] - X[:, 0, 1]) - (X[:, 1, 1] - X[:, 0, 1]) * (X[:, 2, 0] - X[:, 0, 0])
    assert (ar > 0).all()
    assert ar.sum() / 2 == pytest.approx(region.area, rel=2e-3)
    assert len(m.rings) == 2
    assert Polygon(m.nodes[m.rings[0]]).exterior.is_ccw
    assert not Polygon(m.nodes[m.rings[1]]).exterior.is_ccw
    c = X.mean(axis=1)
    straddle = (X[:, :, 0].min(1) < 12 - 1e-9) & (X[:, :, 0].max(1) > 12 + 1e-9)
    assert not straddle.any()
    edge = np.hypot(*np.diff(m.nodes[m.rings[0][0::2]], axis=0).T)
    deep = (np.abs(c[:, 0] - 45) < 5) & (np.abs(c[:, 1] - 15) < 5)
    assert np.sqrt(ar[deep] / 2).mean() > 1.5 * edge.mean()


def test_the_same_region_gives_the_same_solution():
    body, brief = shouldered(28.0, 20.0, 4.0)
    a, b = (fe.solve(body, brief, STEEL, h=1.0) for _ in range(2))
    assert np.array_equal(a.mesh.nodes, b.mesh.nodes) and np.array_equal(a.mesh.elements, b.mesh.elements)
    assert np.array_equal(a.cases[0].displacement, b.cases[0].displacement)


def test_the_mesh_is_invariant_to_ring_start_ulps_and_last_bits():
    """#64: vertical-walled stepped outlines (with a 90deg step shorter than `CLUSTER * h`, as the engine's middle
    main caps have) and cornerless pocket loops must give the same mesh regardless of GEOS's ring starting vertex,
    +/-1 ULP shifts in `h`, or 1e-12mm vertex noise."""
    step = 0.349  # < CLUSTER * h (= 0.25 * 1.45 = 0.3625)
    # finely sampled vertical walls matching a polygonized CAD section
    ext = [(-48.0, -50.0), (-28.5, -50.0), (-28.5, -50.0 + step), (28.5, -50.0 + step), (28.5, -50.0),
           (48.0, -50.0), (48.0, -25.0), (48.0, 0.0), (-48.0, 0.0), (-48.0, -25.0)]
    region = Polygon(ext)
    pocket = Point(0.0, -25.0).buffer(8.0, quad_segs=32)
    h = 1.45
    keeps = (rect(28.5, -50.0, 48.0, 0.0), rect(-48.0, -50.0, -28.5, 0.0))
    brief = Brief2D(space=(rect(-48.0, -50.0, 48.0, 0.0),), keep=keeps, avoid=(),
                    cases=((((0.0, -10.0), (0.0, -1000.0)),),),
                    supports=(((38.0, -50.0), "uv"), ((-38.0, -50.0), "v")), thickness=20.0, margin=3.0)

    base = fe.mesh(region, h, keeps=[Polygon(k) for k in keeps], lines=[pocket])
    base_sol = fe.solve(region, brief, STEEL, h=h, web=(pocket, 8.0))

    # Rolling starting vertices of both outer region and pocket loop gives bit-for-bit identical meshes
    ext_rolled = Polygon(ext[5:] + ext[:5])
    p_coords = list(pocket.exterior.coords)[:-1]
    pocket_rolled = Polygon(p_coords[20:] + p_coords[:20])
    rolled = fe.mesh(ext_rolled, h, keeps=[Polygon(k) for k in keeps], lines=[pocket_rolled])
    assert np.array_equal(base.nodes, rolled.nodes)
    assert np.array_equal(base.elements, rolled.elements)

    # +/- 1 ULP in h keeps the same topology and nodes within 1e-12
    for direction in (-math.inf, math.inf):
        m_ulp = fe.mesh(region, math.nextafter(h, direction), keeps=[Polygon(k) for k in keeps], lines=[pocket])
        assert m_ulp.elements.shape == base.elements.shape
        assert np.array_equal(m_ulp.elements, base.elements)
        assert np.hypot(*(m_ulp.nodes - base.nodes).T).max() <= 1e-12

    # 1e-12mm vertex noise keeps identical elements and solution peak within 1e-9 relative
    base_peak = base_sol.peak()
    for seed in range(5):
        rng = np.random.default_rng(seed)
        pts = np.asarray(region.exterior.coords)
        moved = pts + rng.uniform(-1e-12, 1e-12, pts.shape)
        moved[-1] = moved[0]
        s_jit = fe.solve(Polygon(moved), brief, STEEL, h=h, web=(pocket, 8.0))
        assert np.array_equal(s_jit.mesh.elements, base_sol.mesh.elements)
        assert s_jit.peak() == pytest.approx(base_peak, rel=1e-9)


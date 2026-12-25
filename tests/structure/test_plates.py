"""R3 Task 3 (spec §1, §10.1 "Plates"): the Ritz plate superelement (`aicad.kits.structure.plates`) against the plate
fixtures, each through the public API on a unit square (D = 1, ν 0.3, t = 1): R2's corner coefficient 0.025507·q·a⁴/D
(`member_bands.CORNERS`), Li et al.'s central point 0.039142·P·a²/D (`LI_POINT`) and Batista's four simply supported
edges 0.00406235·q·a⁴/D (`BATISTA`). A uniform load is a patch too: one mean patch over the whole square at tensor
Gauss points with their weights, its node at the centroid (an RBE3's force through its weighted centroid spreads as
the weights, so a unit force there is q = 1), the centre's deflection read at a small unloaded mean patch (a free
node's six rows constrain nothing). Then the couplings' order, holes, pockets, the boss cap, the frame and the
refusals."""
import math

import numpy as np
import pytest

from aicad.kits.structure import member_bands as mb
from aicad.kits.structure.plates import CAP, DEGREE, Patch, Plate, PlateError, PlateInvariant, condense

NU = 0.3
E_UNIT = 12 * (1 - NU ** 2)  # D = 1 at t = 1
SQUARE = np.array([[[-0.5, -0.5], [0.5, -0.5], [0.5, 0.5]], [[-0.5, -0.5], [0.5, 0.5], [-0.5, 0.5]]])
X, Y, Z = np.eye(3)


def unit_square(**kw) -> Plate:
    return Plate((0, 0, 0), X, Y, SQUARE, 1.0, E_UNIT, NU, **kw)


def grid(a, b, nx, ny, holes=()):
    """Triangles of the a x b rectangle centred on the origin: nx x ny cells, two triangles a cell, the cells whose
    centres lie in a hole (x0, y0, x1, y1) left out (a hole on the grid's lines is exact)."""
    xs, ys = np.linspace(-a / 2, a / 2, nx + 1), np.linspace(-b / 2, b / 2, ny + 1)
    out = []
    for i in range(nx):
        for j in range(ny):
            cx, cy = (xs[i] + xs[i + 1]) / 2, (ys[j] + ys[j + 1]) / 2
            if any(x0 < cx < x1 and y0 < cy < y1 for x0, y0, x1, y1 in holes):
                continue
            p = [(xs[i], ys[j]), (xs[i + 1], ys[j]), (xs[i + 1], ys[j + 1]), (xs[i], ys[j + 1])]
            out += [[p[0], p[1], p[2]], [p[0], p[2], p[3]]]
    return np.array(out, float)


def disc(cx, cy, r, rings=2, per=8, clip=0.5):
    """A disc's sample points (the centre and `rings` rings) with area weights, clipped to |x|, |y| ≤ clip."""
    pts, w = [(cx, cy)], [1.0]
    for i in range(1, rings + 1):
        rr, k = r * i / rings, per * i
        for a in np.arange(k) * 2 * math.pi / k:
            pts.append((cx + rr * math.cos(a), cy + rr * math.sin(a)))
            w.append(rr * 2 * math.pi / k * (r / rings))
    pts, w = np.array(pts), np.array(w)
    keep = (np.abs(pts[:, 0]) <= clip + 1e-12) & (np.abs(pts[:, 1]) <= clip + 1e-12)
    return np.c_[pts[keep], np.zeros(keep.sum())], w[keep]


def mean_disc(cx, cy, r):
    pts, w = disc(cx, cy, r)
    return Patch((cx, cy, 0.0), pts, "mean", weights=w)


def uniform():
    """The whole square as one mean patch at 30 x 30 Gauss points: a unit force at its node is q = 1."""
    g, wg = np.polynomial.legendre.leggauss(30)
    gx, gy = (a.ravel() / 2 for a in np.meshgrid(g, g, indexing="ij"))
    return Patch((0, 0, 0), np.c_[gx, gy, 0 * gx], "mean", weights=np.outer(wg, wg).ravel() / 4)


def respond(model, held, load, read):
    """The dof `read`'s displacement under a unit force at dof `load`, the dofs `held` (node, dofs) fixed."""
    n = len(model.nodes)
    fixed = {6 * k + d for k, ds in held for d in ds}
    free = [i for i in range(6 * n) if i not in fixed]
    f = np.zeros(6 * n)
    f[load] = 1.0
    u = np.zeros(6 * n)
    u[free] = np.linalg.solve(model.K[np.ix_(free, free)], f[free])
    return float(u[read])


CORNER_PTS = [(sx * 0.5, sy * 0.5) for sx in (-1, 1) for sy in (-1, 1)]
PINNED = [(k, (0, 1, 2)) for k in range(4)]


def corners_uniform(degree, coupling="soft"):
    """w at the centre of the square on four pinned corner patches (mean, r 0.01a) under q = 1."""
    pats = [mean_disc(x, y, 0.01) for x, y in CORNER_PTS] + [uniform(), mean_disc(0, 0, 0.01)]
    return respond(condense(unit_square(), pats, coupling, degree), PINNED, 6 * 4 + 2, 6 * 5 + 2)


def corners_point(degree, coupling="soft"):
    """w under a unit force at a central mean patch (r 0.01a), the corners as above."""
    pats = [mean_disc(x, y, 0.01) for x, y in CORNER_PTS] + [mean_disc(0, 0, 0.01)]
    return respond(condense(unit_square(), pats, coupling, degree), PINNED, 6 * 4 + 2, 6 * 4 + 2)


def edges_mean(degree, k=10):
    """Batista's simply supported square: each edge a row of `k` mean patches (half-discs 0.9 of their half-spacing),
    each node pinned in translation (rotations free), under q = 1. Ten a row is the most a degree-16 field tells apart:
    eleven put more w and ∂w/∂x rows on one line than the field's degree-16 trace along it can separate, so they hold
    one field twice and are refused. The 0.92% is the supports' spacing (w is free between them), not the plate: it
    falls with k (8: 1.5%, 9: 1.2%, 10: 0.92%) and the rigid edge row below reads Batista to 1e-6."""
    s = np.linspace(-0.5, 0.5, k + 1)[:-1] + 0.5 / k
    edge = [mean_disc(x, y, 0.45 / k) for v in s for x, y in ((v, -0.5), (v, 0.5), (-0.5, v), (0.5, v))]
    pats = edge + [uniform(), mean_disc(0, 0, 0.01)]
    n = len(edge)
    return respond(condense(unit_square(), pats, "soft", degree), [(i, (0, 1, 2)) for i in range(n)], 6 * n + 2,
                   6 * (n + 1) + 2)


def edges_rigid(degree):
    """The same edges held rigidly at a row of 2N + 1 points each: one screw-group patch over the whole boundary at
    the stiff end, its node held in all six (u, v and w zero at every edge point: simply supported exactly)."""
    s = np.linspace(-0.5, 0.5, 2 * degree + 1)
    pts = np.vstack([np.c_[s, -0.5 + 0 * s], np.c_[s, 0.5 + 0 * s], np.c_[-0.5 + 0 * s, s], np.c_[0.5 + 0 * s, s]])
    pats = [Patch((0, 0, 0), np.c_[pts, 0 * pts[:, 0]], "screws"), uniform(), mean_disc(0, 0, 0.01)]
    model = condense(unit_square(), pats, "stiff", degree)
    assert model.rigid == (0,)
    return respond(model, [(0, range(6))], 6 + 2, 12 + 2)


# --- the fixtures -----------------------------------------------------------------------------------------------------


def test_the_degree_is_sixteen():
    assert DEGREE == 16


def test_the_corner_square_under_a_uniform_load_is_r2s_coefficient_within_one_percent():
    """0.025507 (CORNERS); the study's fixtures (a) read −0.00% under the mean coupling at every N and r."""
    assert "0.025507" in mb.CORNERS.where and mb.CORNER == 0.025507
    w = corners_uniform(DEGREE)
    assert abs(w / mb.CORNER - 1) < 0.01, w


def test_the_corner_square_under_a_central_point_is_lis_within_one_percent():
    """0.039142 (LI_POINT): the study's (b) −0.32% at N 16 under a mean patch."""
    assert "0.039142" in mb.LI_POINT.where and mb.CORNER_POINT == 0.039142
    w = corners_point(DEGREE)
    assert abs(w / mb.CORNER_POINT - 1) < 0.01, w


def test_the_simply_supported_square_is_batistas_within_one_percent_on_a_row_of_mean_patches():
    """0.00406235 (BATISTA), the edges a fine row of mean patches."""
    assert "0.00406235" in mb.BATISTA.where and mb.SS4 == 0.00406235
    w = edges_mean(DEGREE)
    assert abs(w / mb.SS4 - 1) < 0.01, w


def test_the_simply_supported_square_is_batistas_exactly_when_its_edges_are_held_rigidly():
    """The study's (c): exact to 8 digits from N 16."""
    w = edges_rigid(DEGREE)
    assert abs(w / mb.SS4 - 1) < 1e-4, w


@pytest.mark.parametrize("fixture", [corners_uniform, corners_point, edges_mean, edges_rigid],
                         ids=["corners-uniform", "corners-point", "edges-mean", "edges-rigid"])
def test_degree_sixteen_and_twenty_four_agree_within_two_percent_at_the_loaded_node(fixture):
    lo, hi = fixture(DEGREE), fixture(24)
    assert abs(lo / hi - 1) < 0.02, (lo, hi)


# --- the couplings ----------------------------------------------------------------------------------------------------

E_AL, NU_AL = 69000.0, 0.33


def group(cx, cy, s=12.0, k=4, z=0.0):
    """A screw group: k screws on a circle of radius s round (cx, cy), at height z."""
    return np.array([(cx + s * math.cos(a), cy + s * math.sin(a), z) for a in np.arange(k) * 2 * math.pi / k
                     + math.pi / 4])


SUPPORTS = [(sx * 130, sy * 80) for sx in (-1, 1) for sy in (-1, 1)]


def plate_300x200(holes=(), **kw):
    return Plate((0, 0, 0), X, Y, grid(300, 200, 30, 20, holes), 10.0, E_AL, NU_AL, **kw)


def screwed(load=(0.0, 75.0), kind="screws", node_z=0.0):
    """Four 4-screw groups (M5 on a 12mm circle) at the supports, and one at `load` (its node `node_z` off)."""
    pats = [Patch((x, y, 0), group(x, y), kind, d=5.0) for x, y in SUPPORTS]
    return pats + [Patch((*load, node_z), group(*load), kind, d=5.0)]


def w_at_load(plate, coupling, pats=None):
    """µm along the normal at the load node under 100N, the supports held in translation."""
    model = condense(plate, pats or screwed(), coupling)
    return respond(model, [(k, (0, 1, 2)) for k in range(4)], 6 * 4 + 2, 6 * 4 + 2) * 100 * 1000


def test_the_stiff_end_is_rigid_at_screw_centres_and_never_softer_than_the_mean():
    plate = plate_300x200()
    stiff, soft = condense(plate, screwed(), "stiff"), condense(plate, screwed(), "soft")
    assert stiff.rigid == (0, 1, 2, 3, 4) and soft.rigid == ()
    assert w_at_load(plate, "stiff") <= w_at_load(plate, "soft")
    gap = np.linalg.eigvalsh(stiff.K - soft.K)  # the stiff end's constraints contain the soft end's: Loewner order
    assert gap.min() >= -1e-9 * np.abs(stiff.K).max(), gap.min()


def test_a_mean_patch_is_mean_at_both_ends():
    plate = plate_300x200()
    a, b = condense(plate, screwed(kind="mean"), "stiff"), condense(plate, screwed(kind="mean"), "soft")
    assert a.rigid == () and np.allclose(a.K, b.K, rtol=0, atol=1e-10 * np.abs(a.K).max())


def test_a_two_screw_group_takes_washer_rings_and_is_mean_at_both_ends():
    plate = plate_300x200()
    two = [Patch((x, y, 0), group(x, y, k=2), "screws", d=5.0) for x, y in SUPPORTS] + screwed()[4:]
    stiff = condense(plate, two, "stiff")
    assert stiff.rigid == (4,)


def test_a_screw_in_the_plates_plane_holds_points_along_its_axis():
    """Two screws driven in from the plate's edge (their axes along x, in the plane): their centres alone lie on a
    line, with the points 1.5·d either way along each axis they are a group of six off one line, rigid at the stiff
    end."""
    plate = plate_300x200()
    pts = np.array([(140.0, 60.0, 0.0), (140.0, 30.0, 0.0)])
    side = Patch((140.0, 45.0, 0.0), pts, "screws", d=5.0, axes=[X, X])
    flat = Patch((140.0, 45.0, 0.0), pts, "screws", d=5.0)
    pats = [Patch((x, y, 0), group(x, y), "screws", d=5.0) for x, y in SUPPORTS[:3]]
    assert condense(plate, pats + [side], "stiff").rigid == (0, 1, 2, 3)
    assert condense(plate, pats + [flat], "stiff").rigid == (0, 1, 2)


# --- the domain -------------------------------------------------------------------------------------------------------


def test_a_holed_plate_is_softer_than_the_unholed():
    hole = (-50.0, -30.0, 50.0, 30.0)  # 100 x 60 on the grid's lines, the load at (0, 75) beside it
    for coupling in ("stiff", "soft"):
        assert w_at_load(plate_300x200([hole]), coupling) > 1.05 * w_at_load(plate_300x200(), coupling)


def test_a_pocket_is_softer():
    """A 120 x 80 pocket 3mm deep (floor 7mm) under the load, as the kernel's per-triangle chord."""
    tris = grid(300, 200, 30, 20)
    c = tris.mean(axis=1)
    floor = np.where((np.abs(c[:, 0]) < 60) & (np.abs(c[:, 1] - 40) < 40), 7.0, 10.0)
    pocketed = Plate((0, 0, 0), X, Y, tris, 10.0, E_AL, NU_AL, thickness_at=floor)
    assert w_at_load(pocketed, "soft") > 1.05 * w_at_load(plate_300x200(), "soft")


def test_a_boss_is_capped_at_twice_the_thickness_and_the_cap_reported():
    """A Ø50 boss 52mm thick (the study's 200 x 150 x 12 with a Ø50 x 40 boss) reads as 2·t = 24mm."""
    tris = grid(200, 150, 40, 30)
    boss = lambda x, y: np.where(np.hypot(x, y) < 25, 52.0, 12.0)  # noqa: E731
    capped = lambda x, y: np.minimum(boss(x, y), CAP * 12.0)  # noqa: E731
    pats = [Patch((x, y, 0), group(x, y), "screws", d=5.0) for x, y in ((-85, -60), (85, -60), (-85, 60), (85, 60))]
    pats.append(Patch((0, 0, 0), group(0, 0, s=20.0), "mean", d=5.0))

    def model(t_at):
        return condense(Plate((0, 0, 0), X, Y, tris, 12.0, E_AL, NU_AL, thickness_at=t_at), pats, "soft")

    raw, cap, plain = model(boss), model(capped), model(None)
    assert CAP == 2.0 and raw.t_max == 52.0 and cap.t_max == 24.0
    assert 0.0 < raw.capped < 0.1 and cap.capped == plain.capped == 0.0  # the Ø50 boss's share of 200 x 150
    assert np.allclose(raw.K, cap.K, rtol=0, atol=1e-12 * np.abs(raw.K).max())
    w = [respond(m, [(k, (0, 1, 2)) for k in range(4)], 26, 26) for m in (raw, plain)]
    assert w[0] < w[1]


# --- a strip against beam theory --------------------------------------------------------------------------------------

L_STRIP, B_STRIP, T_STRIP = 1000.0, 40.0, 4.0
G_AL = E_AL / (2 * (1 + NU_AL))


def strip_end(x, z=0.0):
    """A screw group across the strip's end at x: two columns 2mm apart, four screws each."""
    inward = -2.0 if x > 0 else 2.0
    return Patch((x, 0, z), [(x + dx, y, 0.0) for dx in (0.0, inward) for y in (-15, -5, 5, 15)], "screws")


def strip_compliance(coupling, z=0.0, plate=None, degree=DEGREE):
    """The free end node's 6 x 6 compliance, the other end's node held in all six."""
    plate = plate or Plate((0, 0, 0), X, Y, grid(L_STRIP, B_STRIP, 100, 4), T_STRIP, E_AL, NU_AL)
    k = condense(plate, [strip_end(-L_STRIP / 2), strip_end(L_STRIP / 2, z)], coupling, degree).K
    return np.linalg.inv(k[6:, 6:])


A_S, IZ_S, IY_S = B_STRIP * T_STRIP, T_STRIP * B_STRIP ** 3 / 12, B_STRIP * T_STRIP ** 3 / 12
BEAM = {  # (dof, compliance): a cantilever of the strip's section, L its node-to-node length
    "axial": (0, L_STRIP / (E_AL * A_S)),
    "in-plane bending with shear": (1, L_STRIP ** 3 / (3 * E_AL * IZ_S) + L_STRIP / (5 / 6 * G_AL * A_S)),
    "out-of-plane bending": (2, L_STRIP ** 3 / (3 * E_AL * IY_S)),
    "torsion, G·bt³/3": (3, L_STRIP / (G_AL * B_STRIP * T_STRIP ** 3 / 3)),
    "about the normal": (5, L_STRIP / (E_AL * IZ_S)),
}


def test_a_strip_reads_beam_theory_in_every_direction_within_two_percent():
    """1000 x 40 x 4, its ends screw groups, the soft end (mean): the membrane (axial, in-plane bending and the moment
    about the normal), the bending and the twist against a cantilever's closed forms (at degree 16: 0.998, 0.999,
    0.995, 0.999, 0.999); the stiff end is the stiffer in each, by 0.5 to 2.5%."""
    soft, stiff = strip_compliance("soft"), strip_compliance("stiff")
    for name, (dof, beam) in BEAM.items():
        assert abs(soft[dof, dof] / beam - 1) < 0.02, (name, soft[dof, dof] / beam)
        assert 0.95 < stiff[dof, dof] / soft[dof, dof] < 1.0, (name, stiff[dof, dof] / soft[dof, dof])


def test_a_node_off_the_strips_mid_plane_reads_its_lever_within_two_percent():
    """The free end's node 30mm over the mid-plane, pulled along the strip: L/EA + h²·L/EI (0.996 at degree 16)."""
    c = strip_compliance("soft", z=30.0)[0, 0]
    beam = L_STRIP / (E_AL * A_S) + 30.0 ** 2 * L_STRIP / (E_AL * IY_S)
    assert abs(c / beam - 1) < 0.02, c / beam


@pytest.mark.parametrize("degree", [DEGREE, 24])
def test_a_narrow_strip_gridded_across_its_width_integrates_at_full_order(degree):
    """600 x 60 on 30 x 3 cells against the same strip as two triangles (full order everywhere): the order is taken
    per direction, so the cells' 20mm across 60 keep their points across the width (by the longest edge over the
    span they had 3 or 4, and read the strip 5% stiff at degree 16, 16% at 24)."""
    def tip(tris):
        plate = Plate((0, 0, 0), X, Y, tris, 6.0, E_AL, NU_AL)
        ends = [Patch((x, 0, 0), [(x + dx, y, 0.0) for dx in (0.0, -2.0 if x > 0 else 2.0) for y in (-20, 0, 20)],
                      "mean") for x in (-300.0, 300.0)]
        k = condense(plate, ends, "soft", degree).K
        return np.diag(np.linalg.inv(k[6:, 6:]))

    rect = np.array([[[-300, -30], [300, -30], [300, 30]], [[-300, -30], [300, 30], [-300, 30]]], float)
    assert np.allclose(tip(grid(600, 60, 30, 3)), tip(rect), rtol=1e-4, atol=0)


# --- the frame --------------------------------------------------------------------------------------------------------


def _turned(rot):
    return np.kron(np.eye(2 * 5), rot)


def test_k_is_in_world_axes_a_plate_turned_in_the_world_turns_its_k():
    """The plate stood up in the world's XZ plane (e1 = X, e2 = Z, the normal −Y) and its patches with it: K is the
    flat one's carried to the turned axes, Tᵀ·K·T."""
    rot = np.array([X, Z, -Y]).T  # world_turned = rot @ world_flat
    flat = condense(plate_300x200(), screwed(), "stiff")
    tris = grid(300, 200, 30, 20)
    up = Plate((5.0, 7.0, 9.0), X, Z, tris, 10.0, E_AL, NU_AL)
    pats = [Patch(rot @ p.node_point + (5, 7, 9), p.points @ rot.T + (5, 7, 9), p.kind, d=p.d) for p in screwed()]
    turned = condense(up, pats, "stiff")
    t = _turned(rot.T)  # the turned node's world dofs from the flat one's
    assert np.allclose(turned.K, t.T @ flat.K @ t, rtol=0, atol=1e-9 * np.abs(flat.K).max())
    assert np.allclose(turned.nodes, [rot @ p.node_point + (5, 7, 9) for p in screwed()])


def test_a_node_off_the_mid_plane_is_carried_by_an_exact_rigid_offset():
    """The load node 50mm off the mid-plane is the mid-plane node on a rigid arm: u_mid = u_off − Θ x (h·n)."""
    plate = plate_300x200()
    mid, off = (condense(plate, screwed(node_z=h), "soft").K for h in (0.0, 50.0))
    arm = np.eye(30)
    arm[24:27, 27:30] = [[0, -50.0, 0], [50.0, 0, 0], [0, 0, 0]]  # −h·Θ x n, n = Z
    assert np.allclose(off, arm.T @ mid @ arm, rtol=0, atol=1e-9 * np.abs(mid).max())


def test_the_model_says_what_it_is():
    m = condense(plate_300x200(), screwed(), "stiff")
    assert m.K.shape == (30, 30) and m.coupling == "stiff" and m.degree == DEGREE and m.null == 6
    assert m.residual < 1e-12 and m.coefs <= 3 * (DEGREE + 1) * (DEGREE + 2) // 2 and m.gauss > 0
    assert np.allclose(m.nodes, [p.node_point for p in screwed()])


# --- refusals ---------------------------------------------------------------------------------------------------------


def test_a_plate_held_at_one_place_is_refused():
    with pytest.raises(PlateError, match="fewer than two places"):
        condense(plate_300x200(), screwed()[:1], "soft")


def test_a_patch_off_the_plate_is_refused():
    pats = screwed()[:4] + [Patch((0, 200, 0), group(0, 200), "screws", d=5.0)]
    with pytest.raises(PlateError, match="patch 4 lies outside the plate"):
        condense(plate_300x200(), pats, "soft")
    hole = (-50.0, -30.0, 50.0, 30.0)
    pats = screwed()[:4] + [Patch((0, 0, 0), group(0, 0), "screws", d=5.0)]  # in the middle of a 100 x 60 hole
    with pytest.raises(PlateError, match="patch 4 lies outside"):
        condense(plate_300x200([hole]), pats, "soft")


def test_a_small_group_with_no_diameter_is_refused():
    """Two screws, or three in a row, can't hold a node's six motions without their washers."""
    for pts in (group(0, 75, k=2), [(-10, 75, 0), (0, 75, 0), (10, 75, 0)]):
        pats = screwed()[:4] + [Patch((0, 75, 0), pts, "screws")]
        with pytest.raises(PlateError, match="patch 4 has fewer than three points off one line"):
            condense(plate_300x200(), pats, "soft")


def test_two_patches_on_the_same_points_are_refused():
    pats = screwed() + [Patch((0, 75, 5), group(0, 75), "mean", d=5.0)]
    with pytest.raises(PlateError, match="hold the same part of the plate"):
        condense(plate_300x200(), pats, "soft")


def test_bad_arguments_are_value_errors():
    with pytest.raises(ValueError, match="coupling"):
        condense(plate_300x200(), screwed(), "rigid")
    with pytest.raises(ValueError, match="kind"):
        Patch((0, 0, 0), [(0, 0, 0)], "disc")
    with pytest.raises(ValueError, match="orthonormal"):
        Plate((0, 0, 0), X, X, SQUARE, 1.0, 1.0, 0.3)


def test_a_point_just_past_the_edge_is_on_the_plate_by_the_same_reach_as_a_hole():
    """A screw 1mm past the plate's edge (its centre on the edge's chamfer, say) is within the reach a screw in its
    own hole has, past the box as anywhere else."""
    pats = screwed()[:4] + [Patch((151.0, 0, 0), [(151.0, -10, 0), (151.0, 10, 0), (140.0, 0, 0)], "screws", d=5.0)]
    assert condense(plate_300x200(), pats, "stiff").rigid == (0, 1, 2, 3, 4)


def test_a_broken_invariant_is_a_bug_not_a_fallback(monkeypatch):
    """The internal checks raise `PlateInvariant` (an AssertionError), never `PlateError`, which the kernel turns into
    R2's band: a numerical bug can't pass as a plate the superelement can't model."""
    import aicad.kits.structure.plates as plates

    assert issubclass(PlateInvariant, AssertionError) and not issubclass(PlateInvariant, PlateError)
    monkeypatch.setattr(plates, "RIGID_TOL", 0.0)
    with pytest.raises(PlateInvariant, match="free motions"):
        condense(plate_300x200(), screwed(), "soft")


def test_a_plate_with_no_thickness_anywhere_is_refused():
    hollow = Plate(origin=np.zeros(3), e1=np.array([1.0, 0, 0]), e2=np.array([0, 1.0, 0]), thickness=1.0, e=70e3,
                   nu=0.33, triangles=np.array([[[0.0, 0.0], [10.0, 0.0], [0.0, 10.0]]]), thickness_at=np.array([0.0]))
    patches = [Patch(np.array([x, 1.0, 0.0]), np.array([[x, 1.0, 0.0]]), kind="mean") for x in (1.0, 4.0)]
    with pytest.raises(PlateError, match="no thickness anywhere"):
        condense(hollow, patches, coupling="soft")


def test_a_built_plate_is_read_once_on_every_edge_and_over_an_edge_hole():
    """`chord` on a triangle's edge or corner counts it once, not once per triangle; a hole drilled along the plate
    leaves its outline's area alone, and the chord over that area is the plate's volume (#196)."""
    from aicad import Box, Datum, Holes, Part, build, mm
    from aicad.kits.structure import plates
    from aicad.kits.structure.kernel.plate_measured import gate

    class Drilled(Part):
        def build(self):
            self.body = Box(100 * mm, 100 * mm, 10 * mm)
            self.side = Datum.frame(at=(-50 * mm, 0 * mm, 5 * mm), normal="-x")
            self.bore = Holes(6 * mm).through(self.side)

    class Plain(Part):
        def build(self):
            self.body = Box(100 * mm, 100 * mm, 10 * mm)

    plain = gate(build(Plain(), checks=False).built)
    tri = plain.facing[0]
    points = [*tri, *((tri[k] + tri[k - 1]) / 2 for k in range(3)), (0.0, 0.0)]
    inside = [p for p in points if max(abs(p[0]), abs(p[1])) < 49.9]
    assert inside and plain.chord([p[0] for p in inside], [p[1] for p in inside]) == pytest.approx(10.0)
    drilled = gate(build(Drilled(), checks=False).built)
    assert drilled.area == pytest.approx(1e4, rel=1e-6)
    assert drilled.chord([0.0, 0.0], [0.0, 20.0]) == pytest.approx([4.0, 10.0], abs=1e-6)
    at, weight, _ = plates._gauss(drilled.up, 6, 50.0, 50.0)
    assert float(weight @ drilled.chord(at[:, 0], at[:, 1])) == pytest.approx(drilled.volume, rel=1e-3)

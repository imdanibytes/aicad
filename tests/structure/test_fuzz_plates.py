"""R3 Task 3's properties (spec §1 "Condensation", §10.1 "Plates"): on random rectangles, with or without a
rectangular hole, held at random sets of screw groups and mean patches (one node off the mid-plane), the condensed K
is symmetric positive semidefinite with the six rigid motions as its exact null space, the stiff end is at least the
soft end in every direction (Loewner: the rigid constraints contain the mean's on the same points), and K is the same
whatever plate frame describes the plate (its origin moved and its axes turned in the plane, or flipped over) and
turns with the plate when the whole plate is turned in the world."""
import math

import numpy as np
from hypothesis import given
from hypothesis import strategies as st

from aicad.kits.structure.plates import Patch, Plate, condense
from tests.structure.test_plates import grid, group

E_AL, NU_AL = 69000.0, 0.33


@st.composite
def plates(draw):
    """(triangles, thickness, patches as (centre, kind, node height)): an a x b rectangle on a grid of cells about
    25mm, maybe a hole of whole cells, and three to five patches at the centres of cells clear of the hole."""
    nx, ny = draw(st.integers(4, 10)), draw(st.integers(3, 8))
    cell = draw(st.floats(15.0, 35.0))
    a, b = nx * cell, ny * cell
    holes = ()
    if draw(st.booleans()) and nx >= 5 and ny >= 4:
        i, j = draw(st.integers(1, nx - 3)), draw(st.integers(1, ny - 3))
        holes = ((-a / 2 + i * cell, -b / 2 + j * cell, -a / 2 + (i + 2) * cell, -b / 2 + (j + 2) * cell),)
    free = [(-a / 2 + (i + 0.5) * cell, -b / 2 + (j + 0.5) * cell) for i in range(nx) for j in range(ny)
            if not any(x0 < -a / 2 + (i + 0.5) * cell < x1 and y0 < -b / 2 + (j + 0.5) * cell < y1
                       for x0, y0, x1, y1 in holes)]
    at = draw(st.lists(st.sampled_from(free), min_size=3, max_size=5, unique=True))
    kinds = [draw(st.sampled_from(["screws", "screws", "mean"])) for _ in at]
    counts = [draw(st.integers(2, 4)) for _ in at]
    lift = draw(st.floats(-40.0, 40.0))
    t = draw(st.floats(4.0, 15.0))
    pats = [((x, y), k, c, lift if n == 0 else 0.0) for n, ((x, y), k, c) in enumerate(zip(at, kinds, counts))]
    return grid(a, b, nx, ny, holes), t, pats, 0.3 * cell


def build(tris, t, pats, s, origin=(0.0, 0.0, 0.0), rot=np.eye(3), turn=0.0, shift=(0.0, 0.0), flip=False):
    """The plate and its patches, the world turned by `rot` about the origin then moved to `origin`; the plate frame
    turned in the plane by `turn`, its origin moved by `shift` in the plane, and flipped over (e1 and e2 swapped) by
    `flip` (the same plate, other coordinates)."""
    c, sn = math.cos(turn), math.sin(turn)
    e1, e2 = np.array([c, sn, 0.0]), np.array([-sn, c, 0.0])
    if flip:
        e1, e2 = e2, e1
    o = np.array([shift[0], shift[1], 0.0])
    local = np.stack([(tris - o[:2]) @ e1[:2], (tris - o[:2]) @ e2[:2]], axis=-1)  # plate coordinates
    w = lambda p: rot @ np.asarray(p, float) + origin  # noqa: E731
    plate = Plate(w(o), rot @ e1, rot @ e2, local, t, E_AL, NU_AL)
    patches = [Patch(w((x, y, z)), [w(p) for p in group(x, y, s, k)], kind, d=5.0) for (x, y), kind, k, z in pats]
    return plate, patches


def _rotation(a, b, c):
    def r(axis, t):
        k = np.zeros((3, 3))
        k[[2, 0, 1], [1, 2, 0]] = axis
        k = k - k.T
        return np.eye(3) + math.sin(t) * k + (1 - math.cos(t)) * k @ k

    return r(np.array([1.0, 0, 0]), a) @ r(np.array([0, 1.0, 0]), b) @ r(np.array([0, 0, 1.0]), c)


@given(plates(), st.sampled_from(["stiff", "soft"]))
def test_k_is_symmetric_psd_with_exactly_the_six_rigid_motions_as_its_null_space(case, coupling):
    tris, t, pats, s = case
    m = condense(*build(tris, t, pats, s), coupling)
    k = m.K
    assert np.array_equal(k, k.T)
    d = np.sqrt(np.diag(k))
    ev = np.linalg.eigvalsh(k / d[:, None] / d[None, :])
    assert ev[0] > -1e-10 * ev[-1], ev[:8]
    assert int((ev < 1e-10 * ev[-1]).sum()) == 6 and ev[6] > 1e-8 * ev[-1], ev[:8]
    assert m.null == 6 and m.residual < 1e-12


@given(plates())
def test_the_stiff_end_is_at_least_the_soft_end_in_every_direction(case):
    """Rigid at the screw centres ⊂ the mean over the same points: K_stiff − K_soft is PSD, so at every node under
    any hold the stiff end's compliance is the lesser."""
    tris, t, pats, s = case
    plate, patches = build(tris, t, pats, s)
    stiff, soft = condense(plate, patches, "stiff"), condense(plate, patches, "soft")
    gap = np.linalg.eigvalsh(stiff.K - soft.K)
    assert gap[0] >= -1e-9 * np.abs(stiff.K).max(), gap[:3]
    held = [i for i in range(6)] + [6 + i for i in range(3)] + [12 + i for i in range(3)]
    free = [i for i in range(len(stiff.K)) if i not in held]
    for i in free:  # each free dof's compliance with the first node clamped and the next two pinned
        f = np.zeros(len(free))
        f[free.index(i)] = 1.0
        cs = np.linalg.solve(stiff.K[np.ix_(free, free)], f)[free.index(i)]
        cm = np.linalg.solve(soft.K[np.ix_(free, free)], f)[free.index(i)]
        assert cs <= cm * (1 + 1e-7), (i, cs, cm)


@given(plates(), st.sampled_from(["stiff", "soft"]), st.floats(0.0, 6.28),
       st.tuples(st.floats(-50, 50), st.floats(-50, 50)), st.booleans(), st.tuples(st.floats(0, 6.28), st.floats(0, 6.28), st.floats(0, 6.28)),
       st.tuples(st.floats(-500, 500), st.floats(-500, 500), st.floats(-500, 500)))
def test_k_is_the_same_in_any_plate_frame_and_turns_with_the_plate(case, coupling, turn, shift, flip, angles, at):
    tris, t, pats, s = case
    base = condense(*build(tris, t, pats, s), coupling).K
    same = condense(*build(tris, t, pats, s, turn=turn, shift=shift, flip=flip), coupling).K
    scale = np.abs(base).max()
    assert np.allclose(same, base, rtol=0, atol=1e-9 * scale)
    rot = _rotation(*angles)
    moved = condense(*build(tris, t, pats, s, origin=np.array(at), rot=rot, turn=turn, flip=flip), coupling).K
    big = np.kron(np.eye(2 * len(pats)), rot.T)  # the moved node's dofs back to the base's axes
    assert np.allclose(moved, big.T @ base @ big, rtol=0, atol=1e-9 * scale)

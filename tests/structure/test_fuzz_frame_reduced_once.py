"""The frame solver's speed (perf restart, from track A): `solve` reduces the stiffness and its kinematic reference
onto the base ties' null space Z0 once, and solves each state of its active set on a space within Z0's columns
(`_equilibrium` with `base`), never re-reducing the frame's 6n dofs. The invariant: on random frames (R2's chains:
random held dofs, random springs, free dofs) with random one-way rows on top, the reduced equilibrium decides as the
full one does (the same verdict, a mechanism's motion and a solution's displacements alike to the solve's rounding) and
refuses as it does.

The oracle holds where the full solve's own answer does not hang on the null space's basis: a null space's basis is
any orthonormal one (the SVD's pick), yet the Jacobi scaling of the reduced stiffness is not invariant to it, so on
about 1 in 2000 of these frames the full solve itself reads another verdict or motion in a turned basis (measured on
6000: 3, each also one where the reduced solve differed; never the reduced alone). Those are left out (`_robust`).

    uv run pytest -q -p no:randomly tests/structure/test_fuzz_frame_reduced_once.py --hypothesis-profile=fuzz
"""
import numpy as np
from hypothesis import assume, given
from hypothesis import strategies as st

import aicad.structure.frame as fr
from tests.structure.test_fuzz_r2_linear import frames

# two solves of one frame, its products taken in another order, agree to its conditioning (`TOO_SOFT`: ε·1e13 of
# the largest reading, as `test_fuzz_r3_kinematic.READ`)
READ = 2 * fr.ROUNDED * fr.TOO_SOFT


def _model(f, fixed):
    """`solve`'s K, kinematic reference and base null space Z0 for `f` held at `fixed`."""
    n = len(f.nodes)
    Km, _ = fr._members(f)
    K = fr._add_springs(Km, f.springs) if f.springs else Km
    ell = fr._length_scale(f)
    Kref = fr._add_springs(fr.kinematic(f, ell), f.springs, [fr.reference(s.k, fr._spring_scale(ell)) for s in f.springs])
    base = [row for t in f.ties for row, _ in fr._rows(f, t, n)]
    for node, dofs in fixed.items():
        for d in dofs:
            row = np.zeros(6 * n)
            row[6 * node + d] = 1.0
            base.append(row)
    Z0 = fr._null(np.array(base) if base else np.zeros((0, 6 * n)), 6 * n)
    return K, Kref, Z0


def _contacts(draw, n):
    """1 to 4 one-way rows: a node pressed along a random direction against another node or the ground."""
    rows = []
    for _ in range(draw(st.integers(1, 4))):
        j = draw(st.integers(0, n - 1))
        i = draw(st.integers(-1, n - 1))
        normal = np.array([draw(st.floats(-1.0, 1.0)) for _ in range(3)])
        if not float(np.linalg.norm(normal)) > 0.1:
            normal = np.array([0.0, 0.0, 1.0])
        normal = normal / np.linalg.norm(normal)
        row = np.zeros(6 * n)
        row[6 * j:6 * j + 3] += normal
        if 0 <= i != j:
            row[6 * i:6 * i + 3] -= normal
        rows.append(row)
    return np.array(rows)


def _outcome(K, F, Z, Kref, base=None):
    try:
        u, motion = fr._equilibrium(K, F, Z, Kref, base)
    except fr._Ambiguous:
        return "no-gap", None
    except fr._TooSoft:
        return "too-soft", None
    return ("mechanism", motion) if motion is not None else ("solved", u)


def _same(a, b) -> bool:
    if a[0] != b[0]:
        return False
    if a[1] is None:
        return True
    return float(np.abs(a[1] - b[1]).max()) <= READ * float(np.abs(a[1]).max()) + 1e-12


def _robust(K, F, Z, Kref, full) -> bool:
    """Whether the full solve's answer stands in two other bases of the same space (Z turned by fixed rotations)."""
    for seed in (1, 2):
        R = np.linalg.qr(np.random.default_rng(seed).standard_normal((Z.shape[1],) * 2))[0]
        if not _same(full, _outcome(K, F, Z @ R, Kref)):
            return False
    return True


@given(frames(), st.data())
def test_the_reduced_active_set_state_decides_as_the_full_one(frame, data):
    f, fixed, load = frame
    n = len(f.nodes)
    K, Kref, Z0 = _model(f, fixed)
    F = np.zeros(6 * n)
    for node, v in load.items():
        F[6 * node:6 * node + 6] += v
    rows = _contacts(data.draw, n)
    N = fr._null(rows @ Z0, Z0.shape[1], float(np.abs(rows).max())) if Z0.shape[1] else np.zeros((0, 0))
    full = _outcome(K, F, Z0 @ N, Kref)
    assume(_robust(K, F, Z0 @ N, Kref, full))
    reduced = _outcome(Z0.T @ K @ Z0, F, N, Z0.T @ Kref @ Z0, Z0)
    assert full[0] == reduced[0], (full[0], reduced[0])
    if full[1] is not None:
        want, got = full[1], reduced[1]
        assert got.shape == want.shape == (6 * n,)
        scale = float(np.abs(want).max())
        assert float(np.abs(got - want).max()) <= READ * scale + 1e-12, (float(np.abs(got - want).max()), scale)


@given(frames())
def test_with_no_contact_engaged_the_reduced_state_is_the_base_space(frame):
    """The active set's first state with nothing engaged (`space` of an empty set: the identity on Z0's columns)
    decides as Z0 itself does."""
    f, fixed, load = frame
    n = len(f.nodes)
    K, Kref, Z0 = _model(f, fixed)
    F = np.zeros(6 * n)
    for node, v in load.items():
        F[6 * node:6 * node + 6] += v
    full = _outcome(K, F, Z0, Kref)
    assume(_robust(K, F, Z0, Kref, full))
    reduced = _outcome(Z0.T @ K @ Z0, F, np.eye(Z0.shape[1]), Z0.T @ Kref @ Z0, Z0)
    assert full[0] == reduced[0]
    if full[1] is not None:
        scale = float(np.abs(full[1]).max())
        assert float(np.abs(reduced[1] - full[1]).max()) <= READ * scale + 1e-12

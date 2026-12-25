"""R3 Task 7's property (spec §3, §10.1 "The first mode"): Dunkerley ≤ lumped ≤ Rayleigh on one mass model. A random
SPD stiffness K over n dofs, a random carry T from them to m mass dofs (as the loop's rigid arms are: any linear
map), diagonal-positive M: F = T·K⁻¹·Tᵀ, and Rayleigh's quotient on the static shape under a random load."""
import numpy as np
from hypothesis import assume, given
from hypothesis import strategies as st

from aicad.kits.structure.modes import band, dunkerley, lumped_mode, rayleigh


@st.composite
def models(draw):
    n = draw(st.integers(1, 12))
    m = draw(st.integers(1, n))
    seed = draw(st.integers(0, 2**32 - 1))
    rng = np.random.default_rng(seed)
    a = rng.normal(size=(n, n)) * 10.0 ** rng.uniform(-2, 3, size=n)  # columns over five decades
    K = a @ a.T + 10.0 ** draw(st.floats(-6, 1)) * np.eye(n)
    T = rng.normal(size=(m, n))
    if draw(st.booleans()):
        T[:, : max(1, n // 2)] = 0.0  # mass only on some dofs
        T[:, -1] += 1.0
    M = np.diag(10.0 ** rng.uniform(-3, 2, size=m))
    f = rng.normal(size=n)
    return K, T, M, f


@given(models())
def test_dunkerley_lumped_rayleigh_are_ordered(model):
    K, T, M, f = model
    F = T @ np.linalg.solve(K, T.T)
    u = np.linalg.solve(K, f)
    q = T @ u
    if float(q @ M @ q) <= 1e-12 * float(f @ u) * np.trace(M) * np.trace(F) or float(f @ u) <= 0:
        return  # the load moves no mass: Rayleigh reads infinity, the order holds trivially
    d, lumped, r = dunkerley(F, M), lumped_mode(F, M), rayleigh(float(f @ u), q, M)
    assert d <= lumped * (1 + 1e-9), (d, lumped)
    assert lumped <= r * (1 + 1e-6), (lumped, r)
    got = band(F, M, float(f @ u), q)
    assert got.dunkerley <= got.lumped <= got.rayleigh


@given(models(), st.data())
def test_holding_dofs_keeps_the_order_and_is_the_held_model(model, data):
    """Conditioning on unit loads at random held dofs (`modes.held`) is the model with those dofs removed from K, and
    Dunkerley ≤ lumped ≤ Rayleigh holds on it."""
    from aicad.kits.structure.modes import held

    K, T, M, f = model
    n = K.shape[0]
    # a stiffness conditioned as a frame's reduced K is (the kinematic reference refuses past TOO_SOFT): past 1e8 the
    # Schur complement's cancellation, not the model, decides the last digits
    assume(n >= 2 and np.linalg.cond(K) < 1e8)
    fix = sorted(data.draw(st.sets(st.integers(0, n - 1), min_size=1, max_size=n - 1)))
    keep = [i for i in range(n) if i not in fix]
    P = np.eye(n)[:, fix]
    G = np.linalg.inv(K)
    TP = np.hstack([T.T, P])  # unit loads at the masses and at the held dofs
    Ucols = G @ TP
    u = G @ f
    Q, H = T @ np.hstack([Ucols, u[:, None]]), P.T @ np.hstack([Ucols, u[:, None]])
    m = T.shape[0]
    F_c, work_c, q_c = held(Q[:, :m], Q[:, m:-1], H[:, m:-1], float(f @ u), Q[:, -1], H[:, -1])
    Kk = K[np.ix_(keep, keep)]
    Tk = T[:, keep]
    direct = Tk @ np.linalg.solve(Kk, Tk.T)
    # the Schur complement cancels: its error is rounding's in F_mm (cond(K)·eps of it), not of what is left
    free = np.abs(Q[:, :m]).max()
    assert np.allclose(F_c, direct, rtol=1e-6, atol=1e3 * np.finfo(float).eps * np.linalg.cond(K) * free)
    # the order where the held dofs leave at least a percent of the masses' compliance (cancellation mild)
    assume(np.abs(direct).max() > 1e-2 * free)
    if float(q_c @ M @ q_c) <= 1e-9 * max(float(work_c), 1e-300) * np.trace(M) * max(np.trace(F_c), 1e-300) \
            or work_c <= 1e-12 * float(f @ u):
        return
    got = band(F_c, M, work_c, q_c)
    assert got.dunkerley <= got.lumped <= got.rayleigh


@given(st.integers(1, 5), st.integers(0, 2**32 - 1))
def test_carry_reads_a_rigid_motion_exactly(count, seed):
    """Any nodes, any centre, any small rigid motion (v, ω): every mass point reads v + ω × c and ω."""
    from aicad.kits.structure.modes import MassPoint, carry

    rng = np.random.default_rng(seed)
    places = rng.uniform(-500, 500, size=(count, 3))
    centre = rng.uniform(-500, 500, size=3)
    v, w = rng.normal(size=3), rng.normal(size=3) * 1e-3
    mp = MassPoint("p", 1.0, tuple(centre), tuple(map(tuple, np.eye(3))), tuple(range(count)),
                   tuple(map(tuple, places)))
    u = np.concatenate([np.r_[v + np.cross(w, p), w] for p in places])
    expected = np.r_[v + np.cross(w, centre), w]
    assert np.allclose(carry([mp], count) @ u, expected, rtol=1e-10, atol=1e-12 * np.abs(expected).max())


@st.composite
def block_masses(draw):
    """`mass_matrix`'s shape: m positive semidefinite 6 x 6 blocks on the diagonal, some singular (a point mass with
    no rotary inertia), over five decades."""
    m = draw(st.integers(1, 30))
    rng = np.random.default_rng(draw(st.integers(0, 2**32 - 1)))
    M = np.zeros((6 * m, 6 * m))
    for i in range(m):
        a = rng.normal(size=(6, draw(st.integers(1, 6)))) * 10.0 ** rng.uniform(-3, 2)
        M[6 * i:6 * i + 6, 6 * i:6 * i + 6] = a @ a.T
    return M


@given(block_masses())
def test_a_block_diagonal_root_is_the_full_one(M):
    # perf restart (2026-10-26): `_half` takes a block-diagonal M by its blocks; it is the full eigensolve's M½
    from aicad.kits.structure.modes import _half

    w, v = np.linalg.eigh(M)
    full = (v * np.sqrt(np.clip(w, 0.0, None))) @ v.T
    got = _half(M)
    scale = max(float(np.abs(full).max()), 1e-300)
    assert np.allclose(got, full, rtol=0, atol=1e-6 * scale)
    assert np.allclose(got @ got, M, rtol=0, atol=1e-9 * float(np.abs(M).max()))
    assert np.allclose(got, got.T, rtol=0, atol=1e-12 * scale)

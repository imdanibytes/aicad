"""R3 Task 7's property (spec §3, §10.1 "The first mode"): Dunkerley ≤ lumped ≤ Rayleigh on one mass model. A random
SPD stiffness K over n dofs, a random carry T from them to m mass dofs (as the loop's rigid arms are: any linear
map), diagonal-positive M: F = T·K⁻¹·Tᵀ, and Rayleigh's quotient on the static shape under a random load."""
import numpy as np
from hypothesis import given
from hypothesis import strategies as st

from aicad.structure.modes import band, dunkerley, lumped_mode, rayleigh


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

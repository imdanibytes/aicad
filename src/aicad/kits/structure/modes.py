"""R3 spec §3: the first mode as a band. A loop's masses as `MassPoint`s (a part's mass and rotary inertia at its
centre), each carried from frame nodes by rigid arms (`carry`): one node, or several as an RBE3-style mean, the
centre's six motions the mean of each node's motion carried rigidly to it (u + θ × r, θ). Unit loads at each mass
point's six dofs give the mass-point compliance F = T·K⁺·Tᵀ (the kernel's, on the pose's factorisation), and then:

- Dunkerley's bound (`dunkerley`): 1/ω² = trace(M·F), a lower bound;
- the lumped mode (`lumped_mode`): 1/ω² = λ_max(M½·F·M½), the discrete model's own first mode;
- Rayleigh's quotient (`rayleigh`) on a static shape u under a load f: ω² = f·u / (Tu)ᵀM(Tu), an upper bound.

For one K, one T and one M the three are ordered by construction: trace ≥ λ_max for a positive semidefinite matrix,
and the lumped mode is the minimum of the Rayleigh quotient uᵀKu / uᵀTᵀMTu over every u, which the static shape is
one of (fᵀu = uᵀKu). `band` computes them together and holds them to that order.

Held dofs (`held`): the loop solved with only the work held, a node held as well is conditioned on
by unit loads at its dofs: F_c = F_mm − F_mf·F_ff⁺·F_fm is exactly the compliance with those dofs at zero (the Schur
complement of the held block), and the static shape conditioned the same way (its reactions at the held dofs added) is
the constrained model's own, so the order holds on it too.

Units: N, mm, kg (rotary inertia kg·mm²), so F·M is in 1e-3 s² and f = √(1000/λ)/2π Hz. Pure numpy."""
import math
from dataclasses import dataclass

import numpy as np

from aicad.strength.frame import jacobi_scale

# the ordering's slack, relative: rounding in F's solve, its symmetrisation and a held block's Schur complement (whose
# cancellation reads about 1e-6 on a stiffness over five decades, the fuzz's); a model inconsistent with itself is off
# by its stiffnesses' ratio, orders more
ORDER_TOL = 1e-4


@dataclass(frozen=True)
class MassPoint:
    """A lumped mass: `name` (its part), `kg`, its `centre` (mm), its rotary `inertia` about the centre (3 x 3,
    kg·mm², world axes), and the frame `nodes` that carry it with each node's place (`places`, mm, where it stands at
    the pose): its six motions the mean of each node's carried rigidly to the centre."""

    name: str
    kg: float
    centre: tuple
    inertia: tuple
    nodes: tuple
    places: tuple

    def matrix(self) -> np.ndarray:
        """Its 6 x 6 mass matrix: kg on the translations, the inertia on the rotations."""
        m = np.zeros((6, 6))
        m[:3, :3] = np.eye(3) * self.kg
        m[3:, 3:] = np.asarray(self.inertia, float)
        return m


def _rigid(r) -> np.ndarray:
    """The 6 x 6 map from a node's motion (u, θ) to a point at arm `r` from it carried rigidly: (u + θ × r, θ)."""
    rx, ry, rz = r
    t = np.eye(6)
    t[:3, 3:] = -np.array([[0.0, -rz, ry], [rz, 0.0, -rx], [-ry, rx, 0.0]])  # θ × r = -[r]× θ
    return t


def carry(masses: list, n: int) -> np.ndarray:
    """T (6m x 6n): each mass point's six motions from the frame's `n` nodes' (node by node, u v w θx θy θz), the mean
    of its nodes' rigid carries. A part moving rigidly reads exactly that motion at its centre, whatever its nodes."""
    T = np.zeros((6 * len(masses), 6 * n))
    for i, mp in enumerate(masses):
        w = 1.0 / len(mp.nodes)
        for node, place in zip(mp.nodes, mp.places):
            T[6 * i:6 * i + 6, 6 * node:6 * node + 6] += w * _rigid(np.subtract(mp.centre, place))
    return T


def held(F_mm: np.ndarray, F_mf: np.ndarray, F_ff: np.ndarray, work: float, q: np.ndarray, h: np.ndarray):
    """`(F_c, work_c, q_c)`: the mass-point compliance and a static shape with dofs `f` held at zero (the module's
    docstring). `F_mm` (6m x 6m) the masses', `F_mf` their motions under unit loads at the held dofs, `F_ff` the held
    dofs' own; `work` f·u, `q` the masses' and `h` the held dofs' motions in the shape. The shape's reactions at the
    held dofs, λ = −F_ff⁺·h, add F_mf·λ to `q` and h·λ to the work (reciprocity: the load's work through a held dof's
    unit solution is that dof's motion under the load). Redundant holds (a dof the others already fix) are read by the
    pseudo-inverse, taken on F_ff scaled to a unit diagonal: its translations (mm/N) and rotations (rad/N·mm) differ
    by the square of a length, so unscaled a stiff rotation reads as a redundant hold and is let go."""
    F_ff = _sym(F_ff)
    if not F_ff.size:
        return _sym(F_mm), work, np.asarray(q, float)
    d = jacobi_scale(F_ff)
    S = np.linalg.pinv(F_ff / np.outer(d, d), rcond=1e-12, hermitian=True) / np.outer(d, d)
    F_mf = np.asarray(F_mf, float)
    lam = -S @ np.asarray(h, float)
    return _sym(_sym(F_mm) - F_mf @ S @ F_mf.T), float(work + np.asarray(h, float) @ lam), np.asarray(q) + F_mf @ lam


def mass_matrix(masses: list) -> np.ndarray:
    """M (6m x 6m), block diagonal: each mass point's `matrix()`."""
    M = np.zeros((6 * len(masses), 6 * len(masses)))
    for i, mp in enumerate(masses):
        M[6 * i:6 * i + 6, 6 * i:6 * i + 6] = mp.matrix()
    return M


def _hz(lam: float) -> float:
    return math.sqrt(1000.0 / lam) / (2 * math.pi) if lam > 0 else math.inf


def _half(M: np.ndarray) -> np.ndarray:
    """M½, the symmetric square root of a symmetric positive semidefinite M. A block-diagonal M of 6 x 6 blocks
    (`mass_matrix`'s) by its blocks, each its own block's root: the same M½, without the full eigensolve that took
    most of a router pose's first modes (perf restart, 2026-10-26: 28s of `band`'s 38s)."""
    M = (M + M.T) / 2
    n = M.shape[0]
    if n and n % 6 == 0:
        m = n // 6
        blocks = M.reshape(m, 6, m, 6).transpose(0, 2, 1, 3)  # blocks[i, j]: M's (i, j) 6 x 6 block
        diag = blocks[np.arange(m), np.arange(m)]
        off = blocks.copy()
        off[np.arange(m), np.arange(m)] = 0.0
        if not off.any():
            w, v = np.linalg.eigh(diag)
            h = (v * np.sqrt(np.clip(w, 0.0, None))[:, None, :]) @ v.transpose(0, 2, 1)
            out = np.zeros_like(M)
            for i in range(m):
                out[6 * i:6 * i + 6, 6 * i:6 * i + 6] = h[i]
            return out
    w, v = np.linalg.eigh(M)
    return (v * np.sqrt(np.clip(w, 0.0, None))) @ v.T


def _sym(F: np.ndarray) -> np.ndarray:
    F = np.asarray(F, float)
    return (F + F.T) / 2


def dunkerley(F: np.ndarray, M: np.ndarray, h: np.ndarray | None = None) -> float:
    """Dunkerley's lower bound on the first mode (Hz): 1/ω² = trace(M·F). `h`: M½, when already made."""
    h = _half(M) if h is None else h
    return _hz(float(np.trace(h @ _sym(F) @ h)))


def lumped_mode(F: np.ndarray, M: np.ndarray, h: np.ndarray | None = None) -> float:
    """The lumped model's first mode (Hz): 1/ω² the largest eigenvalue of M½·F·M½ (a symmetric eigensolve). `h`:
    M½, when already made."""
    h = _half(M) if h is None else h
    return _hz(float(np.linalg.eigvalsh(h @ _sym(F) @ h)[-1]))


def rayleigh(work: float, q: np.ndarray, M: np.ndarray) -> float:
    """Rayleigh's quotient (Hz) on a static shape: `work` f·u (N·mm) under its load, `q` the mass points' motions in
    it (6m, mm and rad): ω² = 1000·work / qᵀMq, an upper bound on the first mode."""
    q = np.asarray(q, float)
    den = float(q @ M @ q)
    if den <= 0 or work <= 0:
        return math.inf
    return math.sqrt(1000.0 * work / den) / (2 * math.pi)


@dataclass(frozen=True)
class Modes:
    """The first mode's band (Hz): `dunkerley` ≤ `lumped` ≤ `rayleigh`."""

    dunkerley: float
    lumped: float
    rayleigh: float


def band(F: np.ndarray, M: np.ndarray, work: float, q: np.ndarray) -> Modes:
    """The three on one mass model (the module's docstring), their order asserted: out of it by more than
    `ORDER_TOL` is a model inconsistent with itself (F, the shape and M from different stiffnesses), never rounding."""
    h = _half(M)  # one M½ for both
    d, lumped, r = dunkerley(F, M, h), lumped_mode(F, M, h), rayleigh(work, q, M)
    if not (d <= lumped * (1 + ORDER_TOL) and lumped <= r * (1 + ORDER_TOL)):
        raise ArithmeticError(f"the first mode's bounds are out of order: Dunkerley {d:.6g}, lumped {lumped:.6g}, "
                              f"Rayleigh {r:.6g}Hz (one mass model and one stiffness give them in order)")
    return Modes(min(d, lumped), lumped, max(r, lumped))

"""Q3 sketch (scratch, NOT src): E1's frame solver with a spring element, as R2 §1 asks.

`Spring(i, j, k, frame)`: a stiffness between two nodes at one point (as a `Tie` is), `k` a (6,) diagonal or a (6, 6)
matrix in the spring's own rows (`frame`: rows 0..2 the directions it acts along, dofs 3..5 about them, as a Tie's),
assembled beside the members as Tᵀ [k −k; −k k] T with T = kron(I4, R). The spring's force on j (what j takes from
i) is −k (R u_j − R u_i)... i.e. f_j = −k·δ with δ = R(u_j − u_i) ⊕ R(θ_j − θ_i).

`solve_s(frame, fixed, loads, springs)` is `aicad.structure.frame.solve` copied verbatim with three additions, each
marked `# R2 sketch:` below:
  1. springs assembled into K after the beams;
  2. `_checked` extended: a spring's nodes at one point (AT_ONE_POINT), its k symmetric and positive semi-definite;
  3. the solution carries each spring's force and each element's strain energy ½uₑᵀKₑuₑ (beams and springs), so
     every term's share of F·u is its energy over the total (Clapeyron: the ties do no work, C u = 0).
Everything else (null space of the ties, active set, mechanism test, forces by lstsq) is untouched.

`Reduced` (Q2): the same equilibrium, factored once (Z0, Kr = Z0ᵀKZ0 by Cholesky) and reused for several load vectors
and for several spring bands (Kr = Z0ᵀK_mZ0 + Σ Z0ᵀK_sZ0, the springs' parts kept apart), valid while no one-way tie
changes state."""
import time
from dataclasses import dataclass, field

import numpy as np

from aicad.errors import AicadError
from aicad.structure import frame as F
from aicad.structure.frame import (AT_ONE_POINT, ROUNDING, Frame, Solution, Unsolved, _axes, _checked, _condense,
                                   _equilibrium, _null, _rows, beam_local)

IDENTITY = ((1.0, 0.0, 0.0), (0.0, 1.0, 0.0), (0.0, 0.0, 1.0))


@dataclass
class Spring:
    """A stiffness between nodes `i` and `j` (at one point): `k` (6,) along/about `frame`'s rows (N/mm, N·mm/rad), or
    a full (6, 6) in those rows; `tag` what it is (a carriage, a drive, a joint)."""

    i: int
    j: int
    k: object
    frame: tuple = IDENTITY
    tag: object = None

    def local(self) -> np.ndarray:
        k = np.asarray(self.k, float)
        k = np.diag(k) if k.ndim == 1 else k
        return np.block([[k, -k], [-k, k]])

    def T(self) -> np.ndarray:
        return np.kron(np.eye(4), np.asarray(self.frame, float))

    def idx(self) -> np.ndarray:
        return np.r_[6 * self.i:6 * self.i + 6, 6 * self.j:6 * self.j + 6]

    def global_(self) -> np.ndarray:
        T = self.T()
        return T.T @ self.local() @ T


@dataclass
class SolutionS(Solution):
    spring_forces: list = field(default_factory=list)  # per spring (6,): j's force and moment from i, its rows
    beam_energy: np.ndarray = None  # per beam: ½ uₑᵀ Kₑ uₑ (N·mm)
    spring_energy: np.ndarray = None  # per spring


def _checked_s(frame: Frame, springs) -> None:
    _checked(frame)
    for s in springs:  # R2 sketch (2): a spring holds one point, as a joint does; its k a stiffness
        gap = float(np.linalg.norm(np.subtract(frame.nodes[s.j], frame.nodes[s.i])))
        if gap > AT_ONE_POINT:
            raise AicadError(f"a spring between frame nodes {s.i} and {s.j} {gap:.3g}mm apart ({s.tag}): a spring "
                             f"acts at one point; bring its nodes there with arms")
        k = np.asarray(s.k, float)
        k = np.diag(k) if k.ndim == 1 else k
        if not np.allclose(k, k.T) or np.linalg.eigvalsh(k).min() < -1e-12 * max(abs(k).max(), 1e-300):
            raise AicadError(f"a spring's stiffness is symmetric and not negative ({s.tag})")


def assemble(frame: Frame, springs=()):
    """K (members and springs) and the beams' (T, kl, idx), as `solve` builds them."""
    n = len(frame.nodes)
    K = np.zeros((6 * n, 6 * n))
    kept = []
    for b in frame.beams:
        L, R = _axes(frame.nodes[b.i], frame.nodes[b.j], b.y)
        kl = beam_local(b.E, b.G, b.A, b.Iy, b.Iz, b.J, b.Ay, b.Az, L)
        T = np.kron(np.eye(4), R)
        idx = np.r_[6 * b.i:6 * b.i + 6, 6 * b.j:6 * b.j + 6]
        K[np.ix_(idx, idx)] += T.T @ kl @ T
        kept.append((T, kl, idx))
    for s in springs:  # R2 sketch (1): a spring beside the members
        idx = s.idx()
        K[np.ix_(idx, idx)] += s.global_()
    return K, kept


def solve_s(frame: Frame, fixed: dict, loads: dict, springs=(), *, passes: int | None = None) -> SolutionS:
    """`aicad.structure.frame.solve` with springs (see the module's docstring)."""
    _checked_s(frame, springs)
    n = len(frame.nodes)
    K, kept = assemble(frame, springs)
    F_ = np.zeros(6 * n)
    for node, f in loads.items():
        F_[6 * node:6 * node + 6] += f
    base, owner = [], []
    one: dict = {}
    for k, t in enumerate(frame.ties):
        for row, d in _rows(frame, t, n):
            if t.one_way:
                one[k] = row
            else:
                base.append(row)
                owner.append((k, d))
    for node, dofs in fixed.items():
        for d in dofs:
            row = np.zeros(6 * n)
            row[6 * node + d] = 1.0
            base.append(row)
            owner.append((("fixed", node), d))
    Cb = np.array(base) if base else np.zeros((0, 6 * n))
    Z0 = _null(Cb, 6 * n)
    cap = passes if passes is not None else 8 + 4 * len(one)
    scale = max(1.0, float(np.abs(F_).max()) if F_.size else 0.0)
    engaged = set(one)

    def space(active):
        if not active:
            return Z0
        rows = np.array([one[k] for k in sorted(active)])
        return Z0 @ _null(rows @ Z0, Z0.shape[1], float(np.abs(rows).max()))

    P, slaves = _condense(frame, fixed, n)
    armed = {k for k, _ in slaves}
    rest = [(row, who) for row, who in zip(base, owner) if who[0] not in armed]
    rest_P = np.array([row for row, _ in rest]) @ P if rest else np.zeros((0, P.shape[1]))
    arm_rows = {k: _rows(frame, frame.ties[k], n) for k, _ in slaves}

    def forces_of(u, active):
        order = sorted(active)
        rows = [row for row, _ in rest] + [one[k] for k in order]
        who = [w for _, w in rest] + [(k, 0) for k in order]
        residual = K @ u - F_
        C = np.vstack([rest_P, np.array([one[k] for k in order]) @ P]) if order else rest_P
        lam = np.linalg.lstsq(C.T, P.T @ residual, rcond=None)[0] if len(C) else np.zeros(0)
        out: dict = {}
        for (k, dof), value in zip(who, lam):
            out.setdefault(k, np.zeros(6))[dof] = value
        left = residual - (np.array(rows).T @ lam if rows else 0.0)
        for k, j in slaves:
            f = left[6 * j:6 * j + 6].copy()
            out[k] = f
            for row, d in arm_rows[k]:
                left = left - row * f[d]
        return out

    u, motion = _equilibrium(K, F_, space(engaged))
    if motion is not None:
        raise Unsolved(motion.reshape(n, 6))
    forces, converged = forces_of(u, engaged), False
    for _ in range(cap):
        pulling = {k: forces.get(k, np.zeros(6))[0] for k in engaged}
        worst = min(pulling, key=lambda k: (pulling[k], k), default=None)
        if worst is None or pulling[worst] >= -ROUNDING * scale:
            converged = True
            break
        engaged.discard(worst)
        while True:
            target, motion = _equilibrium(K, F_, space(engaged))
            step = (target - u) if motion is None else motion
            size = max(float(np.abs(step).max()), 1e-300)
            alpha, closing = (1.0 if motion is None else np.inf), None
            room = ROUNDING * max(size, float(np.abs(u).max()))
            for k in sorted(set(one) - engaged):
                rate = float(one[k] @ step)
                gap = max(float(one[k] @ u), 0.0)
                if rate < -1e-9 * size and (motion is not None or gap + rate < -room):
                    if gap / -rate < alpha:
                        alpha, closing = gap / -rate, k
            if closing is None and motion is not None:
                raise Unsolved(motion.reshape(n, 6))
            u = u + alpha * step
            if closing is None:
                break
            engaged.add(closing)
        forces = forces_of(u, engaged)
    if not converged:
        u, motion = _equilibrium(K, F_, space(engaged))
        if motion is not None:
            raise Unsolved(motion.reshape(n, 6))
        forces = forces_of(u, engaged)
    ends = [kl @ (T @ u[idx]) for T, kl, idx in kept]
    tie_forces = [forces.get(k, np.zeros(6)) for k in range(len(frame.ties))]
    reactions = {node: np.array([forces.get(("fixed", node), np.zeros(6))[d] for d in range(6)]) for node in fixed}
    # R2 sketch (3): each spring's force and every element's strain energy
    beam_energy = np.array([0.5 * float((T @ u[idx]) @ e) for (T, kl, idx), e in zip(kept, ends)])
    s_forces, s_energy = [], []
    for s in springs:
        R = np.asarray(s.frame, float)
        ue = u[s.idx()]
        d = np.r_[R @ (ue[6:9] - ue[0:3]), R @ (ue[9:12] - ue[3:6])]
        k = np.asarray(s.k, float)
        k = np.diag(k) if k.ndim == 1 else k
        s_forces.append(-k @ d)
        s_energy.append(0.5 * float(d @ k @ d))
    return SolutionS(u.reshape(n, 6), ends, tie_forces, reactions, sorted(set(one) - engaged), converged,
                     s_forces, beam_energy, np.array(s_energy))


class Reduced:
    """Q2: one frame's ties eliminated once (Z0), its members' and each spring's reduced stiffness kept apart, so a
    band's K is A + Σ αₛBₛ and each is factored once (Cholesky) for any number of load vectors. No one-way ties
    (or all of them engaged: a state fixed beforehand). `timing` records each step's seconds."""

    def __init__(self, frame: Frame, fixed: dict, springs=(), one_way="engaged"):
        n = len(frame.nodes)
        self.n = n
        self.timing = {}
        t = time.perf_counter()
        Km, _ = assemble(frame, ())
        self.timing["assemble"] = time.perf_counter() - t
        rows = []
        for t_ in frame.ties:
            if t_.one_way and one_way != "engaged":
                continue
            rows += [r for r, _ in _rows(frame, t_, n)]
        for node, dofs in fixed.items():
            for d in dofs:
                r = np.zeros(6 * n)
                r[6 * node + d] = 1.0
                rows.append(r)
        t = time.perf_counter()
        self.Z = _null(np.array(rows), 6 * n)
        self.timing["null space (SVD)"] = time.perf_counter() - t
        t = time.perf_counter()
        self.A = self.Z.T @ Km @ self.Z
        self.B = []
        for s in springs:
            G = np.zeros((6 * n, 12))
            G[s.idx(), np.arange(12)] = 1.0
            Zs = G.T @ self.Z  # (12, r): the spring's dofs in the reduced space
            self.B.append(Zs.T @ s.global_() @ Zs)
        self.timing["reduce"] = time.perf_counter() - t

    def factor(self, alphas=None):
        import scipy.linalg as sl

        Kr = self.A.copy()
        for a, B in zip(alphas if alphas is not None else [1.0] * len(self.B), self.B):
            Kr += a * B
        t = time.perf_counter()
        d = np.sqrt(np.abs(np.diag(Kr)))
        cho = sl.cho_factor(Kr / d[:, None] / d[None, :])
        self.timing["cholesky"] = time.perf_counter() - t
        return cho, d

    def solve(self, factored, loads_list):
        import scipy.linalg as sl

        cho, d = factored
        Fm = np.zeros((6 * self.n, len(loads_list)))
        for c, loads in enumerate(loads_list):
            for node, f in loads.items():
                Fm[6 * node:6 * node + 6, c] += f
        t = time.perf_counter()
        x = sl.cho_solve(cho, (self.Z.T @ Fm) / d[:, None]) / d[:, None]
        self.timing["back-substitute"] = time.perf_counter() - t
        return (self.Z @ x).T.reshape(len(loads_list), self.n, 6)

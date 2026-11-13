"""A frame reduced once and solved for many loads (`Linear`): its kinematic and rigid freedoms condensed, the
stiffness factored, each load set solved by substitution (`LinearSolution`). Split out of `structure.frame`, which
still serves these names (its module `__getattr__`)."""
import hashlib
from dataclasses import dataclass, field

import numpy as np

from aicad.errors import AicadError
from aicad.structure.frame import (
    BeamFrame, IllConditioned, Unsolved, _Ambiguous, _Free, _TooSoft, _at_one_point, _checked, _condense, _digest,
    _free_motions, _hold, _ill, _kinematic_beams, _kinematic_rows, _kinematic_supers, _length_scale, _loaded, _members,
    _null, _read, _relative_eigen, _relative_one, _rigid_null, _rows, _single, _spring_scale, _stiffness, _super_K,
    _super_idx, _too_soft, reference,
)


@dataclass
class LinearSolution:
    """`Linear.solve`'s readings, one per load: `u` (n, 6) each; `beam_energy` and `spring_energy` (per load, per
    element: N·mm); `spring_forces` (per load, per spring (6,): its force and moment on j in its rows); `work` (per
    load: ½F·u, N·mm, which the energies sum to); `modes` (per load: None, or with `keep=True` the free motion a load
    drives, (n, 6) as `Unsolved.mode`, its readings NaN); R3 `super_energy` (per load, per `Super`: N·mm)."""

    u: list
    beam_energy: np.ndarray
    spring_energy: np.ndarray
    spring_forces: list
    work: np.ndarray
    modes: list = field(default_factory=list)
    super_energy: np.ndarray | None = None


class Linear:
    """R2 (spec §4 "Solves"): a frame with no one-way ties, reduced once and solved for many springs' stiffnesses and
    many loads (the tip check's band ends, poses and directions). Its ties are eliminated once (the arms condensed by
    `_condense`, the null space of the other rows taken on what is left), its members' reduced stiffness `A` kept, and
    each spring's deformation rows on the reduced space `H`, so a solve is A + Hᵀ·diag(k)·H, one Cholesky and a
    back-substitution per load. `place` re-places the springs (a pose moves the guides and drives) without reducing
    again; `solve(..., ks=)` gives them other stiffnesses (a band's end).

    Free motions are classified as `solve` classifies them (spec §1), by the same rule: once on the kinematic reference
    (R3, spec §6: the members at s·D·P·D, `A_kin`, and every spring's non-zero dofs at `reference(k, _spring_scale)`)
    by its spectral gap (`_free_motions`; `IllConditioned` "no-gap" where there is none), cached per placement and zero
    pattern, so the band ends that share a zero pattern share it and a pose placed again finds its own; each band end
    is then solved on their complement by one Cholesky, the free motions held in the scaled metric (`_hold`) and taken
    out. A free motion a load drives (its work over `DRIVEN` of itself, per unit of the free motion at its own nodes:
    R2 fix A4) is a mechanism (`Unsolved`, or with `keep=True` that load's `modes` entry, the others solved). Where the
    band end's stiffness is too soft to read off the reference's free motions (`_read`) it is refused `IllConditioned`
    "too-soft", naming the members its loads bend, unless the band end's own null space is larger than the reference's
    (a member band zeroing a beam): then the relative cut on it decides each load not driven, as E1's did, so a load's
    verdict is its own, never its batch's. Springs or none (R3 review), the same reference, as `solve`. A Cholesky that
    did not throw is never taken as proof (`_read`'s pivot test). Out of `tip_ok`'s range (springs near zero, 1e-12 of
    typical, or far over `RIGID`, 1e15) the two solvers may differ on a verdict: both are then reading rounding.

    R3 (spec §1, the plan's Task 2): a `Super` is reduced once onto the dofs its nodes reach (`Z`'s rows there, its
    non-zero columns: its nodes' own where nothing ties them, but where ties spread them, as a null space of the tie
    rows makes `Z` dense, up to every column, so `S` is then dense r x r), so a band end's K for it
    (`solve(..., supers=)`, the stiff and soft couplings) is one Z_eᵀ·K·Z_e added to the reduced stiffness, as a
    spring's band end is: the same one Cholesky a solve, and no new classification (the kinematic reference holds a
    `Super` by its nodes' places alone).
    `solve` and `free_motions` run on `BLAS_THREADS` (half the cores: `_bounded_blas`, where the measurements are), the
    reduction (`__init__`, `members`: a few large products) on BLAS's own: `members` read 4.1s threaded and 12.4s on
    one thread with one build alone, 9.0s and 11.9s with two at once, so bounding it buys nothing."""

    def __init__(self, frame: BeamFrame, fixed: dict):
        _checked(frame)
        one = [t.tag for t in frame.ties if t.one_way]
        if one:
            raise AicadError(f"a linear frame has no one-way ties ({one[0]}): bond the contact, or solve with "
                             f"`solve`'s active set")
        n = len(frame.nodes)
        self.frame, self.n = frame, n
        Km, self.kept = _members(frame)
        P, slaves = _condense(frame, fixed, n)
        armed = {k for k, _ in slaves}
        rows = [row for k, t in enumerate(frame.ties) if k not in armed for row, _ in _rows(frame, t, n)]
        for node, dofs in fixed.items():
            for d in dofs:
                row = np.zeros(6 * n)
                row[6 * node + d] = 1.0
                rows.append(row)
        C = np.array(rows) @ P if rows else np.zeros((0, P.shape[1]))
        self.Z = P @ _null(C, P.shape[1])
        self.A = self.Z.T @ Km @ self.Z
        # R3: each `Super` on the dofs its nodes reach: its rows of Z and the columns non-zero there
        self.supers = list(frame.supers)
        self._reach = []
        for e in self.supers:
            Ze = self.Z[_super_idx(e)]
            cols = np.flatnonzero(np.abs(Ze).max(axis=0) > 0) if Ze.size else np.zeros(0, int)
            self._reach.append((cols, Ze[:, cols]))
        self.S = self._supered([e.K for e in self.supers])
        self._fit = {(e.nodes, _digest(e.K)) for e in self.supers}  # the Ks checked against their nodes (by their bytes: an id
        # is reused once its array is freed, and a band end's K is often a temporary)
        # R3: the members on the kinematic reference, reduced as A is: Σ (W·Z_e)ᵀ(W·Z_e), never the dense 6n x 6n
        self.ell = _length_scale(frame)
        self._super_rows = _kinematic_supers(frame, self.ell)
        self.A_kin = self._kinematic(_kinematic_beams(frame, self.ell) + self._super_rows)
        self.place(frame.springs)

    def _supered(self, Ks) -> np.ndarray:
        """The `Super`s at `Ks` (one K each) on the reduced space: Σ Z_eᵀ·K·Z_e, each on its own block."""
        r = self.Z.shape[1]
        out = np.zeros((r, r))
        for (cols, Zc), K in zip(self._reach, Ks):
            out[np.ix_(cols, cols)] += Zc.T @ K @ Zc
        return out

    def _super_Ks(self, supers) -> list:
        """The `Super`s' Ks at a band end (`supers`, one each; default their own), each checked as a `Super`'s is
        (`_super_K`, `_rigid_null`) the first time it is seen."""
        if supers is None:
            return [e.K for e in self.supers]
        if len(supers) != len(self.supers):
            raise AicadError(f"a band end's superelement stiffnesses are one K a superelement: {len(supers)} given "
                             f"for {len(self.supers)}")
        out = []
        for e, K in zip(self.supers, supers):
            K = np.asarray(K, float)
            key = _digest(K) if K.shape == (6 * len(e.nodes),) * 2 else None
            if key is None or (e.nodes, key) not in self._fit:
                checked = _super_K(K, len(e.nodes), e.tag)
                _rigid_null(e, checked, self.frame.nodes)
                if np.array_equal(checked, K):
                    self._fit.add((e.nodes, key))
                K = checked
            out.append(K)
        return out

    def _kinematic(self, rows: list) -> np.ndarray:
        """The reduced kinematic stiffness of elements `rows` (`(W, idx)` each): GᵀG, G their W·Z stacked."""
        r = self.Z.shape[1]
        if not rows or not r:
            return np.zeros((r, r))
        G = np.concatenate([W @ self.Z[idx] for W, idx in rows])
        return G.T @ G

    def members(self, beams) -> tuple:
        """`(A, kept)`: the reduced stiffness of other members on the same nodes (a band's end: the same beams, other
        sections), and their `(T, kl, idx)` for `solve(..., kept=)`."""
        Km, kept = _members(BeamFrame(self.frame.nodes, list(beams), []))
        return self.Z.T @ Km @ self.Z, kept

    def place(self, springs, at: dict | None = None) -> None:
        """Re-place the springs (each between nodes at one point, as the frame's nodes stand or as `at` (node ->
        point) places them: a pose moves the parts that carry them): their rows on the reduced space."""
        where = (lambda k: at.get(k, self.frame.nodes[k])) if at is not None else (lambda k: self.frame.nodes[k])
        for s in springs:
            _at_one_point(s, where(s.i), where(s.j))
        self.springs = list(springs)
        r = self.Z.shape[1]
        H = np.zeros((6 * len(self.springs), r))
        for k, s in enumerate(self.springs):
            R = np.asarray(s.frame, float)
            for off in (0, 3):
                zi = self.Z[6 * s.i + off:6 * s.i + off + 3]
                zj = self.Z[6 * s.j + off:6 * s.j + off + 3]
                H[6 * k + off:6 * k + off + 3] = R @ (zj - zi)
        self.H = H
        # the reference's free motions, per placement and reference (their bytes): a pose placed again (the tip
        # report's solves) finds its own
        self._placed = hashlib.blake2b(H.tobytes(), digest_size=16).digest()
        if not hasattr(self, "_free"):
            self._free: dict = {}

    @_single
    def free_motions(self, ks: list | None = None) -> np.ndarray:
        """The free motions of the reference for the springs at `ks` (default their own): orthonormal columns on the
        reduced space (r, f), each a free motion of every band end with the same zero pattern; `IllConditioned`
        where the reference has no clear gap."""
        return self._classified(ks).Q

    def _reference(self, ks, A_kin=None) -> np.ndarray:
        """The kinematic reference (reduced) for the springs at `ks`: `A_kin` (default the frame's members') and each
        spring's non-zero dofs at the kinematic scale."""
        kvec = self._kvec(ks)
        base = self.A_kin if A_kin is None else A_kin
        if not self.springs:  # the members alone (R3 review: springs or none, every frame on the reference)
            return base
        ref = np.concatenate([reference(k, _spring_scale(self.ell)) for k in kvec.reshape(-1, 6)])
        return base + (self.H.T * ref) @ self.H

    def _classified(self, ks) -> _Free:
        """The reference's `_Free` for the springs at `ks`, cached per placement and zero pattern."""
        kvec = self._kvec(ks)
        key = (self._placed, (kvec > 0).tobytes())
        if key not in self._free:
            # its eigenvalues always: a Cholesky gate (skip them where every pivot is over 1e-9; the router's sound
            # references read 1.3e-5, its free ones 2e-13) was falsified by the fuzz profile, rounding lifting a
            # zero spring's pivot over it (the pivot is ~rounding/v_m², v_m the free motion's last component)
            try:
                self._free[key] = _free_motions(self._reference(ks))
            except _Ambiguous as err:
                self._free[key] = _ill(_Ambiguous(self.Z @ err.motions, err.low, err.high), self.frame.beams,
                                       self.kept, self._named(None))
        got = self._free[key]
        if isinstance(got, IllConditioned):
            raise got
        return got

    def _kvec(self, ks) -> np.ndarray:
        if ks is None:
            ks = [s.k for s in self.springs]
        elif len(ks) != len(self.springs):
            raise AicadError(f"a band end's stiffnesses are six finite values a spring, one per spring: {len(ks)} "
                             f"given for {len(self.springs)} springs")
        return np.concatenate([_stiffness(k, s.tag) for k, s in zip(ks, self.springs)]) if self.springs else \
            np.zeros(0)

    def _named(self, Ks) -> list:
        """The `Super`s with their Ks (default their own) and dofs, for `_bent`."""
        return [(e, K, _super_idx(e)) for e, K in zip(self.supers, Ks if Ks is not None else
                                                      [e.K for e in self.supers])]

    @_single
    def solve(self, loads: list, ks: list | None = None, A: np.ndarray | None = None,
              kept: list | None = None, keep: bool = False, supers: list | None = None) -> LinearSolution:
        """Each load (node -> (6,)) solved with the springs at their own `k`, or at `ks` (a (6,) beside each), the
        members' reduced stiffness `A` (`members()`: a band's end; its `kept` the beams' own, for their energies), and
        R3 the `Super`s at their own K or at `supers` (one K each, over its nodes: a band end's coupling). A load that
        drives a free motion raises `Unsolved`, or with `keep` is marked in `modes` (its readings NaN) and the rest
        solved; a reference with no clear gap, or a band end too soft to read, raises `IllConditioned`."""
        n, r = self.n, self.Z.shape[1]
        kvec = self._kvec(ks)
        Ks = self._super_Ks(supers)
        base = self.A if A is None else A
        Kr = base + (self.H.T * kvec) @ self.H if len(kvec) else base.copy()
        if self.supers:
            Kr = Kr + (self.S if supers is None else self._supered(Ks))
        F = np.zeros((6 * n, len(loads)))
        for c, load in enumerate(loads):
            for node, f in load.items():
                F[6 * node:6 * node + 6, c] += f
        Fr = self.Z.T @ F
        sizes = [max(float(np.linalg.norm(F[:, c])), 1e-300) for c in range(len(loads))]
        modes: list = [None] * len(loads)
        X = np.zeros((r, len(loads)))
        kept = self.kept if kept is None else kept
        if r:
            free = self._classified(ks)
            Q = free.Q
            for c in range(len(loads)):  # R2 fix A4: each load's drive judged per free motion at its own nodes
                if free.verdict(Fr[:, c], sizes[c], self.Z[_loaded(F[:, c], n)]) == "driven":
                    self._mark(Q @ (Q.T @ Fr[:, c]), modes, c, keep)
            live = [c for c in range(len(loads)) if modes[c] is None]
            if live:
                try:
                    got = _read(_hold(Kr, Q), Fr[:, live])
                    X[:, live] = got - Q @ (Q.T @ got) if Q.shape[1] else got
                except _TooSoft as err:
                    if not self._freer(ks, A, kept, Q.shape[1]):
                        raise _too_soft(_TooSoft(err.condition, self.Z @ err.response, err.why), self._beams(kept),
                                        kept, self._named(Ks)) from None
                    # the band end frees a motion the reference holds (a member band zeroing a beam): the
                    # relative cut on it decides each load the reference's motions don't
                    X = X + self._relatives(Kr, Fr, sizes, modes, keep, live)
        driven = np.array([m is not None for m in modes], bool)
        U = self.Z @ X
        U[:, driven] = np.nan
        beams = np.zeros((len(loads), len(kept)))
        for b, (T, kl, idx) in enumerate(kept):
            local = T @ U[idx]  # (12, m)
            beams[:, b] = 0.5 * np.einsum("im,im->m", local, kl @ local)
        D = (self.H @ X).T.reshape(len(loads), len(self.springs), 6)  # each spring's deformation, per load
        D[driven] = np.nan
        kk = kvec.reshape(len(self.springs), 6) if self.springs else np.zeros((0, 6))
        springs = 0.5 * np.einsum("lsd,sd,lsd->ls", D, kk, D)
        forces = [[-kk[s] * D[c, s] for s in range(len(self.springs))] for c in range(len(loads))]
        work = 0.5 * np.einsum("im,im->m", F, U)
        sup = np.zeros((len(loads), len(self.supers)))
        for e, (_, K, idx) in enumerate(self._named(Ks)):
            sup[:, e] = 0.5 * np.einsum("im,im->m", U[idx], K @ U[idx])
        return LinearSolution([U[:, c].reshape(n, 6) for c in range(len(loads))], beams, springs, forces, work, modes,
                              sup)

    def _beams(self, kept) -> list:
        """The frame's beams beside `kept` (a band end's members, `(T, kl, idx)` each), for `_bent` to name: the
        frame's own where they are one for one, else each the frame's beam on the same two nodes, None where there is
        none (R3 review: tagless stand-ins named a member "the member between frame nodes i and j")."""
        if len(kept) == len(self.frame.beams):
            return self.frame.beams
        on = {}
        for b in self.frame.beams:
            on.setdefault(frozenset((b.i, b.j)), b)
        return [on.get(frozenset((int(idx[0]) // 6, int(idx[6]) // 6))) for _, _, idx in kept]

    def _freer(self, ks, A, kept, free: int) -> bool:
        """Whether a band end's own null space is larger than the reference's (`free` motions): only a band end with
        other members (`A` given) can be (a member band zeroing a beam, or dropping it); its members are then put on
        the kinematic reference by their own stiffness (`_kinematic_rows` with `k`: a zeroed property frees what it
        held) and its free motions counted."""
        if A is None or A is self.A:
            return False
        rows = []
        for T, kl, idx in kept:
            pts = (self.frame.nodes[int(idx[0]) // 6], self.frame.nodes[int(idx[6]) // 6])
            rows.append((_kinematic_rows(pts, self.ell, T.T @ kl @ T), idx))
        try:
            return _free_motions(self._reference(ks, self._kinematic(rows + self._super_rows))).Q.shape[1] > free
        except _Ambiguous:
            return True

    def _mark(self, motion, modes, c, keep) -> None:
        """Load `c` drives `motion` (on the reduced space): `Unsolved`, or marked in `modes` with `keep`."""
        full = self.Z @ motion
        mode = (full / np.abs(full).max()).reshape(self.n, 6)
        if not keep:
            raise Unsolved(mode)
        modes[c] = mode

    def _relatives(self, Kr, Fr, sizes, modes, keep, which) -> np.ndarray:
        """The loads `which` by `_relative` on `Kr` (its eigenvalue problem once): their columns solved, a driven one
        marked (`_mark`)."""
        X = np.zeros_like(Fr)
        eigen = _relative_eigen(Kr)
        for c in which:
            x, motion = _relative_one(eigen, Fr[:, c], sizes[c])
            if motion is not None:
                self._mark(motion, modes, c, keep)
            else:
                X[:, c] = x
        return X

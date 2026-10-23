"""R3 feasibility, item C: a kinematic reference for `aicad.structure.frame`'s mechanism test, installed by
monkeypatching (probe code; nothing in src/ changes).

Today the reference is the frame's own members plus each spring's non-zero rows at the members' stiffness where it
acts (`reference`, `_reference_scales`): its free motions are the true ones, but the members' own spread (a 2mm rod
beside a 60mm arm) puts real soft modes 1e-11 to 1e-15 of the largest, so a free motion is told from a soft one only
to rounding over that (the grey band, `REACH_CAP`, `ill-conditioned`).

The kinematic reference keeps every element's null space and nothing else: each beam's 12x12 stiffness replaced by
`s·D·P·D`, P the projector onto the complement of the beam's six rigid motions in scaled coordinates q = D·x
(D = 1 on translations, ℓ on rotations: `MODE` "own", ℓ the beam's length; "global", one ℓ for the frame, the median
beam length; "unit", ℓ = 1mm), s = 1. null(D·P·D) = D⁻¹·range(D·N) = N, the beam's rigid motions, exactly, so the
assembled reference has the true frame's free motions. Springs keep today's rule (`reference()`), their scales read
from the kinematic members where they act (`_node_stiffness` on these elements), so a spring and its neighbours are
commensurate.

`install(mode)` patches `_node_stiffness` (returns the kinematic members' node stiffness, and stashes their K),
`_add_springs` (a reference, called with `ks`, is built on the stashed kinematic K, not Km), `Linear.__init__` (keeps
Zᵀ·K_kin·Z) and `Linear._classified` (classifies on it). `uninstall()` restores them."""
import os

import numpy as np

import aicad.structure.frame as fr

MODE = os.environ.get("KIN_MODE", "own")
_ORIG = {}
STASH = {}
STATS = {"builds": 0, "seconds": 0.0}


def _rigid(xi, xj):
    """The 12x6 rigid motions of a two-node element (translations, then rotations about the midpoint)."""
    c = (np.asarray(xi, float) + np.asarray(xj, float)) / 2
    N = np.zeros((12, 6))
    for k in range(3):
        e = np.eye(3)[k]
        N[0:3, k] = e
        N[6:9, k] = e
        N[0:3, 3 + k] = np.cross(e, np.asarray(xi, float) - c)
        N[3:6, 3 + k] = e
        N[6:9, 3 + k] = np.cross(e, np.asarray(xj, float) - c)
        N[9:12, 3 + k] = e
    return N


def element(xi, xj, ell):
    """The kinematic 12x12 (global axes) of a beam between xi and xj, rotations scaled by `ell`."""
    D = np.r_[np.ones(3), np.full(3, ell), np.ones(3), np.full(3, ell)]
    Q, _ = np.linalg.qr(D[:, None] * _rigid(xi, xj))
    P = np.eye(12) - Q @ Q.T
    return D[:, None] * P * D[None, :]


def kinematic(frame, mode=None):
    """(K_kin (6n x 6n), kept-like list [(I12, k_e, idx)])."""
    import time

    t = time.perf_counter()
    mode = mode or MODE
    n = len(frame.nodes)
    K = np.zeros((6 * n, 6 * n))
    lengths = [float(np.linalg.norm(np.subtract(frame.nodes[b.j], frame.nodes[b.i]))) for b in frame.beams]
    glob = float(np.median(lengths)) if lengths else 1.0
    kept = []
    I12 = np.eye(12)
    for b, ell in zip(frame.beams, lengths):
        scale = ell if mode == "own" else glob if mode == "global" else 1.0
        ke = element(frame.nodes[b.i], frame.nodes[b.j], max(scale, 1e-9))
        idx = np.r_[6 * b.i:6 * b.i + 6, 6 * b.j:6 * b.j + 6]
        K[np.ix_(idx, idx)] += ke
        kept.append((I12, ke, idx))
    STATS["builds"] += 1
    STATS["seconds"] += time.perf_counter() - t
    return K, kept


def _node_stiffness(frame, kept, P, slaves):
    K, kin_kept = kinematic(frame)
    STASH["K"] = K
    STASH["frame"] = id(frame)
    return _ORIG["_node_stiffness"](frame, kin_kept, P, slaves)


def _add_springs(K, springs, ks=None):
    if ks is not None and "K" in STASH and STASH["K"].shape == K.shape:
        return _ORIG["_add_springs"](STASH["K"], springs, ks)
    return _ORIG["_add_springs"](K, springs, ks)


def _init(self, frame, fixed):
    _ORIG["init"](self, frame, fixed)
    self._Akin = self.Z.T @ STASH["K"] @ self.Z


def _classified(self, ks):
    kvec = self._kvec(ks)
    ref = np.concatenate([fr.reference(k, c) for k, c in zip(kvec.reshape(-1, 6), self._scales)]) \
        if self.springs else np.zeros(0)
    key = (self._placed, ref.tobytes(), "kin")
    if key not in self._free:
        try:
            self._free[key] = fr._free_motions(self._Akin + (self.H.T * ref) @ self.H)
        except fr._Ambiguous as err:
            self._free[key] = fr._ill(fr._Ambiguous(self.Z @ err.motions, err.low, err.high), self.frame.beams,
                                      self.kept)
    got = self._free[key]
    if isinstance(got, fr.IllConditioned):
        raise got
    return got


def install(mode=None):
    global MODE
    if mode:
        MODE = mode
    if _ORIG:
        return
    _ORIG.update(_node_stiffness=fr._node_stiffness, _add_springs=fr._add_springs, init=fr.Linear.__init__,
                 classified=fr.Linear._classified)
    fr._node_stiffness = _node_stiffness
    fr._add_springs = _add_springs
    fr.Linear.__init__ = _init
    fr.Linear._classified = _classified


def uninstall():
    if not _ORIG:
        return
    fr._node_stiffness = _ORIG["_node_stiffness"]
    fr._add_springs = _ORIG["_add_springs"]
    fr.Linear.__init__ = _ORIG["init"]
    fr.Linear._classified = _ORIG["classified"]
    _ORIG.clear()

"""A 3D frame solved by the direct stiffness method (E1 spec §3): Timoshenko beams (Przemieniecki's 12x12) between
nodes; rigid arms, joints and contacts as constraints between nodes, eliminated through the constraints' null space
(no penalty stiffness: measured while planning, penalties 1e2 to 1e6 times the stiffest member left the probe
plotter's frame unsolvable at a residual of 3%); one-way contacts by a primal active set (E1 Fix A: the contacts
engaged and released one at a time, each step stopped where a released contact closes again, until every engaged
contact presses and every released one stands open); a free motion the loads drive is a mechanism (`Unsolved`, the
motion they drive), one they do no work on is left where it is. R2 (spec §1): springs between nodes at one point
(`Spring`: a carriage on its rail, a drive, a joint that bends), each element's strain energy (its share of the
load's work), the free motions of a frame with springs classified once with every spring stiff (`REF_FORCE`,
`REF_MOMENT`), and `Linear`, a frame with no one-way ties reduced once and solved for many springs' stiffnesses and
loads (the tip check's bands and poses). Units N, mm, MPa (N/mm²), rad. Pure: numpy only."""
import hashlib
from dataclasses import dataclass, field

import numpy as np

from aicad.errors import AicadError

SINGULAR = 1e-12  # a scaled eigenvalue under this: the frame moves freely (a mechanism)
# numeric tolerances (design choice: not engineering data): a tie's two nodes this near are one point (mm); a beam
# shorter than this has no length (mm)
AT_ONE_POINT = 1e-3
NO_LENGTH = 1e-9
# a contact's force or a step's closing this small against the loads or the motion is rounding (patches tied at their
# corners make redundant ties, whose least-squares forces carry the solver's noise)
ROUNDING = 1e-6
# R2 (spec §1): a free motion is driven when the load's work on it is over this share of the load itself (its size,
# not the largest generalised force: with a load locked to the ground by ties alone, every generalised force is
# rounding, and a relative test called a rod's unloaded spin driven: the feasibility study's locked-load repro).
# |F| sums N and N·mm, so a load carrying a large moment (1e6 N·mm) could hide a translational mechanism it drives
# under 1 N (none at today's loads: the tip check's are forces alone)
DRIVEN = 1e-6
# R2: a spring's reference stiffness, the free motions of a frame with springs classified once with each spring's
# non-zero dofs at least this stiff (design choices: a 1 m length scale, REF_MOMENT/REF_FORCE = 1000² mm², and stiffer
# than any catalogue term: about 16 times a block's 63 N/µm, 1e5 to 1e6 times a 2020 or 4040 member's EI/L and 2.5e6
# times a bracket's 4e5 N·mm/rad): a soft spring then never reads as a mechanism (the study: at 0.1 N/µm the router's
# loop showed 2-3 spurious free motions under the relative cut; a 1e2 N/mm or 4e5 N·mm/rad spring sits 4 to 7 decades
# above the cut), and a free motion of the reference is one of every band (a spring only softens a motion it holds)
REF_FORCE = 1e6  # N/mm (1000 N/µm)
REF_MOMENT = 1e12  # N·mm/rad
IDENTITY = ((1.0, 0.0, 0.0), (0.0, 1.0, 0.0), (0.0, 0.0, 1.0))


@dataclass
class Beam:
    """A member between nodes `i` and `j`: E, G (MPa), A, Ay, Az (shear areas), Iy, Iz (about its local y and z), J;
    `y` a direction for its local y (square to i→j after projection)."""

    i: int
    j: int
    E: float
    G: float
    A: float
    Iy: float
    Iz: float
    J: float
    Ay: float
    Az: float
    y: tuple
    tag: object = None


@dataclass
class Tie:
    """Nodes `i` and `j` held together: an arm (`arm`: j moves rigidly with i, any distance apart), or, at one point
    (within `AT_ONE_POINT`, else refused), a joint or contact holding the dofs `held` (0, 1, 2 along `frame`'s rows;
    3, 4, 5 about them); `one_way` (a contact, row 0 its normal out of i into j): `held` must be (0,), and it holds
    only while j presses on i (its force on j along row 0 positive), free to open (j moving off along row 0)."""

    i: int
    j: int
    frame: tuple = ((1.0, 0.0, 0.0), (0.0, 1.0, 0.0), (0.0, 0.0, 1.0))
    held: tuple = (0, 1, 2, 3, 4, 5)
    one_way: bool = False
    arm: bool = False
    tag: object = None


@dataclass
class Spring:
    """R2 (spec §1): a stiffness between nodes `i` and `j` at one point (within `AT_ONE_POINT`, as a joint's tie):
    `k` (6,) along `frame`'s rows (0, 1, 2: N/mm) and about them (3, 4, 5: N·mm/rad), 0 a free dof; assembled as
    Tᵀ[k −k; −k k]T beside the members. Its deformation is j's motion relative to i's in its rows, and its force on j
    −k times that. `tag` what it is (a carriage on its rail, a drive, a joint)."""

    i: int
    j: int
    k: tuple
    frame: tuple = IDENTITY
    tag: object = None

    def rows(self, n: int) -> np.ndarray:
        """Its deformation as rows on the frame's 6n dofs: (6, 6n), δ = rows @ u."""
        R = np.asarray(self.frame, float)
        out = np.zeros((6, 6 * n))
        for off in (0, 3):
            out[off:off + 3, 6 * self.j + off:6 * self.j + off + 3] = R
            out[off:off + 3, 6 * self.i + off:6 * self.i + off + 3] = -R
        return out


@dataclass
class Frame:
    nodes: list = field(default_factory=list)  # (x, y, z) mm
    beams: list = field(default_factory=list)
    ties: list = field(default_factory=list)
    springs: list = field(default_factory=list)  # R2: `Spring`s

    def node(self, p) -> int:
        self.nodes.append(tuple(float(c) for c in p))
        return len(self.nodes) - 1


def _axes(p, q, y_hint):
    x = np.subtract(q, p)
    L = float(np.linalg.norm(x))
    x = x / L
    y = np.asarray(y_hint, float)
    y = y - x * float(x @ y)
    if np.linalg.norm(y) < 1e-6:
        y = np.cross(x, (0.0, 0.0, 1.0) if abs(x[2]) < 0.9 else (1.0, 0.0, 0.0))
    y = y / np.linalg.norm(y)
    return L, np.vstack([x, y, np.cross(x, y)])


def beam_local(E, G, A, Iy, Iz, J, Ay, Az, L) -> np.ndarray:
    """The 12x12 Timoshenko beam stiffness in its own axes (Przemieniecki), dofs u v w θx θy θz at i, then j."""
    k = np.zeros((12, 12))
    py = 12 * E * Iz / (G * Ay * L * L) if Ay > 0 else 0.0
    pz = 12 * E * Iy / (G * Az * L * L) if Az > 0 else 0.0
    ea, gj = E * A / L, G * J / L
    k[0, 0] = k[6, 6] = ea
    k[0, 6] = k[6, 0] = -ea
    k[3, 3] = k[9, 9] = gj
    k[3, 9] = k[9, 3] = -gj
    a = E * Iz / (1 + py)
    k[1, 1] = k[7, 7] = 12 * a / L ** 3
    k[1, 7] = k[7, 1] = -12 * a / L ** 3
    k[1, 5] = k[5, 1] = k[1, 11] = k[11, 1] = 6 * a / L ** 2
    k[7, 5] = k[5, 7] = k[7, 11] = k[11, 7] = -6 * a / L ** 2
    k[5, 5] = k[11, 11] = (4 + py) * a / L
    k[5, 11] = k[11, 5] = (2 - py) * a / L
    b = E * Iy / (1 + pz)
    k[2, 2] = k[8, 8] = 12 * b / L ** 3
    k[2, 8] = k[8, 2] = -12 * b / L ** 3
    k[2, 4] = k[4, 2] = k[2, 10] = k[10, 2] = -6 * b / L ** 2
    k[8, 4] = k[4, 8] = k[8, 10] = k[10, 8] = 6 * b / L ** 2
    k[4, 4] = k[10, 10] = (4 + pz) * b / L
    k[4, 10] = k[10, 4] = (2 - pz) * b / L
    return k


@dataclass
class Solution:
    u: np.ndarray  # (n, 6): displacements (mm) and rotations (rad)
    beam_ends: list  # per beam: (12,) end forces in its own axes, at i then j (N, N·mm)
    tie_forces: list  # per tie: (6,) force and moment j takes from i, in the tie's frame (an arm's in world axes)
    reactions: dict  # node -> (6,)
    released: list  # one-way ties standing open
    converged: bool = True  # False: the passes ran out before the contacts settled (the state given is consistent:
    # its released ties carry nothing, but an engaged one may pull or a released one press back)
    beam_energy: np.ndarray | None = None  # R2: per beam, its strain energy ½uₑᵀKₑuₑ (N·mm)
    spring_forces: list = field(default_factory=list)  # R2: per spring (6,): its force and moment on j, in its rows
    spring_energy: np.ndarray | None = None  # R2: per spring, ½δᵀkδ (N·mm)


class Unsolved(Exception):
    """The frame moves freely: `mode` (n, 6), the free motion the loads drive (their projection on the free
    motions, so two independent mechanisms are not mixed when only one is loaded)."""

    def __init__(self, mode):
        super().__init__("the frame is a mechanism")
        self.mode = mode


def _skew(r):
    return np.array([[0.0, -r[2], r[1]], [r[2], 0.0, -r[0]], [-r[1], r[0], 0.0]])


def _rows(frame, t, n):
    """The tie's constraint rows (each (6n,)), and per row the tie's dof it holds."""
    rows = []
    i, j = 6 * t.i, 6 * t.j
    if t.arm:
        r = np.subtract(frame.nodes[t.j], frame.nodes[t.i])
        S = _skew(r)  # θ x r = -r x θ = -S θ ... u_j = u_i + θ_i x r = u_i - S θ_i
        for k in range(3):
            row = np.zeros(6 * n)
            row[j + k] = 1.0
            row[i + k] = -1.0
            row[i + 3:i + 6] += S[k]
            rows.append((row, k))
        for k in range(3):
            row = np.zeros(6 * n)
            row[j + 3 + k] = 1.0
            row[i + 3 + k] = -1.0
            rows.append((row, 3 + k))
        return rows
    R = np.asarray(t.frame, float)
    for d in t.held:
        row = np.zeros(6 * n)
        off = 3 if d >= 3 else 0
        row[j + off:j + off + 3] = R[d % 3]
        row[i + off:i + off + 3] = -R[d % 3]
        rows.append((row, d))
    return rows


def _null(C, ncols, scale=None):
    """The null space of `C` (columns), its rank counted against `scale` (default its largest singular value): the
    one-way rows on the base's free space are measured against the rows themselves, so a row the base already holds
    (a contact beside a rigid joint) is rounding, not a constraint (E1 Fix C1: against its own rounding it took a
    motion out of the free space, and the forces stopped balancing the loads)."""
    if C.shape[0] == 0:
        return np.eye(ncols)
    try:
        U, s, Vt = np.linalg.svd(C, full_matrices=True)
    except np.linalg.LinAlgError:  # LAPACK's gesdd fails to converge on some finite C (A1 after-probe 3): Cᵀ's left
        Ut, s, _ = np.linalg.svd(C.T, full_matrices=True)  # vectors are C's right ones, by another path
        Vt = Ut.T
    ref = s[0] if scale is None else scale
    rank = int((s > 1e-10 * ref).sum()) if s.size and ref > 0 else 0
    return Vt[rank:].T


def _condense(frame: Frame, fixed: dict, n: int) -> tuple[np.ndarray, list]:
    """The arms as a map from the kept nodes' dofs: `(P, slaves)`, P (6n x 6m) carrying the kept nodes' motion to every
    node's (a slave node moves rigidly with its arm's master: u_j = u_i + θ_i x r, θ_j = θ_i), `slaves` the arms it
    takes `(tie index, slave node)`, leaves first. Each node is a slave once, never a held one, never in a loop."""
    master: dict = {}
    for k, t in enumerate(frame.ties):
        if t.arm and t.j != t.i and t.j not in master and t.j not in fixed:
            master[t.j] = k
    depth: dict = {}

    def deep(j, seen=()):
        if j not in master:
            return 0
        if j in depth:
            return depth[j]
        if j in seen:  # a loop of arms: this one stays a row
            del master[j]
            return 0
        got = 1 + deep(frame.ties[master[j]].i, (*seen, j))
        if j in master:
            depth[j] = got
        return got if j in master else 0

    for j in list(master):
        deep(j)
    kept = [a for a in range(n) if a not in master]
    col = {a: c for c, a in enumerate(kept)}
    P = np.zeros((6 * n, 6 * len(kept)))
    for a, c in col.items():
        P[6 * a:6 * a + 6, 6 * c:6 * c + 6] = np.eye(6)
    for j in sorted(master, key=lambda x: depth.get(x, 0)):  # masters before their slaves
        i = frame.ties[master[j]].i
        A = np.eye(6)
        A[:3, 3:] = -_skew(np.subtract(frame.nodes[j], frame.nodes[i]))
        P[6 * j:6 * j + 6] = A @ P[6 * i:6 * i + 6]
    slaves = [(master[j], j) for j in sorted(master, key=lambda x: -depth.get(x, 0))]
    return P, slaves


def _checked(frame: Frame) -> None:
    """Refuse a frame the solver cannot stand behind: a beam of no length, a tie (not an arm) between nodes apart,
    a one-way tie holding anything but its normal."""
    for b in frame.beams:
        if float(np.linalg.norm(np.subtract(frame.nodes[b.j], frame.nodes[b.i]))) < NO_LENGTH:
            raise AicadError(f"a beam of zero length between frame nodes {b.i} and {b.j} ({b.tag}): join coincident "
                             f"nodes with a Tie instead")
    for t in frame.ties:
        gap = float(np.linalg.norm(np.subtract(frame.nodes[t.j], frame.nodes[t.i])))
        if not t.arm and gap > AT_ONE_POINT:
            raise AicadError(f"a tie between frame nodes {t.i} and {t.j} {gap:.3g}mm apart ({t.tag}): a joint holds "
                             f"one point; tie nodes apart with arm=True")
        if t.one_way and tuple(t.held) != (0,):
            raise AicadError(f"a one-way tie holds only its normal, held=(0,), not {tuple(t.held)} ({t.tag}): hold "
                             f"the other dofs with a second tie")
    for s in frame.springs:
        _at_one_point(s, frame.nodes[s.i], frame.nodes[s.j])
        _stiffness(s.k, s.tag)


def _at_one_point(s, pi, pj) -> None:
    """Refuse a spring whose nodes stand apart (at `pi`, `pj`)."""
    gap = float(np.linalg.norm(np.subtract(pj, pi)))
    if gap > AT_ONE_POINT:
        raise AicadError(f"a spring between frame nodes {s.i} and {s.j} {gap:.3g}mm apart ({s.tag}): a spring "
                         f"acts at one point; bring its nodes there with arms")


def _stiffness(k, tag) -> np.ndarray:
    """A spring's stiffness (its own, or a band end's for it): six finite values, none negative."""
    got = np.asarray(k, float)
    if got.shape != (6,) or not np.all(np.isfinite(got)) or (got < 0).any():
        raise AicadError(f"a spring's stiffness is six finite values, none negative, not {tuple(np.ravel(got))} "
                         f"({tag})")
    return got


def _equilibrium(K, F, Z, Kref=None):
    """The displacements on the constrained space `Z` (columns): `(u, None)`, or `(None, motion)` when a free motion
    there is one the loads drive (the loads' projection on the free motions, mapped back: unit largest component).
    R2: a free motion is driven when the load's work on it is over `DRIVEN` of the load's own size (|F|), not of the
    largest generalised force. `Kref` (a frame with springs): the stiffness with every spring at its reference, whose
    free motions are classified once (each is free in K too: a spring only softens it) and K solved on their
    complement by Cholesky, with no relative cut, so a soft spring is never read as a mechanism; where K is not
    positive definite there (a spring at zero frees a motion the reference holds) the relative cut on K decides."""
    if Z.shape[1] == 0:  # every dof held: nothing moves
        return np.zeros(K.shape[0]), None
    Kr = Z.T @ K @ Z
    Fr = Z.T @ F
    size = max(float(np.linalg.norm(F)), 1e-300)
    if Kref is not None:
        got = _referenced(Kr, Z.T @ Kref @ Z, Fr, size)
        if got is not None:
            x, motion = got
            if motion is not None:
                motion = Z @ motion
                return None, motion / np.abs(motion).max()
            return Z @ x, None
    x, motion = _relative(Kr, Fr, size)
    if motion is not None:
        motion = Z @ motion
        return None, motion / np.abs(motion).max()
    return Z @ x, None


def _relative(Kr, Fr, size):
    """`(x, None)` or `(None, motion)` on a reduced stiffness by the relative cut (`SINGULAR` of its largest
    Jacobi-scaled eigenvalue): E1's classification, with R2's absolute driven test. `Fr` one load (a vector)."""
    d = np.sqrt(np.maximum(np.abs(np.diag(Kr)), 1e-300))
    Ks = Kr / d[:, None] / d[None, :]
    w, V = np.linalg.eigh(Ks)
    top = max(float(w[-1]), 1e-300)
    live = w > SINGULAR * top
    g = V.T @ (Fr / d)
    Q = None
    if (~live).any():
        Q, _ = np.linalg.qr(V[:, ~live] / d[:, None])  # the free motions, orthonormal in displacement (Z's columns are)
        # a free motion the loads drive: a mechanism; one they do no work on (a rod free to slide sideways between two
        # faces it bears on) is left where it is
        if float(np.linalg.norm(Q.T @ Fr)) > DRIVEN * size:
            return None, Q @ (Q.T @ Fr)
    x = (V[:, live] @ (g[live] / w[live])) / d
    if Q is not None:  # none of a free motion the loads do no work on (fuzz B8: a beam pinned at both ends kept an
        # arbitrary share of its free twist, orthogonal to it only in the scaled space, and its load point moved across)
        x = x - Q @ (Q.T @ x)
    return x, None


def _free_motions(K) -> np.ndarray:
    """The free motions of a reduced stiffness by the relative cut, orthonormal columns (r, f)."""
    d = np.sqrt(np.maximum(np.abs(np.diag(K)), 1e-300))
    w, V = np.linalg.eigh(K / d[:, None] / d[None, :])
    free = w <= SINGULAR * max(float(w[-1]), 1e-300)
    if not free.any():
        return np.zeros((K.shape[0], 0))
    return np.linalg.qr(V[:, free] / d[:, None])[0]


def _referenced(Kr, Kref, Fr, size):
    """R2: `(x, None)`, `(None, motion)` (a free motion of the reference the load drives), or None when `Kr` is not
    positive definite off the reference's free motions (`_equilibrium` then classifies on `Kr` itself). The
    reference's free motions are held by a stiffness on them alone while solving, then taken out: the load does no
    work on them, so the solution has none of them."""
    Q = _free_motions(Kref)
    if Q.shape[1] and float(np.linalg.norm(Q.T @ Fr)) > DRIVEN * size:
        return None, Q @ (Q.T @ Fr)
    held = Kr + max(float(np.abs(np.diag(Kr)).max()), 1.0) * (Q @ Q.T) if Q.shape[1] else Kr
    try:
        x = _spd_solve(held, Fr)
    except np.linalg.LinAlgError:
        return None
    return (x - Q @ (Q.T @ x) if Q.shape[1] else x), None


def _spd_solve(K, B):
    """K⁻¹B for a symmetric positive definite `K`, by a Jacobi-scaled Cholesky and two triangular solves (numpy has
    none: a row at a time, O(n²) a column); `np.linalg.LinAlgError` when K is not positive definite, or a pivot of
    its scaled factor is under `SINGULAR` (a Cholesky that did not throw is not proof of it)."""
    d = np.sqrt(np.abs(np.diag(K)))
    if (d <= 0).any():
        raise np.linalg.LinAlgError("a zero diagonal")
    L = np.linalg.cholesky(K / d[:, None] / d[None, :])
    if float(np.diag(L).min()) ** 2 <= SINGULAR:  # a pivot rounding's, though positive: a matrix singular in exact
        # arithmetic whose factor did not throw (a zero spring in turned rows: +1e-16, R2 Task 1's review); the
        # scaled matrix has a unit diagonal, so the pivot is already relative
        raise np.linalg.LinAlgError("a pivot at rounding")
    vector = np.ndim(B) == 1
    X = (np.asarray(B, float).reshape(len(d), -1) / d[:, None]).copy()
    n = len(d)
    for i in range(n):
        X[i] = (X[i] - L[i, :i] @ X[:i]) / L[i, i]
    for i in range(n - 1, -1, -1):
        X[i] = (X[i] - L[i + 1:, i] @ X[i + 1:]) / L[i, i]
    X = X / d[:, None]
    return X[:, 0] if vector else X


def _members(frame: Frame):
    """K of the members alone (6n x 6n) and each beam's `(T, kl, idx)`."""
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
    return K, kept


def _add_springs(K, springs, ks=None) -> np.ndarray:
    """K with `springs` added, each at its own `k` or at `ks`'s (a list beside them)."""
    out = K.copy()
    for s, k in zip(springs, ks if ks is not None else [s.k for s in springs]):
        R = np.asarray(s.frame, float)
        T = np.kron(np.eye(2), R)
        kg = T.T @ np.diag(np.asarray(k, float)) @ T  # (6, 6) in world axes
        a, b = np.r_[6 * s.i:6 * s.i + 6], np.r_[6 * s.j:6 * s.j + 6]
        out[np.ix_(a, a)] += kg
        out[np.ix_(b, b)] += kg
        out[np.ix_(a, b)] -= kg
        out[np.ix_(b, a)] -= kg
    return out


def reference(k) -> np.ndarray:
    """A spring's reference stiffness: each non-zero dof at least `REF_FORCE` (along) or `REF_MOMENT` (about)."""
    k = np.asarray(k, float)
    ref = np.r_[np.full(3, REF_FORCE), np.full(3, REF_MOMENT)]
    return np.where(k > 0, np.maximum(k, ref), 0.0)


def _spring_reading(u, s):
    """A spring's deformation's force on j and its strain energy, from the displacements `u` (6n,)."""
    R = np.asarray(s.frame, float)
    i, j = 6 * s.i, 6 * s.j
    d = np.r_[R @ (u[j:j + 3] - u[i:i + 3]), R @ (u[j + 3:j + 6] - u[i + 3:i + 6])]
    k = np.asarray(s.k, float)
    return -k * d, 0.5 * float(d @ (k * d))


def solve(frame: Frame, fixed: dict, loads: dict, *, passes: int | None = None) -> Solution:
    """`fixed` node -> dofs (0..5) held at zero; `loads` node -> (6,) force and moment. One-way ties by a primal
    active set: all engaged first; then each pass either releases the one pulling hardest, or moves toward the
    current state's solution only as far as the first released tie that closes (engaging it). It stops when every
    engaged one-way tie presses and every released one stands open, or after `passes` passes (default 8 + 4 per
    one-way tie; `Solution.converged` False). Where constraints are redundant (two ties on one motion), the forces
    between them are the least-squares split (`lstsq`): any split balances, and this one is the even one."""
    _checked(frame)
    n = len(frame.nodes)
    Km, kept = _members(frame)
    K = _add_springs(Km, frame.springs) if frame.springs else Km
    # R2: with springs, free motions are classified once with every spring stiff (`_equilibrium`)
    Kref = _add_springs(Km, frame.springs, [reference(s.k) for s in frame.springs]) if frame.springs else None
    F = np.zeros(6 * n)
    for node, f in loads.items():
        F[6 * node:6 * node + 6] += f
    base, owner = [], []
    one: dict = {}  # one-way tie -> its row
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
    scale = max(1.0, float(np.abs(F).max()) if F.size else 0.0)
    engaged = set(one)

    def space(active):
        if not active:
            return Z0
        rows = np.array([one[k] for k in sorted(active)])
        return Z0 @ _null(rows @ Z0, Z0.shape[1], float(np.abs(rows).max()))

    # the arms condensed out (E1 Fix B: the probe's least squares over every row took most of its time): the other
    # rows' forces from the kept nodes' equilibrium, then each arm, leaves first, takes what is left at its slave node
    P, slaves = _condense(frame, fixed, n)
    armed = {k for k, _ in slaves}
    rest = [(row, who) for row, who in zip(base, owner) if who[0] not in armed]
    rest_P = np.array([row for row, _ in rest]) @ P if rest else np.zeros((0, P.shape[1]))
    arm_rows = {k: _rows(frame, frame.ties[k], n) for k, _ in slaves}

    def forces_of(u, active):
        order = sorted(active)
        rows = [row for row, _ in rest] + [one[k] for k in order]
        who = [w for _, w in rest] + [(k, 0) for k in order]
        residual = K @ u - F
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

    def balance(Z):  # R2: with springs, free motions classified on the reference (its own call without: E1's)
        return _equilibrium(K, F, Z) if Kref is None else _equilibrium(K, F, Z, Kref)

    u, motion = balance(space(engaged))
    if motion is not None:  # held by every contact it has and still free: a mechanism
        raise Unsolved(motion.reshape(n, 6))
    forces, converged = forces_of(u, engaged), False
    for _ in range(cap):
        # K u = F + Cᵀλ: λ is the force each row's constraint puts on j along the row (and −λ on i): what j takes
        # from i; a support's λ its reaction on the frame. A one-way tie pulls when its λ is negative
        pulling = {k: forces.get(k, np.zeros(6))[0] for k in engaged}
        worst = min(pulling, key=lambda k: (pulling[k], k), default=None)
        if worst is None or pulling[worst] >= -ROUNDING * scale:
            converged = True
            break
        engaged.discard(worst)
        while True:  # move toward the new state's solution, engaging any released tie that closes on the way
            target, motion = balance(space(engaged))
            step = (target - u) if motion is None else motion
            size = max(float(np.abs(step).max()), 1e-300)
            alpha, closing = (1.0 if motion is None else np.inf), None
            # a step closes a released tie when it would press in past rounding: one that is redundant (its patch's
            # other corners hold the same motion) moves by rounding alone, and closing it on that would cycle
            room = ROUNDING * max(size, float(np.abs(u).max()))
            for k in sorted(set(one) - engaged):
                rate = float(one[k] @ step)
                gap = max(float(one[k] @ u), 0.0)
                if rate < -1e-9 * size and (motion is not None or gap + rate < -room):
                    if gap / -rate < alpha:
                        alpha, closing = gap / -rate, k
            if closing is None and motion is not None:  # nothing it can close on: free under the loads
                raise Unsolved(motion.reshape(n, 6))
            u = u + alpha * step
            if closing is None:
                break
            engaged.add(closing)
        forces = forces_of(u, engaged)
    if not converged:  # out of passes: report the state reached, solved as it stands (its released ties carry 0)
        u, motion = balance(space(engaged))
        if motion is not None:
            raise Unsolved(motion.reshape(n, 6))
        forces = forces_of(u, engaged)
    ends = [kl @ (T @ u[idx]) for T, kl, idx in kept]
    tie_forces = [forces.get(k, np.zeros(6)) for k in range(len(frame.ties))]
    reactions = {node: np.array([forces.get(("fixed", node), np.zeros(6))[d] for d in range(6)]) for node in fixed}
    # R2: each element's strain energy, its share of the load's work (Clapeyron: the ties do none)
    beam_energy = np.array([0.5 * float((T @ u[idx]) @ e) for (T, _, idx), e in zip(kept, ends)])
    readings = [_spring_reading(u, s) for s in frame.springs]
    return Solution(u.reshape(n, 6), ends, tie_forces, reactions, sorted(set(one) - engaged), converged,
                    beam_energy, [f for f, _ in readings], np.array([e for _, e in readings]))


@dataclass
class LinearSolution:
    """`Linear.solve`'s readings, one per load: `u` (n, 6) each; `beam_energy` and `spring_energy` (per load, per
    element: N·mm); `spring_forces` (per load, per spring (6,): its force and moment on j in its rows); `work` (per
    load: ½F·u, N·mm, which the energies sum to); `modes` (per load: None, or with `keep=True` the free motion a load
    drives, (n, 6) as `Unsolved.mode`, its readings NaN)."""

    u: list
    beam_energy: np.ndarray
    spring_energy: np.ndarray
    spring_forces: list
    work: np.ndarray
    modes: list = field(default_factory=list)


class Linear:
    """R2 (spec §4 "Solves"): a frame with no one-way ties, reduced once and solved for many springs' stiffnesses and
    many loads (the tip check's band ends, poses and directions). Its ties are eliminated once (the arms condensed by
    `_condense`, the null space of the other rows taken on what is left), its members' reduced stiffness `A` kept, and
    each spring's deformation rows on the reduced space `H`, so a solve is A + Hᵀ·diag(k)·H, one Cholesky and a
    back-substitution per load. `place` re-places the springs (a pose moves the guides and drives) without reducing
    again; `solve(..., ks=)` gives them other stiffnesses (a band's end).

    Free motions are classified as `solve` classifies them (spec §1): once on the reference (the frame's own members,
    every spring's non-zero dofs at `reference()`: its eigenvalues), cached per reference and placement, so the band
    ends that share a zero pattern share it and a pose placed again finds its own; each band end is then solved on
    their complement by one Cholesky, the free motions held by a stiffness on them alone and taken out. A free
    motion a load drives is a mechanism (`Unsolved`, or with `keep=True` that load's `modes` entry, the others
    solved); where the band end's own stiffness is not positive definite off the reference's free motions (a member
    band zeroing a stiffness), the relative cut on it decides, as `_equilibrium` does. A Cholesky that did not throw
    is never taken as proof (`_spd_solve`'s pivot test), and the reference's eigenvalues are always solved: a
    Cholesky gate on it was falsified (see `free_motions`)."""

    def __init__(self, frame: Frame, fixed: dict):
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
        self.place(frame.springs)

    def members(self, beams) -> tuple:
        """`(A, kept)`: the reduced stiffness of other members on the same nodes (a band's end: the same beams, other
        sections), and their `(T, kl, idx)` for `solve(..., kept=)`."""
        Km, kept = _members(Frame(self.frame.nodes, list(beams), []))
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

    def free_motions(self, ks: list | None = None) -> np.ndarray:
        """The free motions of the reference for the springs at `ks` (default their own): orthonormal columns on the
        reduced space (r, f), each a free motion of every band end with the same zero pattern."""
        kvec = self._kvec(ks)
        ref = np.where(kvec > 0, np.maximum(kvec, np.tile([REF_FORCE] * 3 + [REF_MOMENT] * 3, len(self.springs))),
                       0.0)
        key = (self._placed, ref.tobytes())
        if key not in self._free:
            # its eigenvalues always: a Cholesky gate (skip them where every pivot is over 1e-9; the router's sound
            # references read 1.3e-5, its free ones 2e-13) was falsified by the fuzz profile, rounding lifting a
            # zero spring's pivot over it (the pivot is ~rounding/v_m², v_m the free motion's last component)
            self._free[key] = _free_motions(self.A + (self.H.T * ref) @ self.H)
        return self._free[key]

    def _kvec(self, ks) -> np.ndarray:
        if ks is None:
            ks = [s.k for s in self.springs]
        elif len(ks) != len(self.springs):
            raise AicadError(f"a band end's stiffnesses are six finite values a spring, one per spring: {len(ks)} "
                             f"given for {len(self.springs)} springs")
        return np.concatenate([_stiffness(k, s.tag) for k, s in zip(ks, self.springs)]) if self.springs else \
            np.zeros(0)

    def solve(self, loads: list, ks: list | None = None, A: np.ndarray | None = None,
              kept: list | None = None, keep: bool = False) -> LinearSolution:
        """Each load (node -> (6,)) solved with the springs at their own `k`, or at `ks` (a (6,) beside each), and the
        members' reduced stiffness `A` (`members()`: a band's end; its `kept` the beams' own, for their energies). A
        load that drives a free motion raises `Unsolved`, or with `keep` is marked in `modes` (its readings NaN) and
        the rest solved."""
        n, r = self.n, self.Z.shape[1]
        kvec = self._kvec(ks)
        base = self.A if A is None else A
        Kr = base + (self.H.T * kvec) @ self.H if len(kvec) else base.copy()
        F = np.zeros((6 * n, len(loads)))
        for c, load in enumerate(loads):
            for node, f in load.items():
                F[6 * node:6 * node + 6, c] += f
        Fr = self.Z.T @ F
        modes: list = [None] * len(loads)
        X = np.zeros((r, len(loads)))
        if r:
            Q = self.free_motions(ks) if len(kvec) else _free_motions(base)
            try:
                X = self._held(Kr, Q, Fr, modes, F, keep)
            except np.linalg.LinAlgError:  # not positive definite off the reference's free motions: the relative cut
                modes = [None] * len(loads)
                X = self._held(Kr, _free_motions(Kr), Fr, modes, F, keep)
        driven = np.array([m is not None for m in modes], bool)
        U = self.Z @ X
        U[:, driven] = np.nan
        kept = self.kept if kept is None else kept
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
        return LinearSolution([U[:, c].reshape(n, 6) for c in range(len(loads))], beams, springs, forces, work, modes)

    def _held(self, Kr, Q, Fr, modes, F, keep) -> np.ndarray:
        """The loads solved on the complement of the free motions `Q` (held by a stiffness on them alone, then taken
        out: a load that does no work on them moves none of them); a load that drives one: `Unsolved`, or marked in
        `modes` with `keep` (its column solved as zero)."""
        n = self.n
        if Q.shape[1]:
            for c in range(Fr.shape[1]):
                if float(np.linalg.norm(Q.T @ Fr[:, c])) > DRIVEN * max(float(np.linalg.norm(F[:, c])), 1e-300):
                    motion = self.Z @ (Q @ (Q.T @ Fr[:, c]))
                    mode = (motion / np.abs(motion).max()).reshape(n, 6)
                    if not keep:
                        raise Unsolved(mode)
                    modes[c] = mode
        live = np.array([m is None for m in modes], bool)
        X = np.zeros_like(Fr)
        if not live.any():
            return X
        held = Kr + max(float(np.abs(np.diag(Kr)).max()), 1.0) * (Q @ Q.T) if Q.shape[1] else Kr
        got = _spd_solve(held, Fr[:, live])
        X[:, live] = got - Q @ (Q.T @ got) if Q.shape[1] else got
        return X

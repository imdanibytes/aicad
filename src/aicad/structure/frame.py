"""A 3D frame solved by the direct stiffness method (E1 spec §3): Timoshenko beams (Przemieniecki's 12x12) between
nodes; rigid arms, joints and contacts as constraints between nodes, eliminated through the constraints' null space
(no penalty stiffness: measured while planning, penalties 1e2 to 1e6 times the stiffest member left the probe
plotter's frame unsolvable at a residual of 3%); one-way contacts by a primal active set (E1 Fix A: the contacts
engaged and released one at a time, each step stopped where a released contact closes again, until every engaged
contact presses and every released one stands open); a free motion the loads drive is a mechanism (`Unsolved`, the
motion they drive), one they do no work on is left where it is. Units N, mm, MPa (N/mm²), rad. Pure: numpy only."""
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
class Frame:
    nodes: list = field(default_factory=list)  # (x, y, z) mm
    beams: list = field(default_factory=list)
    ties: list = field(default_factory=list)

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


def _equilibrium(K, F, Z):
    """The displacements on the constrained space `Z` (columns): `(u, None)`, or `(None, motion)` when a free motion
    there is one the loads drive (the loads' projection on the free motions, mapped back: unit largest component)."""
    if Z.shape[1] == 0:  # every dof held: nothing moves
        return np.zeros(K.shape[0]), None
    Kr = Z.T @ K @ Z
    Fr = Z.T @ F
    d = np.sqrt(np.maximum(np.abs(np.diag(Kr)), 1e-300))
    Ks = Kr / d[:, None] / d[None, :]
    w, V = np.linalg.eigh(Ks)
    top = max(float(w[-1]), 1e-300)
    live = w > SINGULAR * top
    g = V.T @ (Fr / d)
    # a free motion the loads drive: a mechanism; one they do no work on (a rod free to slide sideways between two
    # faces it bears on) is left where it is
    if (~live).any() and np.abs(g[~live]).max() > 1e-6 * max(np.abs(g).max(), 1e-300):
        Q, _ = np.linalg.qr(V[:, ~live] / d[:, None])  # the free motions, orthonormal in displacement (Z's columns are)
        motion = Z @ (Q @ (Q.T @ Fr))
        return None, motion / np.abs(motion).max()
    x = (V[:, live] @ (g[live] / w[live])) / d
    if (~live).any():  # none of a free motion the loads do no work on (fuzz B8: a beam pinned at both ends kept an
        # arbitrary share of its free twist, orthogonal to it only in the scaled space, and its load point moved across)
        Q, _ = np.linalg.qr(V[:, ~live] / d[:, None])
        x = x - Q @ (Q.T @ x)
    return Z @ x, None


def solve(frame: Frame, fixed: dict, loads: dict, *, passes: int | None = None) -> Solution:
    """`fixed` node -> dofs (0..5) held at zero; `loads` node -> (6,) force and moment. One-way ties by a primal
    active set: all engaged first; then each pass either releases the one pulling hardest, or moves toward the
    current state's solution only as far as the first released tie that closes (engaging it). It stops when every
    engaged one-way tie presses and every released one stands open, or after `passes` passes (default 8 + 4 per
    one-way tie; `Solution.converged` False). Where constraints are redundant (two ties on one motion), the forces
    between them are the least-squares split (`lstsq`): any split balances, and this one is the even one."""
    _checked(frame)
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

    u, motion = _equilibrium(K, F, space(engaged))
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
            target, motion = _equilibrium(K, F, space(engaged))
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
        u, motion = _equilibrium(K, F, space(engaged))
        if motion is not None:
            raise Unsolved(motion.reshape(n, 6))
        forces = forces_of(u, engaged)
    ends = [kl @ (T @ u[idx]) for T, kl, idx in kept]
    tie_forces = [forces.get(k, np.zeros(6)) for k in range(len(frame.ties))]
    reactions = {node: np.array([forces.get(("fixed", node), np.zeros(6))[d] for d in range(6)]) for node in fixed}
    return Solution(u.reshape(n, 6), ends, tie_forces, reactions, sorted(set(one) - engaged), converged)

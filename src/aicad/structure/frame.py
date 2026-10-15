"""A 3D frame solved by the direct stiffness method (E1 spec §3): Timoshenko beams (Przemieniecki's 12x12) between
nodes; rigid arms, joints and contacts as constraints between nodes, eliminated through the constraints' null space
(no penalty stiffness: measured while planning, penalties 1e2 to 1e6 times the stiffest member left the probe
plotter's frame unsolvable at a residual of 3%); one-way contacts by a primal active set (E1 Fix A: the contacts
engaged and released one at a time, each step stopped where a released contact closes again, until every engaged
contact presses and every released one stands open); a free motion the loads drive is a mechanism (`Unsolved`, the
motion they drive), one they do no work on is left where it is. R2 (spec §1): springs between nodes at one point
(`Spring`: a carriage on its rail, a drive, a joint that bends), each element's strain energy (its share of the
load's work), the free motions of a frame with springs classified once on a reference (every spring as stiff as the
frame where it acts) by a spectral gap, refused `ill-conditioned` where there is none, and `Linear`, a frame with no
one-way ties reduced once and solved for many springs' stiffnesses and loads (the tip check's bands and poses). Units
N, mm, MPa (N/mm²), rad. Pure: numpy only."""
import hashlib
from dataclasses import dataclass, field

import numpy as np

from aicad.errors import AicadError, caller_source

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
# R2: stiffer than any catalogue term (design choices: a 1 m length scale, REF_MOMENT/REF_FORCE = 1000² mm², about 16
# times a block's 63 N/µm, 1e5 to 1e6 times a 2020 or 4040 member's EI/L and 2.5e6 times a bracket's 4e5 N·mm/rad): the
# tip check's "rigid" as a spring (`tip.RIGID`), and the reference stiffness of a spring between nodes no member reaches
REF_FORCE = 1e6  # N/mm (1000 N/µm)
REF_MOMENT = 1e12  # N·mm/rad
# R2 fix A2 (the controller's decision on fix-A-rereview I3): a frame with springs has its free motions classified once,
# on a reference with each spring's non-zero dofs as stiff as the frame's members where it acts (`reference`, so the
# reference is dimensionless: a fixed 1e6 N/mm beside a 1000mm 8mm rod's 3600 N/mm spread the scaled spectrum, and the
# weak router's softest real mode sat 1.57x over the old cut); a mode is free when its Jacobi-scaled eigenvalue is
# under FREE_CUT of the largest AND a clear gap of FREE_GAP separates it from the next mode up; modes under the cut
# with no such gap are refused `ill-conditioned` rather than guessed (aicad's choices: measured, every free motion of
# the router's and the weak router's references reads at rounding, under 2.2e-16, and their softest real modes 3.2e-11
# and 4.1e-11, so the cut stands about 450x over rounding and 300x under them, and their gaps are 1.5e5 and 3.8e5;
# ROUNDED, double precision's epsilon, floors an eigenvalue for the gap)
FREE_CUT = 1e-13
FREE_GAP = 1e3
ROUNDED = float(np.finfo(float).eps)
# R2 fix A3 (fix-A2-rereview C1, the controller's decision): rounding fixes a free motion only to about
# ε/(each soft mode's scaled eigenvalue) of that mode (an eigenvector's backward error over its gap; no refinement takes
# it lower), so a load's work on a computed free motion carries about ε·Σ|v_jᵀF_s|/λ_j of rounding, summed over the
# reference's modes above the free run: that load's own reach (`_Free.bound`: ε times its scaled response, the
# spread of the free motions' metric taken in). A load is undriven while its work is under DRIVEN of itself; driven
# when over DRIVEN and over FREE_LEAK times its reach; between the two aicad can't tell and refuses (`Undecided`). A2
# took the reach frame-wide (ε over the next mode), so one unloaded slender member anywhere raised every load's limit,
# up to 1e-2, and a driven slide read a finite deflection. FREE_LEAK is aicad's choice: measured against the exact
# (kinematic) free motions (fix-A3-rereview), rounding's actual leak is at most 0.76 of the reach over 13,800 loads on
# 4600 turned slender chains (rods 300 to 2000 x 2 to 15mm) and 0.52 over 6000 loads on arms with slender rods hung on
# them, so 10 stands 13x over it. The two solvers' rounding differs, so a load whose reach crosses DRIVEN and which
# does no work may be refused by one and read undriven by the other (4 of 600 such chains), never driven by one and
# undriven by the other. R2 fix A4, measured per unit of the free motion at the tip at 30ff991c: the router's
# undriven loads work at most 1.2e-9 of themselves (800x under DRIVEN), its closest driven load 1.2e4x over its limit;
# the weak router's 1.8e-9 and 1.9e4x. The reach sums the modes under SOFT_KEEP of the largest exactly and bounds the
# rest by the softest of them (aicad's: it keeps the cached modes to the soft ones, under 80 of the router's 834 dofs;
# measured, on both routers the reach so bounded is the exact sum over every mode to 3 digits)
FREE_LEAK = 10.0
SOFT_KEEP = 1e-4
# R2 fix A4 (fix-A3-rereview I1, the controller's decision): a load whose work is under DRIVEN is undriven only while
# its own reach is under REACH_CAP of itself; over it, rounding could hide a drive of up to 0.76 of that reach, several
# times DRIVEN (a load square to the computed free motion of a turned chain of 1666 x 5.15mm rods did 3.9e-6 of itself
# on the exact one, and both solvers read a finite 64m), so it is refused (`Undecided`), never read finite. aicad's
# choice: measured, the finite readings it refuses on slender chains all deflect 138mm or more at 30N (no design), and
# the weak router's largest undriven reach stands 6x under it at 9d6d5c4d (1.56e-6) and 22x at 30ff991c (4.4e-7; the
# router's 5.8e-10)
REACH_CAP = 1e-5
# R2 fix A4 (fix-A3-rereview m3): a drive is judged per free motion, its work over the free motion's own size at the
# loaded nodes (`_Free.share`: a unit slide of m nodes moves each by 1/√m, so a load on one of them registered 1/√m of
# its share, and the router's stage passed 1e-5 of its load along free rails at 1.66µm); floored at the load's reach
# over DRIVEN (`_Free.scale`), under which rounding alone could put the work there, so the floor never calls a load
# driven that rounding could have moved, and never relaxes the test past DRIVEN of the load itself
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


class IllConditioned(AicadError):
    """R2 fix A2: a frame whose reference has modes under `FREE_CUT` with no clear gap (`FREE_GAP`) between them, so
    a free motion can't be told from a soft one (`ill-conditioned`, naming the members those modes bend and a fix):
    refused rather than guessed. `members` the names, softest first; `low` the softest mode's scaled eigenvalue over
    the largest."""

    code = "ill-conditioned"

    def __init__(self, members: list, low: float, high: float):
        named = ", ".join(members[:3]) if members else "its members"
        at = (lambda v: "rounding" if v <= ROUNDED else f"{v:.1e}")
        span = at(high) if at(low) == at(high) else f"{at(low)} to {at(high)}"
        super().__init__(f"can't tell a free motion from a soft one (ill-conditioned): the frame's softest motions sit "
                         f"at {span} of its stiffest, under aicad's cut of {FREE_CUT:g}, with no gap of {FREE_GAP:g}x "
                         f"to set the free ones apart; they bend {named}: give the slenderest a stiffer section or a "
                         f"shorter span, or hold the motion they allow (a joint, a drive, a support)",
                         source=caller_source())
        self.members, self.low = list(members), low


class _Ambiguous(Exception):
    """`_free_motions` found modes under the cut with no clear gap: `motions` (columns, on the space it was given;
    mapped by its caller), `low` and `high` their scaled eigenvalues over the largest."""

    def __init__(self, motions, low, high):
        super().__init__("no clear gap")
        self.motions, self.low, self.high = motions, low, high


def _bent(motions, beams: list, kept: list) -> list:
    """The members `motions` (columns on the frame's 6n dofs) bend, by their share of each motion's strain energy,
    summed, largest first (a beam's `tag`, its first item when a tuple: a member's name)."""
    shares = np.zeros(len(kept))
    for u in np.asarray(motions).T:
        e = np.array([0.5 * float((T @ u[idx]) @ (kl @ (T @ u[idx]))) for T, kl, idx in kept])
        if e.sum() > 0:
            shares += e / e.sum()
    names: list = []
    for b in np.argsort(-shares, kind="stable"):
        if shares[b] <= 0:
            break
        tag = beams[b].tag
        name = _name(tag) if tag is not None else f"the member between frame nodes {beams[b].i} and {beams[b].j}"
        if name not in names:
            names.append(name)
    return names


def _name(tag) -> str:
    return str(tag[0] if isinstance(tag, tuple) and tag else tag)


def _ill(err: _Ambiguous, beams: list, kept: list) -> IllConditioned:
    """The refusal for `err` (its motions on the frame's 6n dofs), naming the members its motions bend."""
    return IllConditioned(_bent(err.motions, beams, kept), err.low, err.high)


class _Undecided(Exception):
    """R2 fix A3: a load whose drive aicad can't tell (`_Free.verdict`): `motion` the free motion it would drive, or
    with `capped` the one that moves the loaded nodes most, and `response` its soft response (on the space it was
    given; mapped by its caller); `work` and `bound` its work and its reach of rounding per unit of the free motion at
    the loaded nodes, over the load's size (R2 fix A4: `_Free.scale`), `reach` its reach over its size alone; `capped`
    (R2 fix A4) its work under `DRIVEN` but its reach over `REACH_CAP`; `x` with `capped`, where asked, the still
    state it would have (the release loop's provisional one), or None."""

    def __init__(self, motion, response, work, bound, reach=0.0, capped=False, x=None):
        super().__init__("undecided")
        self.motion, self.response, self.work, self.bound = motion, response, work, bound
        self.reach, self.capped, self.x = reach, capped, x


class Undecided(IllConditioned):
    """R2 fix A3 (fix-A2-rereview C1, the controller's decision): a load whose work on a free motion is over `DRIVEN`
    of itself but within `FREE_LEAK` times its own reach of rounding, or (R2 fix A4, fix-A3-rereview I1) under
    `DRIVEN` with its reach over `REACH_CAP` (`capped`), so aicad can't tell whether it drives the motion (a mechanism)
    or not: refused, coded `ill-conditioned` as its family, naming the load, the free motion and the members the load
    bends. `work` and `bound` per unit of the free motion at the loaded nodes (R2 fix A4), `reach` the bound over the
    load alone; `reason` the clause that says why, for a caller's own words (`holds`, `tip_ok`); `motion` (n, 6) the
    free motion, its largest component 1, for the caller to name what moves, or None; `loads` the batch's loads so
    refused (indices; `[0]` from `solve`)."""

    def __init__(self, load: str, motion: str, members: list, work: float, bound: float, loads: list,
                 reach: float = 0.0, capped: bool = False, mode=None):
        named = ", ".join(members[:3]) if members else "its members"
        self.reason = _reason(work, bound, reach, capped, members)
        fix = ("hold the motion (a drive, a joint, a support) if it is meant to be still" if capped else
               "square the load to it or hold the motion (a drive, a joint, a support) if it is meant to be still")
        AicadError.__init__(
            self, f"can't tell whether {load} drives a free motion (ill-conditioned): {motion}; {self.reason}: {fix}, "
                  f"or give the slenderest of {named} a stiffer section or a shorter span", source=caller_source())
        self.members, self.low = list(members), None
        self.work, self.bound, self.loads = work, bound, list(loads)
        self.reach, self.capped, self.motion = reach, capped, mode

    def reworded(self, message: str) -> "Undecided":
        """This refusal in the caller's own terms (`holds`: its loads and parts), its numbers kept, at the user's
        line."""
        new = Undecided.__new__(Undecided)
        new.__dict__.update(self.__dict__)
        AicadError.__init__(new, message, source=caller_source())
        return new


def _reason(work: float, bound: float, reach: float, capped: bool, members: list) -> str:
    """Why aicad can't tell (`Undecided.reason`): the work against `DRIVEN` and what rounding could put there or hide,
    with the members the load bends."""
    bends = f", as it bends {', '.join(members[:3])}" if members else ""
    if capped:  # R2 fix A4 (fix-A3-rereview I1)
        return (f"the load works {work:.1e} of itself on it, under aicad's {DRIVEN:g} for a drive, but its reach of "
                f"rounding there is {reach:.1e} of itself, over aicad's cap of {REACH_CAP:g}{bends}, so rounding "
                f"could hide a drive")
    return (f"the load works {work:.1e} of itself on it, over aicad's {DRIVEN:g} for a drive, but rounding could put "
            f"up to {FREE_LEAK * bound:.1e} there from this load ({FREE_LEAK:g}x its reach{bends})")


_DOFS = ("slides along its x", "slides along its y", "slides along its z", "turns about its x", "turns about its y",
         "turns about its z")


def _load_words(load: dict) -> str:
    """A load (node -> (6,)) in words: each node's force (N) and moment (N·m), with its direction."""
    parts = []
    for node, v in load.items():
        v = np.asarray(v, float)
        for vec, unit, scale, verb in ((v[:3], "N", 1.0, "along"), (v[3:], "N·m", 1e-3, "about")):
            size = float(np.linalg.norm(vec))
            if size > 0:
                axis = ", ".join(f"{c:.3f}" for c in vec / size)
                parts.append(f"{size * scale:.3g}{unit} at frame node {node} {verb} ({axis})")
    return "the load (" + " and ".join(parts or ["nothing"]) + ")"


def _motion_words(motion, springs: list, ks: list, n: int) -> str:
    """A free motion (6n,) in words: the springs whose free dofs (zero in `ks`) it moves, largest first, each phrase
    once; else the frame nodes that move most."""
    u = np.asarray(motion, float)
    top = max(float(np.abs(u).max()), 1e-300)
    moved = []
    for s, k in zip(springs, ks):
        d = s.rows(n) @ u
        for dof in range(6):
            if float(np.asarray(k, float)[dof]) == 0.0 and abs(d[dof]) > 1e-3 * top:
                name = _name(s.tag) if s.tag is not None else f"the spring between frame nodes {s.i} and {s.j}"
                moved.append((-abs(d[dof]), f"{name} {_DOFS[dof]}"))
    if moved:  # R2 fix A4 (fix-A3-rereview I2): the same phrase once ("guide slides along its x" three times)
        return "the free motion where " + ", ".join(list(dict.fromkeys(w for _, w in sorted(moved)))[:3])
    nodes = np.argsort(-np.abs(u.reshape(n, 6)).max(axis=1), kind="stable")[:3]
    return "the free motion that moves frame nodes " + ", ".join(str(int(a)) for a in nodes)


def _undecided(err: _Undecided, load: dict, springs: list, ks: list, beams: list, kept: list, n: int,
               loads: list) -> Undecided:
    """The refusal for `err` (its motion and response on the frame's 6n dofs)."""
    m = np.asarray(err.motion, float)
    top = float(np.abs(m).max()) if m.size else 0.0
    return Undecided(_load_words(load), _motion_words(m, springs, ks, n),
                     _bent(np.asarray(err.response)[:, None], beams, kept), err.work, err.bound, loads,
                     err.reach, err.capped, (m / top).reshape(n, 6) if top > 0 else None)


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


def _equilibrium(K, F, Z, Kref=None, provisional=False):
    """The displacements on the constrained space `Z` (columns): `(u, None)`, or `(None, motion)` when a free motion
    there is one the loads drive (the loads' projection on the free motions, mapped back: unit largest component).
    R2: a free motion is driven when the load's work on it is over `DRIVEN` of the load's own size (|F|), not of the
    largest generalised force. `Kref` (a frame with springs): the stiffness with every spring at its reference, whose
    free motions are classified once (each is free in K too: a spring only softens it) and K solved on their
    complement by Cholesky, with no relative cut, so a soft spring is never read as a mechanism; where K is not
    positive definite there (a spring at zero frees a motion the reference holds) the relative cut on K decides. R2 fix
    A4: the drive judged per free motion at the loaded nodes (`_Free.scale`); `provisional`, `_referenced`'s."""
    if Z.shape[1] == 0:  # every dof held: nothing moves
        return np.zeros(K.shape[0]), None
    Kr = Z.T @ K @ Z
    Fr = Z.T @ F
    size = max(float(np.linalg.norm(F)), 1e-300)
    if Kref is not None:
        try:
            got = _referenced(Kr, Z.T @ Kref @ Z, Fr, size, Z[_loaded(F, K.shape[0] // 6)], provisional)
        except _Ambiguous as err:  # its motions on the frame's dofs, for `solve` to name
            raise _Ambiguous(Z @ err.motions, err.low, err.high) from None
        except _Undecided as err:  # its motion, response and still state on the frame's dofs, for `solve`
            raise _Undecided(Z @ err.motion, Z @ err.response, err.work, err.bound, err.reach, err.capped,
                             None if err.x is None else Z @ err.x) from None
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
    return _relative_one(_relative_eigen(Kr), Fr, size)


def _jacobi(K) -> np.ndarray:
    """The Jacobi scale `d` = sqrt|diag K| that `_relative_eigen`, `_free_motions` and `_hold` share (R2 fix H1, the
    final review's I4: three copies disagreed): a zero diagonal, a dof nothing holds, at the largest's (1 when nothing
    is held at all), never floored at 1e-300, whose 1/1e-150 blew a zero row degenerate with other free motions up
    (|Kx - F|/|F| to 2.3e123) or read a false mechanism."""
    d2 = np.abs(np.diag(K)).astype(float)
    d2[d2 <= 0] = max(float(d2.max()), 1.0) if len(d2) else 1.0
    return np.sqrt(d2)


def _relative_eigen(Kr):
    """`_relative`'s eigenvalue problem, once for any number of loads: `(d, w, V)`."""
    d = _jacobi(Kr)
    Ks = Kr / d[:, None] / d[None, :]
    w, V = np.linalg.eigh(Ks)
    return d, w, V


def _relative_one(eigen, Fr, size):
    """`_relative` for one load on its eigenvalue problem."""
    d, w, V = eigen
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


@dataclass
class _Free:
    """A reference's free motions: `Q` orthonormal columns (r, f) in displacement; for each load's reach of rounding
    on them (`bound`, R2 fix A3), the reference's Jacobi scale `d` (r,), its soft modes above the free run (`soft`,
    scaled eigenvectors (r, m), under `SOFT_KEEP` of the largest) and their eigenvalues over the largest (`rel`), the
    softest of the rest over the largest (`tail`), and `spread`, the largest stretch of the scaled metric's free
    motions into displacement (1/σ_min of their QR factor)."""

    Q: np.ndarray
    d: np.ndarray | None = None
    soft: np.ndarray | None = None
    rel: np.ndarray | None = None
    tail: float = np.inf
    spread: float = 0.0

    def work(self, Fr) -> float:
        """A load's work on the free motions (`Fr` on the reduced space): |QᵀF|."""
        return float(np.linalg.norm(self.Q.T @ Fr)) if self.Q.shape[1] else 0.0

    def bound(self, Fr) -> float:
        """The work rounding can put on the free motions from this load: ε·spread·|y|, y = Σ_j v_j (v_jᵀF_s)/λ_j over
        the modes above the free run (F_s = F/d; the modes past `SOFT_KEEP` bounded by the softest of them)."""
        if not self.Q.shape[1]:
            return 0.0
        Fs = np.asarray(Fr, float) / self.d
        y2 = float(np.sum(((self.soft.T @ Fs) / self.rel) ** 2)) if self.soft.shape[1] else 0.0
        if np.isfinite(self.tail):
            y2 += (float(np.linalg.norm(Fs)) / self.tail) ** 2
        return ROUNDED * self.spread * float(np.sqrt(y2))

    def response(self, Fr) -> np.ndarray:
        """The load's response in the soft modes (on the reduced space, unscaled): what it bends, for a refusal."""
        if self.soft is None or not self.soft.shape[1]:
            return np.zeros_like(np.asarray(Fr, float))
        return (self.soft @ ((self.soft.T @ (np.asarray(Fr, float) / self.d)) / self.rel)) / self.d

    def share(self, at) -> float:
        """R2 fix A4 (fix-A3-rereview m3): the most a unit free motion moves the loaded nodes, σ_max of the free
        motions on their dofs (`at`: the reduced space's rows there, (6k, r)); 1 without `at` (the whole motion)."""
        if at is None or not self.Q.shape[1] or not len(at):
            return 1.0
        return float(np.linalg.norm(np.asarray(at, float) @ self.Q, 2))

    def scale(self, Fr, size, at=None) -> float:
        """R2 fix A4: what a load's work and reach are taken over, besides its size: the free motions' share at the
        loaded nodes (`share`), floored at the load's reach over `DRIVEN` (under which rounding alone could put the
        work there), at most 1 (the whole motion: never a looser test than `DRIVEN` of the load itself)."""
        if not self.Q.shape[1]:
            return 1.0
        return min(1.0, max(self.share(at), self.bound(Fr) / (DRIVEN * size)))

    def verdict(self, Fr, size, at=None) -> str:
        """A load's (`Fr`, of size |F| `size`, on the nodes whose rows are `at`): "undriven" while its work on the free
        motions is under `DRIVEN` of its size per unit of the free motion there (R2 fix A4: `scale`) and its own reach
        (`bound`) under `REACH_CAP` of its size; "driven" over `DRIVEN` so and over `FREE_LEAK` times its reach; else
        "undecided": rounding could have put that work there, or hidden a drive (R2 fix A3, A4: never called
        undriven)."""
        work, bound = self.work(Fr), self.bound(Fr)
        if work <= DRIVEN * size * self.scale(Fr, size, at):
            return "undriven" if bound <= REACH_CAP * size else "undecided"
        return "driven" if work > FREE_LEAK * bound else "undecided"

    def undecided(self, Fr, size, at=None) -> "_Undecided":
        """The `_Undecided` for a load `verdict` can't tell (on the reduced space): its work and reach per unit of the
        free motion at its nodes, its reach alone, whether it is `capped`; its motion the free motion it would drive,
        or when capped (its drive at rounding) the free motion that moves its nodes most."""
        s = self.scale(Fr, size, at)
        work, bound = self.work(Fr), self.bound(Fr)
        capped = work <= DRIVEN * size * s
        motion = self.Q @ (self.Q.T @ Fr)
        if capped and at is not None and len(at) and self.Q.shape[1]:
            v = np.linalg.svd(np.asarray(at, float) @ self.Q)[2][0]
            motion = self.Q @ v
        return _Undecided(motion, self.response(Fr), work / (size * s), bound / (size * s), bound / size, capped)


def _free_motions(K) -> _Free:
    """R2 fix A2: the free motions of a reference (a reduced stiffness with every spring stiff) by a spectral gap: of
    its Jacobi-scaled eigenvalues over the largest, the free ones are the lowest run under `FREE_CUT` that a clear gap
    (`FREE_GAP`, each floored at `ROUNDED`) separates from the next mode up; with modes under the cut and no such gap,
    `_Ambiguous`. They are refined by two steps of inverse iteration shifted to the free run's top, so both solvers
    land on the same motions (an eigenvector of the run carries rounding/(each soft mode) of the soft modes, which no
    refinement takes below that: each load's reach, `_Free.bound`, R2 fix A3)."""
    d = _jacobi(K)  # a dof nothing holds at the largest (R2 fix D2: at 1e-150 its free motion's `spread` read 1e-150,
    # or 1e300 mixed with another, and an undriven load was refused)
    Ks = K / d[:, None] / d[None, :]
    w, V = np.linalg.eigh(Ks)
    top = max(float(w[-1]), 1e-300)
    rel = w / top
    under = int((rel < FREE_CUT).sum())
    if not under:
        return _Free(np.zeros((K.shape[0], 0)))
    floor = np.maximum(rel, ROUNDED)
    above = np.r_[floor[1:], np.inf]
    clear = [b for b in range(1, under + 1) if above[b - 1] >= FREE_GAP * floor[b - 1]]
    if not clear:
        raise _Ambiguous(V[:, :under] / d[:, None], float(max(rel[0], 0.0)), float(rel[under - 1]))
    b = clear[-1]
    free = V[:, :b]
    shifted = Ks + floor[b - 1] * top * np.eye(len(d))
    try:
        for _ in range(2):
            got = np.linalg.qr(np.linalg.solve(shifted, free))[0]
            if not np.all(np.isfinite(got)):
                break
            free = got
    except np.linalg.LinAlgError:  # an exactly singular shift: the eigenvectors stand
        pass
    Q, R = np.linalg.qr(free / d[:, None])
    sigma = np.linalg.svd(R, compute_uv=False)
    keep = int((rel[b:] < SOFT_KEEP).sum())
    return _Free(Q, d, V[:, b:b + keep].copy(), floor[b:b + keep].copy(),
                 float(floor[b + keep]) if b + keep < len(rel) else np.inf, 1.0 / max(float(sigma.min()), 1e-300))


def _hold(K, Q):
    """K with its free motions `Q` (orthonormal columns) held by a unit stiffness in K's Jacobi-scaled metric, for
    a Cholesky: K + (D Qs)(D Qs)ᵀ, Qs orthonormal spanning D Q, D = sqrt(diag K) (a zero diagonal at the largest's:
    a dof nothing holds, all free). fix-A-rereview I1: an unscaled hold, max(diag K)·QQᵀ, drove a sound slender
    frame's scaled pivot to 1e-13, under the pivot floor, and `Linear` raised a raw `LinAlgError`."""
    if not Q.shape[1]:
        return K
    d = _jacobi(K)
    DQ = d[:, None] * np.linalg.qr(d[:, None] * Q)[0]
    return K + DQ @ DQ.T


def _referenced(Kr, Kref, Fr, size, at=None, provisional=False):
    """R2: `(x, None)`, `(None, motion)` (a free motion of the reference the load drives), or None when `Kr` is not
    positive definite off the reference's free motions (`_equilibrium` then classifies on `Kr` itself). The
    reference's free motions are held by a stiffness on them alone while solving (`_hold`), then taken out: the load
    does no work on them, so the solution has none of them. `_Ambiguous` from the reference's classification;
    `_Undecided` where aicad can't tell whether the load (on the nodes whose rows are `at`) drives them
    (`_Free.verdict`); with `provisional`, a capped one carries the still state it would have (R2 fix A4: `solve`'s
    release loop moves on from it)."""
    free = _free_motions(Kref)
    Q = free.Q
    verdict = free.verdict(Fr, size, at)
    if verdict == "undecided":  # R2 fix A3: refused, never called undriven
        err = free.undecided(Fr, size, at)
        if provisional and err.capped:
            err.x = _held(Kr, Q, Fr)
        raise err
    if verdict == "driven":
        return None, Q @ (Q.T @ Fr)
    x = _held(Kr, Q, Fr)
    return None if x is None else (x, None)


def _held(Kr, Q, Fr):
    """K⁻¹F off the free motions `Q` (held while solving, then taken out), or None where K is not positive definite
    off them."""
    try:
        x = _spd_solve(_hold(Kr, Q), Fr)
    except np.linalg.LinAlgError:
        return None
    return x - Q @ (Q.T @ x) if Q.shape[1] else x


def _loaded(F, n: int) -> np.ndarray:
    """R2 fix A4: the dofs of the nodes a load (6n,) or loads (6n, m) bear on, every dof of each."""
    on = np.abs(np.asarray(F, float).reshape(n, 6, -1)).max(axis=(1, 2)) > 0
    return (6 * np.flatnonzero(on)[:, None] + np.arange(6)).ravel()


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


def reference(k, scale) -> np.ndarray:
    """A spring's reference stiffness (R2 fix A2): each non-zero dof at `scale` (6,), the frame's own stiffness where
    the spring acts (`_reference_scales`), whatever its own: the reference's free motions are the same for any
    positive stiffness, and one as stiff as the frame keeps its scaled spectrum compact."""
    return np.where(np.asarray(k, float) > 0, np.asarray(scale, float), 0.0)


def _node_stiffness(frame: Frame, kept: list, P, slaves) -> np.ndarray:
    """(n, 2): per frame node, the members' stiffness where it stands: the mean of the translational and of the
    rotational diagonal of the condensed members' stiffness (Pᵀ·Km·P, arms condensed) at the kept node it moves with
    (itself, or the root of its arms). Summed beam by beam, so no dense product."""
    n = len(frame.nodes)
    master = {j: frame.ties[k].i for k, j in slaves}

    def root(a):
        while a in master:
            a = master[a]
        return a

    roots = [root(a) for a in range(n)]
    col = {a: c for c, a in enumerate(a for a in range(n) if a not in master)}
    arm = [P[6 * a:6 * a + 6, 6 * col[roots[a]]:6 * col[roots[a]] + 6] for a in range(n)]
    blocks = np.zeros((n, 6, 6))
    for T, kl, idx in kept:
        kg = T.T @ kl @ T
        ends = ((0, int(idx[0]) // 6), (6, int(idx[6]) // 6))
        for p, a in ends:
            for q, b in ends:
                if roots[a] == roots[b]:
                    blocks[roots[a]] += arm[a].T @ kg[p:p + 6, q:q + 6] @ arm[b]
    out = np.zeros((n, 2))
    for a in range(n):
        r = roots[a]
        out[a] = (np.trace(blocks[r, :3, :3]) / 3, np.trace(blocks[r, 3:, 3:]) / 3)
    return out


def _reference_scales(springs, stiffness) -> list:
    """Each spring's reference scale (6,): along its rows the larger of its two nodes' translational member
    stiffness (`_node_stiffness`), about them the larger rotational one; where no member reaches either node, the
    stiffest node's of the frame, else `REF_FORCE`/`REF_MOMENT` (a frame of springs alone)."""
    top = stiffness.max(axis=0) if len(stiffness) else np.zeros(2)
    out = []
    for s in springs:
        t, r = np.maximum(stiffness[s.i], stiffness[s.j])
        t = t if t > 0 else (top[0] if top[0] > 0 else REF_FORCE)
        r = r if r > 0 else (top[1] if top[1] > 0 else REF_MOMENT)
        out.append(np.r_[np.full(3, t), np.full(3, r)])
    return out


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
    between them are the least-squares split (`lstsq`): any split balances, and this one is the even one. R2 fix A4
    (fix-A3-rereview m2): a load aicad can't tell drives a free motion (`Undecided`) is refused only where the loop
    ends on that state or nothing closes on its step, never on a state the loop moves on from."""
    _checked(frame)
    n = len(frame.nodes)
    Km, kept = _members(frame)
    K = _add_springs(Km, frame.springs) if frame.springs else Km
    P, slaves = _condense(frame, fixed, n)
    # R2: with springs, free motions are classified once with every spring stiff (`_equilibrium`): as stiff as the
    # frame where it acts (R2 fix A2)
    Kref = None
    if frame.springs:
        scales = _reference_scales(frame.springs, _node_stiffness(frame, kept, P, slaves))
        Kref = _add_springs(Km, frame.springs, [reference(s.k, c) for s, c in zip(frame.springs, scales)])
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

    def refused(err):  # R2 fix A3: a drive aicad can't tell, refused naming the load, the motion, what it bends
        return _undecided(err, loads, frame.springs, [s.k for s in frame.springs], frame.beams, kept, n, [0])

    def balance(Z, defer=False):
        """`(u, motion, grey)`: R2, with springs, free motions classified on the reference (its own call without:
        E1's). R2 fix A4 (fix-A3-rereview m2): with `defer` (the release loop's states), a load aicad can't tell
        drives a free motion is not refused there: `grey` its `_Undecided`, its drive a step direction as a drive's
        (`motion`), or, under `DRIVEN` (capped), its still state a provisional `u`; refused only where the loop ends
        on it or nothing closes on its step."""
        if Kref is None:
            return (*_equilibrium(K, F, Z), None)
        try:
            return (*_equilibrium(K, F, Z, Kref, defer), None)
        except _Ambiguous as err:  # R2 fix A2: no clear gap on the reference: refused, naming what it bends
            raise _ill(err, frame.beams, kept) from None
        except _Undecided as err:
            if defer:
                top = float(np.abs(err.motion).max())
                if not err.capped and top > 0:
                    return None, err.motion / top, err
                if err.capped and err.x is not None:
                    return err.x, None, err
            raise refused(err) from None

    u, motion, grey = balance(space(engaged), defer=True)
    if motion is not None:  # held by every contact it has and still free: a mechanism (or can't tell)
        if grey is not None:
            raise refused(grey)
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
            target, motion, grey = balance(space(engaged), defer=True)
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
                if grey is not None:  # R2 fix A4: an undecided drive nothing stops: can't tell whether it moves
                    raise refused(grey)
                raise Unsolved(motion.reshape(n, 6))
            u = u + alpha * step
            if closing is None:
                break
            engaged.add(closing)
        forces = forces_of(u, engaged)
    if not converged:  # out of passes: report the state reached, solved as it stands (its released ties carry 0)
        u, motion, _ = balance(space(engaged))
        if motion is not None:
            raise Unsolved(motion.reshape(n, 6))
        forces = forces_of(u, engaged)
    elif grey is not None:  # R2 fix A4: the loop ended on a state aicad can't tell (its provisional still state)
        raise refused(grey)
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

    Free motions are classified as `solve` classifies them (spec §1), by the same rule: once on the reference (the
    frame's own members, every spring's non-zero dofs at `reference()`, as stiff as the frame where it acts) by its
    spectral gap (`_free_motions`; `IllConditioned` where there is none), cached per placement and zero pattern, so
    the band ends that share a zero pattern share it and a pose placed again finds its own; each band end is then
    solved on their complement by one Cholesky, the free motions held in the scaled metric (`_hold`) and taken out. A
    free motion a load drives is a mechanism (`Unsolved`, or with `keep=True` that load's `modes` entry, the others
    solved); where the band end's own stiffness is not positive definite off the reference's free motions (a member
    band zeroing a stiffness), the relative cut on it decides each load not driven, as `_equilibrium` does, so a
    load's verdict is its own, never its batch's. A load whose work on a free motion is within its own reach of
    rounding (R2 fix A3: `_Free.verdict`), or under `DRIVEN` with its reach over `REACH_CAP` (R2 fix A4), is refused
    (`Undecided`), naming it; each judged per unit of the free motion at its own nodes (R2 fix A4). Without springs,
    no reference: the relative cut, as `solve`. A Cholesky that did not throw is never taken as proof (`_spd_solve`'s
    pivot test). Out of `tip_ok`'s range (springs near zero, 1e-12 of typical, or far over `RIGID`, 1e15) the two
    solvers may differ on a verdict: both are then reading rounding."""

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
        self._stiffness = _node_stiffness(frame, self.kept, P, slaves)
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
        self._scales = _reference_scales(self.springs, self._stiffness)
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
        reduced space (r, f), each a free motion of every band end with the same zero pattern; `IllConditioned`
        where the reference has no clear gap."""
        return self._classified(ks).Q

    def _classified(self, ks) -> _Free:
        """The reference's `_Free` for the springs at `ks`, cached per placement and reference."""
        kvec = self._kvec(ks)
        ref = np.concatenate([reference(k, c) for k, c in zip(kvec.reshape(-1, 6), self._scales)]) \
            if self.springs else np.zeros(0)
        key = (self._placed, ref.tobytes())
        if key not in self._free:
            # its eigenvalues always: a Cholesky gate (skip them where every pivot is over 1e-9; the router's sound
            # references read 1.3e-5, its free ones 2e-13) was falsified by the fuzz profile, rounding lifting a
            # zero spring's pivot over it (the pivot is ~rounding/v_m², v_m the free motion's last component)
            try:
                self._free[key] = _free_motions(self.A + (self.H.T * ref) @ self.H)
            except _Ambiguous as err:
                self._free[key] = _ill(_Ambiguous(self.Z @ err.motions, err.low, err.high), self.frame.beams,
                                       self.kept)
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

    def solve(self, loads: list, ks: list | None = None, A: np.ndarray | None = None,
              kept: list | None = None, keep: bool = False) -> LinearSolution:
        """Each load (node -> (6,)) solved with the springs at their own `k`, or at `ks` (a (6,) beside each), and the
        members' reduced stiffness `A` (`members()`: a band's end; its `kept` the beams' own, for their energies). A
        load that drives a free motion raises `Unsolved`, or with `keep` is marked in `modes` (its readings NaN) and
        the rest solved; a reference with no clear gap raises `IllConditioned`, and a load whose drive is within its
        reach of rounding raises `Undecided` (R2 fix A3), keep or not, naming the first such load (`loads` all)."""
        n, r = self.n, self.Z.shape[1]
        kvec = self._kvec(ks)
        base = self.A if A is None else A
        Kr = base + (self.H.T * kvec) @ self.H if len(kvec) else base.copy()
        F = np.zeros((6 * n, len(loads)))
        for c, load in enumerate(loads):
            for node, f in load.items():
                F[6 * node:6 * node + 6, c] += f
        Fr = self.Z.T @ F
        sizes = [max(float(np.linalg.norm(F[:, c])), 1e-300) for c in range(len(loads))]
        modes: list = [None] * len(loads)
        X = np.zeros((r, len(loads)))
        if r:
            if not len(kvec):  # no springs, no reference: the relative cut, load by load, as `solve`
                X = self._relatives(Kr, Fr, sizes, modes, keep, range(len(loads)))
            else:
                free = self._classified(ks)
                Q = free.Q
                # R2 fix A4: each load's drive judged per free motion at its own nodes (`_Free.scale`)
                at = [self.Z[_loaded(F[:, c], n)] for c in range(len(loads))]
                verdicts = [free.verdict(Fr[:, c], sizes[c], at[c]) for c in range(len(loads))]
                undecided = [c for c, v in enumerate(verdicts) if v == "undecided"]
                if undecided:  # R2 fix A3: refused, naming the first, whatever its batch-mates read
                    c = undecided[0]
                    got = free.undecided(Fr[:, c], sizes[c], at[c])
                    err = _Undecided(self.Z @ got.motion, self.Z @ got.response, got.work, got.bound, got.reach,
                                     got.capped)
                    raise _undecided(err, loads[c], self.springs, list(kvec.reshape(-1, 6)), self.frame.beams,
                                     self.kept, n, undecided)
                for c in range(len(loads)):
                    if verdicts[c] == "driven":
                        self._mark(Q @ (Q.T @ Fr[:, c]), modes, c, keep)
                live = [c for c in range(len(loads)) if modes[c] is None]
                if live:
                    try:
                        got = _spd_solve(_hold(Kr, Q), Fr[:, live])
                        X[:, live] = got - Q @ (Q.T @ got) if Q.shape[1] else got
                    except np.linalg.LinAlgError:  # not positive definite off the reference's free motions: the
                        # relative cut on the band end decides each load the reference's motions don't
                        X = X + self._relatives(Kr, Fr, sizes, modes, keep, live)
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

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
one-way ties reduced once and solved for many springs' stiffnesses and loads (the tip check's bands and poses). R3
(spec §6): the reference is kinematic (`kinematic`: every element at one well-conditioned stiffness of its own null
space, rotations scaled by one global length), so a load is driven or not at rounding, and a frame whose true
stiffness is too soft to read is refused `ill-conditioned` (`IllConditioned.reason` "too-soft") rather than guessed.
Units N, mm, MPa (N/mm²), rad. Pure: numpy only."""
import contextlib
import functools
import hashlib
import os
import sys
from dataclasses import dataclass, field

import numpy as np
from threadpoolctl import ThreadpoolController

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
# on a reference; a mode is free when its Jacobi-scaled eigenvalue is under FREE_CUT of the largest AND a clear gap of
# FREE_GAP separates it from the next mode up; modes under the cut with no such gap are refused `ill-conditioned`
# rather than guessed (ROUNDED, double precision's epsilon, floors an eigenvalue for the gap). R3 (spec §6, the
# feasibility study's C): the reference is kinematic (`kinematic`), every beam and spring at one stiffness of its own
# null space, so its free motions are the true frame's and its real modes no longer carry the members' own spread (a
# 2mm rod beside a 60mm arm put R2's at 1e-11 to 1e-15 of the largest). aicad's choices, kept from R2 and measured on
# the kinematic reference: the router's softest real mode 2.7e-8 of its stiffest (2.7e5x the cut; R2's reference
# 1.3e-10), its least gap 7.1e7 (1.2e5); the weak router's 8.8e-9 and 4.1e7; the study's hard cases (rods 1000 to
# 2000 x 0.5 to 8mm, a 100-node arm) 3.5e-8 to 1.7e-2, their gaps 2e7 to 4e13. A
# chain of n kinematic beams softens as about n⁻⁴, so about 1000 beams in series would reach the cut; the gap test
# stays as a guard against a modelling error (`IllConditioned.reason` "no-gap")
FREE_CUT = 1e-13
FREE_GAP = 1e3
ROUNDED = float(np.finfo(float).eps)
# R2 fix A3: rounding fixes a free motion only to about ε/(each soft mode's scaled eigenvalue) of that mode, so a load's
# work on a computed free motion carries about ε·Σ|v_jᵀF_s|/λ_j of rounding over the reference's modes above the free
# run: the load's reach (`_Free.bound`). R3: on the kinematic reference the reach is at most 1.4e-9 of the load on
# every case measured (R2's reference: up to 1.25e-3), under DRIVEN by 700x, so R2's grey band (a load within
# FREE_LEAK times its reach, `Undecided`) and its cap (REACH_CAP) are retired: a load is driven over DRIVEN and undriven
# under it. The reach stays only as the floor of the per-motion normalisation below. It sums the modes under SOFT_KEEP
# of the largest exactly and bounds the rest by the softest of them (aicad's: measured on both routers, the reach so
# bounded is the exact sum over every mode to 3 digits)
SOFT_KEEP = 1e-4
# R3: a computed free motion's entries carry about r·ε of rounding (r its dofs: the eigen and QR steps are backward
# stable to a modest multiple of r·ε, Householder's bound), so a load on nodes the free motion does not move still
# does up to that much work on it, per unit of itself, which `_Free.bound` adds to the rounding's reach as ENTRY·r·ε·|F|.
# The margin, 10, is the worst measured rounded up 4x: the fuzz profile's random frames, where a load on a held beam
# did 1.5r·ε and 2.3r·ε of work on the free beam beside it (`test_fuzz_r3_kinematic._beside`) and read a false drive.
# It is the work's floor, not the share's (`_Free.share`, the free motion's size at the loaded nodes, carries the same
# r·ε but is compared with DRIVEN of the load, so its floor would be ENTRY·r·ε/DRIVEN, the floor `_Free.scale` takes
# from `bound` already); at the router's 1164 reduced dofs it is 2.6e-12 of the load, 4e5x under DRIVEN, so it never
# hides a drive
ENTRY = 10.0
# R2 fix A4 (fix-A3-rereview m3): a drive is judged per free motion, its work over the free motion's own size at the
# loaded nodes (`_Free.share`: a unit slide of m nodes moves each by 1/√m, so a load on one of them registered 1/√m of
# its share, and the router's stage passed 1e-5 of its load along free rails at 1.66µm); floored at the load's reach
# over DRIVEN (`_Free.scale`), under which rounding alone could put the work there, so the floor never calls a load
# driven that rounding could have moved, and never relaxes the test past DRIVEN of the load itself
# R3 (spec §6): the kinematic reference's one scale, s in s·D·P·D (dimensionless: the classification is Jacobi-scaled
# and relative to the largest mode, so s only fixes the reference's units, 1 on a translation and ℓ² on a rotation)
KIN_SCALE = 1.0
# R3 (spec §6, the study's C decision 3): the true stiffness is too soft to read when its held Cholesky fails its pivot
# test or its estimated condition passes TOO_SOFT: a backward-stable solve's error is about ε·κ, 2e-3 at 1e13
# (aicad's: the study's readings at κ 2e12 to 4.3e12 matched a 50-digit solve to 1e-5 to 1e-4, 1e-2 on one moment, and
# its 1000 x 0.5mm hair, κ past 1e15, read 2.27e8mm or a false mechanism). The limit is on the estimate (`_condition`),
# a lower bound that reads under the true condition: by 1.8x to 2.1x on 1000mm wires of 0.7 to 0.9mm, welded or sprung
# (measured: true κ 4.1e12 to 1.8e13), and by 2.6x to 6.5x on the R3 review's 0.9mm hairs (a true 2.4e13 estimated at
# 3.7e12 to 4.6e12). So a frame is read up to a true condition of about 2e13 to 6.5e13, and those read were measured
# within 2e-4 to 1e-3 of a 50-digit solve, the margin accepted; the frames past it (the hair, 6.9e13 estimated 3.35e13)
# are refused
TOO_SOFT = 1e13
IDENTITY = ((1.0, 0.0, 0.0), (0.0, 1.0, 0.0), (0.0, 0.0, 1.0))
# R3 (spec §1 "In the frame", the plan's Task 2): a `Super`'s K has exactly six free motions, its Jacobi-scaled
# eigenvalues under SUPER_NULL of its largest (`plates.NULL_CUT`, the plate study's; a beam's 12x12 reads its six at
# 1e-16 and its softest held motion at 0.1, a 1000 x 0.5mm hair's too: Jacobi scaling takes out its units and
# slenderness), and those six are its nodes' rigid motions, |K·R|/|K| under SUPER_RIGID (R orthonormal; spec §1, as
# `plates.RIGID_TOL`: a beam's reads 1e-14, a plate's 1e-18)
SUPER_NULL = 1e-10
SUPER_RIGID = 1e-12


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
class Super:
    """R3 (spec §1 "In the frame"): a multi-node element, a symmetric positive semidefinite stiffness `K` (6n x 6n,
    world axes, N/mm and N·mm/rad) over the frame nodes `nodes` (n of them, distinct; K's dofs node by node, u v w θx
    θy θz each), its null space exactly the six rigid motions of its nodes. Task 3's plate condensed to its patches'
    nodes (`plates.PlateModel.K`, over `PlateModel.nodes` in order) is one, taken as it is. It takes part in assembly,
    the kinematic reference, `Linear`'s factorisation (its K given per band end, `Linear.solve(..., supers=)`), the
    strain-energy shares (`Solution.super_energy`) and what a load bends (named by `tag`) as a beam does. Checked on
    construction (`_super_K`: its size, finite, symmetric, positive semidefinite, six free motions), and against its
    nodes' places when a solver takes the frame (`_checked`: the six are their rigid motions)."""

    nodes: tuple
    K: np.ndarray
    tag: object = None

    def __post_init__(self):
        self.nodes = tuple(int(i) for i in self.nodes)
        if not self.nodes:
            raise AicadError(f"a superelement ({_named(self.tag)}) is over at least one node: none given")
        if len(set(self.nodes)) != len(self.nodes):
            raise AicadError(f"a superelement ({_named(self.tag)}) is over distinct nodes, one block of six dofs each: "
                             f"one node is named twice; join coincident nodes with a Tie instead")
        self.K = _super_K(self.K, len(self.nodes), self.tag)


def _named(tag) -> str:
    return _name(tag) if tag is not None else "untagged"


def _super_K(K, n: int, tag) -> np.ndarray:
    """A superelement's stiffness over `n` nodes (its own, or a band end's for it), checked and made exactly symmetric:
    (6n, 6n), finite, symmetric to 1e-10 of its largest entry, positive semidefinite and with exactly six free motions
    (its Jacobi-scaled eigenvalues, none under -`SUPER_NULL` of the largest, six under it); else refused."""
    got = np.array(K, float)
    what = f"a superelement's stiffness ({_named(tag)})"
    if got.shape != (6 * n, 6 * n):
        raise AicadError(f"{what} is {6 * n} x {6 * n} over its {n} nodes, six dofs each, not "
                         f"{' x '.join(map(str, got.shape))}")
    if not np.all(np.isfinite(got)):
        raise AicadError(f"{what} has entries that are not finite")
    top = float(np.abs(got).max()) if got.size else 0.0
    if not top > 0:
        raise AicadError(f"{what} is all zero: it holds nothing, so it is no element (leave it out)")
    if float(np.abs(got - got.T).max()) > 1e-10 * top:
        raise AicadError(f"{what} is not symmetric: a stiffness is (its work is ½uᵀKu)")
    got = (got + got.T) / 2
    d = np.sqrt(np.maximum(np.abs(np.diag(got)), 1e-300 * top))
    with _bounded_blas():
        w = np.linalg.eigvalsh(got / d[:, None] / d[None, :])
    if w[0] < -SUPER_NULL * w[-1]:
        raise AicadError(f"{what} is not positive semidefinite (its least scaled eigenvalue {w[0] / max(w[-1], 1e-300):.1e}"
                         f" of its largest): an element's energy is never negative")
    free = int((w < SUPER_NULL * w[-1]).sum())
    if free != 6:
        raise AicadError(f"{what} has {free} free motions, not the six rigid motions of its nodes: "
                         + ("it holds a rigid motion, which an element never does" if free < 6 else
                            "it leaves a deformation free (a node it does not hold, or a mechanism in it)"))
    return got


_POOL: ThreadpoolController | None = None
_POOL_MODULES = 0  # `sys.modules`' size when `_POOL` was made
# R3 (Task 2's follow-up): `Linear.solve`'s BLAS threads, half the cores. Measured on the router's two `tip_ok` checks
# (4 cores, warm section store; wood/aluminium seconds, alike conditions in each column): one build alone 31.5/11.8
# with BLAS's own threads, 38.2/16.6 at 2, 43.7/19.3 at 1; two builds at once 261/251 (each) with BLAS's own threads,
# its per-row triangular solves oversubscribing the cores (482s of `solve`), 40.9/14.9 at 2, 43.1/16.6 at 1. Half the
# cores keeps two builds at once within 1.3x of one alone, and costs one alone the least of the bounded settings
def _cores() -> int:
    """The cores this process may run on: `os.process_cpu_count` (3.13), else its affinity, else the machine's."""
    if hasattr(os, "process_cpu_count"):
        return os.process_cpu_count() or 1
    if hasattr(os, "sched_getaffinity"):
        return len(os.sched_getaffinity(0)) or 1
    return os.cpu_count() or 1


BLAS_THREADS = max(1, _cores() // 2)


def _bounded_blas():
    """R3 (the plan's Task 2): a context in which BLAS runs on `BLAS_THREADS` threads, for the dense work in `Super`'s
    checks, `Linear.solve` and `solve`'s active set (threaded OpenBLAS ran the plate study's 975-square Cholesky 60x
    slower on a shared 4-core box; the plan asked for one thread, and half the cores measured better, `BLAS_THREADS`;
    the plotter's active sets, 241 states of ~600-square eigen and LU steps, ran 14x slower at theaiserver's 48
    threads than on a 4-core box: 187s against 30s, 2026-10-25). One
    controller, made on first use, its limit set per call (threadpoolctl's `threadpool_limits` re-reads the loaded
    libraries each time: 0.48ms a call, against 0.004ms here). A cap, never a raise: at most what BLAS runs on now
    (`OPENBLAS_NUM_THREADS=1`, a caller's own limit), and nothing to do where it already runs on no more.
    The limit is process-wide and not thread-safe (threadpoolctl sets the library's global count): latent, since a
    build runs its solves on one Python thread. Made again whenever modules were imported since: a BLAS loaded after
    it (scipy's beside numpy's) was otherwise left at its own count."""
    global _POOL, _POOL_MODULES
    if _POOL is None or len(sys.modules) != _POOL_MODULES:
        _POOL, _POOL_MODULES = ThreadpoolController(), len(sys.modules)
    now = [lc.num_threads for lc in _POOL.lib_controllers if lc.user_api == "blas"]
    if not now or max(now) <= BLAS_THREADS:
        return contextlib.nullcontext()
    return _POOL.limit(limits=min(BLAS_THREADS, min(now)), user_api="blas")


def _digest(K) -> bytes:
    """A stiffness's bytes, hashed: what a checked K is remembered by."""
    return hashlib.blake2b(np.ascontiguousarray(K, float).tobytes(), digest_size=16).digest()


def _single(method):
    """`method` run under `_bounded_blas`."""
    @functools.wraps(method)
    def run(*args, **kwargs):
        with _bounded_blas():
            return method(*args, **kwargs)

    return run


@dataclass
class BeamFrame:
    nodes: list = field(default_factory=list)  # (x, y, z) mm
    beams: list = field(default_factory=list)
    ties: list = field(default_factory=list)
    springs: list = field(default_factory=list)  # R2: `Spring`s
    supers: list = field(default_factory=list)  # R3: `Super`s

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
    super_energy: np.ndarray | None = None  # R3: per `Super`, ½uₑᵀKₑuₑ (N·mm)


class Unsolved(Exception):
    """The frame moves freely: `mode` (n, 6), the free motion the loads drive (their projection on the free
    motions, so two independent mechanisms are not mixed when only one is loaded)."""

    def __init__(self, mode):
        super().__init__("the frame is a mechanism")
        self.mode = mode


class IllConditioned(AicadError):
    """A frame aicad can't read, refused rather than guessed (`ill-conditioned`, naming members and a fix), in one of
    two forms (`reason`):
    - "no-gap" (R2 fix A2): its reference has modes under `FREE_CUT` with no clear gap (`FREE_GAP`) between them, so a
      free motion can't be told from a soft one; on the kinematic reference (R3) only geometry can make one, so it says
      a modelling error. `members` the members those modes bend, softest first; `low` the softest mode's scaled
      eigenvalue over the largest.
    - "too-soft" (R3, spec §6): the true stiffness off its free motions is too soft to read, so the deflection would
      be rounding: its held Cholesky fails (`why` "factor"), a pivot of it is at rounding (`SINGULAR`, "pivot"), or
      its estimated condition (`condition`, inf where the factor failed) passes `TOO_SOFT` ("condition"). The limit is
      on the estimate, a lower bound measured 1.8x to 6.5x under the true condition (`TOO_SOFT`'s note). `members` the
      members the load bends most, read from the true stiffness's response under it (never the reference's soft
      modes); `low` None.
    R2's third form, a load whose drive rounding could hide (`Undecided`), retired with the kinematic reference (R3:
    each load's reach of rounding at most 1.4e-9 of it, so no load sits between rounding and `DRIVEN`)."""

    code = "ill-conditioned"

    def __init__(self, members: list, low: float | None = None, high: float | None = None, reason: str = "no-gap",
                 condition: float | None = None, why: str | None = None):
        named = ", ".join(members[:3]) if members else "its members"
        if reason == "too-soft":
            if why is None:
                why = "condition" if condition is not None and np.isfinite(condition) else "factor"
            how = {"factor": "its factor failed: not positive definite at rounding",
                   "pivot": f"a pivot of its factor at rounding, under aicad's {tens(SINGULAR)} of the largest",
                   "condition": f"its estimated condition {condition or 0:.1e}, over aicad's limit of "
                                f"{tens(TOO_SOFT)}"}[why]
            message = (f"too soft to read (ill-conditioned): under the load the frame's stiffness is conditioned past "
                       f"what aicad reads ({how}), so its deflection would be rounding; the load bends {named} most: "
                       f"stiffen them (a stiffer section) or shorten them, or hold the part they carry (a joint, a "
                       f"drive, a support)")
        else:
            at = (lambda v: "rounding" if v <= ROUNDED else f"{v:.1e}")
            span = at(high) if at(low) == at(high) else f"{at(low)} to {at(high)}"
            message = (f"can't tell a free motion from a soft one (ill-conditioned): the frame's softest motions sit "
                       f"at {span} of its stiffest, under aicad's cut of {FREE_CUT:g}, with no gap of {FREE_GAP:g}x "
                       f"to set the free ones apart; they bend {named}: give the slenderest a stiffer section or a "
                       f"shorter span, or hold the motion they allow (a joint, a drive, a support)")
        super().__init__(message, source=caller_source())
        self.members, self.low, self.reason, self.condition = list(members), low, reason, condition
        self.why = why if reason == "too-soft" else None


def tens(x: float) -> str:
    """A power of ten as aicad writes its limits (1e13, 1e-12), any other value as `:g`."""
    p = round(float(np.log10(x))) if x > 0 else None
    return f"1e{p}" if p is not None and x == 10.0 ** p else f"{x:g}"


class _Ambiguous(Exception):
    """`_free_motions` found modes under the cut with no clear gap: `motions` (columns, on the space it was given;
    mapped by its caller), `low` and `high` their scaled eigenvalues over the largest."""

    def __init__(self, motions, low, high):
        super().__init__("no clear gap")
        self.motions, self.low, self.high = motions, low, high


class _TooSoft(Exception):
    """R3: `_read` found the true stiffness too soft to read (`TOO_SOFT`): `condition` its estimate (inf where the
    factor failed), `response` the loads' response on the true stiffness (columns, on the space it was given; mapped
    by its caller), for the members it bends; `why` which test refused it ("factor", "pivot" or "condition")."""

    def __init__(self, condition, response=None, why="condition"):
        super().__init__("too soft to read")
        self.condition, self.response, self.why = condition, response, why


def _bent(motions, beams: list, kept: list, supers: list = ()) -> list:
    """The members `motions` (columns on the frame's 6n dofs) bend, by their share of each motion's strain energy on
    the members' true stiffness (`kept`, and R3 the `Super`s' `(super, K, idx)`), summed, largest first (a beam's or a
    `Super`'s `tag`, its first item when a tuple: a member's name; a beam None is left unnamed)."""
    supers = list(supers)
    shares = np.zeros(len(kept) + len(supers))
    for u in np.asarray(motions).T:
        e = np.array([0.5 * float((T @ u[idx]) @ (kl @ (T @ u[idx]))) for T, kl, idx in kept]
                     + [0.5 * float(u[idx] @ (K @ u[idx])) for _, K, idx in supers])
        if np.isfinite(e).all() and e.sum() > 0:
            shares += e / e.sum()
    names: list = []
    for b in _ranked(shares, [_element_name(b, beams, kept, supers) for b in range(len(shares))]):
        if shares[b] <= 0:
            break
        if b >= len(kept):
            sup = supers[b - len(kept)][0]
            name = _name(sup.tag) if sup.tag is not None else \
                f"the superelement over frame nodes {', '.join(map(str, sup.nodes))}"
        elif beams[b] is None:
            continue
        else:
            tag = beams[b].tag
            name = _name(tag) if tag is not None else f"the member between frame nodes {beams[b].i} and {beams[b].j}"
        if name not in names:
            names.append(name)
    return names


# R3 (Task 2's follow-up): shares within this of each other, relative, are a tie, ranked by the members' names, so a
# message never turns on rounding (the router stage's two rails share a load's energy to 5e-12 of each other, and a
# change in their sections' last digits swapped them)
TIE = 1e-9


def _element_name(b, beams, kept, supers) -> str:
    """Element `b`'s name for ordering ties (`_bent`'s order: beams, then `Super`s); "" where it has none."""
    if b >= len(kept):
        tag = supers[b - len(kept)][0].tag
    else:
        tag = beams[b].tag if beams[b] is not None else None
    return _name(tag) if tag is not None else ""


def _ranked(shares, names) -> list:
    """The indices of `shares` largest first, shares within `TIE` (relative) of the first of their run ordered by name,
    then index: a deterministic order however rounding falls. Each run is measured from its first share, so two shares
    at the edge of `TIE` from it (one just in, one just out) can still swap with rounding."""
    order = list(np.argsort(-np.asarray(shares), kind="stable"))
    out, k = [], 0
    while k < len(order):
        top = float(shares[order[k]])
        run = [order[k]]
        k += 1
        while k < len(order) and abs(float(shares[order[k]]) - top) <= TIE * abs(top):
            run.append(order[k])
            k += 1
        out += sorted(run, key=lambda b: (names[b], b))
    return out


def _name(tag) -> str:
    return str(tag[0] if isinstance(tag, tuple) and tag else tag)


def _ill(err: _Ambiguous, beams: list, kept: list, supers: list = ()) -> IllConditioned:
    """The "no-gap" refusal for `err` (its motions on the frame's 6n dofs), naming the members its motions bend."""
    return IllConditioned(_bent(err.motions, beams, kept, supers), err.low, err.high)


def _too_soft(err: _TooSoft, beams: list, kept: list, supers: list = ()) -> IllConditioned:
    """The "too-soft" refusal for `err` (its response on the frame's 6n dofs), naming the members the load bends
    most on the true stiffness."""
    return IllConditioned(_bent(err.response, beams, kept, supers), reason="too-soft", condition=err.condition,
                          why=err.why)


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


def _condense(frame: BeamFrame, fixed: dict, n: int) -> tuple[np.ndarray, list]:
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


def _checked(frame: BeamFrame) -> None:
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
    for e in frame.supers:
        _rigid_null(e, e.K, frame.nodes)


def _super_idx(e) -> np.ndarray:
    """A `Super`'s dofs on the frame's 6n, node by node."""
    return (6 * np.asarray(e.nodes)[:, None] + np.arange(6)).ravel()


def _rigid_null(e, K, nodes) -> None:
    """Refuse a `Super` whose K (its own, or a band end's) holds its nodes' rigid motions (at their places in
    `nodes`): |K·R|/|K| (R orthonormal) over `SUPER_RIGID`. Its six free motions are then exactly those (`_super_K`
    counted six)."""
    if max(e.nodes) >= len(nodes) or min(e.nodes) < 0:
        raise AicadError(f"a superelement ({_named(e.tag)}) is over nodes the frame does not have")
    with _bounded_blas():
        R, _ = np.linalg.qr(_rigid([nodes[i] for i in e.nodes]))
        residual = float(np.linalg.norm(K @ R) / np.linalg.norm(K))
    if not residual < SUPER_RIGID:
        raise AicadError(f"a superelement's stiffness ({_named(e.tag)}) resists its nodes' rigid motions "
                         f"(|K·rigid|/|K| {residual:.1e}, over aicad's {tens(SUPER_RIGID)}): its K is over other "
                         f"points than its nodes, or its nodes are given in another order than its K's")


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


def _equilibrium(K, F, Z, Kref, base=None):
    """The displacements on the constrained space `Z` (columns): `(u, None)`, or `(None, motion)` when a free motion
    there is one the loads drive (the loads' projection on the free motions, mapped back: unit largest component).
    R2: a free motion is driven when the load's work on it is over `DRIVEN` of the load's own size (|F|), not of the
    largest generalised force. `Kref`: the kinematic reference (R3, `kinematic`, with any springs), whose free motions
    are the true stiffness's and are classified once; K is solved on their complement by Cholesky, with no relative
    cut, so a soft member or spring is never read as a mechanism, and where K is too soft to read there (`_read`) the
    frame is refused (`_TooSoft`, its response on the frame's dofs, for `solve` to name). R2 fix A4: the drive judged
    per free motion at the loaded nodes (`_Free.scale`). (R3 review: a frame with no springs too, where E1's relative
    cut on K called a welded 1000 x 1.2mm wire's loads across it mechanisms.) With `base` (B, the frame's dofs by
    columns), `K` and `Kref` are already on it (BᵀKB, reduced once for every state `solve`'s active set visits) and
    `Z` is a space within its columns; `F`, the answers and the refusals' motions stay on the frame's dofs."""
    out = (lambda v: v) if base is None else (lambda v: base @ v)
    if Z.shape[1] == 0:  # every dof held: nothing moves
        return np.zeros(len(F)), None
    Kr = Z.T @ K @ Z
    Fr = Z.T @ (F if base is None else base.T @ F)
    size = max(float(np.linalg.norm(F)), 1e-300)
    loaded = _loaded(F, len(F) // 6)
    at = Z[loaded] if base is None else base[loaded] @ Z
    try:
        x, motion = _referenced(Kr, Z.T @ Kref @ Z, Fr, size, at)
    except _Ambiguous as err:  # its motions on the frame's dofs, for `solve` to name
        raise _Ambiguous(out(Z @ err.motions), err.low, err.high) from None
    except _TooSoft as err:  # its response on the frame's dofs, for `solve` to name
        raise _TooSoft(err.condition, out(Z @ err.response.reshape(Z.shape[1], -1)), err.why) from None
    if motion is not None:
        motion = out(Z @ motion)
        return None, motion / np.abs(motion).max()
    return out(Z @ x), None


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
    on them (`bound`, R2 fix A3; on the kinematic reference only the floor of `scale`), the reference's Jacobi scale
    `d` (r,), its soft modes above the free run (`soft`, scaled eigenvectors (r, m), under `SOFT_KEEP` of the largest)
    and their eigenvalues over the largest (`rel`), the softest of the rest over the largest (`tail`), and `spread`,
    the largest stretch of the scaled metric's free motions into displacement (1/σ_min of their QR factor)."""

    Q: np.ndarray
    d: np.ndarray | None = None
    soft: np.ndarray | None = None
    rel: np.ndarray | None = None
    tail: float = np.inf
    spread: float = 0.0

    def work(self, Fr) -> float:
        """A load's work on the free motions (`Fr` on the reduced space): |QᵀF|."""
        return float(np.linalg.norm(self.Q.T @ Fr)) if self.Q.shape[1] else 0.0

    def bound(self, Fr, size: float | None = None) -> float:
        """The work rounding can put on the free motions from this load: ε·spread·|y|, y = Σ_j v_j (v_jᵀF_s)/λ_j over
        the modes above the free run (F_s = F/d; the modes past `SOFT_KEEP` bounded by the softest of them), and R3
        the free motions' own rounding, `ENTRY`·r·ε an entry over r dofs (the eigen and QR steps' backward error,
        Householder's r·ε, with aicad's margin), times the load's size: on the kinematic reference the soft modes'
        share is so small that this one decides (the fuzz profile: a 1 N·mm moment on a held beam beside a free one,
        or beside one on a ball joint, did 4.5ε and 34ε of work on the computed free motions that move none of its
        node, 1.5r·ε and 2.3r·ε, over the soft modes' 4ε, and read a false mechanism). The size is the load's own,
        |F| (`size`), where given, never only the reduced |Fr|: a load locked to the ground by ties reduces to rounding
        of itself (ZᵀF at ε·|F|), and against |Fr| that rounding's work on a free motion beside it read as a drive (R3
        review: E1's locked-load repro, `test_r2_springs`, once springless frames took the kinematic reference)."""
        if not self.Q.shape[1]:
            return 0.0
        Fr = np.asarray(Fr, float)
        Fs = Fr / self.d
        y2 = float(np.sum(((self.soft.T @ Fs) / self.rel) ** 2)) if self.soft.shape[1] else 0.0
        if np.isfinite(self.tail):
            y2 += (float(np.linalg.norm(Fs)) / self.tail) ** 2
        load = max(float(np.linalg.norm(Fr)), size or 0.0)
        return ROUNDED * (self.spread * float(np.sqrt(y2)) + ENTRY * len(self.d) * load)

    def share(self, at) -> float:
        """R2 fix A4 (fix-A3-rereview m3): the most a unit free motion moves the loaded nodes, σ_max of the free
        motions on their dofs (`at`: the reduced space's rows there, (6k, r)); 1 without `at` (the whole motion)."""
        if at is None or not self.Q.shape[1] or not len(at):
            return 1.0
        return float(np.linalg.norm(np.asarray(at, float) @ self.Q, 2))

    def scale(self, Fr, size, at=None) -> float:
        """R2 fix A4: what a load's work is taken over, besides its size: the free motions' share at the loaded nodes
        (`share`), floored at the load's reach over `DRIVEN` (under which rounding alone could put the work there), at
        most 1 (the whole motion: never a looser test than `DRIVEN` of the load itself)."""
        if not self.Q.shape[1]:
            return 1.0
        return min(1.0, max(self.share(at), self.bound(Fr, size) / (DRIVEN * size)))

    def verdict(self, Fr, size, at=None) -> str:
        """A load's (`Fr`, of size |F| `size`, on the nodes whose rows are `at`): "driven" when its work on the free
        motions is over `DRIVEN` of its size per unit of the free motion there (R2 fix A4: `scale`), else "undriven".
        R3: on the kinematic reference no load's reach comes near `DRIVEN`, so R2's third verdict, "undecided" (a work
        within rounding's reach of the limit), is retired."""
        return "driven" if self.work(Fr) > DRIVEN * size * self.scale(Fr, size, at) else "undriven"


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


def _referenced(Kr, Kref, Fr, size, at=None):
    """R2: `(x, None)` or `(None, motion)` (a free motion of the reference the load drives). R3: the reference is
    kinematic, so its free motions are the true stiffness's, and they are held by a stiffness on them alone while
    solving (`_hold`), then taken out: the load does no work on them, so the solution has none of them. `_Ambiguous`
    from the reference's classification; `_TooSoft` where `Kr` is too soft to read off them (`_read`)."""
    free = _free_motions(Kref)
    Q = free.Q
    if free.verdict(Fr, size, at) == "driven":
        return None, Q @ (Q.T @ Fr)
    return _held(Kr, Q, Fr), None


def _held(Kr, Q, Fr):
    """K⁻¹F off the free motions `Q` (held while solving, then taken out); `_TooSoft` where K is too soft to read
    off them (`_read`)."""
    x = _read(_hold(Kr, Q), Fr)
    return x - Q @ (Q.T @ x) if Q.shape[1] else x


def _loaded(F, n: int) -> np.ndarray:
    """R2 fix A4: the dofs of the nodes a load (6n,) or loads (6n, m) bear on, every dof of each."""
    on = np.abs(np.asarray(F, float).reshape(n, 6, -1)).max(axis=(1, 2)) > 0
    return (6 * np.flatnonzero(on)[:, None] + np.arange(6)).ravel()


def _cholesky(K):
    """`(d, L)`: the Jacobi scale of a symmetric `K` and the Cholesky factor of K scaled by it (unit diagonal, so a
    pivot is already relative); `np.linalg.LinAlgError` where there is none (a zero diagonal, or not positive definite
    in numpy's factor)."""
    d = np.sqrt(np.abs(np.diag(K)))
    if (d <= 0).any():
        raise np.linalg.LinAlgError("a zero diagonal")
    return d, np.linalg.cholesky(K / d[:, None] / d[None, :])


def _substitute(d, L, B):
    """K⁻¹B by the two triangular solves on `_cholesky`'s factor (numpy has none: a row at a time, O(n²) a column)."""
    vector = np.ndim(B) == 1
    X = _triangular(L, np.asarray(B, float).reshape(len(d), -1) / d[:, None]) / d[:, None]
    return X[:, 0] if vector else X


def _triangular(L, G):
    """(LLᵀ)⁻¹G, the scaled solve, column by column at once."""
    X = np.array(G, float)
    n = len(X)
    for i in range(n):
        X[i] = (X[i] - L[i, :i] @ X[:i]) / L[i, i]
    for i in range(n - 1, -1, -1):
        X[i] = (X[i] - L[i + 1:, i] @ X[i + 1:]) / L[i, i]
    return X


def _spd_solve(K, B):
    """K⁻¹B for a symmetric positive definite `K`, by a Jacobi-scaled Cholesky and two triangular solves;
    `np.linalg.LinAlgError` when K is not positive definite, or a pivot of its scaled factor is under `SINGULAR` (a
    Cholesky that did not throw is not proof of it)."""
    d, L = _cholesky(K)
    if float(np.diag(L).min()) ** 2 <= SINGULAR:  # a pivot rounding's, though positive: a matrix singular in exact
        # arithmetic whose factor did not throw (a zero spring in turned rows: +1e-16, R2 Task 1's review)
        raise np.linalg.LinAlgError("a pivot at rounding")
    return _substitute(d, L, B)


# R3: `_read`'s condition estimate is refined (inverse iteration) only where its cheap bounds come within this of
# `TOO_SOFT` (aicad's: the cheap bounds read the study's 1000 x 0.5mm hair, κ 6.9e13, at 3.4e11 to 6.4e12, a
# hundredth to a twentieth of it), so a sound frame pays no more solves
REFINE = 1e-3
REFINE_STEPS = 3


def _read(K, B):
    """R3 (spec §6): K⁻¹B for the true stiffness `K` (its free motions held), or `_TooSoft` where it is too soft to
    read: its factor fails, a pivot is under `SINGULAR`, or its estimated condition (`_condition`) passes `TOO_SOFT`.
    The refusal carries the loads' response on the true stiffness (the back-substitution, or where the factor failed a
    solve on its eigenvectors: `_response`), for the members it bends."""
    B = np.asarray(B, float)
    vector = B.ndim == 1
    B = B.reshape(K.shape[0], -1)
    try:
        d, L = _cholesky(K)
    except np.linalg.LinAlgError:
        raise _TooSoft(np.inf, _response(K, B), "factor") from None
    probe = np.random.default_rng(0).standard_normal(len(d))  # fixed: the same frame reads the same
    G = np.column_stack([B / d[:, None], probe])
    Y = _triangular(L, G)
    condition = _condition(L, K / d[:, None] / d[None, :], G, Y)
    X = Y[:, :B.shape[1]] / d[:, None]
    if float(np.diag(L).min()) ** 2 <= SINGULAR:
        raise _TooSoft(condition, X, "pivot")
    if not condition <= TOO_SOFT:
        raise _TooSoft(condition, X, "condition")
    return X[:, 0] if vector else X


def _condition(L, Ks, G, Y) -> float:
    """An estimate of the scaled stiffness `Ks`'s condition (λ_max/λ_min) from its factor `L` and the solves `Y` of
    `G` (the loads, scaled, and a fixed probe last), never over the true one (each term a lower bound, so aicad never
    refuses a frame whose condition is under its own): the ratio of the largest to the smallest pivot squared (each
    pivot squared lies between Ks's least and largest eigenvalue), and a lower bound on λ_max (1, its diagonal, or the
    probe's Rayleigh quotient) times the most any column is stretched (a lower bound on 1/λ_min). Where these come
    within `REFINE` of `TOO_SOFT`, `REFINE_STEPS` steps of inverse iteration on the probe sharpen the stretch."""
    pivots = np.diag(L) ** 2
    probe = G[:, -1]
    top = max(1.0, float(probe @ Ks @ probe) / float(probe @ probe))
    sizes = np.linalg.norm(G, axis=0)
    live = sizes > 0
    stretch = float((np.linalg.norm(Y[:, live], axis=0) / sizes[live]).max()) if live.any() else 0.0
    out = max(float(pivots.max() / pivots.min()), top * stretch)
    if np.isfinite(out) and REFINE * TOO_SOFT < out <= TOO_SOFT:
        y = Y[:, -1]
        for _ in range(REFINE_STEPS):
            size = float(np.linalg.norm(y))
            if not size > 0:
                break
            y = _triangular(L, (y / size)[:, None])[:, 0]
            out = max(out, top * float(np.linalg.norm(y)))
    return out


def _response(K, B):
    """The loads' response (columns) on a symmetric `K` whose factor failed: a solve on the Jacobi-scaled matrix's
    eigenvectors, each eigenvalue floored at rounding's of the largest (so the softest modes the loads reach dominate,
    as they do the true response), for the members it bends."""
    d = _jacobi(K)
    w, V = np.linalg.eigh(K / d[:, None] / d[None, :])
    w = np.maximum(np.abs(w), ROUNDED * max(float(np.abs(w).max()), 1e-300))
    return (V @ ((V.T @ (np.asarray(B, float).reshape(len(d), -1) / d[:, None])) / w[:, None])) / d[:, None]


def _members(frame: BeamFrame):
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
    """A spring's stiffness on the reference: each non-zero dof at `scale` (6,), whatever its own (R2 fix A2: the
    reference's free motions are the same for any positive stiffness, and one commensurate with the members keeps its
    scaled spectrum compact). R3: `scale` is the kinematic one (`_spring_scale`), so a spring enters as s·D·P·D, P
    onto the rows it holds."""
    return np.where(np.asarray(k, float) > 0, np.asarray(scale, float), 0.0)


def _length_scale(frame: BeamFrame) -> float:
    """R3 (spec §6): ℓ, the kinematic reference's one length, by which its rotations are scaled to lengths: the
    frame's median beam length (the study's C1: each beam's own length mixed a 0.15mm beam's rotational scale with a
    500mm one's, and a real frame's reference was itself ill-conditioned), or with no beam its node cloud's size (the
    diagonal of the box round its nodes), 1mm for nodes at one point."""
    if frame.beams:
        return float(np.median([np.linalg.norm(np.subtract(frame.nodes[b.j], frame.nodes[b.i])) for b in frame.beams]))
    if not frame.nodes:
        return 1.0
    pts = np.asarray(frame.nodes, float)
    size = float(np.linalg.norm(pts.max(axis=0) - pts.min(axis=0)))
    return size if size > NO_LENGTH else 1.0


def _spring_scale(ell: float) -> np.ndarray:
    """A spring's kinematic scale (6,): `KIN_SCALE` along its rows, KIN_SCALE·ℓ² about them (a rotation times ℓ)."""
    return np.r_[np.full(3, KIN_SCALE), np.full(3, KIN_SCALE * ell * ell)]


def _rigid(points) -> np.ndarray:
    """The (6m, 6) rigid motions of an element over m nodes at `points`: three translations, then three rotations
    about the points' centroid."""
    pts = np.asarray(points, float)
    r = pts - pts.mean(axis=0)
    N = np.zeros((6 * len(pts), 6))
    for a, ra in enumerate(r):
        N[6 * a:6 * a + 3, :3] = np.eye(3)
        N[6 * a:6 * a + 3, 3:] = -_skew(ra)  # θ x r = -r x θ
        N[6 * a + 3:6 * a + 6, 3:] = np.eye(3)
    return N


def _kinematic_rows(points, ell: float, k=None) -> np.ndarray:
    """R3 (spec §6): `W` with WᵀW = s·D·P·D, an element's stiffness on the kinematic reference (6m dofs over m nodes at
    `points`, global axes): D 1 on translations and ℓ on rotations, P the projector off the element's own null space
    in the coordinates q = D·x, s `KIN_SCALE`. Without `k` its null space is its rigid motions (P = I − QQᵀ, Q spanning
    D·N); with `k`, the element's own stiffness, one with a zero section property, it is that stiffness's (the range
    of D⁻¹kD⁻¹, eigenvalues over 1e-12 of its largest), so a member free to bend or twist is free on the reference too.
    null(D·P·D) = D⁻¹·null(P) = the element's null space, exactly, for any positive D: the reference's free motions are
    the true frame's."""
    pts = np.asarray(points, float)
    D = np.tile(np.r_[np.ones(3), np.full(3, ell)], len(pts))
    if k is None:
        U = np.linalg.svd(D[:, None] * _rigid(pts), full_matrices=True)[0][:, 6:]
    else:
        w, V = np.linalg.eigh(np.asarray(k, float) / D[:, None] / D[None, :])
        U = V[:, w > 1e-12 * max(float(w.max()), 1e-300)]
    return np.sqrt(KIN_SCALE) * U.T * D[None, :]


def _kinematic_beams(frame: BeamFrame, ell: float) -> list:
    """Each beam's `(W, idx)` on the kinematic reference (`_kinematic_rows`), its 12 dofs `idx`. A beam with every
    section property positive takes the rigid motions' complement (all of them at once: a stacked SVD); one with a zero
    property its own stiffness's range."""
    out = [None] * len(frame.beams)
    full = [b for b, beam in enumerate(frame.beams)
            if min(beam.E, beam.G, beam.A, beam.Iy, beam.Iz, beam.J) > 0]
    if full:
        D = np.tile(np.r_[np.ones(3), np.full(3, ell)], 2)
        N = np.stack([_rigid((frame.nodes[frame.beams[b].i], frame.nodes[frame.beams[b].j])) for b in full])
        U = np.linalg.svd(D[None, :, None] * N, full_matrices=True)[0][:, :, 6:]
        W = np.sqrt(KIN_SCALE) * np.swapaxes(U, 1, 2) * D[None, None, :]
        for c, b in enumerate(full):
            out[b] = W[c]
    for b, beam in enumerate(frame.beams):
        if out[b] is None:
            L, R = _axes(frame.nodes[beam.i], frame.nodes[beam.j], beam.y)
            T = np.kron(np.eye(4), R)
            kl = beam_local(beam.E, beam.G, beam.A, beam.Iy, beam.Iz, beam.J, beam.Ay, beam.Az, L)
            out[b] = _kinematic_rows((frame.nodes[beam.i], frame.nodes[beam.j]), ell, T.T @ kl @ T)
    return [(W, np.r_[6 * b.i:6 * b.i + 6, 6 * b.j:6 * b.j + 6]) for W, b in zip(out, frame.beams)]


def _kinematic_supers(frame: BeamFrame, ell: float) -> list:
    """R3 (spec §1, §6): each `Super`'s `(W, idx)` on the kinematic reference, as a beam's: s·D·P·D over its nodes, P
    off their rigid motions (its null space, asserted), whatever its K, so a band end's K never moves the reference."""
    return [(_kinematic_rows([frame.nodes[i] for i in e.nodes], ell), _super_idx(e)) for e in frame.supers]


def kinematic(frame: BeamFrame, ell: float | None = None) -> np.ndarray:
    """R3 (spec §6): the members' stiffness on the kinematic reference (6n x 6n): each beam at s·D·P·D
    (`_kinematic_rows`), rotations scaled by one global length `ell` (default the frame's, `_length_scale`). Its
    springs enter beside it at `reference(k, _spring_scale(ell))`, per zero pattern; its ties stay exact (the
    constrained space). The study's C: on it each load's reach of rounding falls from up to 1.25e-3 of the load to at
    most 1.4e-9, and the router's softest real mode from 1.3e-10 of its stiffest to 2.7e-8."""
    ell = _length_scale(frame) if ell is None else ell
    n = len(frame.nodes)
    K = np.zeros((6 * n, 6 * n))
    for W, idx in _kinematic_beams(frame, ell) + _kinematic_supers(frame, ell):
        K[np.ix_(idx, idx)] += W.T @ W
    return K


def _spring_reading(u, s):
    """A spring's deformation's force on j and its strain energy, from the displacements `u` (6n,)."""
    R = np.asarray(s.frame, float)
    i, j = 6 * s.i, 6 * s.j
    d = np.r_[R @ (u[j:j + 3] - u[i:i + 3]), R @ (u[j + 3:j + 6] - u[i + 3:i + 6])]
    k = np.asarray(s.k, float)
    return -k * d, 0.5 * float(d @ (k * d))


@_single
def solve(frame: BeamFrame, fixed: dict, loads: dict, *, passes: int | None = None) -> Solution:
    """`fixed` node -> dofs (0..5) held at zero; `loads` node -> (6,) force and moment. One-way ties by a primal
    active set: all engaged first; then each pass either releases the one pulling hardest, or moves toward the
    current state's solution only as far as the first released tie that closes (engaging it). It stops when every
    engaged one-way tie presses and every released one stands open, or after `passes` passes (default 8 + 4 per
    one-way tie; `Solution.converged` False). Where constraints are redundant (two ties on one motion), the forces
    between them are the least-squares split (`lstsq`): any split balances, and this one is the even one.
    Springs or none, free motions are classified on the kinematic reference (R3, spec §6): a frame with no clear gap
    there, or one too soft to read at any state the loop solves, is refused `IllConditioned` ("no-gap" or
    "too-soft")."""
    _checked(frame)
    n = len(frame.nodes)
    Km, kept = _members(frame)
    K = _add_springs(Km, frame.springs) if frame.springs else Km
    supers = [(e, e.K, _super_idx(e)) for e in frame.supers]  # R3: each `Super` assembled as a beam is
    for _, Ke, idx in supers:
        K[np.ix_(idx, idx)] += Ke
    P, slaves = _condense(frame, fixed, n)
    # R2: with springs, free motions are classified once on a reference (`_equilibrium`); R3: the kinematic one, every
    # member and every spring's non-zero dofs at one stiffness of their own null space (`kinematic`), springs or none
    ell = _length_scale(frame)
    Kref = _add_springs(kinematic(frame, ell), frame.springs,
                        [reference(s.k, _spring_scale(ell)) for s in frame.springs])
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

    # the stiffnesses reduced onto Z0 once; each state the active set visits is a space within it (its columns), so
    # a state costs products of Z0's width, not the frame's 6n
    K0, Kref0 = Z0.T @ K @ Z0, Z0.T @ Kref @ Z0

    def space(active):
        if not active:
            return np.eye(Z0.shape[1])
        rows = np.array([one[k] for k in sorted(active)])
        return _null(rows @ Z0, Z0.shape[1], float(np.abs(rows).max()))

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

    def balance(Z):
        """`(u, motion)`: free motions classified on the kinematic reference (R3); no clear gap there, or a stiffness
        too soft to read, refused, naming what it bends."""
        try:
            return _equilibrium(K0, F, Z, Kref0, Z0)
        except _Ambiguous as err:  # R2 fix A2: no clear gap on the reference
            raise _ill(err, frame.beams, kept, supers) from None
        except _TooSoft as err:  # R3: the true stiffness too soft to read under the load
            raise _too_soft(err, frame.beams, kept, supers) from None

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
    super_energy = np.array([0.5 * float(u[idx] @ (Ke @ u[idx])) for _, Ke, idx in supers])
    return Solution(u.reshape(n, 6), ends, tie_forces, reactions, sorted(set(one) - engaged), converged,
                    beam_energy, [f for f, _ in readings], np.array([e for _, e in readings]), super_energy)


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

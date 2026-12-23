"""How bodies held by joints move in space: any joints, any loops, any number of freedoms, and the forces that go with
the motion.

`aicad.mechanism` moves a unit by a coordinate whose formula its kind knows (a slide, a swing, a planar linkage). Here
nothing is known but the joints. A `SpatialSystem` is `SpatialBody` bodies, each with a mass, a centre and an inertia, and
`SpatialJoint`s, each between two frames, one on either body (None: the ground). A joint's kind says which of the six freedoms between
its frames it leaves free (`KINDS`); everything else is solved:

- `mobility()`: how many ways it can still move, how many constraints say what others already do, and which joints
  those are;
- `assemble(state)`: the nearest state that closes every joint, driven coordinates at their given values;
- `solve(state, t)`: the accelerations and the force and torque in every joint, a drive's own force among them (inverse
  dynamics is a system whose every freedom is driven);
- `run(state, until)`: the motion under gravity, springs, applied loads and drives.

SI units throughout: m, kg, s, N, rad. A state is `MotionState(x, r, v, w)`: each body's centre of mass, its rotation
matrix, its velocity and its angular velocity, all in world axes.

**The method.** Absolute coordinates: 6 unknowns a body, one sparse matrix for the whole system,
`[M Cᵀ; C -e]`, factorised once an evaluation, so the cost grows with the bodies and not with their square. `e` is
small enough to leave the motion alone and lets a loop be over-constrained, as real ones are (a planar loop of hinges
in space says three things twice): refinement brings the constraints back to round-off, and the forces of joints that
share a load come out as the least that carry it, which is a choice, not a fact: `Mobility.repeated` names them.
Integration is explicit (Dormand-Prince 8(5,3)) with each accepted step's state brought back onto its constraints, so
a very stiff spring costs small steps.

Not here: contact and its impacts, friction, flexible bodies.

Pure Python and NumPy: never imports OCP or `aicad.kernel`."""
import math
from dataclasses import dataclass, field, replace
from functools import cached_property, partial

import numpy as np
from scipy.integrate import DOP853
from scipy.linalg import lu_factor, lu_solve
from scipy.sparse import bmat, coo_matrix, csc_matrix
from scipy.sparse.csgraph import connected_components
from scipy.sparse.linalg import splu

from aicad.errors import AicadError

# A joint's constraint rows, in order: the second frame's origin along the first's x, y and z, then the cosines
# between two axes, one of either frame, kept square: x with z', y with z', x with y'. z' is the second frame's z.
ROWS = ("x", "y", "z", "xz", "yz", "xy")
KINDS = {  # kind -> the rows it holds
    "fixed": ("x", "y", "z", "xz", "yz", "xy"),
    "revolute": ("x", "y", "z", "xz", "yz"),  # turns about z
    "prismatic": ("x", "y", "xz", "yz", "xy"),  # runs along z
    "cylindrical": ("x", "y", "xz", "yz"),  # turns about z and runs along it
    "universal": ("x", "y", "z", "xy"),  # turns about the first's x and the second's y
    "spherical": ("x", "y", "z"),
    "planar": ("z", "xz", "yz"),  # slides over the first's xy plane, and turns in it
    "inline": ("x", "y"),  # a point on a line
}
COORDINATE = {"revolute": "turn", "cylindrical": "turn", "prismatic": "run"}  # what a drive or a tie of the kind means
SOFT = 1e-9  # `e`, of each constraint's own scale: far below what a joint's direction is worth, far above round-off
REFINE = 4  # solves again on what is left, so a direction that is not nearly repeated is exact
DENSE = 500  # unknowns: up to this a full matrix is quicker than a sparse one
CLOSED = 1e-13  # m and rad, for a system a metre across: a state on its constraints. Where a position nearly gains a
# freedom (a four-bar with its bars in line) what is left open, and a step's error, are what a motion could leave by
RANK = 1e-8  # a constraint direction's singular value, of the largest, below which it says nothing new


class MotionError(AicadError):
    """A system that cannot be assembled or moved (`bad-motion`)."""

    code = "bad-motion"


@dataclass(frozen=True)
class SpatialBody:
    """A rigid body: its mass (kg) and its inertia about its centre of mass (3 x 3, kg·m², in the body's axes)."""

    name: str
    mass: float
    inertia: np.ndarray


@dataclass(frozen=True)
class SpatialJoint:
    """`kind` between a frame of body `a` and one of body `b` (indices; None: the ground): `pa` its origin from the
    body's centre of mass, `ra` its axes as columns, both in the body's axes (the ground's: the world's). `drive`, a
    function of time giving the coordinate, its rate and its second rate, holds the joint's coordinate to it."""

    name: str
    kind: str
    a: int | None
    b: int | None
    pa: np.ndarray
    ra: np.ndarray
    pb: np.ndarray
    rb: np.ndarray
    drive: object = None
    spring: object = None  # (coordinate, rate) -> the force or torque along the coordinate, on `b`


@dataclass(frozen=True)
class JointTie:
    """Joint `driven`'s coordinate goes `ratio` times joint `by`'s, as from the state a run starts in (a gear pair, a
    lead screw: m per rad)."""

    driven: int
    by: int
    ratio: float


@dataclass(frozen=True)
class MotionState:
    x: np.ndarray  # (n, 3)
    r: np.ndarray  # (n, 3, 3)
    v: np.ndarray
    w: np.ndarray


@dataclass(frozen=True)
class Forces:
    """`acceleration` (n, 6: linear, angular); `on_b` (joints, 6): the force and torque each joint puts on its body
    `b` at the joint, in world axes; `drives`, each driven joint's own force or torque, by name."""

    acceleration: np.ndarray
    on_b: np.ndarray
    drives: dict


@dataclass(frozen=True)
class Mobility:
    freedoms: int
    redundant: int
    repeated: tuple = ()  # names of the joints that take part in saying something twice
    loose: tuple = ()  # names of the bodies that can still move


def cross(a: np.ndarray, b: np.ndarray) -> np.ndarray:
    return np.stack([a[..., 1] * b[..., 2] - a[..., 2] * b[..., 1], a[..., 2] * b[..., 0] - a[..., 0] * b[..., 2],
                     a[..., 0] * b[..., 1] - a[..., 1] * b[..., 0]], axis=-1)


def skew(a: np.ndarray) -> np.ndarray:
    z = np.zeros(a.shape[:-1])
    return np.stack([np.stack([z, -a[..., 2], a[..., 1]], -1), np.stack([a[..., 2], z, -a[..., 0]], -1),
                     np.stack([-a[..., 1], a[..., 0], z], -1)], -2)


def turned(w: np.ndarray) -> np.ndarray:
    """The rotations by the vectors `w` (rad), `(..., 3, 3)`."""
    a = np.linalg.norm(w, axis=-1)[..., None, None]
    k = skew(w)
    small = a < 1e-6
    safe = np.where(small, 1.0, a)
    s = np.where(small, 1 - a * a / 6, np.sin(safe) / safe)
    c = np.where(small, 0.5 - a * a / 24, (1 - np.cos(safe)) / safe ** 2)
    return np.eye(3) + s * k + c * (k @ k)


def orthonormal(r: np.ndarray) -> np.ndarray:
    u, _, vt = np.linalg.svd(r)
    return u @ vt


class SpatialSystem:
    """The module's. `load(t, state) -> (n, 6)` gives forces at the centres of mass and torques, world axes."""

    def __init__(self, bodies, joints, *, ties=(), gravity=(0.0, 0.0, -9.80665), load=None):
        self.bodies, self.joints, self.ties = tuple(bodies), tuple(joints), tuple(ties)
        self.gravity, self.load = np.asarray(gravity, float), load
        self.n = n = len(self.bodies)
        for j in self.joints:
            if j.kind not in KINDS:
                raise MotionError(f"joint {j.name}: no kind {j.kind!r} (kinds: {', '.join(KINDS)})")
            if j.a == j.b:
                raise MotionError(f"joint {j.name} joins {'the ground' if j.a is None else self.bodies[j.a].name} to "
                                  f"itself")
            if (j.drive or j.spring) and j.kind not in COORDINATE:
                raise MotionError(f"joint {j.name}: a {j.kind} joint has no single coordinate to drive or spring "
                                  f"(those that have: {', '.join(COORDINATE)})")
        self.mass = np.array([b.mass for b in self.bodies])
        self.inertia = np.array([b.inertia for b in self.bodies], float).reshape(n, 3, 3)
        ground = [n if e is None else e for j in self.joints for e in (j.a, j.b)]  # the ground: a body more, still
        self.ends = np.array(ground, dtype=int).reshape(-1, 2)
        self.pa, self.pb = (np.array([getattr(j, k) for j in self.joints], float).reshape(-1, 3) for k in ("pa", "pb"))
        self.ra, self.rb = (np.array([getattr(j, k) for j in self.joints], float).reshape(-1, 3, 3)
                            for k in ("ra", "rb"))
        self.keep = np.array([[row in KINDS[j.kind] for row in ROWS] for j in self.joints], bool).reshape(-1, 6)
        self.runs = np.array([COORDINATE.get(j.kind) == "run" for j in self.joints], bool)
        self.driven = np.array([i for i, j in enumerate(self.joints) if j.drive is not None], dtype=int)
        self.sprung = np.array([i for i, j in enumerate(self.joints) if j.spring is not None], dtype=int)
        self.m_joint = int(self.keep.sum())
        self.m = self.m_joint + len(self.driven) + len(self.ties)

    # --- where the joints are -------------------------------------------------------------------------------------

    def _frames(self, s: MotionState):
        x = np.concatenate([s.x, np.zeros((1, 3))])
        r = np.concatenate([s.r, np.eye(3)[None]])
        a, b = self.ends[:, 0], self.ends[:, 1]
        arm_a, arm_b = np.einsum("nij,nj->ni", r[a], self.pa), np.einsum("nij,nj->ni", r[b], self.pb)
        return arm_a, arm_b, r[a] @ self.ra, r[b] @ self.rb, x[b] + arm_b - x[a] - arm_a

    def coordinates(self, s: MotionState, near: np.ndarray | None = None) -> np.ndarray:
        """Each joint's coordinate: its run along z (m) or its turn about it (rad), the turn within half a turn of
        `near` (default 0)."""
        _, _, fa, fb, d = self._frames(s)
        run = np.einsum("ni,ni->n", fa[:, :, 2], d)
        turn = np.arctan2(np.einsum("ni,ni->n", fa[:, :, 1], fb[:, :, 0]),
                          np.einsum("ni,ni->n", fa[:, :, 0], fb[:, :, 0]))
        near = np.zeros(len(turn)) if near is None else near
        turn = turn + 2 * np.pi * np.round((near - turn) / (2 * np.pi))
        return np.where(self.runs, run, turn)

    def _coordinate_rates(self, s: MotionState) -> np.ndarray:
        on_a, on_b = self._blocks(s)
        u = np.concatenate([np.concatenate([s.v, s.w], axis=1), np.zeros((1, 6))])
        return (np.einsum("ni,ni->n", on_a[:, 6], u[self.ends[:, 0]])
                + np.einsum("ni,ni->n", on_b[:, 6], u[self.ends[:, 1]]))

    def _targets(self, t: float) -> np.ndarray:
        return np.array([self.joints[i].drive(t) for i in self.driven], float).reshape(-1, 3)

    def residual(self, s: MotionState, t: float, near=None, start=None) -> np.ndarray:
        """How far each constraint is from holding (m and, for axes, about rad)."""
        _, _, fa, fb, d = self._frames(s)
        rows = np.concatenate([np.einsum("nij,ni->nj", fa, d),
                               np.stack([np.einsum("ni,ni->n", fa[:, :, i], fb[:, :, k])
                                         for i, k in ((0, 2), (1, 2), (0, 1))], -1)], axis=1)
        out = [rows[self.keep]]
        if len(self.driven) or self.ties:
            q = self.coordinates(s, self._near(t, near))
            out.append(q[self.driven] - self._targets(t)[:, 0])
            q0 = np.zeros(len(q)) if start is None else start
            out.append(np.array([(q[k.driven] - q0[k.driven]) - k.ratio * (q[k.by] - q0[k.by]) for k in self.ties]))
        return np.concatenate(out)

    def _near(self, t: float, near) -> np.ndarray:
        near = np.zeros(len(self.joints)) if near is None else near.copy()
        if len(self.driven):
            near[self.driven] = self._targets(t)[:, 0]
        return near

    def _blocks(self, s: MotionState):
        """`(on a, on b)`: each joint's six constraint rows and its coordinate's, by the velocities of its bodies,
        `(joints, 7, 6)` each."""
        arm_a, arm_b, fa, fb, d = self._frames(s)
        k = len(self.joints)
        on_a, on_b = np.zeros((k, 7, 6)), np.zeros((k, 7, 6))
        axes = fa.transpose(0, 2, 1)
        on_b[:, :3, :3], on_a[:, :3, :3] = axes, -axes
        on_b[:, :3, 3:], on_a[:, :3, 3:] = -axes @ skew(arm_b), axes @ skew(arm_a + d)
        for row, (i, j) in enumerate(((0, 2), (1, 2), (0, 1)), start=3):
            c = cross(fa[:, :, i], fb[:, :, j])
            on_a[:, row, 3:], on_b[:, row, 3:] = c, -c
        on_a[:, 6], on_b[:, 6] = on_a[:, 2], on_b[:, 2]
        turns = ~self.runs
        on_a[turns, 6, :3] = on_b[turns, 6, :3] = 0.0
        on_a[turns, 6, 3:], on_b[turns, 6, 3:] = -fa[turns, :, 2], fa[turns, :, 2]
        return on_a, on_b

    @cached_property
    def _pattern(self):
        """The constraint matrix's entries, by row and column, and which of `_blocks`' they are."""
        rows = np.full((len(self.joints), 7), -1)
        rows[:, :6][self.keep] = np.arange(self.m_joint)
        rows[self.driven, 6] = self.m_joint + np.arange(len(self.driven))
        at, picked = [], []
        for side in (0, 1):
            j, r = np.nonzero((rows >= 0) & (self.ends[:, side] < self.n)[:, None])
            at.append((rows[j, r], self.ends[j, side]))
            picked.append((j, r))
        return at, picked

    def jacobian(self, s: MotionState) -> csc_matrix:
        """The constraints' rates by the bodies' velocities (6 a body: linear, angular)."""
        blocks, (at, picked) = self._blocks(s), self._pattern
        row, col, value = [], [], []
        for side in (0, 1):
            (r, body), (j, k) = at[side], picked[side]
            row.append(np.repeat(r, 6))
            col.append((body[:, None] * 6 + np.arange(6)).ravel())
            value.append(blocks[side][j, k].ravel())
        for i, tie in enumerate(self.ties):
            for joint, by in ((tie.driven, 1.0), (tie.by, -tie.ratio)):
                for side in (0, 1):
                    body = self.ends[joint, side]
                    if body < self.n:
                        row.append(np.full(6, self.m_joint + len(self.driven) + i))
                        col.append(body * 6 + np.arange(6))
                        value.append(by * blocks[side][joint, 6])
        return coo_matrix((np.concatenate(value), (np.concatenate(row), np.concatenate(col))),
                          shape=(self.m, 6 * self.n)).tocsc()

    # --- what it can do -------------------------------------------------------------------------------------------

    def groups(self) -> list[np.ndarray]:
        """The bodies in groups that no joint links but through the ground, each solved alone."""
        links = [(a, b) for a, b in self.ends if a < self.n and b < self.n]
        links += [(x, y) for k in self.ties for x in self.ends[k.driven] for y in self.ends[k.by]
                  if x < self.n and y < self.n]
        a = np.array(links, dtype=int).reshape(-1, 2)
        _, label = connected_components(coo_matrix((np.ones(len(a)), (a[:, 0], a[:, 1])), shape=(self.n, self.n)),
                                        directed=False)
        order = np.argsort(label, kind="stable")
        return np.split(order, np.flatnonzero(np.diff(label[order])) + 1)

    def mobility(self, s: MotionState) -> Mobility:
        """What the joints leave free at `s`, drives held. At a dead point it is that position's, not the motion's."""
        c = self.jacobian(s).tocsr()
        freedoms, redundant, repeated, loose = 0, 0, [], []
        scale = np.tile([1.0] * 3 + [1.0 / self._reach(s)] * 3, self.n)
        owner = np.repeat(np.arange(len(self.joints)), 6).reshape(-1, 6)[self.keep]
        owner = np.concatenate([owner, self.driven, np.array([k.driven for k in self.ties], dtype=int)])
        for group in self.groups():
            cols = (group[:, None] * 6 + np.arange(6)).ravel()
            part = c[:, cols]
            rows = np.flatnonzero(np.diff(part.indptr))
            a = part[rows].toarray() * scale[cols]
            a /= np.maximum(np.linalg.norm(a, axis=1, keepdims=True), 1e-300)
            u, sv, vt = np.linalg.svd(a)
            rank = int((sv > RANK * max(sv[0], 1e-300)).sum()) if len(sv) else 0
            freedoms += len(cols) - rank
            redundant += len(rows) - rank
            part_of = np.abs(u[:, rank:]).max(axis=1, initial=0.0) > 1e-6
            repeated += [self.joints[owner[r]].name for r in rows[part_of]]
            moves = np.abs(vt[rank:]).max(axis=0, initial=0.0).reshape(-1, 6).max(axis=1) > 1e-6
            loose += [self.bodies[i].name for i in group[moves]]
        return Mobility(freedoms, redundant, tuple(dict.fromkeys(repeated)), tuple(loose))

    def _reach(self, s: MotionState) -> float:
        """A length of the size of the joints' arms (m), which weighs a turn against a run."""
        return max(float(np.abs(np.concatenate([self.pa[self.ends[:, 0] < self.n], self.pb[self.ends[:, 1] < self.n],
                                                np.zeros((1, 3))])).max()), 1e-3)

    # --- solving --------------------------------------------------------------------------------------------------

    def _mass_matrix(self, s: MotionState):
        """`(M, M's inertia blocks in world axes)`."""
        turning = s.r @ self.inertia @ s.r.transpose(0, 2, 1)
        i = np.arange(self.n)
        base = i[:, None] * 6
        lin = (base + np.arange(3)).ravel()
        row = (base[:, :, None] + 3 + np.arange(3)[None, :, None] + np.zeros((1, 1, 3), int)).ravel()
        col = (base[:, :, None] + 3 + np.arange(3)[None, None, :] + np.zeros((1, 3, 1), int)).ravel()
        return coo_matrix((np.concatenate([np.repeat(self.mass, 3), turning.ravel()]),
                           (np.concatenate([lin, row]), np.concatenate([lin, col]))),
                          shape=(6 * self.n,) * 2).tocsc(), turning

    def _saddle(self, m, c, f: np.ndarray, g: np.ndarray):
        """`M a + Cᵀ y = f`, `C a = g`, whatever `C` repeats."""
        weight = m.diagonal()
        row = np.asarray(c.multiply(c).multiply(1.0 / weight[None, :]).sum(axis=1)).ravel()  # each constraint's own C M⁻¹ Cᵀ
        size = 1.0 / np.sqrt(np.maximum(row, 1e-300))
        cs = csc_matrix(c.multiply(size[:, None]))
        k = len(g)
        whole = bmat([[m, cs.T], [cs, -SOFT * _identity(k)]], format="csc")
        if len(f) + k <= DENSE:
            factors = lu_factor(whole.toarray(), check_finite=False)
            solve = partial(lu_solve, factors, check_finite=False)
        else:
            solve = splu(whole).solve
        a, y = np.zeros(len(f)), np.zeros(k)
        gs = g * size
        for _ in range(REFINE):
            step = solve(np.concatenate([f - m @ a - cs.T @ y, gs - cs @ a]))
            a, y = a + step[:len(f)], y + step[len(f):]
        return a, y * size

    def assemble(self, s: MotionState, t: float = 0.0, *, near=None, start=None, most: int = 60) -> MotionState:
        """The nearest state (by mass and inertia) that closes every joint at `t`, and its velocities."""
        for _ in range(most):
            g = self.residual(s, t, near, start)
            if not self.m or np.abs(g).max() < CLOSED * max(1.0, float(np.abs(s.x).max(initial=0.0))):
                break
            m, _ = self._mass_matrix(s)
            step, _ = self._saddle(m, self.jacobian(s), np.zeros(6 * self.n), -g)
            step = step.reshape(-1, 6)
            most_turn = np.abs(step[:, 3:]).max()
            step *= min(1.0, 0.5 / most_turn) if most_turn > 0 else 1.0
            s = replace(s, x=s.x + step[:, :3], r=orthonormal(turned(step[:, 3:]) @ s.r))
        else:
            worst = int(np.abs(g).argmax())
            raise MotionError(f"the joints cannot be closed: {self._named(worst)} stays {abs(g[worst]):.3g} from its "
                              f"place" + (" (m, or rad)" if worst < self.m_joint else ""))
        return self._settle_rates(s, t)

    def _settle_rates(self, s: MotionState, t: float) -> MotionState:
        if not self.m:
            return s
        m, _ = self._mass_matrix(s)
        u = np.concatenate([s.v, s.w], axis=1).ravel()
        c = self.jacobian(s)
        step, _ = self._saddle(m, c, np.zeros(6 * self.n), self._rate_targets(t) - c @ u)
        u = (u + step).reshape(-1, 6)
        return replace(s, v=u[:, :3], w=u[:, 3:])

    def _named(self, row: int) -> str:
        if row < self.m_joint:
            j, r = np.argwhere(self.keep)[row]
            return f"{self.joints[j].name} ({self.joints[j].kind}, {ROWS[r]})"
        i = row - self.m_joint
        return (f"the drive of {self.joints[self.driven[i]].name}" if i < len(self.driven) else
                f"the tie of {self.joints[self.ties[i - len(self.driven)].driven].name}")

    def _rate_targets(self, t: float, order: int = 1) -> np.ndarray:
        out = np.zeros(self.m)
        if len(self.driven):
            out[self.m_joint:self.m_joint + len(self.driven)] = self._targets(t)[:, order]
        return out

    def _applied(self, s: MotionState, t: float, turning: np.ndarray) -> np.ndarray:
        """Every force that is not a joint's holding: gravity, `load`, springs and the gyroscopic torque."""
        f = np.zeros((self.n + 1, 6))
        f[:-1, :3] = self.mass[:, None] * self.gravity
        f[:-1, 3:] = -cross(s.w, np.einsum("nij,nj->ni", turning, s.w))
        if self.load is not None:
            f[:-1] += self.load(t, s)
        if len(self.sprung):
            on_a, on_b = self._blocks(s)
            q = self.coordinates(s)
            u = np.concatenate([np.concatenate([s.v, s.w], axis=1), np.zeros((1, 6))])
            for i in self.sprung:
                a, b = self.ends[i]
                rate = on_a[i, 6] @ u[a] + on_b[i, 6] @ u[b]
                push = self.joints[i].spring(q[i], rate)
                f[a] += push * on_a[i, 6]
                f[b] += push * on_b[i, 6]
        return f[:-1].ravel()

    def _bias(self, s: MotionState) -> np.ndarray:
        """The constraints' accelerations at the velocities of `s` with no acceleration, in closed form: what a
        difference of two rates would lose to round-off, a position near a dead point multiplies."""
        arm_a, arm_b, fa, fb, d = self._frames(s)
        v, w = (np.concatenate([u, np.zeros((1, 3))])[self.ends] for u in (s.v, s.w))
        wa, wb = w[:, 0], w[:, 1]

        def turning(e, by):  # a vector fixed in a body turning at `by`: itself, its rate and its rate's rate
            rate = cross(by, e)
            return e, rate, cross(by, rate)

        def product(e, g):  # the second rate of e . g
            return sum(k * np.einsum("ni,ni->n", p, q) for k, p, q in ((1, e[2], g[0]), (2, e[1], g[1]), (1, e[0], g[2])))

        a, b = ([turning(f[:, :, i], by) for i in range(3)] for f, by in ((fa, wa), (fb, wb)))
        (_, rate_a, second_a), (_, rate_b, second_b) = turning(arm_a, wa), turning(arm_b, wb)
        between = d, v[:, 1] + rate_b - v[:, 0] - rate_a, second_b - second_a
        rows = np.stack([product(e, between) for e in a] + [product(a[i], b[k]) for i, k in ((0, 2), (1, 2), (0, 1))], -1)
        q = np.where(self.runs, rows[:, 2], np.einsum("ni,ni->n", a[2][1], wb - wa))
        return np.concatenate([rows[self.keep], q[self.driven],
                               np.array([q[k.driven] - k.ratio * q[k.by] for k in self.ties])])

    def solve(self, s: MotionState, t: float = 0.0) -> Forces:
        """The accelerations at `s` and what every joint carries."""
        a, y = self._accelerate(s, t)
        k = len(self.joints)
        on_b = np.zeros((k, 6))
        _, arm_b, fa, fb, _d = self._frames(s)
        rows = np.zeros((k, 6))
        rows[self.keep] = -y[:self.m_joint]
        on_b[:, :3] = np.einsum("nij,nj->ni", fa, rows[:, :3])
        for row, (i, j) in enumerate(((0, 2), (1, 2), (0, 1)), start=3):
            on_b[:, 3:] -= rows[:, row, None] * cross(fa[:, :, i], fb[:, :, j])
        drives = {}
        for i, j in enumerate(self.driven):
            push = -y[self.m_joint + i]
            drives[self.joints[j].name] = float(push)
            on_b[j, :3 if self.runs[j] else 6][-3:] += push * fa[j, :, 2]
        return Forces(a.reshape(-1, 6), on_b, drives)

    def _accelerate(self, s: MotionState, t: float):
        m, turning = self._mass_matrix(s)
        f = self._applied(s, t, turning)
        if not self.m:
            return splu(m).solve(f), np.zeros(0)
        return self._saddle(m, self.jacobian(s), f, self._rate_targets(t, 2) - self._bias(s))

    def energy(self, s: MotionState) -> float:
        """Kinetic, and potential in gravity (J)."""
        _, turning = self._mass_matrix(s)
        return float(0.5 * (self.mass * (s.v ** 2).sum(1)).sum() + 0.5 * np.einsum("ni,nij,nj->", s.w, turning, s.w)
                     - (self.mass[:, None] * s.x * self.gravity).sum())

    # --- in time --------------------------------------------------------------------------------------------------

    def run(self, s: MotionState, until: float, *, rtol: float = 1e-10, atol: float = 1e-12, longest: float = math.inf,
            at=None) -> "MotionRun":
        """The motion from `s` (assembled first) to `until` (s): the states at the times `at`, else at each step."""
        s = self.assemble(s)
        start = near = self.coordinates(s)
        rate = self._coordinate_rates(s)
        n = self.n
        base = s.r

        def pack(state):
            return np.concatenate([state.x.ravel(), np.zeros(3 * n), state.v.ravel(), state.w.ravel()])

        def unpack(y):  # the turn since the last step, as a vector: exact, and small over a step
            x, turn, v, w = (part.reshape(n, 3) for part in np.split(y, 4))
            return MotionState(x, turned(turn) @ base, v, w), turn

        def rates(t, y):
            state, turn = unpack(y)
            a, _ = self._accelerate(state, t)
            a = a.reshape(-1, 6)
            return np.concatenate([state.v.ravel(), _turn_rate(turn, state.w).ravel(), a[:, :3].ravel(),
                                   a[:, 3:].ravel()])

        stops = [until] if at is None else sorted({*(float(v) for v in at if 0 < v <= until), until})
        times, states, t, steps, first = [0.0], [s], 0.0, 0, None
        for stop in stops:
            while t < stop - 1e-14 * max(1.0, stop):
                solver = DOP853(rates, t, pack(s), stop, rtol=rtol, atol=atol, max_step=longest,
                                first_step=None if first is None else min(first, stop - t))
                message = solver.step()
                if solver.status == "failed":
                    raise MotionError(f"the motion cannot be followed past {t:.6g} s: {message}")
                state, _ = unpack(solver.y)
                # where each turn should have got to, so that a step past half a turn is counted
                near = near + (solver.t - t) * (rate + self._coordinate_rates(state)) / 2
                t, first = solver.t, solver.h_abs
                s = self.assemble(replace(state, r=orthonormal(state.r)), t, near=near, start=start)
                near, base, steps = self.coordinates(s, near), s.r, steps + 1
                rate = self._coordinate_rates(s)
                if at is None:
                    times.append(t)
                    states.append(s)
            if at is not None:
                times.append(t)
                states.append(s)
        return MotionRun(self, np.array(times), states, steps, start)


@dataclass(frozen=True)
class MotionRun:
    system: SpatialSystem
    times: np.ndarray
    states: list
    steps: int
    start: np.ndarray = field(repr=False)

    def forces(self) -> list:
        return [self.system.solve(s, t) for t, s in zip(self.times, self.states)]


def _identity(k: int):
    i = np.arange(k)
    return csc_matrix((np.ones(k), (i, i)), shape=(k, k))


def _turn_rate(turn: np.ndarray, w: np.ndarray) -> np.ndarray:
    """The rate of the rotation vectors `turn` at the angular velocities `w` (world axes)."""
    a2 = (turn ** 2).sum(-1, keepdims=True)
    a = np.sqrt(a2)
    small = a < 1e-3
    safe = np.where(small, 1.0, a)
    k = np.where(small, 1 / 12 + a2 / 720, (1 - safe / 2 * np.cos(safe / 2) / np.sin(safe / 2)) / safe ** 2)
    c = cross(turn, w)
    return w - c / 2 + k * cross(turn, c)

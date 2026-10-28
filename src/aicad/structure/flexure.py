"""A planar compliant mechanism's large-deflection solve (the flexure kit, `aicad.kits.flex`): rigid bodies joined by
flexure leaves, one body held (the ground), driven by a travel imposed at a point of one body along a direction.

**The model.** Each leaf is a straight strip of in-plane thickness `t` and depth `b` (along the part's z), joined
rigidly at its ends to two bodies, cut into `ELEMENTS` co-rotational Euler-Bernoulli beam elements (Crisfield,
Non-linear Finite Element Analysis of Solids and Structures, vol. 1, §7.3: the element's own axial stretch and two end
rotations measured from the chord, its tangent stiffness K = BᵀDB + N·zzᵀ/l + (M₁ + M₂)/l²·(rzᵀ + zrᵀ)).
So a leaf bends, stretches and swings through any rotation: an elastica, not a pseudo-rigid-body pivot, and a long
leaf, a short hinge and a leaf guiding a parallelogram are one kind of thing. A body is three dofs (its reference point's x, y
and its turn); a leaf's end nodes ride on their bodies (their position the body's turned offset, their rotation the
body's), its inner nodes free.

**The drive** is a constraint, the point's travel along its direction, held by a Lagrange multiplier: its reaction is
the force the actuator must give. A **stop** (`Stop`) holds a body's point at a set travel along a direction (a jaw
on the object it grips): its multiplier is the contact force. Each is solved by Newton's method on the stationary
point of the strain energy under the constraints, stepped along the travel from the rest pose (`path`), so a solve
follows the branch it starts on.

**What a state reads** (`State`): every body's pose, each leaf's nodes (its bent centreline), its axial force (tension
positive) and its largest bending moment, and its peak surface stress |N|/A + |M|·(t/2)/I at the element ends (no
stress concentration: a leaf's root fillet is the kit's to count). Units: mm, N, MPa (N/mm²), rad.

Not modelled: shear deformation (a leaf over 5 thicknesses long is a beam), out-of-plane bending and twist, contact
between bodies (`Stop` excepted), friction, creep, and the material's own nonlinearity (linear elastic to the
stress the check limits).

Pure: never imports OCP or `aicad.kernel`."""
import math
from dataclasses import dataclass, field

import numpy as np

ELEMENTS = 12  # beam elements per leaf: its tip within 0.1% of the elastica's at PL²/EI = 2 (tests)
TOL = 1e-9  # Newton's stop: the residual's norm, relative to the stiffness times the travel
MAX_NEWTON = 40
STEPS = 16  # load steps from the rest pose to a travel (`path` halves a step that fails to converge)


class SolveError(Exception):
    """A solve that does not converge (a buckled leaf, a lock-up, a travel past what the mechanism can reach)."""


@dataclass(frozen=True)
class Body:
    """A rigid body: `name`, its reference point `ref` (x, y, mm: where its pose is measured), `ground` (held)."""

    name: str
    ref: tuple
    ground: bool = False


@dataclass(frozen=True)
class Leaf:
    """A flexure leaf from body `a` at point `pa` to body `b` at `pb` (rest, mm), `t` thick in the plane and `depth`
    deep (z), of modulus `e` (MPa)."""

    name: str
    a: str
    b: str
    pa: tuple
    pb: tuple
    t: float
    depth: float
    e: float

    @property
    def length(self) -> float:
        return math.dist(self.pa, self.pb)

    @property
    def area(self) -> float:
        return self.t * self.depth

    @property
    def inertia(self) -> float:
        """Its second moment about the bending axis (z), b·t³/12."""
        return self.depth * self.t ** 3 / 12


@dataclass(frozen=True)
class Push:
    """A travel imposed on body `body`'s point `at` (rest, mm) along the unit `along`."""

    body: str
    at: tuple
    along: tuple


@dataclass(frozen=True)
class Stop:
    """Body `body`'s point `at` held at `travel` (mm) along the unit `along` from its rest place (a jaw on an
    object)."""

    body: str
    at: tuple
    along: tuple
    travel: float


@dataclass(frozen=True)
class Model:
    bodies: tuple
    leaves: tuple
    push: Push

    def body(self, name: str) -> Body:
        return next(b for b in self.bodies if b.name == name)


@dataclass
class LeafState:
    """A leaf in a state: its `nodes` ((x, y, rotation) each, from end a to end b), its axial force `n` (N, tension
    positive; the elements' mean), its largest bending moment `m` (N·mm), its peak surface `stress` (MPa) and where
    along it that peak is (`at`, 0 at end a to 1 at end b)."""

    nodes: np.ndarray
    n: float
    m: float
    stress: float
    at: float
    n_min: float = 0.0  # its most compressive element's axial force (N, negative in compression)
    # each node's surface stresses (MPa), (ELEMENTS + 1, 2): on the leaf's left side (seen from end a to end b), then
    # its right, the axial stress plus or minus the bending stress, no stress concentration
    fibres: np.ndarray = field(default=None, repr=False)


@dataclass
class State:
    """A solved state at `travel`: each body's pose (`poses[name]` = (dx, dy, turn): its reference point moved by
    (dx, dy), turned `turn` rad about it), each leaf's `LeafState`, the drive's `force` (N, the actuator's push along
    its direction; negative: it pulls) and each stop's force (`stop_forces`, N, the push the stop takes along its
    `along`)."""

    travel: float
    poses: dict
    leaves: dict
    force: float
    stop_forces: tuple = ()
    q: np.ndarray = field(default=None, repr=False)

    def transform(self, body: Body) -> tuple:
        """`(tx, ty, turn)`: the body's motion as a turn about the origin then a shift, p' = R(turn)·p + (tx, ty)."""
        dx, dy, th = self.poses[body.name]
        c, s = math.cos(th), math.sin(th)
        rx, ry = body.ref
        return (rx + dx - (c * rx - s * ry), ry + dy - (s * rx + c * ry), th)

    def point(self, body: Body, p) -> tuple:
        """Where body point `p` (rest) is in this state."""
        tx, ty, th = self.transform(body)
        c, s = math.cos(th), math.sin(th)
        return (c * p[0] - s * p[1] + tx, s * p[0] + c * p[1] + ty)


class _Assembly:
    """The dof map: each free body's three dofs, then each leaf's inner nodes' three."""

    def __init__(self, model: Model):
        self.model = model
        self.body_dof = {}
        k = 0
        for b in model.bodies:
            if not b.ground:
                self.body_dof[b.name] = k
                k += 3
        self.leaf_dof = []
        self.rest = []  # per leaf: rest node coordinates (ELEMENTS + 1, 2)
        for leaf in model.leaves:
            self.leaf_dof.append(k)
            k += 3 * (ELEMENTS - 1)
            a, b = np.array(leaf.pa, float), np.array(leaf.pb, float)
            self.rest.append(np.array([a + (b - a) * i / ELEMENTS for i in range(ELEMENTS + 1)]))
        self.n = k
        self.bodies = {b.name: b for b in model.bodies}

    def body_pose(self, q, name):
        k = self.body_dof.get(name)
        return (0.0, 0.0, 0.0) if k is None else (q[k], q[k + 1], q[k + 2])

    def end_node(self, q, name, p):
        """The node riding on body `name` at rest point `p`: its (x, y, rotation), the offset turned, and the
        Jacobian rows (3 x 3) of the node's dofs on the body's, None for the ground."""
        body = self.bodies[name]
        dx, dy, th = self.body_pose(q, name)
        c, s = math.cos(th), math.sin(th)
        ox, oy = p[0] - body.ref[0], p[1] - body.ref[1]
        rx, ry = c * ox - s * oy, s * ox + c * oy
        x, y = body.ref[0] + dx + rx, body.ref[1] + dy + ry
        jac = None if body.ground else np.array([[1.0, 0.0, -ry], [0.0, 1.0, rx], [0.0, 0.0, 1.0]])
        return np.array([x, y, th]), jac, (rx, ry)

    def leaf_nodes(self, q, i):
        """Leaf i's nodes (ELEMENTS + 1, 3) in this state."""
        leaf = self.model.leaves[i]
        rest = self.rest[i]
        a, _, _ = self.end_node(q, leaf.a, leaf.pa)
        b, _, _ = self.end_node(q, leaf.b, leaf.pb)
        k = self.leaf_dof[i]
        inner = rest[1:-1] + q[k:k + 3 * (ELEMENTS - 1)].reshape(-1, 3)[:, :2]
        rot = q[k:k + 3 * (ELEMENTS - 1)].reshape(-1, 3)[:, 2]
        mid = np.column_stack([inner, rot])
        return np.vstack([a, mid, b])

    def system(self, q):
        """The internal force vector, tangent stiffness and per-leaf element forces (N, M1, M2) at `q`."""
        f = np.zeros(self.n)
        kmat = np.zeros((self.n, self.n))
        forces = []
        for i, leaf in enumerate(self.model.leaves):
            nodes = self.leaf_nodes(q, i)
            rest = self.rest[i]
            l0 = leaf.length / ELEMENTS
            beta0 = math.atan2(rest[-1, 1] - rest[0, 1], rest[-1, 0] - rest[0, 0])
            ea, ei = leaf.e * leaf.area, leaf.e * leaf.inertia
            # each element's dof indices into q (-1: the node rides a body, mapped below)
            k0 = self.leaf_dof[i]
            elem = []
            for j in range(ELEMENTS):
                xi, xj = nodes[j], nodes[j + 1]
                dxv, dyv = xj[0] - xi[0], xj[1] - xi[1]
                ln = math.hypot(dxv, dyv)
                c, s = dxv / ln, dyv / ln
                beta = math.atan2(dyv, dxv)
                rigid = _wrap(beta - beta0)
                t1, t2 = _wrap(xi[2] - rigid), _wrap(xj[2] - rigid)
                u = ln - l0
                n = ea * u / l0
                m1 = ei / l0 * (4 * t1 + 2 * t2)
                m2 = ei / l0 * (2 * t1 + 4 * t2)
                r = np.array([-c, -s, 0.0, c, s, 0.0])
                z = np.array([s, -c, 0.0, -s, c, 0.0])
                b = np.vstack([r, np.array([0, 0, 1.0, 0, 0, 0]) - z / ln, np.array([0, 0, 0, 0, 0, 1.0]) - z / ln])
                d = np.array([[ea / l0, 0, 0], [0, 4 * ei / l0, 2 * ei / l0], [0, 2 * ei / l0, 4 * ei / l0]])
                fe = b.T @ np.array([n, m1, m2])
                ke = b.T @ d @ b + n * np.outer(z, z) / ln + (m1 + m2) / ln ** 2 * (np.outer(r, z) + np.outer(z, r))
                elem.append((n, m1, m2))
                self._scatter(q, f, kmat, fe, ke, i, j, k0, leaf)
            forces.append(elem)
        return f, kmat, forces

    def _scatter(self, q, f, kmat, fe, ke, i, j, k0, leaf):
        """Adds element j of leaf i's force and stiffness to the global ones, through the body maps at its ends."""
        maps = []
        for end, node in ((0, j), (1, j + 1)):
            if node == 0 or node == ELEMENTS:
                name, p = (leaf.a, leaf.pa) if node == 0 else (leaf.b, leaf.pb)
                _, jac, (rx, ry) = self.end_node(q, name, p)
                if jac is None:
                    maps.append(None)
                else:
                    maps.append((self.body_dof[name], jac, (rx, ry)))
            else:
                maps.append((k0 + 3 * (node - 1), np.eye(3), None))
        for ea_, ma in enumerate(maps):
            if ma is None:
                continue
            ka, ja, off = ma
            fa = fe[3 * ea_:3 * ea_ + 3]
            f[ka:ka + 3] += ja.T @ fa
            if off is not None:  # the offset turns with the body: f·d²p/dθ² = −f·(R·offset)
                kmat[ka + 2, ka + 2] += -(fa[0] * off[0] + fa[1] * off[1])
            for eb, mb in enumerate(maps):
                if mb is None:
                    continue
                kb, jb, _ = mb
                kmat[ka:ka + 3, kb:kb + 3] += ja.T @ ke[3 * ea_:3 * ea_ + 3, 3 * eb:3 * eb + 3] @ jb


def _wrap(a: float) -> float:
    return (a + math.pi) % (2 * math.pi) - math.pi


def _constraint(asm: _Assembly, q, body: str, at, along):
    """A point's travel along `along` and its gradient and its Hessian's one term (on the body's turn)."""
    b = asm.bodies[body]
    if b.ground:
        raise SolveError(f"the drive or stop is on the ground body {body}: it cannot move")
    x, jac, (rx, ry) = asm.end_node(q, body, at)
    rest = np.array(at, float)
    g = (x[0] - rest[0]) * along[0] + (x[1] - rest[1]) * along[1]
    grad = np.zeros(asm.n)
    k = asm.body_dof[body]
    grad[k:k + 3] = jac[:2].T @ np.array(along, float)
    hess_tt = -(rx * along[0] + ry * along[1])
    return g, grad, (k + 2, hess_tt)


def _newton(asm: _Assembly, q, travel: float, stops: tuple):
    """Solves for the stationary energy at the drive's `travel` with the stops held, from `q`. Returns q, the
    multipliers (drive first) and the element forces."""
    push = asm.model.push
    cons = [(push.body, push.at, push.along, travel)] + [(s.body, s.at, s.along, s.travel) for s in stops]
    nc = len(cons)
    lam = np.zeros(nc)
    scale = None
    for _ in range(MAX_NEWTON):
        f, kmat, forces = asm.system(q)
        if scale is None:
            scale = max(1.0, float(np.max(np.abs(np.diag(kmat)))))
        resid = f.copy()
        gs = np.zeros(nc)
        a = np.zeros((nc, asm.n))
        hk = kmat.copy()
        for c, (body, at, along, target) in enumerate(cons):
            g, grad, (kt, htt) = _constraint(asm, q, body, at, along)
            gs[c] = g - target
            a[c] = grad
            resid += lam[c] * grad
            hk[kt, kt] += lam[c] * htt
        big = np.block([[hk, a.T], [a, np.zeros((nc, nc))]])
        rhs = -np.concatenate([resid, gs])
        norm = math.sqrt(float(resid @ resid) / scale ** 2 + float(gs @ gs))
        if norm < TOL * max(1.0, abs(travel)):
            return q, lam, forces
        try:
            step = np.linalg.solve(big, rhs)
        except np.linalg.LinAlgError as e:
            raise SolveError("the mechanism has a free motion the leaves do not hold (a singular stiffness)") from e
        if not np.all(np.isfinite(step)):
            raise SolveError("the solve diverged")
        dq = step[:asm.n]
        biggest = float(np.max(np.abs(dq))) if dq.size else 0.0
        limit = 2.0  # mm (or rad): a step no bigger than this, so Newton keeps to its branch
        if biggest > limit:
            step = step * (limit / biggest)
        q = q + step[:asm.n]
        lam = lam + step[asm.n:]
    raise SolveError(f"no equilibrium found at a travel of {travel:.3g}mm")


def _state(asm: _Assembly, q, lam, forces, travel: float) -> State:
    poses = {b.name: asm.body_pose(q, b.name) for b in asm.model.bodies}
    leaves = {}
    for i, leaf in enumerate(asm.model.leaves):
        nodes = asm.leaf_nodes(q, i)
        c = leaf.t / 2
        best, where, mmax = 0.0, 0.0, 0.0
        ns = [e[0] for e in forces[i]]
        for j, (n, m1, m2) in enumerate(forces[i]):
            for k, m in ((j, m1), (j + 1, m2)):
                s = abs(n) / leaf.area + abs(m) * c / leaf.inertia
                if s > best:
                    best, where = s, k / ELEMENTS
                mmax = max(mmax, abs(m))
        moment = np.zeros(ELEMENTS + 1)  # the internal moment at each node, sagging positive: −M1 at i, M2 at j
        axial = np.zeros(ELEMENTS + 1)
        count = np.zeros(ELEMENTS + 1)
        for j, (n, m1, m2) in enumerate(forces[i]):
            moment[j] += -m1
            moment[j + 1] += m2
            axial[j] += n
            axial[j + 1] += n
            count[j] += 1
            count[j + 1] += 1
        moment, axial = moment / count, axial / count
        bend = moment * c / leaf.inertia
        fibres = np.column_stack([axial / leaf.area - bend, axial / leaf.area + bend])
        leaves[leaf.name] = LeafState(nodes, float(np.mean(ns)), mmax, best, where, float(min(ns)), fibres)
    # the drive's multiplier is minus the force the actuator applies along its direction
    return State(travel, poses, leaves, float(-lam[0]), tuple(float(-x) for x in lam[1:]), q)


def solve(model: Model, travel: float, *, stops: tuple = (), steps: int = STEPS, start: State | None = None) -> State:
    """The state at the drive's `travel` (mm), stepped from `start` (default the rest pose)."""
    asm = _Assembly(model)
    q = np.zeros(asm.n) if start is None else start.q.copy()
    t0 = 0.0 if start is None else start.travel
    return _march(asm, q, t0, travel, stops, steps)


def _march(asm, q, t0, t1, stops, steps):
    if t1 == t0:
        q, lam, forces = _newton(asm, q, t1, stops)
        return _state(asm, q, lam, forces, t1)
    h = (t1 - t0) / steps
    t = t0
    lam = forces = None
    halvings = 0
    while (t1 - t) * math.copysign(1, h) > 1e-12:
        nxt = t + h if abs(t1 - t) > abs(h) else t1
        try:
            q2, lam, forces = _newton(asm, q, nxt, stops)
        except SolveError:
            halvings += 1
            if halvings > 8:
                raise
            h /= 2
            continue
        q, t = q2, nxt
    if forces is None:
        q, lam, forces = _newton(asm, q, t1, stops)
    return _state(asm, q, lam, forces, t1)


def path(model: Model, travel: float, samples: int = 8) -> list:
    """States from the rest pose to `travel`, `samples` of them evenly along it (the last at `travel`)."""
    out, start = [], None
    for k in range(1, samples + 1):
        start = solve(model, travel * k / samples, steps=max(2, STEPS // samples), start=start)
        out.append(start)
    return out

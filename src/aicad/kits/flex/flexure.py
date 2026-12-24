"""A planar compliant mechanism's large-deflection solve (the flexure kit, `aicad.kits.flex`): rigid bodies joined by
flexure leaves, one body held (the ground), driven by one actuator: a travel imposed at a point of one body along a
direction (`FlexPush`), a force given there instead (`FlexLoad`), or a crank turned about a ground point whose pin rides in a
slot of the body or is pinned to it (`Crank`). Guides (`SlotGuide`) hold a body's point on a line, and hard stops
(`HardContact`) close when a body reaches them.

**The model.** Each leaf is a strip of in-plane thickness `t` and depth `b` (along the part's z), joined rigidly at
its ends to two bodies, cut into `ELEMENTS` co-rotational Euler-Bernoulli beam elements (Crisfield, Non-linear Finite
Element Analysis of Solids and Structures, vol. 1, §7.3: the element's own axial stretch and two end rotations
measured from the chord, its tangent stiffness K = BᵀDB + N·zzᵀ/l + (M₁ + M₂)/l²·(rzᵀ + zrᵀ)). So a leaf bends,
stretches and swings through any rotation: an elastica, not a pseudo-rigid-body pivot, and a long leaf, a short hinge
and a leaf guiding a parallelogram are one kind of thing. A body is three dofs (its reference point's x, y and its
turn); a leaf's end nodes ride on their bodies (their position the body's turned offset, their rotation the body's),
its inner nodes free.

**Varying sections.** A leaf may vary in thickness along it (`varying_leaf`: a tapered leaf, a circular or elliptical
notch hinge): each node has its own thickness (its stress read there), and each element its own section, the uniform
one with its compliance, A = l/∫ds/A(s) and I = l/∫ds/I(s) over the element (12-point Gauss): exact for a constant
force and moment over the element, so a notch's rotational compliance is the integral ∫ds/EI(s) that Paros and
Weisbord's closed form is (`aicad.kits.flex.flex_rules.notch_compliance`; tests).

**The drive** is a constraint held by a Lagrange multiplier λ, whose reaction is the actuator's effort: its
generalized force along its own coordinate, λ·∂g/∂(the drive's value) (the envelope theorem: the stored energy's
derivative along the drive). A `FlexPush` holds its point's travel (mm; its effort the force along `along`, N). A `Crank`
turns (rad, counter-clockwise about +z) its pin about its centre on the ground: with a `slot` (a Scotch yoke) the pin
is held on the slot's line through the body (one constraint, the slot turning with the body); without, the body's
point is pinned to it (two). Its effort is the torque the crank must give (N·mm, counter-clockwise). A `FlexLoad` is no
constraint: its value is a force (N) along `along` at its point, the external work −F·travel on the energy, and the
travel it reaches is the result (`FlexState.moved`).

**Guides and stops.** A `SlotGuide` holds a body's point on the line through its rest place along `along` (a ground pin
in a slot of the body, frictionless): one constraint whose multiplier is the pin's sideways force. A `HeldStop` holds a
body's point at a set travel (a jaw on the object it grips): its multiplier is the contact force. A `HardContact` is a
unilateral hard stop: the body's point closing along `along` (fixed in the part's xy) toward the ground, or toward
another body's coincident point, by at most `gap`. It is inactive while open; once it would close past its gap it
becomes a held constraint, and it stays so while its multiplier pushes. An active set inside each load step: Newton
converges with the set, then the most-penetrated open stop is added or the most-pulling closed one dropped, and it
re-solves until neither (`MAX_SET` rounds).

Each solve is Newton's method on the stationary point of the strain energy under the constraints, stepped along the
drive's value from the rest pose (`path`), so a solve follows the branch it starts on.

**What a state reads** (`FlexState`): every body's pose, each leaf's nodes (its bent centreline), its axial force (tension
positive) and its largest bending moment, its peak surface stress |N|/A + |M|·(t/2)/I at its nodes (each node's own
section; no stress concentration: a leaf's root fillet or a notch's Kt is the kit's to count), the drive's effort,
each stop's and guide's force and each contact's force and the gap it has left, and the leaves' strain energy. Units: mm, N, MPa (N/mm²), rad.

Not modelled: shear deformation (a leaf over 5 thicknesses long is a beam), out-of-plane bending and twist, friction
(at the jaws, the guides, the slots and the stops), the contacts' own compliance (a stop is rigid), creep, and the
material's own nonlinearity (linear elastic to the stress the check limits).

Each solve runs BLAS on one thread (`_one_thread`): its matrices are a few hundred square, where threaded OpenBLAS on
a shared 4-core box ran a 105-square solve 400 times slower (0.15s against 0.35ms, measured 2026-10-28).

Pure: never imports OCP or `aicad.kernel`."""
import contextlib
import math
import sys
from dataclasses import dataclass, field

import numpy as np
from threadpoolctl import ThreadpoolController

ELEMENTS = 12  # beam elements per leaf: its tip within 0.1% of the elastica's at PL²/EI = 2 (tests)
TOL = 1e-9  # Newton's stop: the residual's norm, relative to the stiffness times the travel
MAX_NEWTON = 40
STEPS = 16  # load steps from the rest pose to a travel (`path` halves a step that fails to converge)
MAX_SET = 12  # active-set rounds per step (a stop added or dropped each)
PENETRATION = 1e-7  # mm: an open stop closed past its gap by more than this is added
PULL = 1e-7  # N: a closed stop pulling by more than this is dropped
_GAUSS = np.polynomial.legendre.leggauss(12)


class SolveError(Exception):
    """A solve that does not converge (a buckled leaf, a lock-up, a travel past what the mechanism can reach)."""


@dataclass(frozen=True)
class RigidBody:
    """A rigid body: `name`, its reference point `ref` (x, y, mm: where its pose is measured), `ground` (held)."""

    name: str
    ref: tuple
    ground: bool = False


@dataclass(frozen=True)
class Leaf:
    """A flexure leaf from body `a` at point `pa` to body `b` at `pb` (rest, mm), `t` thick in the plane (its thinnest,
    for a varying one) and `depth` deep (z), of modulus `e` (MPa). A varying leaf (`varying_leaf`) has each node's
    thickness `thick` (ELEMENTS + 1, from end a) and each element's equivalent `sections` ((area, inertia) each)."""

    name: str
    a: str
    b: str
    pa: tuple
    pb: tuple
    t: float
    depth: float
    e: float
    thick: tuple | None = None
    sections: tuple | None = None

    @property
    def length(self) -> float:
        return math.dist(self.pa, self.pb)

    @property
    def area(self) -> float:
        return self.t * self.depth

    @property
    def inertia(self) -> float:
        """Its second moment about the bending axis (z), b·t³/12 (its thinnest section's, for a varying one)."""
        return self.depth * self.t ** 3 / 12

    def node_t(self, k: int) -> float:
        return self.t if self.thick is None else self.thick[k]

    def section(self, j: int) -> tuple:
        """Element j's (area, inertia)."""
        return (self.area, self.inertia) if self.sections is None else self.sections[j]


def varying_leaf(name, a, b, pa, pb, profile, depth: float, e: float) -> Leaf:
    """A leaf whose thickness is `profile(s)` (mm) at s from 0 (end a) to 1 (end b): each node's thickness, and each
    element's area and inertia with its compliance (12-point Gauss on 1/A and 1/I over it)."""
    thick = tuple(float(profile(k / ELEMENTS)) for k in range(ELEMENTS + 1))
    xs, ws = _GAUSS
    sections, thinnest = [], min(thick)
    for j in range(ELEMENTS):
        s = (j + (xs + 1) / 2) / ELEMENTS
        ts = np.array([float(profile(v)) for v in s])
        if np.any(ts <= 0):
            raise SolveError(f"leaf {name}'s thickness is not positive along it")
        thinnest = min(thinnest, float(ts.min()))
        inv_a = float(ws @ (1 / ts)) / 2
        inv_i = float(ws @ (1 / ts ** 3)) / 2
        sections.append((depth / inv_a, depth / 12 / inv_i))
    return Leaf(name, a, b, tuple(pa), tuple(pb), thinnest, depth, e, thick, tuple(sections))


@dataclass(frozen=True)
class FlexPush:
    """A travel (mm) imposed on body `body`'s point `at` (rest, mm) along the unit `along`."""

    body: str
    at: tuple
    along: tuple


@dataclass(frozen=True)
class FlexLoad:
    """A force (N) given at body `body`'s point `at` along the unit `along` (a force-controlled actuator): the travel
    is the solve's result."""

    body: str
    at: tuple
    along: tuple


@dataclass(frozen=True)
class Crank:
    """A crank turning (rad, counter-clockwise) about `centre` on the ground, its pin at `pin` at rest riding in a slot
    of `body` along the unit `slot` (rest; it turns with the body), or pinned to the body at `pin` (`slot` None)."""

    body: str
    centre: tuple
    pin: tuple
    slot: tuple | None = None

    def pin_at(self, turn: float) -> tuple:
        """The pin's place and its derivative along the turn."""
        c, s = math.cos(turn), math.sin(turn)
        ox, oy = self.pin[0] - self.centre[0], self.pin[1] - self.centre[1]
        px, py = c * ox - s * oy, s * ox + c * oy
        return (self.centre[0] + px, self.centre[1] + py), (-py, px)


@dataclass(frozen=True)
class SlotGuide:
    """Body `body`'s point `at` (rest) held on the line through it along the unit `along` (a ground pin in a slot of
    the body that turns with it)."""

    body: str
    at: tuple
    along: tuple


@dataclass(frozen=True)
class HeldStop:
    """Body `body`'s point `at` held at `travel` (mm) along the unit `along` from its rest place (a jaw on an
    object)."""

    body: str
    at: tuple
    along: tuple
    travel: float


@dataclass(frozen=True)
class HardContact:
    """A hard stop `name`: body `body`'s point `at` closing along the unit `along` (fixed in the part's xy) by at most
    `gap` (mm) toward the ground, or toward body `against`'s point coincident with it at rest."""

    name: str
    body: str
    at: tuple
    along: tuple
    gap: float
    against: str | None = None


@dataclass(frozen=True)
class FlexModel:
    bodies: tuple
    leaves: tuple
    push: object  # the drive: a FlexPush, FlexLoad or Crank
    guides: tuple = ()
    contacts: tuple = ()

    def body(self, name: str) -> RigidBody:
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
    # its right, the axial stress plus or minus the bending stress at the node's own section, no stress concentration
    fibres: np.ndarray = field(default=None, repr=False)


@dataclass
class FlexState:
    """A solved state at the drive's value `travel` (mm for a push, rad for a crank, N for a load): each body's pose
    (`poses[name]` = (dx, dy, turn): its reference point moved by (dx, dy), turned `turn` rad about it), each leaf's
    `LeafState`, the drive's effort `force` (a push's force along its direction, N, negative a pull; a crank's torque,
    N·mm, counter-clockwise; a load's own force), each stop's force (`stop_forces`, N, the push the stop takes along
    its `along`), each guide's sideways force (`guide_forces`, N), each contact's force (`contacts[name]`, N, 0 while
    open) and the gap it has left (`gaps[name]`, mm, 0 closed), and the drive point's travel along its direction
    (`moved`, mm; None for a crank)."""

    travel: float
    poses: dict
    leaves: dict
    force: float
    stop_forces: tuple = ()
    q: np.ndarray = field(default=None, repr=False)
    guide_forces: tuple = ()
    contacts: dict = field(default_factory=dict)
    gaps: dict = field(default_factory=dict)
    moved: float | None = None
    active: frozenset = frozenset()
    energy: float = 0.0  # the leaves' strain energy (N·mm)

    def transform(self, body: RigidBody) -> tuple:
        """`(tx, ty, turn)`: the body's motion as a turn about the origin then a shift, p' = R(turn)·p + (tx, ty)."""
        dx, dy, th = self.poses[body.name]
        c, s = math.cos(th), math.sin(th)
        rx, ry = body.ref
        return (rx + dx - (c * rx - s * ry), ry + dy - (s * rx + c * ry), th)

    def point(self, body: RigidBody, p) -> tuple:
        """Where body point `p` (rest) is in this state."""
        tx, ty, th = self.transform(body)
        c, s = math.cos(th), math.sin(th)
        return (c * p[0] - s * p[1] + tx, s * p[0] + c * p[1] + ty)


class _Assembly:
    """The dof map: each free body's three dofs, then each leaf's inner nodes' three."""

    def __init__(self, model: FlexModel):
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
        self.energy = 0.0
        for i, leaf in enumerate(self.model.leaves):
            nodes = self.leaf_nodes(q, i)
            rest = self.rest[i]
            l0 = leaf.length / ELEMENTS
            beta0 = math.atan2(rest[-1, 1] - rest[0, 1], rest[-1, 0] - rest[0, 0])
            k0 = self.leaf_dof[i]
            elem = []
            for j in range(ELEMENTS):
                area, inertia = leaf.section(j)
                ea, ei = leaf.e * area, leaf.e * inertia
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
                self.energy += 0.5 * (n * u + m1 * t1 + m2 * t2)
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


@dataclass
class _Row:
    """One constraint g(q) = 0 at a value: g, its gradient, its Hessian's entries [(i, j, v)], and ∂g/∂value."""

    g: float
    grad: np.ndarray
    hess: list
    dvalue: float = 0.0


def _linear(asm: _Assembly, q, terms, along, target: float) -> _Row:
    """g = Σ sign·(X_body(p) − p)·along − target over `terms` [(body, p, sign)]: a point's travel (or two points'
    relative travel) along a fixed direction."""
    g, grad, hess = -target, np.zeros(asm.n), []
    for body, p, sign in terms:
        x, jac, (rx, ry) = asm.end_node(q, body, p)
        g += sign * ((x[0] - p[0]) * along[0] + (x[1] - p[1]) * along[1])
        if jac is None:
            continue
        k = asm.body_dof[body]
        grad[k:k + 3] += sign * (jac[:2].T @ np.array(along, float))
        hess.append((k + 2, k + 2, -sign * (rx * along[0] + ry * along[1])))
    return _Row(g, grad, hess, -1.0)


def _slot(asm: _Assembly, q, body: str, p, slot, pin, dpin=(0.0, 0.0)) -> _Row:
    """The ground point `pin` held on the line through body point `p` along `slot` (rest), the line turning with
    the body: g = n(θ)·(pin − ref − d) − n₀·(p − ref), n₀ the slot's normal."""
    b = asm.bodies[body]
    k = asm.body_dof[body]
    dx, dy, th = asm.body_pose(q, body)
    n0 = (-slot[1], slot[0])
    c, s = math.cos(th), math.sin(th)
    n = (c * n0[0] - s * n0[1], s * n0[0] + c * n0[1])
    dn = (-n[1], n[0])
    w = (pin[0] - b.ref[0] - dx, pin[1] - b.ref[1] - dy)
    o = (p[0] - b.ref[0], p[1] - b.ref[1])
    g = n[0] * w[0] + n[1] * w[1] - (n0[0] * o[0] + n0[1] * o[1])
    grad = np.zeros(asm.n)
    grad[k], grad[k + 1], grad[k + 2] = -n[0], -n[1], dn[0] * w[0] + dn[1] * w[1]
    hess = [(k, k + 2, -dn[0]), (k + 2, k, -dn[0]), (k + 1, k + 2, -dn[1]), (k + 2, k + 1, -dn[1]),
            (k + 2, k + 2, -(n[0] * w[0] + n[1] * w[1]))]
    return _Row(g, grad, hess, n[0] * dpin[0] + n[1] * dpin[1])


def _ground_check(asm: _Assembly, body: str, what: str):
    if asm.bodies[body].ground:
        raise SolveError(f"the {what} is on the ground body {body}: it cannot move")


def _drive_rows(asm: _Assembly, q, value: float) -> list:
    d = asm.model.push
    if isinstance(d, FlexLoad):
        return []
    if isinstance(d, FlexPush):
        _ground_check(asm, d.body, "drive")
        return [_linear(asm, q, [(d.body, d.at, 1)], d.along, value)]
    _ground_check(asm, d.body, "crank")
    pin, dpin = d.pin_at(value)
    if d.slot is not None:
        return [_slot(asm, q, d.body, d.pin, d.slot, pin, dpin)]
    rows = []
    for axis, dp in (((1.0, 0.0), dpin[0]), ((0.0, 1.0), dpin[1])):
        row = _linear(asm, q, [(d.body, d.pin, 1)], axis, pin[0] - d.pin[0] if axis[0] else pin[1] - d.pin[1])
        row.dvalue = -dp
        rows.append(row)
    return rows


def _contact_row(asm: _Assembly, q, c: HardContact) -> _Row:
    terms = [(c.body, c.at, 1)] + ([(c.against, c.at, -1)] if c.against is not None else [])
    return _linear(asm, q, terms, c.along, c.gap)


def _rows(asm: _Assembly, q, value: float, stops: tuple, active: frozenset) -> tuple:
    """`(rows, drive row count)`: the drive's rows, then each stop's, each guide's and each active contact's."""
    drive = _drive_rows(asm, q, value)
    rows = list(drive)
    for s in stops:
        _ground_check(asm, s.body, "stop")
        rows.append(_linear(asm, q, [(s.body, s.at, 1)], s.along, s.travel))
    for gd in asm.model.guides:
        _ground_check(asm, gd.body, "guide")
        rows.append(_slot(asm, q, gd.body, gd.at, gd.along, gd.at))
    for c in asm.model.contacts:
        if c.name in active:
            rows.append(_contact_row(asm, q, c))
    return rows, len(drive)


def _newton(asm: _Assembly, q, value: float, stops: tuple, active: frozenset = frozenset(), final: bool = True):
    """Solves for the stationary energy at the drive's `value` with the stops, guides and `active` contacts held, from
    `q`. Returns q, the multipliers (the drive's first, then the stops', guides' and active contacts') and the element
    forces. A `final` solve (the march's last) also waits for its step to settle: the residual is normed by the
    stiffest dof (a leaf's stretch), so on its own it leaves a soft travel or a multiplier a few 1e-5 off."""
    load = asm.model.push if isinstance(asm.model.push, FlexLoad) else None
    lam = None
    scale = None
    last = math.inf  # the last step's largest dof change
    for _ in range(MAX_NEWTON):
        f, kmat, forces = asm.system(q)
        if scale is None:
            scale = max(1.0, float(np.max(np.abs(np.diag(kmat)))) if asm.n else 1.0)
        rows, _ = _rows(asm, q, value, stops, active)
        nc = len(rows)
        if lam is None:
            lam = np.zeros(nc)
        resid = f.copy()
        hk = kmat.copy()
        if load is not None:  # the external work −F·travel: its gradient and its one Hessian term
            _ground_check(asm, load.body, "load")
            tr = _linear(asm, q, [(load.body, load.at, 1)], load.along, 0.0)
            resid -= value * tr.grad
            for i, j, v in tr.hess:
                hk[i, j] -= value * v
        gs = np.zeros(nc)
        a = np.zeros((nc, asm.n))
        for c, row in enumerate(rows):
            gs[c] = row.g
            a[c] = row.grad
            resid += lam[c] * row.grad
            for i, j, v in row.hess:
                hk[i, j] += lam[c] * v
        big = np.block([[hk, a.T], [a, np.zeros((nc, nc))]])
        rhs = -np.concatenate([resid, gs])
        norm = math.sqrt(float(resid @ resid) / scale ** 2 + float(gs @ gs))
        if norm < TOL * max(1.0, abs(value)) and (not final or last < 1e-10):
            return q, lam, forces
        try:
            step = np.linalg.solve(big, rhs)
        except np.linalg.LinAlgError as e:
            raise SolveError("the mechanism has a free motion the leaves do not hold (a singular stiffness)") from e
        if not np.all(np.isfinite(step)):
            raise SolveError("the solve diverged")
        dq = step[:asm.n]
        biggest = float(np.max(np.abs(dq))) if dq.size else 0.0
        last = biggest
        limit = 2.0  # mm (or rad): a step no bigger than this, so Newton keeps to its branch
        if biggest > limit:
            step = step * (limit / biggest)
        q = q + step[:asm.n]
        lam = lam + step[asm.n:]
    raise SolveError(f"no equilibrium found at the drive's {value:.3g}")


def _closing(asm: _Assembly, q, c: HardContact) -> float:
    """How far contact `c` has closed (mm along its direction)."""
    return _contact_row(asm, q, c).g + c.gap


def _settle(asm: _Assembly, q, value: float, stops: tuple, active: frozenset, final: bool = True):
    """Newton with the active set of contacts: adds the most-penetrated open one, or drops the most-pulling closed
    one, and re-solves until neither. Returns q, multipliers, forces and the active set."""
    contacts = asm.model.contacts
    for _ in range(MAX_SET):
        q2, lam, forces = _newton(asm, q, value, stops, active, final)
        if not contacts:
            return q2, lam, forces, active
        held = [c for c in contacts if c.name in active]
        base = len(lam) - len(held)
        open_ = [(_closing(asm, q2, c) - c.gap, c.name) for c in contacts if c.name not in active]
        worst = max(open_, default=(0.0, None))
        if worst[0] > PENETRATION:
            active = active | {worst[1]}
            continue
        pulls = [(lam[base + k], c.name) for k, c in enumerate(held)]
        least = min(pulls, default=(0.0, None))
        if least[0] < -PULL:
            active = active - {least[1]}
            q = q2
            continue
        return q2, lam, forces, active
    raise SolveError("the hard stops do not settle: one closes and opens in turn (a stop's gap or direction is off)")


def _state(asm: _Assembly, q, lam, forces, value: float, stops: tuple, active: frozenset) -> FlexState:
    model = asm.model  # asm.energy is the converged q's: Newton's last assembly was there
    poses = {b.name: asm.body_pose(q, b.name) for b in model.bodies}
    leaves = {}
    for i, leaf in enumerate(model.leaves):
        nodes = asm.leaf_nodes(q, i)
        moment = np.zeros(ELEMENTS + 1)  # the internal moment at each node, sagging positive: −M1 at i, M2 at j
        axial = np.zeros(ELEMENTS + 1)
        count = np.zeros(ELEMENTS + 1)
        best, where, mmax = 0.0, 0.0, 0.0
        ns = [e[0] for e in forces[i]]
        for j, (n, m1, m2) in enumerate(forces[i]):
            for k, m in ((j, m1), (j + 1, m2)):
                tk = leaf.node_t(k)
                s = abs(n) / (tk * leaf.depth) + abs(m) * 6 / (leaf.depth * tk ** 2)
                if s > best:
                    best, where = s, k / ELEMENTS
                mmax = max(mmax, abs(m))
            moment[j] += -m1
            moment[j + 1] += m2
            axial[j] += n
            axial[j + 1] += n
            count[j] += 1
            count[j + 1] += 1
        moment, axial = moment / count, axial / count
        tn = np.array([leaf.node_t(k) for k in range(ELEMENTS + 1)])
        bend = moment * 6 / (leaf.depth * tn ** 2)
        direct = axial / (leaf.depth * tn)
        fibres = np.column_stack([direct - bend, direct + bend])
        leaves[leaf.name] = LeafState(nodes, float(np.mean(ns)), mmax, best, where, float(min(ns)), fibres)
    rows, nd = _rows(asm, q, value, stops, active)
    effort = value if isinstance(model.push, FlexLoad) else float(sum(lam[r] * rows[r].dvalue for r in range(nd)))
    k = nd
    stop_forces = tuple(float(-x) for x in lam[k:k + len(stops)])
    k += len(stops)
    guide_forces = tuple(float(abs(x)) for x in lam[k:k + len(model.guides)])
    k += len(model.guides)
    contacts, gaps = {}, {}
    for c in model.contacts:
        if c.name in active:
            contacts[c.name], gaps[c.name] = float(lam[k]), 0.0
            k += 1
        else:
            contacts[c.name], gaps[c.name] = 0.0, float(max(0.0, c.gap - _closing(asm, q, c)))
    moved = None
    if isinstance(model.push, (FlexPush, FlexLoad)):
        d = model.push
        moved = float(_linear(asm, q, [(d.body, d.at, 1)], d.along, 0.0).g)
    return FlexState(value, poses, leaves, effort, stop_forces, q, guide_forces, contacts, gaps, moved, active,
                 asm.energy)


_POOL, _POOL_MODULES = None, 0


def _one_thread():
    """A context in which BLAS runs on one thread (`aicad.structure.frame._bounded_blas`'s pattern: one controller,
    made again when modules were imported since; a cap, never a raise)."""
    global _POOL, _POOL_MODULES
    if _POOL is None or len(sys.modules) != _POOL_MODULES:
        _POOL, _POOL_MODULES = ThreadpoolController(), len(sys.modules)
    now = [lc.num_threads for lc in _POOL.lib_controllers if lc.user_api == "blas"]
    if not now or max(now) <= 1:
        return contextlib.nullcontext()
    return _POOL.limit(limits=1, user_api="blas")


def solve(model: FlexModel, travel: float, *, stops: tuple = (), steps: int = STEPS, start: FlexState | None = None) -> FlexState:
    """The state at the drive's value `travel` (mm for a push, rad for a crank, N for a load), stepped from `start`
    (default the rest pose)."""
    with _one_thread():
        return _solve(model, travel, stops, steps, start)


def _solve(model, travel, stops, steps, start):
    asm = _Assembly(model)
    q = np.zeros(asm.n) if start is None else start.q.copy()
    t0 = 0.0 if start is None else start.travel
    active = frozenset() if start is None else start.active
    return _march(asm, q, t0, travel, stops, steps, active)


def _march(asm, q, t0, t1, stops, steps, active):
    if t1 == t0:
        q, lam, forces, active = _settle(asm, q, t1, stops, active)
        return _state(asm, q, lam, forces, t1, stops, active)
    h = (t1 - t0) / steps
    t = t0
    lam = forces = None
    halvings = 0
    while (t1 - t) * math.copysign(1, h) > 1e-12:
        nxt = t + h if abs(t1 - t) > abs(h) * (1 + 1e-9) else t1  # the last step lands on t1 exactly
        try:
            q2, lam, forces, act2 = _settle(asm, q, nxt, stops, active, final=nxt == t1)
        except SolveError:
            halvings += 1
            if halvings > 8:
                raise
            h /= 2
            continue
        q, t, active = q2, nxt, act2
    if forces is None:
        q, lam, forces, active = _settle(asm, q, t1, stops, active)
    return _state(asm, q, lam, forces, t1, stops, active)


def path(model: FlexModel, travel: float, samples: int = 8) -> list:
    """States from the rest pose to `travel`, `samples` of them evenly along it (the last at `travel`)."""
    out, start = [], None
    for k in range(1, samples + 1):
        start = solve(model, travel * k / samples, steps=max(2, STEPS // samples), start=start)
        out.append(start)
    return out

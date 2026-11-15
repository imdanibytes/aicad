"""Statics by virtual work (engine spec `docs/superpowers/specs/2026-11-14-aicad-mechanism-engine-design.md` §2.5, E5):
the generalised force on each coordinate of a `Mech` at a pose, from gravity on every body's mass, the members'
forces and stated loads, and each coordinate's generalised inertia. The arithmetic lives here; the kernel reads the
model into it (`aicad.kits.mech.kernel.virtual_work`: the masses and centres from the `MassReader`'s reckoning, the
members' states, the bodies' transforms at each pose from `Mech.moves`).

A pose's points move with the coordinates; the virtual work of a force F at a point p over coordinate q_i is
F · dp/dq_i. The derivative is a finite difference of the points at nearby values of q_i (`stencil`): central
inside the range, one-sided (second order) at its ends, so a linkage is never solved past its range:

    Q_i = sum_bodies m g · dc/dq_i  +  sum_members (F_a · da/dq_i + F_b · db/dq_i)  +  sum_loads F · dp/dq_i + M · w_i

with g along the built root's -z, each member's force at the pose (`MemberState`), and w_i a body's turn per unit
of q_i (`turn_rate`). Q_i is the force the mechanism puts on its coordinate: what a drive must hold against (with
its sign reversed), zero where the mechanism is balanced. Its units: N on a coordinate in mm, N·m (per radian) on one
in deg (`per_unit`). The generalised inertia M_ii = sum m |dc/dq_i|^2 + w_i · I w_i (kg, or kg·m² per radian²).

Pure Python: never imports OCP or `aicad.kernel` (as the mechanism)."""
import math
from dataclasses import dataclass

from aicad.core.vec import dot

G = 9.80665  # m/s^2, standard gravity
STEP = {"deg": 0.01, "mm": 0.01}  # the finite difference's step in each unit (a linkage's solve is exact)
# with a follower (solved by bisection to `FOLLOWED_TOL` mm): a step its quantisation is lost in, tol / step
# 2e-6 mm per deg (1.1e-4 mm/rad); the central difference's own error is h^2/6 of the third derivative, small on a
# cam or horn turning a degree
FOLLOWED_STEP = {"deg": 0.5, "mm": 0.5}
FOLLOWED_TOL = 1e-6  # mm


def stencil(c, v: float, steps: dict = STEP) -> tuple:
    """`(h, ((value, weight), ...))`: where to read the points for d/dq of coordinate `c` at `v`, and their weights
    (the derivative is sum weight · f(value) / h): central inside `c`'s range (or on a sampled turn, which has no
    ends), else one-sided at second order so no value leaves the range."""
    h = steps[c.unit]
    lo, hi = min(c.lo, c.hi), max(c.lo, c.hi)
    if c.sampled or (v - h >= lo - 1e-9 and v + h <= hi + 1e-9) or hi - lo < 2 * h:
        return h, ((v - h, -0.5), (v + h, 0.5))
    if v - h < lo - 1e-9:
        return h, ((v, -1.5), (v + h, 2.0), (v + 2 * h, -0.5))
    return h, ((v, 1.5), (v - h, -2.0), (v - 2 * h, 0.5))


def rate(points, weights, h: float) -> tuple:
    """d/dq of a point read at a stencil's values (`points`, in the stencil's order)."""
    return tuple(sum(w * p[k] for p, w in zip(points, weights)) / h for k in range(3))


def turn_rate(rotations, weights, h: float, at) -> tuple:
    """A body's turn per unit of q (rad, a vector): from its rotation matrices (3 x 3, rows) at a stencil's values
    and `at` (the pose's), w = vee(dR/dq · R^T), the skew part of it."""
    dr = [[sum(w * r[i][j] for r, w in zip(rotations, weights)) / h for j in range(3)] for i in range(3)]
    s = [[sum(dr[i][k] * at[j][k] for k in range(3)) for j in range(3)] for i in range(3)]  # dR · R^T
    return ((s[2][1] - s[1][2]) / 2, (s[0][2] - s[2][0]) / 2, (s[1][0] - s[0][1]) / 2)


def rotated_inertia(inertia, r) -> tuple:
    """`R I R^T`: a body's inertia (3 x 3, about its centre, as built) at a pose turned by `r` (3 x 3)."""
    ri = [[sum(r[i][k] * inertia[k][j] for k in range(3)) for j in range(3)] for i in range(3)]
    return tuple(tuple(sum(ri[i][k] * r[j][k] for k in range(3)) for j in range(3)) for i in range(3))


def per_unit(unit: str) -> float:
    """What turns a virtual work per unit of a coordinate (N·mm per mm or per deg) into its generalised force: N on a
    coordinate in mm, N·m per radian on one in deg."""
    return 1.0 if unit == "mm" else 180.0 / math.pi / 1000.0


def inertia_unit(unit: str) -> float:
    """What turns sum (g · (mm per unit)^2) into the generalised inertia: kg on mm, kg·m² per radian² on deg."""
    return 1e-3 if unit == "mm" else 1e-9 * (180.0 / math.pi) ** 2


@dataclass(frozen=True)
class Generalised:
    """The generalised forces at one pose `q` (`label`): per coordinate, from `gravity`, the `members` and the stated
    `loads` (N or N·m, `per_unit`), and its generalised `inertia` (kg or kg·m²). `springs` per coordinate: per member,
    `(name, force N, its generalised force per newton of its pull, its length mm, taut)`: what a change of its force
    does there (`balance_fix`)."""

    q: tuple
    label: str
    gravity: tuple
    members: tuple
    loads: tuple
    inertia: tuple
    springs: tuple = ()

    @property
    def total(self) -> tuple:
        return tuple(g + m + x for g, m, x in zip(self.gravity, self.members, self.loads))


def taut(spring: tuple) -> bool:
    """Whether a `Generalised.springs` entry is on its line F = F0 + k (L - L0) there: pulling (or pushing) and
    neither slack nor at its shortest (its 5th item; an entry without one is taken as taut)."""
    return len(spring) < 5 or bool(spring[4])


def balance_fix(rows: list, scales) -> tuple:
    """Per spring: `(name, dF0, dk)`, the one change to its initial pull (N) and rate (N/mm) that best cancels the
    residual on every coordinate at once over `rows` (`Generalised`s; least squares, each coordinate's rows divided by
    its `scales` entry, the moment it is read against, so each weighs alike; a coordinate whose scale is 0 is left
    out), and per coordinate the worst residual left after it as a fraction of its scale: `(fixes, lefts)`. A pose
    where any spring is slack or at its shortest (`taut`) is off the line the change assumes: it is left out of the
    fit, and its residual after is read with only its taut springs changed. Its force F = F0 + k (L - L0) changes by
    dF0 + dk (L - L0'), L0' its length at the first pose it is read at (its own L0 cancels with dF0). No spring:
    `([], (None, ...))`."""
    scales = tuple(scales)
    names = sorted({s[0] for r in rows for per in r.springs for s in per if abs(s[2]) > 1e-12})
    if not names:
        return [], tuple(None for _ in scales)
    ref = {}
    for r in rows:
        for per in r.springs:
            for s in per:
                ref.setdefault(s[0], s[3])

    def coefficients(r, i, only_taut):
        by = {s[0]: s for s in r.springs[i]}
        row = []
        for n in names:
            s = by.get(n)
            arm, length = (s[2], s[3]) if s is not None and (taut(s) or not only_taut) else (0.0, ref[n])
            row += [arm, arm * (length - ref[n])]
        return row

    a, b = [], []
    for r in rows:
        if not all(taut(s) for per in r.springs for s in per):
            continue
        for i, scale in enumerate(scales):
            if scale > 1e-12:
                a.append([c / scale for c in coefficients(r, i, False)])
                b.append(-r.total[i] / scale)
    x = _least_squares(a, b) if a else [0.0] * (2 * len(names))
    lefts = tuple(None if scale <= 1e-12 else
                  max(abs(r.total[i] + sum(c * xj for c, xj in zip(coefficients(r, i, True), x))) for r in rows) / scale
                  for i, scale in enumerate(scales))
    return [(n, x[2 * k], x[2 * k + 1]) for k, n in enumerate(names)], lefts


def _least_squares(a: list, b: list) -> list:
    """`x` minimising |a x - b| (normal equations, a ridge of 1e-12 of the trace so a spring that does nothing
    there gets no change)."""
    n = len(a[0])
    m = [[sum(r[i] * r[j] for r in a) for j in range(n)] for i in range(n)]
    v = [sum(r[i] * bi for r, bi in zip(a, b)) for i in range(n)]
    ridge = 1e-12 * max(1e-30, sum(m[i][i] for i in range(n)))
    for i in range(n):
        m[i][i] += ridge
    for c in range(n):  # Gauss-Jordan with partial pivoting
        p = max(range(c, n), key=lambda r: abs(m[r][c]))
        m[c], m[p], v[c], v[p] = m[p], m[c], v[p], v[c]
        for r in range(n):
            if r != c and m[c][c]:
                f = m[r][c] / m[c][c]
                m[r] = [x - f * y for x, y in zip(m[r], m[c])]
                v[r] -= f * v[c]
    return [v[i] / m[i][i] if m[i][i] else 0.0 for i in range(n)]

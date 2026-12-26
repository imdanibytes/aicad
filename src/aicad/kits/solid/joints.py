"""Where two bodies meet, on meshes that do not match: `pair` finds, for each quadrature point of one body's surface,
the point of the other's it faces; `ContactPair` is what they push on each other with there. A bonded meeting holds both
ways. A touching one pushes but never pulls, and holds sideways up to Coulomb's friction. Both are stiff springs whose
push is corrected (an augmented Lagrangian: `settle`) until the two surfaces pass into each other by nothing that
matters."""
from dataclasses import dataclass, field

import numpy as np
import scipy.sparse as sp
from scipy.spatial import cKDTree

from aicad.analysis.elements import TRI6, TetMesh, surface, tri_shape, tri_slopes

STIFF = 10.0  # the springs' stiffness an area, times E over the element's size
FACING = -0.5  # the cosine of the two normals: more than this and the surfaces do not face each other
NEAREST = 12  # the triangles of the other body tried for each point


@dataclass(eq=False)
class ContactPair:
    """`points` (p, 3) of one body, each with the `normal` (p, 3) out of the other body there, the `gap` (p,) as drawn
    (below 0: they overlap), the `area` (p,) it stands for and its triangle `on` (p,), which
    it meets the triangle `faced` (p,) with; `apart` (3p by 3n) gives the
    points' movement away from the ones they face. `mu` its friction, `bonded` whether it holds both ways."""

    points: np.ndarray
    normal: np.ndarray
    gap: np.ndarray
    area: np.ndarray
    on: np.ndarray
    faced: np.ndarray
    apart: sp.csr_matrix
    stiff: float
    mu: float = 0.0
    bonded: bool = False
    name: str = ""
    push: np.ndarray = field(default=None)  # (p,) the settled pressure, MPa
    drag: np.ndarray = field(default=None)  # (p, 3) the settled sideways pull
    slid: np.ndarray = field(default=None)  # (p, 3) where the sideways springs started from

    def __post_init__(self):
        n = len(self.gap)
        self.push = np.zeros(n) if self.push is None else self.push
        self.drag = np.zeros((n, 3)) if self.drag is None else self.drag
        self.slid = np.zeros((n, 3)) if self.slid is None else self.slid

    def _moves(self, u):
        d = (self.apart @ u).reshape(-1, 3)
        along = np.einsum("pi,pi->p", d, self.normal)
        return d, along, d - along[:, None] * self.normal

    def reads(self, u: np.ndarray) -> tuple:
        """`(pressure, sideways pull, held)` at movements `u` (3n,): `held` the share of its sideways spring's pull
        friction lets each point keep (1: it sticks; 0: it is open)."""
        d, along, across = self._moves(u)
        if self.bonded:
            pull = self.drag - self.stiff * d
            p = np.einsum("pi,pi->p", pull, self.normal)
            return p, pull - p[:, None] * self.normal, np.ones(len(p))
        p = np.maximum(self.push - self.stiff * (self.gap + along), 0.0)
        t = self.drag - self.stiff * (across - self.slid)
        t -= np.einsum("pi,pi->p", t, self.normal)[:, None] * self.normal
        size, most = np.linalg.norm(t, axis=1), self.mu * p
        held = np.where(size <= most, 1.0, most / np.maximum(size, 1e-300)) * (p > 0)
        return p, t * held[:, None], held

    def forces(self, u: np.ndarray) -> np.ndarray:
        """The node forces (3n,) the meeting puts on the bodies."""
        p, t, _ = self.reads(u)
        return self.apart.T @ ((p[:, None] * self.normal + t) * self.area[:, None]).ravel()

    def state(self, u: np.ndarray) -> np.ndarray:
        """Each point open (0), sliding (1) or sticking (2)."""
        p, _, held = self.reads(u)
        return np.where(held >= 1, 2, (p > 0).astype(int))

    def tangent(self, u: np.ndarray, trace: float = 0.0):
        """The stiffness the meeting adds at `u`: a sliding point's friction turns with its slide, no more.
        `trace`: a share of each spring left where it carries nothing, so a body not yet touching is not adrift while
        it is solved (it steers the steps and is no part of the balance)."""
        p, t, held = self.reads(u)
        shut = (p > 0) | self.bonded
        nn = self.normal[:, :, None] * self.normal[:, None, :]
        way = t / np.maximum(np.linalg.norm(t, axis=1), 1e-300)[:, None]
        slides = (shut & (held < 1))[:, None, None]
        across = np.eye(3) - nn
        side = held[:, None, None] * (across - slides * way[:, :, None] * way[:, None, :])
        block = (self.stiff * self.area)[:, None, None] * (shut[:, None, None] * (nn + side) + trace * np.eye(3))
        n = len(self.gap)
        d = sp.bsr_matrix((block, np.arange(n), np.arange(n + 1)), shape=(3 * n, 3 * n))
        return (self.apart.T @ (d @ self.apart)).tocsr()

    def settle(self, u: np.ndarray) -> float:
        """Take the push at `u` as the new start of the springs; how far the shut points still overlap (mm), each weighed
        by what it carries: at the sharp edge of a contact the push has no end, so the worst point never settles."""
        p, t, _ = self.reads(u)
        d, along, across = self._moves(u)
        if self.bonded:
            self.drag = p[:, None] * self.normal + t
            return _weighed(np.linalg.norm(d, axis=1), np.linalg.norm(self.drag, axis=1) * self.area)
        self.push, self.drag = p, t
        self.slid = across.copy()
        return _weighed(np.maximum(-(self.gap + along), 0.0), p * self.area)

    def carried(self) -> np.ndarray:
        """The force (3,) the settled meeting puts on the body whose points these are."""
        return ((self.push[:, None] * self.normal * (not self.bonded) + self.drag) * self.area[:, None]).sum(axis=0)


    def holds(self) -> tuple:
        """`(force, moment, area)` the settled meeting carries, in N, N·mm about its middle and mm²."""
        area = float(self.area.sum())
        off = self.points - self.area @ self.points / area
        pull = (self.push[:, None] * self.normal * (not self.bonded) + self.drag) * self.area[:, None]
        return tuple(float(np.linalg.norm(v.sum(axis=0))) for v in (pull, np.cross(off, pull))) + (area,)


def _weighed(values: np.ndarray, by: np.ndarray) -> float:
    total = float(by.sum())
    return float(values @ by) / total if total > 0 else 0.0


def nearest_on(points: np.ndarray, corners: np.ndarray) -> tuple:
    """`(r, distance)`: the place (r, s) on each curved triangle `corners` (p, 6, 3) nearest its point, kept inside."""
    x = np.full((len(points), 2), 1 / 3)
    for _ in range(12):
        n = tri_shape(x)
        d = tri_slopes(x)
        at = np.einsum("pa,pai->pi", n, corners)
        t = np.einsum("pai,paj->pij", corners, d)
        left = points - at
        g = np.einsum("pij,pi->pj", t, left)
        h = np.einsum("pij,pik->pjk", t, t)
        x = _inside(x + np.linalg.solve(h, g[..., None])[..., 0])
    at = np.einsum("pa,pai->pi", tri_shape(x), corners)
    return x, np.linalg.norm(points - at, axis=1)


def _inside(x):
    x = np.maximum(x, 0.0)
    over = np.maximum(x.sum(axis=1) - 1, 0.0)[:, None]
    return np.clip(x - over / 2, 0.0, 1.0)


def pair(mesh: TetMesh, ours: np.ndarray, theirs: np.ndarray, *, reach: float, modulus: float, mu: float = 0.0,
         bonded: bool = False, where: tuple = (), name: str = "") -> ContactPair | None:
    """The meeting of the triangles `ours` and `theirs` (numbers in `mesh.tris`), of the points within `reach` mm of
    each other and facing, and, given `where` (`bolted.PressRing`s), in one of them; None where there are none."""
    points, normals, areas = surface(mesh, mesh.tris[ours])
    on = np.repeat(ours, len(TRI6[1]))
    points, normals, areas = points.reshape(-1, 3), normals.reshape(-1, 3), areas.ravel()
    corners = mesh.points[mesh.tris[theirs]]
    k = min(NEAREST, len(theirs))
    _, near = cKDTree(corners[:, :3].mean(axis=1)).query(points, k=k)
    near = near.reshape(len(points), k)
    x, far = nearest_on(np.repeat(points, k, axis=0), corners[near.ravel()])
    best = far.reshape(-1, k).argmin(axis=1)
    pick = np.arange(len(points)) * k + best
    x, far, tri = x[pick], far[pick], near[np.arange(len(points)), best]
    t = np.einsum("pai,paj->pij", corners[tri], tri_slopes(x))
    n = np.cross(t[..., 0], t[..., 1])
    n /= np.linalg.norm(n, axis=1)[:, None]
    at = np.einsum("pa,pai->pi", tri_shape(x), corners[tri])
    gap = np.einsum("pi,pi->p", points - at, n)
    aside = np.linalg.norm(points - at - gap[:, None] * n, axis=1)
    size = np.sqrt(np.linalg.norm(np.cross(corners[tri][:, 1] - corners[tri][:, 0],
                                           corners[tri][:, 2] - corners[tri][:, 0]), axis=1))
    keep = (far <= reach) & (np.einsum("pi,pi->p", normals, n) < FACING) & (aside <= 0.02 * size)
    if where:
        keep &= np.any([ring.holds(points) for ring in where], axis=0)
    if not keep.any():
        return None
    p = int(keep.sum())
    ours_at = np.tile(tri_shape(TRI6[0]), (len(ours), 1))[keep]
    theirs_at = tri_shape(x[keep])
    rows = np.repeat(np.arange(p), 6)
    shape = (p, len(mesh.points))
    one = sp.csr_matrix((ours_at.ravel(), (rows, mesh.tris[on[keep]].ravel())), shape=shape) - \
        sp.csr_matrix((theirs_at.ravel(), (rows, mesh.tris[theirs][tri[keep]].ravel())), shape=shape)
    stiff = STIFF * modulus / float(np.median(size))
    return ContactPair(points[keep], n[keep], np.zeros(p) if bonded else gap[keep], areas[keep], on[keep], theirs[tri[keep]],
                   sp.kron(one, sp.eye_array(3), format="csr"), stiff, mu, bonded, name)

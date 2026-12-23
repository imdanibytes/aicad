"""Heat inside a solid part: its temperature at each point of its ten-node mesh, settled or a step on in time
(`Solid`). What the air or water round it does comes in as the heat that flows into each point at the surface
temperatures the flow was solved at (`heat`, `at`), and how fast that falls as the surface warms, a **film** coefficient
on each surface face. The film only guides the loop: once the part's temperature is the one the flow was solved at, the
heat is exactly the flow's. Without it a part that touches nothing but the fluid would have no temperature at all.

Lengths mm, film W/(m²·K), conductivity W/(m·K), density kg/m³, heat capacity J/(kg·K), heat W, °C, s. Pure numpy and scipy."""
from dataclasses import dataclass
from functools import cached_property

import numpy as np
import scipy.sparse as sp
from scipy.sparse.linalg import splu

from aicad.kits.solid import elements as el


@dataclass(eq=False)
class Solid:
    """`mesh`; each tet's `conductivity` and `capacity` (density · heat capacity, J/(m³·K)), both (m,)."""

    mesh: el.TetMesh
    conductivity: np.ndarray
    capacity: np.ndarray

    def _assembled(self, blocks: np.ndarray) -> sp.csr_matrix:
        indptr, indices, slot = self.mesh.pattern
        data = np.bincount(slot.ravel(), blocks.reshape(len(blocks), -1).ravel(), minlength=len(indices))
        return sp.csr_matrix((data, indices, indptr), shape=(len(self.mesh.points),) * 2)

    @cached_property
    def conducts(self) -> sp.csr_matrix:
        """W/K between points."""
        dn, w = self.mesh.integrals
        return self._assembled(np.einsum("m,mq,mqai,mqbi->mab", self.conductivity * 1e-3, w, dn, dn, optimize=True))

    @cached_property
    def holds(self) -> sp.csr_matrix:
        """J/K of each point with its neighbours (the consistent matrix)."""
        n = el.shape(el.TET64[0])
        jac = np.einsum("mai,qaj->mqij", self.mesh.points[self.mesh.tets], el.shape_slopes(el.TET64[0]), optimize=True)
        w = np.linalg.det(jac) * el.TET64[1] * self.capacity[:, None] * 1e-9
        return self._assembled(np.einsum("mq,qa,qb->mab", w, n, n, optimize=True))

    def film(self, faces: np.ndarray) -> sp.csr_matrix:
        """W/K between points, of a film of `faces` W/(m²·K) on each of the mesh's surface triangles."""
        at, tris, n = el.tri_shape(el.TRI6[0]), self.mesh.tris, len(self.mesh.points)
        areas = el.surface(self.mesh, tris)[2]
        blocks = np.einsum("k,kq,qa,qb->kab", faces * 1e-6, areas, at, at, optimize=True)
        rows, cols = np.repeat(tris, 6, axis=1).ravel(), np.tile(tris, (1, 6)).ravel()
        return sp.csr_matrix((blocks.ravel(), (rows, cols)), shape=(n, n))

    def temperature(self, *, heat=0.0, film: np.ndarray | None = None, at=0.0, held: dict | None = None, before=None,
                    step: float | None = None) -> np.ndarray:
        """°C at each point: `heat` W into each, as it is with the points `at` °C and falling by `film` (W/(m²·K) on
        each surface triangle) as they warm; the points of `held` (index -> °C) kept. Settled, or, with `before` and a
        `step` (s), what `before` has become after it (backward Euler)."""
        n = len(self.mesh.points)
        a, b = self.conducts, np.broadcast_to(np.asarray(heat, float), n).copy()
        if film is not None:
            guide = self.film(film)
            a, b = a + guide, b + guide @ np.broadcast_to(np.asarray(at, float), n)
        if step is not None:
            a, b = a + self.holds / step, b + self.holds @ before / step
        out, free = np.zeros(n), np.ones(n, bool)
        if held:
            kept = np.fromiter(held, int)
            out[kept], free[kept] = np.fromiter(held.values(), float), False
        a = a.tocsr()
        out[free] = splu(a[free][:, free].tocsc()).solve(b[free] - a[free] @ out)
        return out

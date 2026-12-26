"""What pushes on a mesh: each load gives the node forces it puts on whatever mesh it is asked about, so one load stands
for a coarse mesh and a finer one of the same bodies. In the bodies' own frame, mm, N, MPa, tonnes, s."""
from dataclasses import dataclass

import numpy as np

from aicad.analysis import elements as el

ROUND = 0.02  # of its radius: how far a bore's points may lie off its cylinder


@dataclass(frozen=True)
class PressureLoad:
    """`pressure` (MPa) on faces `faces` (numbers) of body `body`, pushing into it."""

    body: int
    faces: tuple
    pressure: float

    def forces(self, mesh, density) -> np.ndarray:
        on = mesh.on(self.body, self.faces)
        _, normals, areas = el.surface(mesh, mesh.tris[on])
        return el.surface_forces(mesh, mesh.tris[on], -self.pressure * normals, areas)


@dataclass(frozen=True)
class ForceLoad:
    """`force` (N, a vector) spread evenly over faces `faces` of body `body`."""

    body: int
    faces: tuple
    force: tuple

    def forces(self, mesh, density) -> np.ndarray:
        on = mesh.on(self.body, self.faces)
        _, normals, areas = el.surface(mesh, mesh.tris[on])
        return el.surface_forces(mesh, mesh.tris[on], np.asarray(self.force) / areas.sum() + 0 * normals, areas)


@dataclass(frozen=True)
class MovedFace:
    """Faces `faces` of body `body` moved `by` (mm, a vector) from where they were drawn, whatever force it takes: gripped,
    every point of them alike, or `free`, pushed evenly as a `ForceLoad` pushes, on average that far along that way, to turn
    and slide across it as they will. Only a solve that follows the part puts one on (`solid`'s own does not)."""

    body: int
    faces: tuple
    by: tuple
    free: bool = False

    def pull(self, mesh) -> np.ndarray:
        """The node forces (n, 3) of 1N along the way, spread evenly: each node's share in how far the faces have moved."""
        return ForceLoad(self.body, self.faces, tuple(np.asarray(self.by) / np.linalg.norm(self.by))).forces(mesh, None)


@dataclass(frozen=True)
class PinLoad:
    """A pin through `point` along `axis` pushing with `force` (N, square to the axis) on the bore round it: pressed on
    the half it bears on, as the cosine of the angle from the push, along the whole of the bore's length. A film's or
    a tight fit's real pressure is more even or more peaked: it alters the bore's own surface, little beyond."""

    point: tuple
    axis: tuple
    force: tuple

    def bore(self, mesh) -> np.ndarray:
        """The triangles of the bore: the faces round the axis that look at it, the nearest of them."""
        points, normals, _ = el.surface(mesh, mesh.tris)
        arm = points - np.asarray(self.point)
        arm = arm - (arm @ np.asarray(self.axis))[..., None] * np.asarray(self.axis)
        far = np.linalg.norm(arm, axis=-1)
        inward = np.einsum("kqi,kqi->kq", arm, normals) / np.maximum(far, 1e-300)
        face = mesh.tri_body * (mesh.tri_face.max() + 1) + mesh.tri_face
        _, at = np.unique(face, return_inverse=True)
        lo, hi, out = np.full(at.max() + 1, np.inf), np.zeros(at.max() + 1), np.full(at.max() + 1, -1.0)
        np.minimum.at(lo, at, far.min(axis=1)), np.maximum.at(hi, at, far.max(axis=1))
        np.maximum.at(out, at, inward.max(axis=1))
        bore = (hi - lo <= ROUND * hi) & (out < -0.9)
        if not bore.any():
            raise el.NotSolved(f"no bore round the pin at {tuple(round(float(x), 2) for x in self.point)}")
        nearest = hi[bore].min()
        return np.flatnonzero((bore & (hi <= nearest * (1 + ROUND)))[at])

    def forces(self, mesh, density) -> np.ndarray:
        size = float(np.linalg.norm(self.force))
        if size == 0:
            return np.zeros_like(mesh.points)
        on = self.bore(mesh)
        way = np.asarray(self.force) / size
        _, normals, areas = el.surface(mesh, mesh.tris[on])
        pressed = np.maximum(normals @ way * -1.0, 0.0)
        most = size / float((areas * pressed ** 2).sum())
        return el.surface_forces(mesh, mesh.tris[on], -(most * pressed)[..., None] * normals, areas)


@dataclass(frozen=True)
class Moving:
    """The bodies' own inertia as they move together: their frame's origin at acceleration `a` (mm/s²), turning at
    `rate` (rad/s) and `spin_up` (rad/s²), each a vector in that frame."""

    a: tuple
    rate: tuple = (0.0, 0.0, 0.0)
    spin_up: tuple = (0.0, 0.0, 0.0)

    def forces(self, mesh, density) -> np.ndarray:
        a, w, up = (np.asarray(v, float) for v in (self.a, self.rate, self.spin_up))
        return el.body_forces(mesh, density, lambda x: -(a + np.cross(up, x) + np.cross(w, np.cross(w, x))))


@dataclass(frozen=True)
class WeightLoad:
    """The bodies' own weight, `pull` the gravity on them (mm/s², a vector)."""

    pull: tuple

    def forces(self, mesh, density) -> np.ndarray:
        return el.body_forces(mesh, density, lambda x: np.broadcast_to(np.asarray(self.pull, float), x.shape))


__all__ = ["PinLoad", "Moving", "WeightLoad", "PressureLoad", "ForceLoad", "MovedFace"]

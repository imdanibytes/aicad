"""The highest stress in each body, and whether it is one. At a sharp inside corner, and at the edge of what presses on a
flat face or holds one fast, a linear solve's stress has no end: a finer mesh only reads more. So the nodes near one (`unread`) are kept
apart: a body's peak is read away from them, on two meshes, and what stands at each corner is said to be unresolved."""
from dataclasses import dataclass

import numpy as np
from scipy.spatial import cKDTree

from aicad.analysis.field_mesh import Reading

CORNER = 1 / 8  # of a body's mean thickness: how near a sharp corner its stress is the corner's own
SETTLED = 0.05  # a peak that moves by less than this share from one mesh to the finer one is resolved
HOT = 0.75  # of a body's peak: the nodes over it are meshed finer
FINER = 2.0
MORE = 2.0  # a stress no mesh has settled may be this many times what it reads: under its limit by that, it is passed


@dataclass(eq=False)
class Unreadable:
    """Each node's reason not to be read: `why` (n,): -1 none, else its number in `reasons`, each `(body, words)`."""

    why: np.ndarray
    reasons: list

    @property
    def clear(self) -> np.ndarray:
        return self.why < 0


def _words(body, faces) -> str:
    named = [body.faces[f] or f"face {f}" for f in faces]
    return f"the sharp inside corner of {named[0]} and {named[1]}"


def unread(mesh, bodies: list, joint=None, held: tuple = ()) -> Unreadable:
    """The nodes whose stress is a corner's or the edge's of what bears on them or holds them (the faces
    `held`), and why."""
    n = len(mesh.points)
    whose = np.zeros(n, int)
    whose[mesh.tets] = mesh.body[:, None]
    why, reasons = np.full(n, -1), []

    def mark(body, points, words):
        nodes = np.flatnonzero((whose == body) & (why < 0))
        if not len(nodes):
            return
        far, _ = cKDTree(points).query(mesh.points[nodes])
        near = nodes[far <= CORNER * bodies[body].wall]
        if len(near):
            why[near] = len(reasons)
            reasons.append((body, words))

    for i, body in enumerate(bodies):
        for points, faces in body.corners:
            mark(i, points, _words(body, faces))
    for i, face in held:
        ours = mesh.tri_body == i
        fast = ours & (mesh.tri_face == face)
        edge = np.intersect1d(mesh.tris[fast], mesh.tris[ours & ~fast])
        if len(edge):
            mark(i, mesh.points[edge], f"the edge of {bodies[i].faces[face] or bodies[i].name}, held fast")
    for m in joint.model.contacts if joint is not None else ():
        sides = m.on, m.faced
        for tris, other in (sides, sides[::-1]):
            body, against = int(mesh.tri_body[tris[0]]), int(mesh.tri_body[other[0]])
            on = np.unique(mesh.tris[np.unique(tris)])
            if any(m is t for t in joint.threads):  # all of it
                mark(body, mesh.points[on], f"the thread of {bodies[min(body, against, key=lambda b: len(bodies[b].faces))].name}")
                continue
            touching = np.zeros(len(mesh.tris), bool)
            touching[tris] = True
            rest = np.unique(mesh.tris[(mesh.tri_body == body) & ~touching])
            edge = np.intersect1d(on, rest)
            if len(edge):
                mark(body, mesh.points[edge], f"the edge of {bodies[against].name}'s bearing on it")
    return Unreadable(why, reasons)


@dataclass(frozen=True)
class Peak:
    """The highest von Mises stress in one body: `reading`, on what `face` (its name, or "" inside it) and, for one that
    is unresolved, at which corner."""

    body: int
    reading: Reading
    face: str = ""


def _face_at(mesh, body, i: int, node: int) -> str:
    on = np.flatnonzero((mesh.tris == node).any(axis=1) & (mesh.tri_body == i))
    return next((body.faces[f] for f in mesh.tri_face[on] if body.faces[f]), "")


def highest(mesh, bodies: list, stress: np.ndarray, apart: Unreadable, unit: str = "MPa") -> tuple:
    """`(peaks, corners)`: each body's highest stress away from what cannot be read, and the highest at each corner or
    edge that cannot, `stress` von Mises at the nodes (or another value there, in `unit`)."""
    peaks, corners = [], []
    for i, body in enumerate(bodies):
        nodes = np.unique(mesh.tets[mesh.body == i])
        nodes = nodes[apart.clear[nodes]]
        k = int(nodes[stress[nodes].argmax()])
        peaks.append(Peak(i, Reading(float(stress[k]), unit, tuple(map(float, mesh.points[k]))), _face_at(mesh, body, i, k)))
    for r, (i, words) in enumerate(apart.reasons):
        nodes = np.flatnonzero(apart.why == r)
        k = int(nodes[stress[nodes].argmax()])
        corners.append(Peak(i, Reading(float(stress[k]), unit, tuple(map(float, mesh.points[k])), None, False, words)))
    return peaks, corners


def settled(coarse: list, fine: list) -> list:
    """The finer mesh's peaks, each with the band its move from the coarser one gives it."""
    out = []
    for a, b in zip(coarse, fine):
        was, now = a.reading.value, b.reading.value
        moved = abs(now - was)
        ok = moved <= SETTLED * max(now, 1e-9)
        unit = b.reading.unit
        why = "" if ok else f"{was:.3g}{unit} on one mesh and {now:.3g}{unit} on a finer one"
        out.append(Peak(b.body, Reading(now, unit, b.reading.at, (now - moved, now + moved), ok, why), b.face))
    return out


def hot(mesh, bodies: list, stresses: list, apart: Unreadable) -> list:
    """For each body, the points `(x, y, z, size)` to mesh finer: round its highest stress in each state (`stresses`, von
    Mises at the nodes)."""
    volume = mesh.integrals[1].sum(axis=1)
    edge = (volume * 6 * np.sqrt(2)) ** (1 / 3)
    out = []
    for i in range(len(bodies)):
        tets = np.flatnonzero(mesh.body == i)
        at_tet = [np.where(apart.clear[mesh.tets[tets]], s[mesh.tets[tets]], 0.0).max(axis=1) for s in stresses]
        wanted = tets[np.any([s > HOT * s.max() for s in at_tet], axis=0)]
        middle = mesh.points[mesh.tets[wanted, :4]].mean(axis=1)
        out.append(tuple((*map(float, p), float(h) / FINER) for p, h in zip(middle, edge[wanted])))
    return out


__all__ = ["MORE", "Peak", "Unreadable", "highest", "hot", "settled", "unread"]

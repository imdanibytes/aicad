"""Which thin curved wall a body buckles in, if any (`dented`), read off the shape it buckles into: what part of that shape
is a round wall leaving its own round, how thick a plain wall would be as stiff (`knockdown.RoundWall`), and how the load presses
it.

A column's sections keep their shape as it bends away, however thin its wall: what each section moves as one is taken off
first, so a slender tube is told from one that dents. A curved wall that is no round cylinder (a cone, a dome, a free
form) is told of, with no factor: the published ones are of cylinders."""
from dataclasses import dataclass

import numpy as np
from OCP.BRepAdaptor import BRepAdaptor_Surface
from OCP.BRepLProp import BRepLProp_SLProps
from OCP.GeomAbs import GeomAbs_Cylinder, GeomAbs_Plane

from aicad.analysis import elements as el
from aicad.kernel.faces import faces_of
from aicad.kits.solid.knockdown import THINNEST, RoundWall

SHARE = 0.1  # of all that moves: a curved wall that moves less is not what buckles
THIN = 10.0  # its radius over its thickness: a thicker wall is no shell
CURVED = 10.0  # its width squared over radius and thickness: a wall less curved buckles as a flat plate, which dents do not weaken
LINES = 1500  # places a wall is read at each way, at most
OPEN = np.pi / 4  # a wall that leaves more of the circle than this out is a piece of one


@dataclass(eq=False)
class _Round:
    """Faces of body `body` round one line: its unit `way` through `at`, `r` that of the largest, and their numbers."""

    body: int
    at: np.ndarray
    way: np.ndarray
    r: float
    faces: list

    def places(self, points: np.ndarray) -> tuple:
        """`(angle, height, radius)` of `points`, and the unit ways out and round there."""
        off = points - self.at
        z = off @ self.way
        out = off - z[..., None] * self.way
        rho = np.linalg.norm(out, axis=-1)
        out = out / np.maximum(rho, 1e-300)[..., None]
        side = np.cross(self.way, np.eye(3)[np.abs(self.way).argmin()])
        side /= np.linalg.norm(side)
        turn = np.arctan2(out @ np.cross(self.way, side), out @ side) % (2 * np.pi)
        return turn, z, rho, out, np.cross(self.way, out)


def _curved(bodies: list, areas: list) -> tuple:
    """`(rounds, others)`: the round faces of `bodies` by the line they are round, and every other face that is not flat, as
    `(body, face, its least radius)`; `areas` each body's faces' meshed areas."""
    rounds, others = [], []
    for i, body in enumerate(bodies):
        faces = faces_of(body.shape)
        for k in np.argsort(areas[i])[::-1]:
            surface = BRepAdaptor_Surface(faces[k])
            if surface.GetType() == GeomAbs_Plane or not areas[i][k]:
                continue
            if surface.GetType() == GeomAbs_Cylinder:
                line, r = surface.Cylinder().Axis(), surface.Cylinder().Radius()
                p, d = line.Location(), line.Direction()
                at, way = np.array([p.X(), p.Y(), p.Z()]), np.array([d.X(), d.Y(), d.Z()])
                one = next((g for g in rounds if g.body == i and np.linalg.norm(np.cross(g.way, way)) < 1e-6
                            and np.linalg.norm(np.cross(at - g.at, g.way)) < 1e-3 * g.r), None)
                if one is None:
                    rounds.append(_Round(i, at, way, r, [int(k)]))
                else:
                    one.faces.append(int(k))
                continue
            u, v = ((a + b) / 2 for a, b in ((surface.FirstUParameter(), surface.LastUParameter()),
                                            (surface.FirstVParameter(), surface.LastVParameter())))
            bend = BRepLProp_SLProps(surface, u, v, 2, 1e-9)
            most = max(abs(bend.MaxCurvature()), abs(bend.MinCurvature())) if bend.IsCurvatureDefined() else 0.0
            if most > 0:
                others.append((i, int(k), 1 / most))
    return rounds, others


def _dents(points: np.ndarray, moves: np.ndarray, weight: np.ndarray, piece: np.ndarray) -> float:
    """What is left of `moves` (n, 3), squared and weighed, once every piece's own movement as one is taken off."""
    order = np.argsort(piece, kind="stable")
    left = 0.0
    for at in np.split(order, np.flatnonzero(np.diff(piece[order])) + 1):
        off = points[at] - points[at].mean(axis=0)
        ways = np.zeros((len(at), 3, 6))
        ways[:, range(3), range(3)] = 1
        ways[:, 0, 4], ways[:, 0, 5], ways[:, 1, 3] = off[:, 2], -off[:, 1], -off[:, 2]
        ways[:, 1, 5], ways[:, 2, 3], ways[:, 2, 4] = off[:, 0], off[:, 1], -off[:, 0]
        root = np.repeat(np.sqrt(weight[at]), 3)
        ways, u = ways.reshape(-1, 6) * root[:, None], moves[at].ravel() * root
        left += float(((u - ways @ np.linalg.lstsq(ways, u, rcond=1e-9)[0]) ** 2).sum())
    return left


def _lines(at: np.ndarray, lo: float, hi: float, off: float) -> np.ndarray:
    """The ends of the strips a wall is read in between `lo` and `hi`: where the mesh has its points, or evenly where
    those are too many."""
    at = np.sort(at[(at > lo + off) & (at < hi - off)])
    at = at[np.append(True, np.diff(at) > off)] if len(at) else at
    return np.concatenate([[lo], at, [hi]]) if len(at) < LINES else np.linspace(lo, hi, LINES + 1)


def _wall(one: _Round, mesh, tris: np.ndarray, own: np.ndarray, moves: np.ndarray) -> RoundWall:
    """The round wall `one`: the metal along every line out from its middle, from the body's boundary `tris` (those of its round
    faces `own`), and how stiff strips of it are, each way, one after another. Where it moves most counts most."""
    corners = mesh.points[tris[:, :3]]
    turn, z, rho, out, _ = one.places(corners)
    every = np.sort(one.places(mesh.points[np.unique(tris[own])])[0])
    gaps = np.append(np.diff(every), every[0] + 2 * np.pi - every[-1])
    whole = gaps.max() < OPEN
    start = 0.0 if whole else every[(gaps.argmax() + 1) % len(every)] - 1e-9
    turn = (turn - start) % (2 * np.pi)
    turn = np.where((np.ptp(turn, axis=1) > np.pi)[:, None] & (turn < np.pi), turn + 2 * np.pi, turn)
    across, up, x = turn * one.r, z, rho - one.r
    off = 1e-6 * one.r
    sides = (_lines(across.ravel() % (2 * np.pi * one.r), 0.0, 2 * np.pi * one.r if whole else across[own].max(), off),
             _lines(up.ravel(), up[own].min(), up[own].max(), off))
    middle = [(s[1:] + s[:-1]) / 2 for s in sides]
    width = [np.diff(s) for s in sides]
    metal, moved = np.zeros((3, len(middle[0]), len(middle[1]))), np.zeros((len(middle[0]), len(middle[1])))
    outward = np.einsum("tci,tci->tc", moves[tris[:, :3]], out)
    for shift in (0.0, -2 * np.pi * one.r):
        flat = np.stack([across + shift, up], axis=-1)
        a, b = flat[:, 1] - flat[:, 0], flat[:, 2] - flat[:, 0]
        size = a[:, 0] * b[:, 1] - a[:, 1] * b[:, 0]
        first = [np.searchsorted(middle[k], flat[..., k].min(axis=1)) for k in range(2)]
        last = [np.searchsorted(middle[k], flat[..., k].max(axis=1)) for k in range(2)]
        for t in np.flatnonzero((last[0] > first[0]) & (last[1] > first[1]) & (np.abs(size) > off ** 2)):
            box = slice(first[0][t], last[0][t]), slice(first[1][t], last[1][t])
            p, q = middle[0][box[0]][:, None] - flat[t, 0, 0], middle[1][box[1]][None] - flat[t, 0, 1]
            i, j = (p * b[t, 1] - q * b[t, 0]) / size[t], (q * a[t, 0] - p * a[t, 1]) / size[t]
            within = (i >= 0) & (j >= 0) & (i + j < 1)
            here = (1 - i - j) * x[t, 0] + i * x[t, 1] + j * x[t, 2]
            sign = np.sign(size[t]) * within
            for power in range(3):
                metal[power][box] += sign * here ** (power + 1) / (power + 1)
            if own[t]:
                at = (1 - i - j) * outward[t, 0] + i * outward[t, 1] + j * outward[t, 2]
                moved[box] = np.where(within, np.maximum(moved[box], at ** 2), moved[box])
    bends = 1.0
    for k in range(2):  # strips along the wall, then round it: metal side by side in each, one strip after the next
        area, first, second = (np.average(m, axis=1 - k, weights=width[1 - k]) for m in metal)
        weight = width[k] * (moved @ width[1] if k == 0 else width[0] @ moved)
        there = area > 1e-9 * area.max()
        stiff = second[there] - first[there] ** 2 / area[there]
        bends *= (weight[there] / area[there]).sum() / (weight[there] / stiff).sum()
    weight = moved * np.outer(*width)
    return RoundWall(one.r, float(12 ** 0.5 * bends ** 0.25), float((metal[0] * weight).sum() / weight.sum()))


def _pressed(one: _Round, mesh, stress: np.ndarray, moves: np.ndarray) -> tuple:
    """The shares of the work the load's `stress` does as the wall buckles, along it, round it and shearing it."""
    mine = np.flatnonzero(mesh.body == one.body)
    slopes, size = (part[mine] for part in mesh.integrals)
    tets = mesh.tets[mine]
    at = np.einsum("qa,mai->mqi", el.shape(el.TET4[0]), mesh.points[tets], optimize=True)
    side = one.places(at)[4]
    leans = np.einsum("mqai,mak->mqki", slopes, moves[tets], optimize=True)
    s = el.tensor(stress[mine])
    up, across = leans @ one.way, np.einsum("mqki,mqi->mqk", leans, side)
    pull = np.einsum("mqij,j->mqi", s, one.way)
    along = (size * (pull @ one.way) * (up ** 2).sum(axis=-1)).sum()
    hoop = (size * np.einsum("mqi,mqij,mqj->mq", side, s, side, optimize=True) * (across ** 2).sum(axis=-1)).sum()
    shear = 2 * (size * (pull * side).sum(axis=-1) * (up * across).sum(axis=-1)).sum()
    total = along + hoop + shear
    return (along / total, hoop / total, shear / total) if total < 0 else (1.0, 0.0, 0.0)


def dented(bodies: list, mesh, stress: np.ndarray, moves: np.ndarray) -> tuple:
    """`(wall, why)`: the thin round wall that `moves` (n, 3) buckles, under the load's `stress` (m, 4, 6), None where none
    does; and why no published factor covers what buckles, or ""."""
    of = [np.flatnonzero(mesh.tri_body == i) for i in range(len(bodies))]
    size = np.zeros(len(mesh.tris))
    size[:] = el.surface(mesh, mesh.tris)[2].sum(axis=1)
    areas = [np.bincount(mesh.tri_face[t], size[t], minlength=len(faces_of(b.shape))) for t, b in zip(of, bodies)]
    whole = float((size * (moves[mesh.tris] ** 2).sum(axis=2).mean(axis=1)).sum())
    rounds, others = _curved(bodies, areas)

    def nodes(body, faces) -> tuple:
        mine = of[body][np.isin(mesh.tri_face[of[body]], faces)]
        at, back = np.unique(mesh.tris[mine], return_inverse=True)
        return at, np.bincount(back.ravel(), np.repeat(size[mine] / 6, 6))

    walls = []
    for one in rounds:
        thick = bodies[one.body].wall
        at, weight = nodes(one.body, one.faces)
        turn, z, *_ = one.places(mesh.points[at])
        if one.r < THIN * thick or (np.ptp(turn) * one.r) ** 2 < CURVED * one.r * thick:
            continue
        section = (z - z.min()) // max((one.r * thick) ** 0.5, np.ptp(z) / 200)
        share = _dents(mesh.points[at], moves[at], weight, section) / whole
        if share > SHARE:
            walls.append((share, one))
    why, most = "", SHARE
    for body, face, r in others:
        thick = bodies[body].wall
        at, weight = nodes(body, [face])
        points = mesh.points[at]
        wide = np.linalg.norm(np.ptp(points, axis=0))
        if r < THIN * thick or wide ** 2 < CURVED * r * thick:
            continue
        piece = np.unique((points - points.min(axis=0)) // r, axis=0, return_inverse=True)[1].ravel()
        share = _dents(points, moves[at], weight, piece) / whole
        if share > most:
            why, most = f"{bodies[body].faces[face] or 'a face'} of {bodies[body].name}, a thin curved wall that is no round cylinder", share
    if not walls:
        return None, why
    _, one = max(walls, key=lambda w: w[0])
    own = np.isin(mesh.tri_face[of[one.body]], one.faces)
    got = _wall(one, mesh, mesh.tris[of[one.body]], own, moves)
    along, hoop, shear = _pressed(one, mesh, stress, moves)
    got = RoundWall(got.r, got.t, got.metal, along, hoop, shear)
    if got.r > THINNEST * got.t:
        why = why or f"a round wall {got.r / got.t:.0f} times thinner than its radius, thinner than any tested"
    return (got if got.r > THIN * got.metal else None), why


__all__ = ["dented"]

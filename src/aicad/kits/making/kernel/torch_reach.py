"""Whether a torch gets to each seam of a weldment, past the parts that are there by then.

A seam is where the boundary of one flat face lies on another. At points along it the torch is tried at every lean of
`LEANS` across the seam and `TRAVELS` along it. It gets in where no point of the parts' surfaces stands within any of
its lengths; the surface points are `STEP` apart, and the torch is read that much fatter, so a way in is never claimed
that isn't there."""
import math
from dataclasses import dataclass

import numpy as np

from aicad.kits.making.kernel.shapes import spread_over

LEANS = (0, -5, 5, -10, 10, -15, 15)  # deg off the seam's bisector: a fillet weld's work angle, typical
TRAVELS = (0, 10, -10, 20, -20, 30, -30)  # deg along the seam: 10 to 20 typical, 30 to get into a corner
STEP = 2.0  # mm
PITCH = 5.0  # mm along a seam
MEETS = 0.1  # mm: two faces this near touch


@dataclass
class WeldSeam:
    """`points` along a fillet, each with the way `along` it; `out`, the bisector the torch comes in on."""

    points: np.ndarray
    along: np.ndarray
    out: np.ndarray


def _boundary(tris) -> np.ndarray:
    """The edges of a triangulated face that only one of its triangles has."""
    seen: dict = {}
    for t in tris:
        for a, b in ((t[0], t[1]), (t[1], t[2]), (t[2], t[0])):
            key = tuple(sorted((tuple(np.round(a, 5)), tuple(np.round(b, 5)))))
            seen.setdefault(key, []).append((a, b))
    return np.array([v[0] for v in seen.values() if len(v) == 1])


def _on_face(points, tris) -> np.ndarray:
    """Which `points` lie on the flat triangles `tris`, within `MEETS`."""
    out = np.zeros(len(points), bool)
    for a, b, c in tris:
        n = np.cross(b - a, c - a)
        area = np.linalg.norm(n)
        if area < 1e-9:
            continue
        n = n / area
        rel = points - a
        near = np.abs(rel @ n) <= MEETS
        u = np.cross(rel, c - a) @ n / area
        v = np.cross(b - a, rel) @ n / area
        slack = MEETS / math.sqrt(area)
        out |= near & (u >= -slack) & (v >= -slack) & (u + v <= 1 + slack)
    return out


def seam_of(piece, normals, a: int, b: int) -> WeldSeam | None:
    """The seam between faces `a` and `b`, None: they don't meet at an inside corner."""
    na, nb = normals[a], normals[b]
    if na @ nb > 0.94:  # 20deg: no corner to fill
        return None
    points, along = [], []
    for one, other in ((a, b), (b, a)):
        for p, q in _boundary(piece.tris[piece.on == one]):
            length = np.linalg.norm(q - p)
            if length < 1e-6:
                continue
            n = max(int(math.ceil(length / PITCH)), 1)
            t = (np.arange(n) + 0.5) / n
            at = p + t[:, None] * (q - p)
            ok = _on_face(at, piece.tris[piece.on == other])
            points.append(at[ok])
            along.append(np.repeat(((q - p) / length)[None], int(ok.sum()), axis=0))
        if sum(map(len, points)):
            break
    if not sum(map(len, points)):
        return None
    out = na + nb
    return WeldSeam(np.concatenate(points), np.concatenate(along), out / np.linalg.norm(out))


def _turned(v, axis, deg: float) -> np.ndarray:
    a = math.radians(deg)
    return v * math.cos(a) + np.cross(axis, v) * math.sin(a) + axis * (axis @ v) * (1 - math.cos(a))


def cloud(piece, bodies) -> tuple:
    """`(points, the body each is on)` over the surfaces of `bodies`."""
    mine = np.isin(piece.owner[piece.on], list(bodies))
    points, which = spread_over(piece.tris[mine], STEP)
    return points, piece.owner[piece.on[mine]][which]


def blocked(torch, seam: WeldSeam, points, owners) -> list:
    """`[(where, the bodies in the way)]`: each point of the seam the torch can't get to, and what stands in the way of
    the lean that comes nearest."""
    far = torch.body()[-1][2]
    fat = STEP * math.sqrt(2) / 2
    out = []
    for p, t in zip(seam.points, seam.along):
        rel = points - p
        near = np.einsum("ij,ij->i", rel, rel) <= (far + torch.grip) ** 2
        rel, who = rel[near], owners[near]
        best = None
        for travel in TRAVELS:
            for lean in LEANS:
                d = _turned(_turned(seam.out, t, lean), np.cross(t, seam.out), travel)
                s = rel @ d
                off2 = np.einsum("ij,ij->i", rel, rel) - s * s
                hit = np.zeros(len(s), bool)
                for r, z0, z1 in torch.body():
                    hit |= (s >= z0 - fat) & (s <= z1 + fat) & (off2 <= (r + fat) ** 2)
                n = int(hit.sum())
                if best is None or n < best[0]:
                    best = (n, hit)
                if n == 0:
                    break
            if best[0] == 0:
                break
        if best[0]:
            out.append((p, sorted(set(who[best[1]].tolist()))))
    return out

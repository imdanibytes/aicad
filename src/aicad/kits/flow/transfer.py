"""Carrying values between two meshes that meet at a surface and share no point (`Attachment`), and moving a fluid's mesh
with the parts in it (`follow`).

**One matrix does both ways.** Each place on the fluid's side (a point, or a point standing for a piece of a face) is
found on the nearest face of the part's surface, and the part's shape functions there say what share of each of the part's
points it has: a row of H, adding to 1. A movement or a temperature goes to the fluid as H·v, so a uniform one stays
uniform. A force or a heat flow goes to the part as Hᵀ·f, so its sum is the same on both sides, and so is its moment
about any axis (as far as the two surfaces are the same surface: `Attachment.gap` is the most they are apart). The work a
force does on a movement is then the same whichever side counts it, which a loop of the two needs to settle on the right
answer.

Pure Python and numpy: never imports OCP or `aicad.kernel`."""
from dataclasses import dataclass

import numpy as np
from scipy.sparse import coo_matrix, csr_matrix, diags
from scipy.sparse.linalg import cg, splu
from scipy.spatial import cKDTree

from aicad.analysis.facets import AnalysisError
from aicad.analysis.field_mesh import FieldMesh
from aicad.kits.flow.mesh_geometry import SIDES, corners

NEAR = 12  # the faces looked at for each place: those whose centres are nearest
SURE = 1.5  # times the bend read off a triangle's own middles: the next one's may be a little more
DIRECT = 60000  # the free points up to which the fluid mesh's movement is solved by factoring


@dataclass(frozen=True, eq=False)
class Attachment:
    """`matrix` H (places, the part's points), `shares` how much of each place is on each of the part's surface faces
    (places, faces), and how far `away` from that surface each place is, mm."""

    matrix: csr_matrix
    shares: csr_matrix
    away: np.ndarray

    @property
    def gap(self) -> float:
        """The most any place is away, mm."""
        return float(self.away.max(initial=0.0))

    def out(self, values: np.ndarray) -> np.ndarray:
        """The part's point `values` (a movement, a temperature) at the places."""
        return self.matrix @ values

    def back(self, amounts: np.ndarray) -> np.ndarray:
        """The places' `amounts` (forces, heat flows) on the part's points, their sum kept."""
        return self.matrix.T @ amounts

    def by_face(self, amounts: np.ndarray) -> np.ndarray:
        """The places' `amounts` summed on each of the part's surface faces."""
        return self.shares.T @ amounts


def _on_triangles(p, a, b, c) -> tuple:
    """`(weights, distance)` of the nearest point to each `p` on each triangle a b c, all (n, 3)."""
    ab, ac, ap = b - a, c - a, p - a

    def dot(x, y):
        return np.einsum("ij,ij->i", x, y)
    d00, d01, d11, d20, d21 = dot(ab, ab), dot(ab, ac), dot(ac, ac), dot(ap, ab), dot(ap, ac)
    det = d00 * d11 - d01 * d01
    v, w = (d11 * d20 - d01 * d21) / det, (d00 * d21 - d01 * d20) / det
    best = np.column_stack([1 - v - w, v, w])
    far = np.where((best >= 0).all(axis=1), 0.0, np.inf)
    # outside the triangle, the nearest point is on one of its edges
    for i, j, s, e in ((0, 1, a, b), (1, 2, b, c), (2, 0, c, a)):
        run = e - s
        t = np.clip(dot(p - s, run) / dot(run, run), 0, 1)
        off = np.linalg.norm(p - s - t[:, None] * run, axis=1)
        closer = off < np.where(far == 0.0, -1.0, far)
        far[closer] = off[closer]
        row = np.zeros((len(p), 3))
        row[np.arange(len(p)), i], row[np.arange(len(p)), j] = 1 - t, t
        best[closer] = row[closer]
    away = np.linalg.norm(p - best[:, :1] * a - best[:, 1:2] * b - best[:, 2:] * c, axis=1)
    return best, away


def _nearest(places: np.ndarray, a, b, c) -> tuple:
    """`(distance, shares, triangle)` of the triangle nearest to each place. The one whose middle is nearest need not be
    it (a long triangle's middle is far from most of it), so triangles are looked through by size, each size as far out
    as one of it could still be nearer than the best found."""
    middle = (a + b + c) / 3
    reach = np.max([np.linalg.norm(p - middle, axis=1) for p in (a, b, c)], axis=0)
    best, share, at = np.full(len(places), np.inf), np.zeros((len(places), 3)), np.zeros(len(places), int)
    sizes = np.floor(np.log2(np.maximum(reach, 1e-12)))
    for size in np.unique(sizes):
        these = np.flatnonzero(sizes == size)
        tree, far = cKDTree(middle[these]), reach[these].max()
        left, seen, k = np.arange(len(places)), 0, min(NEAR, len(these))
        while len(left):
            gap, near = (x.reshape(len(left), k) for x in tree.query(places[left], k=k))
            for j in range(seen, k):
                t = these[near[:, j]]
                w, d = _on_triangles(places[left], a[t], b[t], c[t])
                better = d < best[left]
                best[left[better]], share[left[better]], at[left[better]] = d[better], w[better], t[better]
            left = left[gap[:, -1] < best[left] + far]
            seen, k = k, min(4 * k, len(these))
            if seen == k:
                break
    return best, share, at


def bulges(points: np.ndarray, triangles: np.ndarray) -> tuple:
    """`(off, bend)` of each triangle of second order: how far the true surface stands off it where it is drawn flat (mm),
    and the most that surface bends, 1/mm (an edge L long stands L²·bend/8 off), each the most of it and those it shares
    a corner with: by a round face's rim, the nearest triangle may be the flat face's beside it. None on flat ones."""
    off, bend = np.zeros(len(triangles)), np.zeros(len(triangles))
    for i, j, m in ((0, 1, 3), (1, 2, 4), (2, 0, 5)) if triangles.shape[1] == 6 else ():
        a, b = points[triangles[:, i]], points[triangles[:, j]]
        out = np.linalg.norm(points[triangles[:, m]] - (a + b) / 2, axis=1)
        off, bend = np.maximum(off, out), np.maximum(bend, 8 * out / np.linalg.norm(b - a, axis=1) ** 2)
    most = np.zeros((2, len(points)))
    for i in range(3):
        np.maximum.at(most[0], triangles[:, i], off)
        np.maximum.at(most[1], triangles[:, i], bend)
    return tuple(SURE * most[:, triangles[:, :3]].max(axis=2))


def attach(places: np.ndarray, points: np.ndarray, triangles: np.ndarray, *, within: float, spans=0.0) -> Attachment:
    """`places` (n, 3) on the surface `triangles` ((m, 3), or (m, 6) of second order) over `points`; refused where a
    place is further than `within` mm from it: the two are not one surface. Both are compared as flat triangles, so on a
    round face each may stand off the true one, and off the other, by as much as it bends over an edge: over the
    triangle's own, and over `spans` (mm), the longest edge of the flat face each place is on (0: it is on the true surface)."""
    flat = triangles[:, :3]
    a, b, c = (points[flat[:, i]] for i in range(3))
    best, share, at = _nearest(places, a, b, c)
    off, bend = bulges(points, triangles)
    over = best - (within + off[at] + bend[at] * np.square(spans) / 8)
    if over.max(initial=0.0) > 0:
        i = int(np.argmax(over))
        raise AnalysisError(f"the two meshes are not of one surface: the place at "
                            f"{', '.join(f'{x:.3g}' for x in places[i])} is {best[i]:.3g}mm from it (at most "
                            f"{best[i] - over[i]:.2g}mm)")
    if triangles.shape[1] == 6:
        x, y, z = share.T
        share = np.column_stack([x * (2 * x - 1), y * (2 * y - 1), z * (2 * z - 1), 4 * x * y, 4 * y * z, 4 * z * x])
    nodes = triangles[at]
    rows = np.repeat(np.arange(len(places)), nodes.shape[1])
    on = csr_matrix((np.ones(len(places)), (np.arange(len(places)), at)), shape=(len(places), len(triangles)))
    return Attachment(csr_matrix((share.ravel(), (rows, nodes.ravel())), shape=(len(places), len(points))), on, best)


def longest(points: np.ndarray, triangles: np.ndarray) -> np.ndarray:
    """Each triangle's longest edge, mm."""
    return np.max([np.linalg.norm(points[triangles[:, i]] - points[triangles[:, (i + 1) % 3]], axis=1) for i in range(3)], axis=0)


SPLIT = 4  # each side of a fluid's face, cut into this many: 16 places a triangle


def attach_faces(mesh: FieldMesh, patch: str, points: np.ndarray, triangles: np.ndarray, *, within: float) -> Attachment:
    """Each face of the fluid's `patch` as one place, spread evenly over the part's surface it covers. One spot a face
    would do for the sum alone: where the two meshes are about as fine, it puts one face's heat on a single point of
    the part and none on the next."""
    faces = mesh.patches[patch]
    p = mesh.points
    halves = [faces[:, :3]] if faces.shape[1] == 3 else [faces[:, [0, 1, 2]], faces[:, [0, 2, 3]]]
    spots = np.array([((i + s) / SPLIT, (j + s) / SPLIT) for s, top in ((1 / 3, 0), (2 / 3, 1))
                      for i in range(SPLIT) for j in range(SPLIT - i - top)])
    places, owner, size = [], [], []
    for h in halves:
        a, u, v = p[h[:, 0]], p[h[:, 1]] - p[h[:, 0]], p[h[:, 2]] - p[h[:, 0]]
        places.append((a[:, None] + spots[:, :1] * u[:, None] + spots[:, 1:] * v[:, None]).reshape(-1, 3))
        owner.append(np.repeat(np.arange(len(h)), len(spots)))
        size.append(np.repeat(np.linalg.norm(np.cross(u, v), axis=1), len(spots)))
    owner, size = np.concatenate(owner), np.concatenate(size)
    fine = attach(np.concatenate(places), points, triangles, within=within,
                  spans=np.concatenate([np.repeat(longest(p, h), len(spots)) for h in halves]))
    mean = csr_matrix((size / np.bincount(owner, size)[owner], (owner, np.arange(len(owner)))))
    away = np.zeros(len(faces))
    np.maximum.at(away, owner, fine.away)
    return Attachment((mean @ fine.matrix).tocsr(), (mean @ fine.shares).tocsr(), away)


def edges(mesh: FieldMesh) -> np.ndarray:
    """Each edge of the mesh's cells once, (n, 2)."""
    out = []
    for kind, nodes in mesh.cells.items():
        pairs = {tuple(sorted((s[i], s[(i + 1) % len(s)]))) for s in SIDES[kind] for i in range(len(s))}
        out.append(nodes[:, sorted(pairs)].reshape(-1, 2))
    return np.unique(np.sort(np.concatenate(out), axis=1), axis=0)


class MeshFollower:
    """A fluid's mesh that follows its boundary: its points as a net of springs, each as stiff as its edge is short
    (1/length², so the thin cells at a wall move with it and the large ones far off give way). `flat` patches slide in
    their own plane; the points on every other patch go where they are told."""

    def __init__(self, mesh: FieldMesh, flat: tuple = ()):
        e = edges(mesh)
        length = np.linalg.norm(mesh.points[e[:, 0]] - mesh.points[e[:, 1]], axis=1)
        n = len(mesh.points)
        k = 1 / length ** 2
        pairs = coo_matrix((np.r_[k, k], (np.r_[e[:, 0], e[:, 1]], np.r_[e[:, 1], e[:, 0]])), shape=(n, n)).tocsr()
        self.net = (diags(np.asarray(pairs.sum(axis=1)).ravel()) - pairs).tocsr()
        held = np.zeros(n, bool)
        for name, faces in mesh.patches.items():
            if name not in flat:
                held[np.unique(corners(faces))] = True
        self.held, self.free = held, np.flatnonzero(~held)
        inner = self.net[self.free][:, self.free]
        self.solve = splu(inner.tocsc()).solve if len(self.free) <= DIRECT else self._by_steps(inner)

    @staticmethod
    def _by_steps(inner):
        ease = diags(1 / inner.diagonal())

        def solve(b):
            return np.column_stack([cg(inner, b[:, i], M=ease, rtol=1e-8, maxiter=5000)[0] for i in range(b.shape[1])])
        return solve

    def follow(self, moves: np.ndarray) -> np.ndarray:
        """Every point's movement (n, 3), those on the boundary as `moves` says."""
        out = np.where(self.held[:, None], moves, 0.0)
        if len(self.free) and np.abs(out).max(initial=0.0) > 0:
            out[self.free] = self.solve(-(self.net[self.free] @ out))
        return out

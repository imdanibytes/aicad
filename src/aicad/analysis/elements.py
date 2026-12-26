"""Ten-node tetrahedra in numpy: the shape functions, the element integrals and their assembly. A `TetMesh` is arrays only:
its points, its tets (each its four corners, then the middles of edges 01, 12, 20, 03, 13, 23,
VTK's order), its boundary triangles
(three corners, then the middles of edges 01, 12, 20) with the number of the body face each lies on, and the body each
tet belongs to. Stresses are (xx, yy, zz, xy, yz, zx), shear strains the engineering ones (twice the tensor's).

Units: N, mm, MPa; a density in tonne/mm³, so a force is N and a frequency Hz. Pure numpy and scipy."""
from dataclasses import dataclass, replace
from functools import cached_property

import numpy as np
import scipy.sparse as sp

EDGES = ((0, 1), (1, 2), (2, 0), (0, 3), (1, 3), (2, 3))
TRI_EDGES = ((0, 1), (1, 2), (2, 0))
CHUNK = 20000  # elements integrated at once: 20,000 tets' matrices are 144MB


class NotSolved(RuntimeError):
    """What was asked has no answer here, or the solver stopped short of its tolerance."""


@dataclass(frozen=True)
class Sizing:
    """How fine a mesh one reader of it needs. `size` (mm) the largest element, or `walls` the same in the body's mean wall
    thicknesses; `grading` how fast they grow (0 to 1); `curvature` elements a curve's radius; `per_edge` the least elements
    along an edge; `near` elements across a narrow place (0: not asked); `points` `(x, y, z, size)` where it is to be finer;
    `gridded` the largest block, in mean wall thicknesses, of a regular grid, in place of all the rest, for a body too thin
    and wide to mesh freely whose faces allow one (`gridded.gridded`; 0: not asked); `drawn` meshed from its drawn skin at
    once (`mesher._by_its_skin`): far fewer elements on a body full of small faces, for how it moves and not for its stress
    at them."""

    size: float = np.inf
    walls: float = np.inf
    grading: float = 0.3
    curvature: float = 2.0
    per_edge: float = 1.0
    near: float = 0.0
    points: tuple = ()
    gridded: float = 0.0
    drawn: bool = False

    def on(self, wall: float) -> "Sizing":
        """The same with its largest element in mm alone, on a body of mean thickness `wall`."""
        return replace(self, size=min(self.size, self.walls * wall), walls=np.inf)

    def finer(self, points: tuple = (), share: float = 1.0) -> "Sizing":
        """The same, finer at `points` too, its largest element `share` of this one's."""
        return replace(self, size=self.size * share, walls=self.walls * share, points=(*self.points, *points),
                       gridded=self.gridded * share)


def finest(asked) -> Sizing:
    """The mesh that serves every reader of `asked` (`Sizing`s): the finest of each thing any of them asks."""
    asked = sorted(set(asked), key=repr)
    return Sizing(size=min(a.size for a in asked), walls=min(a.walls for a in asked),
                  grading=min(a.grading for a in asked), curvature=max(a.curvature for a in asked),
                  per_edge=max(a.per_edge for a in asked), near=max(a.near for a in asked),
                  points=tuple(dict.fromkeys(p for a in asked for p in a.points)),
                  gridded=min(a.gridded for a in asked), drawn=all(a.drawn for a in asked))


@dataclass(eq=False)
class TetMesh:
    """`points` (n, 3); `tets` (m, 10); `tris` (k, 6), wound so their normal points out of the body; `tri_face` (k,)
    the body face each triangle lies on; `body` (m,) the body each tet is in; `tri_body` (k,)."""

    points: np.ndarray
    tets: np.ndarray
    tris: np.ndarray
    tri_face: np.ndarray
    body: np.ndarray
    tri_body: np.ndarray

    @cached_property
    def integrals(self) -> tuple:
        """`(dN, w)` at each tet's four Gauss points: the shape functions' gradients (m, 4, 10, 3) and the volume each
        point stands for (m, 4)."""
        return gradients(self.points[self.tets], TET4[0], TET4[1])

    @cached_property
    def pattern(self) -> tuple:
        """The node pairs the tets couple, as a CSR pattern: `(indptr, indices, slot)`, `slot` (m, 100) where each
        tet's pair adds."""
        n = len(self.points)
        rows = np.repeat(self.tets, 10, axis=1).ravel().astype(np.int64)
        cols = np.tile(self.tets, (1, 10)).ravel().astype(np.int64)
        pairs, slot = np.unique(rows * n + cols, return_inverse=True)
        indptr = np.zeros(n + 1, dtype=np.int64)
        np.add.at(indptr, pairs // n + 1, 1)
        return np.cumsum(indptr), pairs % n, slot.reshape(len(self.tets), 100)

    @cached_property
    def corners(self) -> tuple:
        """`(corner nodes, P)`: the nodes at the tets' corners, and the (n, corners) matrix that carries values at them
        to every node, an edge's middle taking the mean of its two ends."""
        ends = np.unique(self.tets[:, :4])
        place = np.full(len(self.points), -1)
        place[ends] = np.arange(len(ends))
        pairs = self.tets[:, np.array(EDGES)].reshape(-1, 2)
        middles, first = np.unique(self.tets[:, 4:], return_index=True)
        pairs = place[pairs[first]]
        rows = np.concatenate([ends, middles, middles])
        cols = np.concatenate([np.arange(len(ends)), pairs[:, 0], pairs[:, 1]])
        values = np.concatenate([np.ones(len(ends)), np.full(2 * len(middles), 0.5)])
        return ends, sp.csr_matrix((values, (rows, cols)), shape=(len(self.points), len(ends)))

    def on(self, body: int, faces) -> np.ndarray:
        """The numbers of the triangles on `faces` (numbers) of body `body`: a face too small to have one of its own
        carries no load and holds nothing, and is refused (`NotSolved`)."""
        found = np.flatnonzero((self.tri_body == body) & np.isin(self.tri_face, faces))
        if not len(found):
            raise NotSolved(f"face {', '.join(map(str, faces))} is smaller than the elements there: nothing can push on "
                            f"it or hold it")
        return found

    def volume(self) -> float:
        return float(self.integrals[1].sum())


def shape(x: np.ndarray) -> np.ndarray:
    """The ten shape functions at (q, 3) reference points."""
    lam = np.column_stack([1 - x.sum(axis=1), x])
    return np.column_stack([lam * (2 * lam - 1)] + [4 * lam[:, i] * lam[:, j] for i, j in EDGES])


def shape_slopes(x: np.ndarray) -> np.ndarray:
    """Their slopes by the reference coordinates, (q, 10, 3)."""
    lam = np.column_stack([1 - x.sum(axis=1), x])
    d = np.array([[-1.0, -1, -1], [1, 0, 0], [0, 1, 0], [0, 0, 1]])
    out = np.empty((len(x), 10, 3))
    for i in range(4):
        out[:, i] = (4 * lam[:, i] - 1)[:, None] * d[i]
    for k, (i, j) in enumerate(EDGES):
        out[:, 4 + k] = 4 * (lam[:, i][:, None] * d[j] + lam[:, j][:, None] * d[i])
    return out


def _tet_rule4():
    a, b = (5 + 3 * np.sqrt(5)) / 20, (5 - np.sqrt(5)) / 20
    return np.array([[b, b, b], [a, b, b], [b, a, b], [b, b, a]]), np.full(4, 1 / 24)


def _tet_rule_collapsed(n: int = 4):
    """A rule exact to degree 2n - 3 by collapsing a cube's Gauss points: `n`³ points, for the mass matrix."""
    g, w = np.polynomial.legendre.leggauss(n)
    g, w = (g + 1) / 2, w / 2
    a, b, c = (v.ravel() for v in np.meshgrid(g, g, g, indexing="ij"))
    wa, wb, wc = (v.ravel() for v in np.meshgrid(w, w, w, indexing="ij"))
    return np.column_stack([a, b * (1 - a), c * (1 - a) * (1 - b)]), wa * wb * wc * (1 - a) ** 2 * (1 - b)


TET4 = _tet_rule4()
TET64 = _tet_rule_collapsed()


def _tri_rule6():
    a, b, wa, wb = 0.445948490915965, 0.091576213509771, 0.223381589678011, 0.109951743655322
    pts = [(a, a), (1 - 2 * a, a), (a, 1 - 2 * a), (b, b), (1 - 2 * b, b), (b, 1 - 2 * b)]
    return np.array(pts), np.array([wa] * 3 + [wb] * 3) / 2


TRI6 = _tri_rule6()


def tri_shape(x: np.ndarray) -> np.ndarray:
    lam = np.column_stack([1 - x.sum(axis=1), x])
    return np.column_stack([lam * (2 * lam - 1)] + [4 * lam[:, i] * lam[:, j] for i, j in TRI_EDGES])


def tri_slopes(x: np.ndarray) -> np.ndarray:
    lam = np.column_stack([1 - x.sum(axis=1), x])
    d = np.array([[-1.0, -1], [1, 0], [0, 1]])
    out = np.empty((len(x), 6, 2))
    for i in range(3):
        out[:, i] = (4 * lam[:, i] - 1)[:, None] * d[i]
    for k, (i, j) in enumerate(TRI_EDGES):
        out[:, 3 + k] = 4 * (lam[:, i][:, None] * d[j] + lam[:, j][:, None] * d[i])
    return out


def gradients(corners: np.ndarray, at: np.ndarray, weights: np.ndarray) -> tuple:
    """The shape functions' gradients and weighted volumes of elements with nodes `corners` (m, 10, 3), at `at`."""
    slopes = shape_slopes(at)
    jac = np.einsum("mai,qaj->mqij", corners, slopes, optimize=True)
    det = np.linalg.det(jac)
    if not (det > 0).all():
        raise NotSolved(f"{int((det <= 0).any(axis=1).sum())} tets are turned inside out")
    return np.einsum("qaj,mqji->mqai", slopes, np.linalg.inv(jac), optimize=True), det * weights


def strain_matrix(dn: np.ndarray) -> np.ndarray:
    """B (..., 6, 30): the strains of the nodes' displacements (x, y, z of each node in turn)."""
    b = np.zeros((*dn.shape[:-2], 6, 30))
    x, y, z = dn[..., 0], dn[..., 1], dn[..., 2]
    b[..., 0, 0::3], b[..., 1, 1::3], b[..., 2, 2::3] = x, y, z
    b[..., 3, 0::3], b[..., 3, 1::3] = y, x
    b[..., 4, 1::3], b[..., 4, 2::3] = z, y
    b[..., 5, 0::3], b[..., 5, 2::3] = z, x
    return b


def isotropic(e: float, nu: float) -> np.ndarray:
    """The 6 by 6 elastic matrix of a material alike every way."""
    lam, mu = e * nu / ((1 + nu) * (1 - 2 * nu)), e / (2 * (1 + nu))
    c = np.zeros((6, 6))
    c[:3, :3] = lam
    c[range(3), range(3)] += 2 * mu
    c[range(3, 6), range(3, 6)] = mu
    return c


def _assembled(mesh: TetMesh, blocks) -> sp.bsr_matrix:
    """The 3 by 3 block matrix of `blocks(slice)` -> (m, 10, 10, 3, 3), summed over the mesh."""
    indptr, indices, slot = mesh.pattern
    data = np.zeros((len(indices), 9))
    for lo in range(0, len(mesh.tets), CHUNK):
        part = slice(lo, lo + CHUNK)
        got = blocks(part).reshape(-1, 9)
        at = slot[part].ravel()
        for k in range(9):
            data[:, k] += np.bincount(at, got[:, k], minlength=len(indices))
    n = 3 * len(mesh.points)
    return sp.bsr_matrix((data.reshape(-1, 3, 3), indices, indptr), shape=(n, n))


def stiffness(mesh: TetMesh, elastic: np.ndarray) -> sp.bsr_matrix:
    """K, with `elastic` (m, 6, 6) each tet's elastic matrix."""
    dn, w = mesh.integrals

    def blocks(part):
        b = strain_matrix(dn[part])
        cb = np.einsum("mij,mqjk->mqik", elastic[part], b, optimize=True) * w[part][..., None, None]
        ke = np.einsum("mqji,mqjk->mik", b, cb, optimize=True)
        return ke.reshape(-1, 10, 3, 10, 3).transpose(0, 1, 3, 2, 4)
    return _assembled(mesh, blocks)


def _scalar_blocks(values: np.ndarray) -> np.ndarray:
    return values[..., None, None] * np.eye(3)


def mass(mesh: TetMesh, density: np.ndarray) -> sp.bsr_matrix:
    """The consistent mass matrix, `density` (m,) each tet's, in tonne/mm³."""
    n = shape(TET64[0])

    def blocks(part):
        jac = np.einsum("mai,qaj->mqij", mesh.points[mesh.tets[part]], shape_slopes(TET64[0]), optimize=True)
        w = np.linalg.det(jac) * TET64[1] * density[part][:, None]
        return _scalar_blocks(np.einsum("mq,qa,qb->mab", w, n, n, optimize=True))
    return _assembled(mesh, blocks)


def stress_stiffness(mesh: TetMesh, stress: np.ndarray) -> sp.bsr_matrix:
    """The geometric stiffness of the Gauss points' `stress` (m, 4, 6): what a stressed body adds to its stiffness
    against sideways movement (a compression takes away)."""
    dn, w = mesh.integrals

    def blocks(part):
        s = tensor(stress[part])
        return _scalar_blocks(np.einsum("mq,mqai,mqij,mqbj->mab", w[part], dn[part], s, dn[part], optimize=True))
    return _assembled(mesh, blocks)


def tensor(s: np.ndarray) -> np.ndarray:
    """(..., 6) stresses as (..., 3, 3) tensors."""
    xx, yy, zz, xy, yz, xz = np.moveaxis(s, -1, 0)
    return np.stack([np.stack([xx, xy, xz], -1), np.stack([xy, yy, yz], -1), np.stack([xz, yz, zz], -1)], -2)


def strains(mesh: TetMesh, u: np.ndarray) -> np.ndarray:
    """The strains at each tet's Gauss points, (m, 4, 6), of the nodes' displacements `u` (n, 3)."""
    grad = np.einsum("mqai,maj->mqij", mesh.integrals[0], u[mesh.tets], optimize=True)
    return np.stack([grad[..., 0, 0], grad[..., 1, 1], grad[..., 2, 2], grad[..., 0, 1] + grad[..., 1, 0],
                     grad[..., 1, 2] + grad[..., 2, 1], grad[..., 0, 2] + grad[..., 2, 0]], -1)


def scatter(n: int, nodes: np.ndarray, forces: np.ndarray) -> np.ndarray:
    """`forces` (..., 3) summed on their `nodes` (...): (n, 3)."""
    at = nodes.ravel()
    f = forces.reshape(-1, 3)
    return np.column_stack([np.bincount(at, f[:, k], minlength=n) for k in range(3)])


def strain_forces(mesh: TetMesh, stress: np.ndarray) -> np.ndarray:
    """The node forces in balance with Gauss point `stress` (m, 4, 6): ∫Bᵀσ, (n, 3). Of C·ε₀, what a strain the body
    is given (a thermal one) pushes with."""
    dn, w = mesh.integrals
    f = np.einsum("mq,mqai,mqij->maj", w, dn, tensor(stress), optimize=True)
    return scatter(len(mesh.points), mesh.tets, f)


def body_forces(mesh: TetMesh, density: np.ndarray, acceleration) -> np.ndarray:
    """The node forces of a body force density·`acceleration`(points (k, 3)) -> (k, 3) mm/s²."""
    n = shape(TET64[0])
    out = np.zeros((len(mesh.points), 3))
    for lo in range(0, len(mesh.tets), CHUNK):
        part = slice(lo, lo + CHUNK)
        corners = mesh.points[mesh.tets[part]]
        jac = np.einsum("mai,qaj->mqij", corners, shape_slopes(TET64[0]), optimize=True)
        w = np.linalg.det(jac) * TET64[1] * density[part][:, None]
        at = np.einsum("qa,mai->mqi", n, corners, optimize=True)
        a = acceleration(at.reshape(-1, 3)).reshape(at.shape)
        out += scatter(len(mesh.points), mesh.tets[part], np.einsum("mq,qa,mqi->mai", w, n, a, optimize=True))
    return out


def surface(mesh: TetMesh, tris: np.ndarray) -> tuple:
    """`(points, normals, areas)` at the six quadrature points of each triangle `tris` (k, 6): (k, 6, 3) twice, the
    normals of unit length pointing out, and the area each point stands for (k, 6)."""
    corners = mesh.points[tris]
    slopes = np.einsum("kai,qaj->kqij", corners, tri_slopes(TRI6[0]), optimize=True)
    n = np.cross(slopes[..., 0], slopes[..., 1])
    size = np.linalg.norm(n, axis=-1)
    return np.einsum("qa,kai->kqi", tri_shape(TRI6[0]), corners, optimize=True), n / size[..., None], size * TRI6[1]


def surface_forces(mesh: TetMesh, tris: np.ndarray, traction: np.ndarray, areas: np.ndarray) -> np.ndarray:
    """The node forces of a `traction` (k, 6, 3) in MPa at `tris`' quadrature points."""
    return scatter(len(mesh.points), tris,
                   np.einsum("kq,qa,kqi->kai", areas, tri_shape(TRI6[0]), traction, optimize=True))


# the four Gauss points' values carried linearly to the four corners, then to the edges' middles
_AT_GAUSS = np.column_stack([1 - TET4[0].sum(axis=1), TET4[0]])
_TO_CORNERS = np.linalg.inv(_AT_GAUSS)
TO_NODES = np.vstack([_TO_CORNERS, [(_TO_CORNERS[i] + _TO_CORNERS[j]) / 2 for i, j in EDGES]])


def at_nodes(mesh: TetMesh, values: np.ndarray) -> np.ndarray:
    """Gauss point `values` (m, 4, c) carried to the nodes and averaged over the tets that meet there, by volume. No
    node is shared between two bodies, so a joint's two sides keep their own stress."""
    w = np.repeat(mesh.integrals[1].sum(axis=1)[:, None], 10, axis=1).ravel()
    each = np.einsum("aq,mqc->mac", TO_NODES, values, optimize=True).reshape(-1, values.shape[-1])
    at, n = mesh.tets.ravel(), len(mesh.points)
    total = np.maximum(np.bincount(at, w, minlength=n), 1e-300)
    return np.column_stack([np.bincount(at, w * each[:, k], minlength=n) / total for k in range(values.shape[-1])])


def von_mises(s: np.ndarray) -> np.ndarray:
    xx, yy, zz, xy, yz, xz = np.moveaxis(s, -1, 0)
    return np.sqrt(0.5 * ((xx - yy) ** 2 + (yy - zz) ** 2 + (zz - xx) ** 2) + 3 * (yz ** 2 + xz ** 2 + xy ** 2))


def rigid_modes(points: np.ndarray) -> np.ndarray:
    """The six movements that strain nothing, (3n, 6): three slides and three turns about the points' middle."""
    x, y, z = (points - points.mean(axis=0)).T
    size = float(np.abs(points - points.mean(axis=0)).max()) or 1.0
    out = np.zeros((3 * len(points), 6))
    for k in range(3):
        out[k::3, k] = 1.0
    out[1::3, 3], out[2::3, 3] = -z / size, y / size
    out[0::3, 4], out[2::3, 4] = z / size, -x / size
    out[0::3, 5], out[1::3, 5] = -y / size, x / size
    return out

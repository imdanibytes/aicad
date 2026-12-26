"""Where parts, bent and moved as far as they are, stand to each other: whether one has passed through itself (`through_itself`), or
how far into another (`passed_in`), which of their points are at what presses on them (`pressed_on`), and whether two sharp edges have passed over
each other (`sharp_edges`, `edges_cross`).

A solve keeps two parts apart by springs that push on what goes in, and follows nothing that a part does to itself: a fold
that would have come to rest on another goes on through it. Nor can it tell which side of a sharp edge a point is to slide
off: what it says as two of them pass is a spike that no real part shows.

Pure Python and numpy: never imports OCP or `aicad.kernel`."""
import numpy as np
from scipy.sparse import csr_matrix
from scipy.spatial import cKDTree

from aicad.analysis import elements as el
from aicad.kits.solid.joints import NEAREST, nearest_on

INSIDE = 0.05  # of an element's height: how deep in it a point is to be to count, past what its straight sides leave out
SHARP = np.cos(np.radians(30))  # between the outward ways of an edge's two faces: under it, nothing slides off it smoothly
SQUARE = np.sin(np.radians(15))  # and at a cut: two faces within half of that of square go smoothly on into their own likeness
ALONG = 0.9  # the cosine between an edge and the way it goes: over it, it slides along itself and passes over nothing


def whose(mesh) -> np.ndarray:
    """The body (n,) each node of `mesh` is of."""
    out = np.zeros(len(mesh.points), int)
    out[mesh.tets] = mesh.body[:, None]
    return out


def _out_of(at: np.ndarray, nodes: np.ndarray, tris: np.ndarray) -> np.ndarray:
    """How far each of `nodes` stands out of the nearest of the triangles `tris` (k, 6) of a body, the nodes standing `at`
    (n, 3): below 0, behind it."""
    corners = at[tris]
    many = min(NEAREST, len(tris))
    _, near = cKDTree(corners[:, :3].mean(axis=1)).query(at[nodes], k=many)
    near = near.reshape(len(nodes), many)
    x, far = nearest_on(np.repeat(at[nodes], many, axis=0), corners[near.ravel()])
    pick = np.arange(len(nodes)) * many + far.reshape(-1, many).argmin(axis=1)
    on, x = corners[near.ravel()[pick]], x[pick]
    slopes = np.einsum("pai,paj->pij", on, el.tri_slopes(x))
    off = at[nodes] - np.einsum("pa,pai->pi", el.tri_shape(x), on)
    return np.where(np.einsum("pi,pi->p", off, np.cross(slopes[..., 0], slopes[..., 1])) < 0, -far[pick], far[pick])


def pressed_on(mesh, moved: np.ndarray, near) -> np.ndarray:
    """Which nodes (n,) stand no further than `near` mm (one for each body) from another body, each having `moved` (n, 3)."""
    at, out = mesh.points + moved, np.zeros(len(moved), bool)
    of = whose(mesh)
    for i, reach in enumerate(near):
        tris = mesh.tris[mesh.tri_body != i]
        ours = np.flatnonzero(of == i)
        lo, hi = at[tris].min(axis=(0, 1)) - reach, at[tris].max(axis=(0, 1)) + reach
        ours = ours[((at[ours] > lo) & (at[ours] < hi)).all(axis=1)]
        if len(ours):
            out[ours[_out_of(at, ours, tris) <= reach]] = True
    return out


def _within(mesh, at: np.ndarray, deeper: float) -> tuple:
    """`(points of the skin, the elements they lie in)`, by number, the nodes standing `at` (n, 3): each `deeper` than that share
    of the element, its sides taken as straight."""
    corners = at[mesh.tets[:, :4]]
    skin = np.unique(mesh.tris)
    middle = corners.mean(axis=1)
    near = cKDTree(at[skin]).query_ball_point(middle, np.linalg.norm(corners - middle[:, None], axis=2).max(axis=1))
    tet = np.repeat(np.arange(len(near)), [len(n) for n in near])
    node = skin[np.concatenate([*near, []]).astype(int)]
    sides = np.swapaxes(corners[:, 1:] - corners[:, :1], 1, 2)
    flat = np.abs(np.linalg.det(sides)) < 1e-12
    sides[flat] = np.nan
    shares = np.einsum("kij,kj->ki", np.linalg.inv(sides)[tet], at[node] - corners[tet, 0])
    deep = np.minimum(shares.min(axis=1), 1 - shares.sum(axis=1)) > deeper
    return node[deep], tet[deep]


def through_itself(mesh, moved: np.ndarray) -> np.ndarray:
    """The points of the skin of `mesh` (`elements.TetMesh`) that lie inside another part of the same body once each node has
    `moved` (n, 3), by number; the elements that share a node with one of a point's own are not another part."""
    node, tet = _within(mesh, mesh.points + moved, INSIDE)
    own = whose(mesh)[node] == mesh.body[tet]
    node, tet = node[own], tet[own]
    if not len(node):
        return node
    of = csr_matrix((np.ones(mesh.tets.size, int), (mesh.tets.ravel(), np.repeat(np.arange(len(mesh.tets)), 10))),
                    shape=(len(moved), len(mesh.tets)))
    points, row = np.unique(node, return_inverse=True)
    ring = of[points] @ of.T
    joined = np.zeros(len(node), bool)
    for k in range(10):
        joined |= np.asarray(ring[row, mesh.tets[tet, k]]).ravel() > 0
    return np.unique(node[~joined])


def passed_in(mesh, moved: np.ndarray) -> float:
    """How far (mm) the skin of one body of `mesh` has gone into another once each node has `moved` (n, 3): 0 for none."""
    at = mesh.points + moved
    node, tet = _within(mesh, at, 0.0)
    other, deepest = whose(mesh)[node] != mesh.body[tet], 0.0
    for body in np.unique(mesh.body[tet[other]]):
        points = np.unique(node[other & (mesh.body[tet] == body)])
        deepest = max(deepest, -float(_out_of(at, points, mesh.tris[mesh.tri_body == body]).min()))
    return deepest


def sharp_edges(mesh, stopped: np.ndarray | None = None) -> np.ndarray:
    """The nodes (k, 3) of each side of a triangle that lies on a sharp outer edge of a body: its ends, then its middle. Where a
    body is cut at a plane it is alike across, whose nodes `stopped` (n, 3) keeps on it, a face that meets the cut squarely
    goes on past it, and has no edge there."""
    turns = [np.roll((0, 1, 2), -i).tolist() + np.roll((3, 4, 5), -i).tolist() for i in range(3)]  # each side first in its turn
    a, b, c, ab, bc, ca = np.moveaxis(mesh.points[np.concatenate([mesh.tris[:, on] for on in turns])], 1, 0)
    out = np.cross(b - a, 2 * (bc + ca - ab) - a - c)  # at the middle of the side, of the triangle as curved as it is
    out /= np.linalg.norm(out, axis=1)[:, None]
    middle = (a + b + c) / 3
    sides = np.concatenate([mesh.tris[:, on] for on in ((0, 1, 3), (1, 2, 4), (2, 0, 5))])
    of = np.tile(np.arange(len(mesh.tris)), 3)
    order = np.argsort(sides[:, 2], kind="stable")  # a middle is of two triangles, one on each side of it
    a, b = order[::2], order[1::2]
    sharp = (np.einsum("ki,ki->k", out[a], out[b]) < SHARP) & (np.einsum("ki,ki->k", out[a], middle[b] - middle[a]) < 0)
    if stopped is not None:
        on = stopped[mesh.tris].all(axis=1)  # which of x, y and z each triangle may not leave: a held one, none of them
        cut = ((np.abs(out[:len(on)]) > SHARP) & on).any(axis=1) & ~on.all(axis=1)
        sharp &= (cut[of[a]] == cut[of[b]]) | (np.abs(np.einsum("ki,ki->k", out[a], out[b])) > SQUARE)
    return sides[a][sharp & (mesh.tri_face[of[a]] != mesh.tri_face[of[b]])]


def edges_cross(mesh, edges: np.ndarray, moved: np.ndarray, way: np.ndarray, near: float) -> bool:
    """Whether one of the `edges` (`sharp_edges`) of a body stands within `near` mm of another's, neither lying along the
    `way` (a unit vector) they go."""
    at = mesh.points + moved
    run = at[edges[:, 1]] - at[edges[:, 0]]
    across = np.abs(run @ way) < ALONG * np.linalg.norm(run, axis=1)
    ends, run, body = at[edges[across, 0]], run[across], whose(mesh)[edges[across, 0]]
    along = np.linspace(0, 1, 9)
    points, of = (ends[:, None] + along[:, None] * run[:, None]).reshape(-1, 3), np.repeat(body, len(along))
    for i in np.unique(body)[1:]:
        ours, theirs = points[of == i], points[of < i]
        if len(ours) and len(theirs) and (cKDTree(theirs).query(ours)[0] <= near).any():
            return True
    return False


__all__ = ["edges_cross", "passed_in", "pressed_on", "sharp_edges", "through_itself", "whose"]

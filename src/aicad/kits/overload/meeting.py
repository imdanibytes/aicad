"""Whether a part, bent as far as it is, has passed through itself (`through_itself`): one part's solve follows its own body
and nothing it runs into, itself least of all, so a fold that would have come to rest on another goes on through it.

Pure Python and numpy: never imports OCP or `aicad.kernel`."""
import numpy as np
from scipy.sparse import csr_matrix
from scipy.spatial import cKDTree

INSIDE = 0.05  # of an element's height: how deep in it a point is to be to count, past what its straight sides leave out


def through_itself(mesh, moved: np.ndarray) -> np.ndarray:
    """The points of the skin of `mesh` (`elements.TetMesh`) that lie inside another part of the same body once each node has
    `moved` (n, 3), by number; the elements that share a node with one of a point's own are not another part."""
    at = mesh.points + moved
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
    deep = np.minimum(shares.min(axis=1), 1 - shares.sum(axis=1)) > INSIDE
    tet, node = tet[deep], node[deep]
    if not len(node):
        return node
    of = csr_matrix((np.ones(mesh.tets.size, int), (mesh.tets.ravel(), np.repeat(np.arange(len(mesh.tets)), 10))),
                    shape=(len(at), len(mesh.tets)))
    points, row = np.unique(node, return_inverse=True)
    ring = of[points] @ of.T
    joined = np.zeros(len(node), bool)
    for k in range(10):
        joined |= np.asarray(ring[row, mesh.tets[tet, k]]).ravel() > 0
    return np.unique(node[~joined])


__all__ = ["through_itself"]

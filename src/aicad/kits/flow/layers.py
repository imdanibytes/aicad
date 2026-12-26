"""Thin cells along a fluid's walls (`layered`): where a flow is slowest across the wall and fastest along it, its drag
and its heat are decided in the first few tenths of a millimetre, which tetrahedra are too lumpy to resolve.

A mesh of tets is pulled in from its walls by the layers' whole thickness, its inside following (`transfer.Follower`),
and the gap is filled with wedges, `count` of them on each wall triangle, each `grow` times as thick as the one before.
The part's surface stays exactly where it was. In a corner between two walls the points move in from both, and where
there is no room for the whole thickness every layer is thinner there, by the same share.

Pure Python and numpy: never imports OCP or `aicad.kernel`."""
import numpy as np
from scipy.spatial import cKDTree

from aicad.analysis.facets import AnalysisError
from aicad.analysis.field_mesh import FieldMesh
from aicad.kits.flow.mesh_geometry import cell_shapes
from aicad.kits.flow.transfer import MeshFollower


def _normals(points, triangles) -> np.ndarray:
    """At each point, the direction that is as far in from every wall triangle round it as can be (least squares), its
    length 1 off a flat wall and more in a corner, so each wall is left by the same distance."""
    p = points[triangles]
    n = np.cross(p[:, 1] - p[:, 0], p[:, 2] - p[:, 0])
    size = np.linalg.norm(n, axis=1)
    n = -n / size[:, None]  # into the fluid
    wide = np.zeros((len(points), 3, 3))
    pull = np.zeros((len(points), 3))
    for i in range(3):
        np.add.at(wide, triangles[:, i], size[:, None, None] * n[:, :, None] * n[:, None, :])
        np.add.at(pull, triangles[:, i], size[:, None] * n)
    on = np.unique(triangles)
    out = np.zeros((len(points), 3))
    lean = 1e-3 * np.trace(wide[on], axis1=1, axis2=2)[:, None, None] * np.eye(3)
    out[on] = np.linalg.solve(wide[on] + lean, pull[on][..., None])[..., 0]
    length = np.linalg.norm(out, axis=1)
    return out * np.minimum(1.0, 1.8 / np.maximum(length, 1e-12))[:, None]


GROW = 1.25  # each layer is this many times as thick as the one under it
TIGHT = 0.1  # a tet left with less than this share of its volume, or a wedge made with less of its, had no room beside it
THINNER = 0.7  # what the layers near such a tet keep of their thickness, a round
ROUNDS = 25


def layered(mesh: FieldMesh, walls: tuple, *, first: float, count: int, grow: float = GROW) -> FieldMesh:
    """`mesh` (tets) with `count` layers of wedges on the patches `walls`, the first `first` mm thick. The other patches
    are flat, and take the layers' edges."""
    heights = first * np.concatenate([[0.0], np.cumsum(grow ** np.arange(count))])
    skin = np.concatenate([mesh.patches[w] for w in walls])
    way = _normals(mesh.points, skin)
    on_wall = np.zeros(len(mesh.points), bool)
    on_wall[skin] = True
    others = [n for n in mesh.patches if n not in walls]
    flat = {}
    for n in others:
        nodes = np.unique(mesh.patches[n])
        p = mesh.points[mesh.patches[n][0]]
        up = np.cross(p[1] - p[0], p[2] - p[0])
        up /= np.linalg.norm(up)
        if np.abs((mesh.points[nodes] - p[0]) @ up).max() > 1e-6 * np.ptp(mesh.points, axis=0).max():
            raise AnalysisError(f"patch {n!r} is not flat: the layers along the walls end at flat openings")
        flat[n] = (nodes, up)
        both = nodes[on_wall[nodes]]  # stay in the opening's plane, and as far off the wall
        across = way[both] - np.outer(way[both] @ up, up)
        way[both] = across / np.maximum(np.linalg.norm(across, axis=1), 1e-12)[:, None]
    # the inside follows: free but on the walls, an opening's own points kept in its plane
    net = MeshFollower(mesh, flat=tuple(others))
    nodes = np.flatnonzero(on_wall)
    tets, whole = mesh.cells["tet4"], cell_shapes(mesh)[0]
    area = np.linalg.norm(np.cross(*(mesh.points[skin[:, i]] - mesh.points[skin[:, 0]] for i in (1, 2))), axis=1) / 2
    share, beside = np.ones(len(mesh.points)), cKDTree(mesh.points[nodes])
    for _ in range(ROUNDS):
        move = net.follow(heights[-1] * share[:, None] * way)
        for its, up in flat.values():
            inner = its[~on_wall[its]]
            move[inner] -= np.outer(move[inner] @ up, up)
        pulled = mesh.points + move
        # the last layer: a wedge between two walls that lean together closes there first
        under = mesh.points + heights[-2] * share[:, None] * way
        last = FieldMesh(np.concatenate([pulled, under]), {"wedge6": np.hstack([skin, skin + len(pulled)])}, {})
        room = area * (heights[-1] - heights[-2]) * share[skin].mean(axis=1)
        tight = np.unique(np.concatenate([tets[cell_shapes(FieldMesh(pulled, {"tet4": tets}, {}))[0] < TIGHT * whole].ravel(),
                                          skin[cell_shapes(last)[0] < TIGHT * room].ravel()]))
        if not len(tight):
            break
        tight = mesh.points[tight]
        near = beside.query_ball_point(tight, 1.5 * heights[-1])
        near = np.unique(np.concatenate([*near, beside.query(tight)[1]]).astype(int))
        share[nodes[near]] *= THINNER
    way = share[:, None] * way
    ids = np.full(len(mesh.points), -1)
    ids[nodes] = np.arange(len(nodes))
    # layer 0 is the wall itself; the last layer is the pulled mesh's own points
    rows = [len(pulled) + k * len(nodes) + ids for k in range(count)]
    rows.append(np.arange(len(mesh.points)))
    points = np.concatenate([pulled, *(mesh.points[nodes] + h * way[nodes] for h in heights[:-1])])
    wedges = np.concatenate([np.hstack([rows[k + 1][skin], rows[k][skin]]) for k in range(count)])
    patches = {w: rows[0][mesh.patches[w]] for w in walls}
    for n in others:
        faces = mesh.patches[n]
        sides = np.concatenate([faces[:, [i, (i + 1) % 3]] for i in range(3)])
        sides = sides[on_wall[sides].all(axis=1)]
        rim = {tuple(sorted(e)) for i in range(3) for e in skin[:, [i, (i + 1) % 3]].tolist()}
        sides = np.array([e for e in sides.tolist() if tuple(sorted(e)) in rim], int).reshape(-1, 2)
        quads = [np.column_stack([rows[k + 1][sides[:, 1]], rows[k + 1][sides[:, 0]], rows[k][sides[:, 0]],
                                  rows[k][sides[:, 1]]]) for k in range(count)]
        patches[n] = np.concatenate([faces[:, [0, 1, 2, 2]], *quads])
    out = FieldMesh(points, {**mesh.cells, "wedge6": wedges}, patches)
    volumes = cell_shapes(out)[0]
    if volumes.min() <= 0:
        raise AnalysisError(f"no room for {count} layers {heights[-1]:.3g}mm thick on the walls: "
                            f"{int((volumes <= 0).sum())} cells are turned inside out; take fewer or thinner ones")
    return out

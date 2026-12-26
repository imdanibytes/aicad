"""A body meshed in ten-node tetrahedra by Netgen (`aicad.analysis.netgen_child`, a process of its own), its boundary
triangles curved onto the body's true faces and numbered by them (`faces_of`), so a load on a feature's face finds
its triangles. A mesh is taken only once it is checked against the body: its volume, and each face's area.

Where its reader asks (`Sizing.gridded`), a body that would take too many of them, its walls thin and wide, is meshed on a
regular grid instead, if its faces all follow one set of axes; so is one that Netgen cannot mesh.
A body Netgen refuses is tried again finer at its narrow places, then finer all over, then from its drawn skin
(`_by_its_skin`). One it cannot mesh at all is a `MeshRefused` that says why, and at which faces."""
import json
import subprocess
import sys
import tempfile
from concurrent.futures import ThreadPoolExecutor
from dataclasses import replace
from functools import partial
from pathlib import Path

import numpy as np
from OCP.BRepGProp import BRepGProp
from OCP.BRepTools import BRepTools
from OCP.GProp import GProp_GProps
from scipy.sparse import coo_matrix
from scipy.sparse.csgraph import connected_components
from scipy.spatial import cKDTree

from aicad.kernel.faces import area, faces_of, volume
from aicad.kernel.triangulate import face_triangles
from aicad.analysis.elements import EDGES, TET4, TRI6, NotSolved, Sizing, TetMesh, gradients, shape_slopes, tri_slopes
from aicad.analysis.kernel.gridded import gridded
from aicad.strength.frame import usable_cores

CHILD = Path(__file__).parent.parent / "netgen_child.py"
TIMEOUT = 600  # s, one body
AREA_OUT = 0.05  # a face's meshed area may differ by this share of its own: more is a face the mesher left out
FLAT_OUT = 0.5  # the same of flat triangles
VOLUME_OUT = 0.02
TRIANGLE = 0.43  # the area of a triangle, of its longest side squared
FREE = 10_000  # triangles on a body's faces, elements as wide as its walls: with more a regular grid is the quicker by far
MOST = 2_000_000  # triangles on a body's faces: Netgen does not finish more in its time
WELD = 1e-3  # mm: two corners of a drawn skin nearer than this are one
DEFLECTION = 0.05  # mm: how far a drawn skin's triangles may stand off the body


class MeshRefused(RuntimeError):
    """A body the mesher cannot mesh; `faces` the numbers of those it could not cover."""

    def __init__(self, why: str, faces: tuple = ()):
        super().__init__(why)
        self.faces = faces


def _run(shape, sizing: Sizing, surface_only: bool = False, skin: np.ndarray | None = None) -> dict:
    with tempfile.TemporaryDirectory(prefix="aicad-mesh-") as folder:
        brep, asked, out = (Path(folder) / n for n in ("body.brep", "asked.json", "out.npz"))
        BRepTools.Write_s(shape, str(brep))
        asked.write_text(json.dumps({"brep": str(brep), **sizing.__dict__, "surface_only": surface_only,
                                     "skin": None if skin is None else str(Path(folder) / "skin.npy")}))
        if skin is not None:
            np.save(Path(folder) / "skin.npy", skin)
        try:
            done = subprocess.run([sys.executable, "-P", str(CHILD), str(asked), str(out)], capture_output=True,
                                  text=True, timeout=TIMEOUT, cwd=folder)
        except subprocess.TimeoutExpired:
            raise MeshRefused(f"Netgen had not finished after {TIMEOUT}s") from None
        if "No module named 'netgen'" in done.stderr:
            raise MeshRefused("Netgen is not installed: pip install 'aicad[solid]'")
        if done.returncode != 0 or not out.exists():
            said = (done.stderr or done.stdout).strip().splitlines()
            raise MeshRefused(said[-1] if said else f"Netgen ended with {done.returncode}")
        with np.load(out) as data:
            return {k: data[k] for k in data.files}


def _uncovered(shape, points, tris, tri_face) -> list:
    """The numbers of the faces whose triangles do not add up to their area. Flat triangles of a surface alone cut the
    corners of a round face: only one they mostly miss is told from them."""
    faces = faces_of(shape)
    if tris.shape[1] == 6:
        slopes = np.einsum("kai,qaj->kqij", points[tris], tri_slopes(TRI6[0]), optimize=True)
        each = np.linalg.norm(np.cross(slopes[..., 0], slopes[..., 1]), axis=-1) @ TRI6[1]
    else:
        a, b, c = (points[tris[:, i]] for i in range(3))
        each = np.linalg.norm(np.cross(b - a, c - a), axis=1) / 2
    got = np.bincount(tri_face, each, minlength=len(faces))
    # a face smaller than a hundredth of the mean says nothing about its size: only whether it is there
    want = np.array([area(f) for f in faces])
    floor = 0.01 * want.mean()
    out = AREA_OUT if tris.shape[1] == 6 else FLAT_OUT
    return [i for i in range(len(faces)) if abs(got[i] - want[i]) > out * max(want[i], floor)]


def _crossed(points, tris, tri_face) -> list:
    """Where the skin's flat triangles cut through each other: `(place, face, face)` each. Two faces that run together
    at a knife edge do, however fine they are meshed, and no tetrahedra fill such a skin."""
    ends = np.sort(np.concatenate([tris[:, [0, 1]], tris[:, [1, 2]], tris[:, [2, 0]]]), axis=1)
    edges, first = np.unique(ends, axis=0, return_index=True)
    edge_face = np.tile(tri_face, 3)[first]
    corners = points[tris]
    middle, half = corners.mean(axis=1), np.linalg.norm(points[edges[:, 0]] - points[edges[:, 1]], axis=1) / 2
    round_ = np.linalg.norm(corners - middle[:, None], axis=2).max(axis=1)
    centre = points[edges].mean(axis=1)
    tree, out = cKDTree(centre), []
    for lo in range(0, len(tris), 1000):
        mine = np.arange(lo, min(lo + 1000, len(tris)))
        near = tree.query_ball_point(middle[mine], round_[mine] + np.quantile(half, 0.99))
        t, e = np.repeat(mine, [len(n) for n in near]), np.concatenate([np.array(n, int) for n in near])
        keep = np.linalg.norm(middle[t] - centre[e], axis=1) < round_[t] + half[e]
        keep &= ~(edges[e][:, :, None] == tris[t][:, None, :]).any(axis=(1, 2))
        t, e = t[keep], e[keep]
        a, start = corners[t], points[edges[e, 0]]
        along = points[edges[e, 1]] - start
        n = np.cross(a[:, 1] - a[:, 0], a[:, 2] - a[:, 0])
        across = np.einsum("ij,ij->i", n, along)
        with np.errstate(divide="ignore", invalid="ignore"):
            far = np.einsum("ij,ij->i", n, a[:, 0] - start) / across
            at = start + far[:, None] * along
            inside = (far > 0) & (far < 1)
            for i in range(3):
                side = np.cross(a[:, (i + 1) % 3] - a[:, i], at - a[:, i])
                inside &= np.einsum("ij,ij->i", side, n) >= 0
        out += [(tuple(map(float, x)), int(tri_face[i]), int(edge_face[j])) for i, j, x in zip(t[inside], e[inside], at[inside])]
    return out


def _straightened(points, tets):
    """`points` with the edges straight of every tet that bending onto the body's faces turned inside out: a curve it
    cannot follow, on a face finer than its element. The face it leaves is checked with the rest (`_uncovered`)."""
    ends, slopes = np.array(EDGES), shape_slopes(np.concatenate([TET4[0], np.eye(4)[:, 1:]]))
    points = points.copy()
    todo = np.arange(len(tets))
    while len(todo):
        turn = np.linalg.det(np.einsum("mai,qaj->mqij", points[tets[todo]], slopes, optimize=True))
        todo = todo[(turn <= 0).any(axis=1)]
        bad = tets[todo]
        middles = points[bad[:, ends]].mean(axis=2)
        if np.allclose(points[bad[:, 4:]], middles):
            break  # straight already: the tet itself is, and is refused
        points[bad[:, 4:]] = middles
        todo = np.flatnonzero(np.isin(tets, bad[:, 4:]).any(axis=1))
    return points


def _sound(shape, got: dict) -> dict:
    """The mesh `got`, no tet of it inside out and as big as the body; `MeshRefused` otherwise."""
    got["points"] = _straightened(got["points"], got["tets"])
    try:
        size = float(gradients(got["points"][got["tets"]], *TET4)[1].sum())
    except NotSolved as err:
        raise MeshRefused(str(err)) from None
    whole = volume(shape)
    if abs(size - whole) > VOLUME_OUT * whole:
        raise MeshRefused(f"the mesh is not the body: {size:.4g} of {whole:.4g}mm³")
    return got


def _skin(shape) -> float:
    props = GProp_GProps()
    BRepGProp.SurfaceProperties_s(shape, props)
    return props.Mass()


def wall(shape) -> float:
    """The mean thickness of `shape` (mm): twice its volume over its skin."""
    return 2 * volume(shape) / _skin(shape)


def _on_a_grid(shape, walls: float) -> dict | None:
    """`shape` on a regular grid of blocks `walls` mean walls long at most, None where its faces do not allow one."""
    got = gridded(shape, walls, wall(shape))
    if got is None:
        return None
    try:
        got = _sound(shape, got)
    except MeshRefused:
        return None
    return None if _uncovered(shape, got["points"], got["tris"], got["tri_face"]) else got


def mesh_body(shape, sizing: Sizing) -> dict:
    """`shape` (one solid) meshed: `points`, `tets`, `tris`, `tri_face`, checked against it; `MeshRefused` otherwise."""
    asks, thin = sizing.gridded and not sizing.points, _skin(shape) > FREE * TRIANGLE * wall(shape) ** 2
    if asks and thin and (got := _on_a_grid(shape, sizing.gridded)) is not None:
        return got
    try:
        return _free(shape, sizing.on(wall(shape)))
    except MeshRefused:
        if asks and not thin and (got := _on_a_grid(shape, sizing.gridded)) is not None:
            return got
        raise


def _free(shape, sizing: Sizing) -> dict:
    """`mesh_body` by Netgen, its elements `sizing.size` (mm) at most."""
    many = _skin(shape) / (TRIANGLE * sizing.size ** 2)
    if many > MOST:
        raise MeshRefused(f"elements of {sizing.size:.2g}mm, as fine as its walls are thin, would take {many / 1e6:.1f} million "
                          f"triangles on its faces alone, and {MOST / 1e6:g} million is the most: ask about a smaller piece")
    if sizing.drawn:
        return _by_its_skin(shape, sizing)
    tried = (sizing, replace(sizing, near=2.0), replace(sizing, size=sizing.size / 2, near=2.0))
    why = None
    for each in tried:
        try:
            got = _sound(shape, _run(shape, each))
        except MeshRefused as err:
            why = err
            continue
        left = _uncovered(shape, got["points"], got["tris"], got["tri_face"])
        if not left:
            return got
        why = MeshRefused(f"{len(left)} of its faces are not covered", tuple(left))
    try:
        return _by_its_skin(shape, sizing)
    except MeshRefused as err:
        raise _why(shape, tried[-1]) or err or why from None


def _by_its_skin(shape, sizing: Sizing) -> dict:
    """`shape` meshed from its drawn triangles, where Netgen cannot mesh its faces: a face too small for an element is
    swallowed by its neighbours, which a mesh made face by face cannot do. Each triangle of the mesh is given to the
    face it lies on; a face so swallowed has none (`TetMesh.on` refuses a load on it)."""
    drawn = face_triangles(faces_of(shape), deflection=min(DEFLECTION, sizing.size / 100))
    if drawn is None:
        raise MeshRefused("OpenCascade cannot draw all of its faces")
    got = _sound(shape, _run(shape, sizing, skin=_closed(np.concatenate(drawn))))
    got["tri_face"] = _faces_under(got["points"][got["tris"][:, :3]].mean(axis=1), drawn, sizing.size)
    return got


def _closed(skin: np.ndarray) -> np.ndarray:
    """The triangles (k, 3, 3) of a drawn `skin`, corners within `WELD` made one and those with no area left out;
    `MeshRefused` where they do not close round a body: Netgen would never end."""
    points, at = np.unique(skin.reshape(-1, 3), axis=0, return_inverse=True)
    pairs = cKDTree(points).query_pairs(WELD, output_type="ndarray")
    _, one = connected_components(coo_matrix((np.ones(len(pairs)), pairs.T), shape=(len(points),) * 2), directed=False)
    _, first = np.unique(one, return_index=True)
    tris = one[at.ravel()].reshape(-1, 3)
    tris = tris[(tris != np.roll(tris, 1, axis=1)).all(axis=1)]
    _, sides = np.unique(np.sort(np.concatenate([tris[:, [0, 1]], tris[:, [1, 2]], tris[:, [2, 0]]]), axis=1), axis=0,
                         return_counts=True)
    if (sides != 2).any():
        raise MeshRefused(f"its drawn skin is open at {int((sides != 2).sum())} edges")
    return points[first][tris]


def _faces_under(points: np.ndarray, drawn: list, size: float) -> np.ndarray:
    """The number of the face nearest each point, `drawn` each face's triangles."""
    owner = np.repeat(np.arange(len(drawn)), [len(t) for t in drawn])
    corners = np.concatenate(drawn)
    middle = corners.mean(axis=1)
    reach = np.linalg.norm(corners - middle[:, None], axis=2).max(axis=1)
    small = reach <= size
    tree, big = cKDTree(middle[small]), np.flatnonzero(~small)
    names, out = np.flatnonzero(small), np.empty(len(points), int)
    for i, near in enumerate(tree.query_ball_point(points, 1.5 * size) if len(names) else [[]] * len(points)):
        some = np.concatenate([names[near], big]).astype(int)
        out[i] = owner[some[_apart(points[i], corners[some]).argmin()]]
    return out


def _apart(p: np.ndarray, corners: np.ndarray) -> np.ndarray:
    """How far point `p` is from each flat triangle of `corners` (k, 3, 3)."""
    a, edges = corners, np.roll(corners, -1, axis=1) - corners
    n = np.cross(edges[:, 0], edges[:, 1])
    n /= np.maximum(np.linalg.norm(n, axis=1), 1e-300)[:, None]
    to = p - a
    along = np.clip(np.einsum("kij,kij->ki", to, edges) / np.maximum((edges ** 2).sum(axis=2), 1e-300), 0, 1)
    rim = np.linalg.norm(to - along[..., None] * edges, axis=2).min(axis=1)
    within = (np.einsum("kij,kj->ki", np.cross(edges, to), n) >= 0).all(axis=1)
    return np.where(within, np.abs(np.einsum("kj,kj->k", to[:, 0], n)), rim)


def _why(shape, sizing: Sizing) -> MeshRefused | None:
    """What is wrong with the skin of a body that would not mesh, where its skin tells."""
    try:
        skin = _run(shape, sizing, surface_only=True)
    except MeshRefused:
        return None
    left = tuple(_uncovered(shape, skin["points"], skin["tris"], skin["tri_face"]))
    if left:
        return MeshRefused(f"{len(left)} of its faces cannot be covered with triangles", left)
    crossed = _crossed(skin["points"], skin["tris"], skin["tri_face"])
    if not crossed:
        return None
    pairs = {tuple(sorted(c[1:])): c[0] for c in reversed(crossed)}
    at = "; ".join("(" + ", ".join(f"{x:.4g}" for x in p) + ")" for p in list(pairs.values())[:3])
    return MeshRefused(f"its skin cuts through itself in {len(pairs)} places, first at {at}mm: two faces run together there "
                       f"with almost no angle between them", tuple(dict.fromkeys(f for pair in pairs for f in pair)))


def side_by_side(meshes: list) -> TetMesh:
    """`meshes` (one body each) in one `TetMesh`, no point shared between two bodies."""
    start = np.cumsum([0] + [len(m.points) for m in meshes])
    return TetMesh(np.concatenate([m.points for m in meshes]),
                   np.concatenate([m.tets + s for m, s in zip(meshes, start)]),
                   np.concatenate([m.tris + s for m, s in zip(meshes, start)]),
                   np.concatenate([m.tri_face for m in meshes]),
                   np.concatenate([np.full(len(m.tets), i) for i, m in enumerate(meshes)]),
                   np.concatenate([np.full(len(m.tris), i) for i, m in enumerate(meshes)]))


def in_parallel(makers: list) -> list:
    """What each of `makers` (a body's mesh each, made in Netgen's own process) gives, at once."""
    with ThreadPoolExecutor(max_workers=max(1, min(usable_cores(), len(makers)))) as pool:
        return list(pool.map(lambda make: make(), makers))


def one_body(shape, sizing: Sizing) -> TetMesh:
    """`mesh_body` as a `TetMesh`."""
    got = mesh_body(shape, sizing)
    return TetMesh(got["points"], got["tets"], got["tris"], got["tri_face"], np.zeros(len(got["tets"]), int),
                   np.zeros(len(got["tris"]), int))


def mesh_bodies(shapes: list, sizings: list) -> TetMesh:
    """`shapes` (one solid each) meshed side by side and put in one `TetMesh`, no point shared between two bodies.
    A triangle's `tri_face` is its face's number in its own body (`faces_of`)."""
    return side_by_side(in_parallel([partial(one_body, *both) for both in zip(shapes, sizings)]))

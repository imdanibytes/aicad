"""A body meshed in ten-node tetrahedra by Netgen (`aicad.kits.solid.netgen_child`, a process of its own), its boundary
triangles curved onto the body's true faces and numbered by them (`faces_of`), so a load on a feature's face finds
its triangles. A mesh is taken only once it is checked against the body: its volume, and each face's area.

A body Netgen refuses is tried again finer at its narrow places, then finer all over. One it cannot mesh at all is a
`MeshRefused` that names the faces it could not cover."""
import json
import subprocess
import sys
import tempfile
from concurrent.futures import ThreadPoolExecutor
from dataclasses import dataclass, replace
from pathlib import Path

import numpy as np
from OCP.BRepTools import BRepTools
from scipy.spatial import cKDTree

from aicad.kernel.faces import area, faces_of, volume
from aicad.kits.solid.elements import EDGES, TET4, TetMesh, shape_slopes
from aicad.structure.frame import _cores

CHILD = Path(__file__).parent.parent / "netgen_child.py"
TIMEOUT = 600  # s, one body
AREA_OUT = 0.05  # a face's meshed area may differ by this share of its own: more is a face the mesher left out
FLAT_OUT = 0.5  # the same of flat triangles
VOLUME_OUT = 0.02


class MeshRefused(RuntimeError):
    """A body the mesher cannot mesh; `faces` the numbers of those it could not cover."""

    def __init__(self, why: str, faces: tuple = ()):
        super().__init__(why)
        self.faces = faces


@dataclass(frozen=True)
class Sizing:
    """`size` (mm) the largest element; `grading` how fast they grow (0 to 1); `curvature` elements a curve's radius;
    `per_edge` the least elements along an edge; `near` elements across a narrow place (0: not asked); `points`
    `(x, y, z, size)` where it is to be finer."""

    size: float
    grading: float = 0.3
    curvature: float = 2.0
    per_edge: float = 1.0
    near: float = 0.0
    points: tuple = ()


def _run(shape, sizing: Sizing, surface_only: bool = False) -> dict:
    with tempfile.TemporaryDirectory(prefix="aicad-mesh-") as folder:
        brep, asked, out = (Path(folder) / n for n in ("body.brep", "asked.json", "out.npz"))
        BRepTools.Write_s(shape, str(brep))
        asked.write_text(json.dumps({"brep": str(brep), **sizing.__dict__, "surface_only": surface_only}))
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
    a, b, c = (points[tris[:, i]] for i in range(3))
    each = np.linalg.norm(np.cross(b - a, c - a), axis=1) / 2
    faces = faces_of(shape)
    got = np.bincount(tri_face, each, minlength=len(faces))
    if tris.shape[1] == 6:  # a curved triangle: its four flat quarters come nearer to it than one
        mids = [points[tris[:, i]] for i in (3, 4, 5)]
        quarters = ((a, mids[0], mids[2]), (mids[0], b, mids[1]), (mids[2], mids[1], c), tuple(mids))
        each = sum(np.linalg.norm(np.cross(q - p, r - p), axis=1) / 2 for p, q, r in quarters)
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


def mesh_body(shape, sizing: Sizing) -> dict:
    """`shape` (one solid) meshed: `points`, `tets`, `tris`, `tri_face`, checked against it; `MeshRefused` otherwise."""
    tried = (sizing, replace(sizing, near=2.0), replace(sizing, size=sizing.size / 2, near=2.0))
    why = None
    for each in tried:
        try:
            got = _run(shape, each)
        except MeshRefused as err:
            why = err
            continue
        got["points"] = _straightened(got["points"], got["tets"])
        body = TetMesh(got["points"], got["tets"], got["tris"], got["tri_face"], np.zeros(len(got["tets"]), int),
                       np.zeros(len(got["tris"]), int))
        whole = volume(shape)
        try:
            out = abs(body.volume() - whole) > VOLUME_OUT * whole
        except ValueError as err:
            why = MeshRefused(str(err))
            continue
        left = _uncovered(shape, got["points"], got["tris"], got["tri_face"])
        if not out and not left:
            return got
        why = MeshRefused(f"the mesh is not the body: {body.volume():.4g} of {whole:.4g}mm³", tuple(left))
    raise _why(shape, tried[-1]) or why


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


def mesh_bodies(shapes: list, sizings: list) -> TetMesh:
    """`shapes` (one solid each) meshed side by side and put in one `TetMesh`, no point shared between two bodies.
    A triangle's `tri_face` is its face's number in its own body (`faces_of`)."""
    with ThreadPoolExecutor(max_workers=max(1, min(_cores(), len(shapes)))) as pool:
        got = list(pool.map(mesh_body, shapes, sizings))
    start = np.cumsum([0] + [len(g["points"]) for g in got])
    return TetMesh(np.concatenate([g["points"] for g in got]),
                np.concatenate([g["tets"] + s for g, s in zip(got, start)]),
                np.concatenate([g["tris"] + s for g, s in zip(got, start)]),
                np.concatenate([g["tri_face"] for g in got]),
                np.concatenate([np.full(len(g["tets"]), i) for i, g in enumerate(got)]),
                np.concatenate([np.full(len(g["tris"]), i) for i, g in enumerate(got)]))

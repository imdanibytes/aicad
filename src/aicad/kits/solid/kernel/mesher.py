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
from OCP.BRepGProp import BRepGProp
from OCP.BRepTools import BRepTools
from OCP.GProp import GProp_GProps

from aicad.kernel.faces import faces_of
from aicad.kits.solid.elements import Mesh
from aicad.structure.frame import _cores

CHILD = Path(__file__).parent.parent / "netgen_child.py"
TIMEOUT = 600  # s, one body
AREA_OUT = 0.05  # a face's meshed area may differ by this share of its own: more is a face the mesher left out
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


def _area(face) -> float:
    props = GProp_GProps()
    BRepGProp.SurfaceProperties_s(face, props)
    return props.Mass()


def _volume(shape) -> float:
    props = GProp_GProps()
    BRepGProp.VolumeProperties_s(shape, props)
    return props.Mass()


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
    """The numbers of the faces whose triangles do not add up to their area."""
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
    want = np.array([_area(f) for f in faces])
    floor = 0.01 * want.mean()
    return [i for i in range(len(faces)) if abs(got[i] - want[i]) > AREA_OUT * max(want[i], floor)]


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
        body = Mesh(got["points"], got["tets"], got["tris"], got["tri_face"], np.zeros(len(got["tets"]), int),
                    np.zeros(len(got["tris"]), int))
        volume = _volume(shape)
        try:
            out = abs(body.volume() - volume) > VOLUME_OUT * volume
        except ValueError as err:
            why = MeshRefused(str(err))
            continue
        left = _uncovered(shape, got["points"], got["tris"], got["tri_face"])
        if not out and not left:
            return got
        why = MeshRefused(f"the mesh is not the body: {body.volume():.4g} of {volume:.4g}mm³", tuple(left))
    try:
        rough = _run(shape, tried[-1], surface_only=True)
        left = tuple(_uncovered(shape, rough["points"], rough["tris"], rough["tri_face"]))
    except MeshRefused:
        left = ()
    raise MeshRefused(str(why), left or why.faces)


def mesh_bodies(shapes: list, sizings: list) -> Mesh:
    """`shapes` (one solid each) meshed side by side and put in one `Mesh`, no point shared between two bodies.
    A triangle's `tri_face` is its face's number in its own body (`faces_of`)."""
    with ThreadPoolExecutor(max_workers=max(1, min(_cores(), len(shapes)))) as pool:
        got = list(pool.map(mesh_body, shapes, sizings))
    start = np.cumsum([0] + [len(g["points"]) for g in got])
    return Mesh(np.concatenate([g["points"] for g in got]),
                np.concatenate([g["tets"] + s for g, s in zip(got, start)]),
                np.concatenate([g["tris"] + s for g, s in zip(got, start)]),
                np.concatenate([g["tri_face"] for g in got]),
                np.concatenate([np.full(len(g["tets"]), i) for i, g in enumerate(got)]),
                np.concatenate([np.full(len(g["tris"]), i) for i, g in enumerate(got)]))

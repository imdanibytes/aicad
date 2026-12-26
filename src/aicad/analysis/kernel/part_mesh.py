"""The mesh of a part, one for every analysis that reads it (`part_mesh`): stress, heat and bending are on the same
points, so one's field is another's load as it stands.

- **In the part's own axes.** A part keeps its mesh wherever a pose, a sim or a machine puts it; a reader places it
  (`PartMesh.stands`), and a field on it turns with the part.
- **What touches it is drawn on it first** (`drawn`): the line where a neighbour ends becomes an edge of the part, and
  the mesh has points along it. Without that a held foot ends raggedly, differently on each side, and growing warm
  tilts the whole part. A face keeps its number however many pieces it is drawn in.
- **As fine as its finest reader asks.** Every check says what it needs before anything is meshed
  (`Declaration.meshes`, gathered by the run whether or not the run measures it), so an answer never rests on which
  checks ran, or in what order.
- **Finer where a solve finds it must be**: `PartMesh.finer(points)` is the same body meshed again with those points.

`view(backbone, built, asks)` is the mesh as a view a plugin reads, keyed by the part and what touches it."""
from collections.abc import Mapping
from dataclasses import dataclass, field, replace
from functools import cached_property
from itertools import combinations

import numpy as np
from OCP.BRepBuilderAPI import BRepBuilderAPI_MakeVertex
from OCP.BRepClass3d import BRepClass3d_SolidExplorer
from OCP.BRepGProp import BRepGProp
from OCP.gp import gp_Pnt
from OCP.GProp import GProp_GProps
from OCP.TopLoc import TopLoc_Location
from OCP.TopoDS import TopoDS

from aicad.analysis.elements import Sizing, TetMesh, finest
from aicad.analysis.entity_keys import PartKey
from aicad.analysis.facets import AnalysisError
from aicad.analysis.field_mesh import FieldMesh
from aicad.analysis.kernel.mesher import one_body, wall
from aicad.analysis.kernel.stored import identity
from aicad.check_run import current, memo
from aicad.core.graph import root_of
from aicad.kernel.common import distance
from aicad.kernel.faces import FaceKey, area, bounds, edges_of, faces_of, solids_of, vertices_of, volume
from aicad.kernel.history import shapes_of
from aicad.kernel.measure.base import placed_bodies
from aicad.kernel.nondestructive import BooleanFailed, nd_split

TOUCH = 1e-3  # mm: bodies this near touch
SLIVER = 0.05  # of the part's mean wall: a contact narrower than this is not drawn, it would only cost elements
STRIP = 0.25  # of the largest element: what a contact leaves of a face beside it is no narrower, nor are elements finer
SAME = 1e-6  # the share of its volume a body may change by as lines are drawn on it


@dataclass(frozen=True, eq=False)
class MarkedPart:
    """`shape`: one solid with its neighbours' lines on it; `face_of[i]`: the number its face i had before; `apart`: the
    neighbours that touch it whose lines are not on it, and why."""

    shape: object
    face_of: np.ndarray
    apart: Mapping


def drawn(shape, touching: Mapping, size: float = np.inf) -> MarkedPart:
    """`shape` (one solid) with the edges of each of `touching` (name -> body) drawn on it where they touch, to be meshed
    in elements of `size` (mm) at most. One that overlaps it would cut it in pieces, one that leaves a sliver would only
    make elements: those are left out."""
    now, numbers, apart = shape, np.arange(len(faces_of(shape))), {}
    mean = wall(shape)
    contact, beside = SLIVER * mean, STRIP * min(size, mean)
    for name, other in touching.items():
        try:
            split = nd_split(now, other)
        except BooleanFailed as err:
            apart[name] = str(err)
            continue
        solids = solids_of(split.Shape())
        if len(solids) != 1 or abs(volume(solids[0]) - volume(shape)) > SAME * volume(shape):
            apart[name] = "the two overlap"
            continue
        was, slivers = {}, []
        for i, face in enumerate(faces_of(now)):
            pieces = shapes_of(split.Modified(face))
            was |= {FaceKey(piece): numbers[i] for piece in pieces}
            if len(pieces) > 1:
                already = _narrowest(face) / 2  # a face as narrow before is no fault of the neighbour's
                widths = [(_narrowest(TopoDS.Face(piece)), _under(piece, other)) for piece in pieces]
                slivers += [w for w, under in widths if w < min(already, contact if under else beside)]
        if slivers:
            apart[name] = f"a sliver of a face {min(slivers):.2g}mm wide would be left beside it"
            continue
        pieces = faces_of(solids[0])
        if any(FaceKey(f) not in was for f in pieces):
            apart[name] = "a face of it could not be followed"
            continue
        now, numbers = solids[0], np.array([was[FaceKey(f)] for f in pieces])
    return MarkedPart(now, numbers, apart)


def _width(face) -> float:
    """The mean width of `face` (mm): twice its area over its rim."""
    props = GProp_GProps()
    BRepGProp.LinearProperties_s(face, props)
    return 2 * area(face) / max(props.Mass(), 1e-300)


def _narrowest(face) -> float:
    """How wide `face` is at its narrowest (mm): its mean width, or less where two of its edges that do not meet pass."""
    edges = edges_of(face)
    ends = [{FaceKey(v) for v in vertices_of(e)} for e in edges]
    return min(_width(face), *(distance(edges[i], edges[j]) for i, j in combinations(range(len(edges)), 2)
                               if not ends[i] & ends[j]), np.inf)


def _under(face, other) -> bool:
    """Whether `face`, a piece of one split along `other`, is where the two touch."""
    inside = BRepClass3d_SolidExplorer.FindAPointInTheFace_s
    p = gp_Pnt()
    return inside(TopoDS.Face(face), p) and distance(BRepBuilderAPI_MakeVertex(p).Vertex(), other) < TOUCH


def _touches(a, b) -> bool:
    lo, hi = np.array(bounds(a)).reshape(2, 3), np.array(bounds(b)).reshape(2, 3)
    if (lo[0] > hi[1] + TOUCH).any() or (hi[0] > lo[1] + TOUCH).any():
        return False
    return distance(a, b) < TOUCH


def _design(built):
    """The whole evaluated design `built` is of in this run, else itself."""
    run = current()
    return (None if run is None or run.mass is None else run.mass.index.get(id(root_of(built.part)))) or built


def neighbours(built, design=None) -> dict:
    """The parts of the evaluated `design` (None: this run's) that touch `built` as drawn, by path: `Built` each."""
    return {b.part.path: b for b, body in placed_bodies(design or _design(built))
            if b.part is not built.part and _touches(built.shape, body.shape)}


def stands(placement) -> tuple:
    """`(turn (3, 3), shift (3,))` of a part placed so: its own point p is at turn @ p + shift in the world."""
    if placement is None:
        return np.eye(3), np.zeros(3)
    rows = np.array([[placement.Value(i, j) for j in range(1, 5)] for i in range(1, 4)])
    return rows[:, :3], rows[:, 3]


@dataclass(eq=False)
class PartMesh:
    """A part meshed: its body `drawn`, `sizing`, and `el` its ten-node tets, each boundary triangle under the number of
    the part's own face (`faces_of`); `placement` puts it in the world (None: where it was modelled)."""

    drawn: MarkedPart
    sizing: Sizing
    placement: object = None
    _kept: dict = field(default_factory=dict)

    @cached_property
    def el(self) -> TetMesh:
        got = one_body(self.drawn.shape, self.sizing)
        return replace(got, tri_face=self.drawn.face_of[got.tri_face])

    @cached_property
    def mesh(self) -> FieldMesh:
        """The same as fields are kept on it: `skin` every boundary triangle."""
        return FieldMesh(self.el.points, {"tet10": self.el.tets}, {"skin": self.el.tris})

    def finer(self, points: tuple = (), share: float = 1.0) -> "PartMesh":
        """The same body, finer at `points` `(x, y, z, size)` too, in the part's own axes, its largest element `share` of
        this mesh's; the same one each time."""
        return self._sized(self.sizing.finer(points, share))

    def on_a_grid(self, gridded: float) -> "PartMesh":
        """The same body on a regular grid where its faces allow one (`Sizing.gridded`); its own, for 0."""
        return self._sized(replace(self.sizing, gridded=gridded))

    def _sized(self, sizing: Sizing) -> "PartMesh":
        if sizing == self.sizing:
            return self
        return self._kept.setdefault(sizing, PartMesh(self.drawn, sizing, self.placement, self._kept))

    @cached_property
    def stands(self) -> tuple:
        return stands(self.placement)


def _sizing(built, asks) -> Sizing:
    run = current()
    return finest((*asks, *(() if run is None else run.meshes.get(built.part.path, ()))))


def part_mesh(built, asks=(), design=None) -> PartMesh:
    """The one mesh of the evaluated part `built`, as fine as this run's checks and `asks` (`Sizing`s) need, kept for the
    run; `design` as `neighbours` takes it."""
    kept, path = memo("backbone"), built.part.path
    key = ("part_mesh", id(built), _sizing(built, asks))
    if kept is not None and key in kept:
        return kept[key][1]
    solids = solids_of(built.shape)
    if len(solids) != 1:
        raise AnalysisError(f"{path} is {len(solids)} solids: a mesh is of one", path=path, code="needs-body")
    back = TopLoc_Location() if built.placement is None else TopLoc_Location(built.placement.Inverted())
    touching = {name: b.shape.Moved(back) for name, b in neighbours(built, design).items()}
    own = solids[0].Moved(back)
    made = PartMesh(drawn(own, touching, key[-1].on(wall(own)).size), key[-1], built.placement)
    if kept is not None:
        kept[key] = (built, made)
    return made


def view(backbone, built, asks=(), design=None) -> str:
    """The name of the view of `part_mesh` on `backbone`: `PartKey` -> `(PartMesh, "")`. It is keyed by what the mesh is
    made from: the part, what touches it, where each stands, and the sizing."""
    name = f"part_mesh:{built.part.path}:{_sizing(built, asks)!r}"

    def digest():
        made = [identity(b) for b in (built, *neighbours(built, design).values())]
        return None if None in made else f"{name}:{made}"
    backbone.provide(name, lambda: ({PartKey(built.part.path): (part_mesh(built, asks, design), "")}, {}), digest)
    return name

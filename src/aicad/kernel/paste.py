"""A solid joined to a body along faces it shares with it, by its outline: `pasted`.

A union finds where two bodies' skins cross. Where the added solid lies on the body along a freeform face and leaves
it tangentially (a round, `kernel.marched`), its skins do not cross but coincide and touch, and OCCT's union looks
for the crossing for minutes, or fails. Nothing is unknown there: the shared faces are given. So each
face of the body the solid lies on is split along the solid's edges, one face at a time, what the solid covers is
dropped from both, and the rest is sewn; a face of the solid that runs on past the body's keeps what does. It is a
union only where the solid lies wholly outside the body; one that does not close is refused (None)."""
from collections.abc import Hashable

from OCP.BRepAdaptor import BRepAdaptor_Curve
from OCP.BRepBuilderAPI import BRepBuilderAPI_Copy, BRepBuilderAPI_MakeVertex, BRepBuilderAPI_Sewing
from OCP.BRepFeat import BRepFeat_SplitShape
from OCP.BRepTools import BRepTools
from OCP.gp import gp_Pnt
from OCP.ShapeFix import ShapeFix_Solid
from OCP.TopAbs import TopAbs_SHELL
from OCP.TopoDS import TopoDS

from aicad.kernel.common import distance
from aicad.kernel.faces import FaceKey, edge_length, edges_of, faces_of, inner_point_of_face, sound_solid, surface_props
from aicad.kernel.nondestructive import BooleanFailed, nd_split
from aicad.kernel.tagged import TaggedShape

ON = 1e-5  # mm: a point this near a face lies on it
SEW = 1e-3  # mm: the sewing tolerance
FUZZY = 1e-4  # mm: an edge of the solid this near one of the body's is it: as near as a round is followed (`marched.FIT`)


def _lies_on(face, others: list) -> list:
    """Those of `others` that a point inside `face` lies on."""
    q = inner_point_of_face(face)
    if q is None:
        return []
    vertex = BRepBuilderAPI_MakeVertex(gp_Pnt(*q)).Vertex()
    return [f for f in others if distance(vertex, f) < ON]


def _area(face) -> float:
    return surface_props(face).Mass()


def _hair(face) -> bool:
    """Whether `face` is thinner than the sewing closes: a sliver a split left between two edges meant as one."""
    return _area(face) < SEW / 2 * sum(edge_length(e) for e in edges_of(face))


def _pieces(face, others: list) -> list:
    """`face` split along the edges of `others`, faces of its own surface. The splitter looks for where they cross it
    and can miss an outline that lies in it whole (OCCT-1032); that is then laid on it as it is."""
    split = faces_of(nd_split(face, *(e for f in others for e in edges_of(f)), fuzzy=FUZZY).Shape())
    if len(split) > 1 or not all(_within(f, [face]) for f in others):
        return split
    own = TopoDS.Face(BRepBuilderAPI_Copy(face).Shape())
    laid = BRepFeat_SplitShape(own)
    try:
        for f in others:
            laid.Add(BRepTools.OuterWire_s(f), own)
        laid.Build()
    except Exception as err:  # OCCT's own exceptions, whatever class the platform gives them (OCCT-064)
        raise BooleanFailed("lay an outline on a face") from err
    return faces_of(laid.Shape()) if laid.IsDone() else split


def _within(face, others: list) -> bool:
    """Whether every edge of `face` lies on `others`, so none of it is off them."""
    def on(edge) -> bool:
        curve = BRepAdaptor_Curve(edge)
        a, b = curve.FirstParameter(), curve.LastParameter()
        return all(min(distance(BRepBuilderAPI_MakeVertex(curve.Value(a + (b - a) * i / 16)).Vertex(), f)
                       for f in others) < ON for i in range(17))
    return all(on(e) for e in edges_of(face))


def pasted(body: TaggedShape, solid: TaggedShape, feature: Hashable) -> TaggedShape | None:
    """`body` and `solid` joined along the faces they share (see the module docstring); None when they do not simply
    meet along faces."""
    skin, added = faces_of(body.shape), faces_of(solid.shape)
    kept: list[tuple] = []  # (face, tags)
    covers: dict = {}  # a face of the body: the solid's faces, or pieces of them, that lie on it
    try:
        for t in added:
            tags = solid.table.faces.get(FaceKey(t), frozenset())
            on = _lies_on(t, skin)
            for piece in [t] if not on or _within(t, on) else _pieces(t, on):
                for f in (under := _lies_on(piece, on)):
                    covers.setdefault(FaceKey(f), []).append(piece)
                if not under and not _hair(piece):
                    kept.append((piece, tags))
        if not covers:
            return None
        covered = 0.0
        for f in skin:
            tags, cover = body.table.faces.get(FaceKey(f), frozenset()), covers.get(FaceKey(f))
            for piece in _pieces(f, cover) if cover else [f]:
                if cover and _lies_on(piece, cover):
                    covered += _area(piece)
                elif not _hair(piece):
                    kept.append((piece, tags))
    except BooleanFailed:
        return None
    laid = [t for cover in covers.values() for t in cover]
    if abs(covered - sum(map(_area, laid))) > SEW * sum(edge_length(e) for t in laid for e in edges_of(t)):
        return None
    sewing = BRepBuilderAPI_Sewing(SEW)
    for f, _ in kept:
        sewing.Add(f)
    sewing.Perform()
    shape = sewing.SewedShape()
    if sewing.NbFreeEdges() or shape.IsNull() or shape.ShapeType() != TopAbs_SHELL:
        return None
    out = ShapeFix_Solid().SolidFromShell(TopoDS.Shell(shape))
    if not sound_solid(out):
        return None
    faces: dict = {FaceKey(f): frozenset() for f in faces_of(out)}
    for f, tags in kept:
        image = FaceKey(TopoDS.Face(sewing.Modified(f)) if sewing.IsModified(f) else f)
        if image not in faces:
            return None
        faces[image] |= tags
    return TaggedShape(out, body.table.advance(faces, feature), {**body.frames, **solid.frames})

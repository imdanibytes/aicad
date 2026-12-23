"""A solid joined to a body along faces it shares with it, by its outline: `pasted`.

A union finds where two bodies' skins cross. Where the added solid lies on the body along a freeform face and leaves
it tangentially (a round, `kernel.marched`), its skins do not cross but coincide and touch, and OCCT's union looks
for the crossing for minutes, or fails. Nothing is unknown there: the shared faces are given. So each
face of the body the solid lies on is split along the solid's edges, one face at a time, what the solid covers is
dropped from both, and the rest is sewn. It is a union only where the solid lies wholly outside the body and every
shared face of it wholly on the body's skin; anything else is refused (None), for a boolean to do."""
from collections.abc import Hashable

from OCP.BRepBuilderAPI import BRepBuilderAPI_MakeVertex, BRepBuilderAPI_Sewing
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


def _lies_on(face, others: list) -> list:
    """Those of `others` that a point inside `face` lies on."""
    q = inner_point_of_face(face)
    if q is None:
        return []
    vertex = BRepBuilderAPI_MakeVertex(gp_Pnt(*q)).Vertex()
    return [f for f in others if distance(vertex, f) < ON]


def pasted(body: TaggedShape, solid: TaggedShape, feature: Hashable) -> TaggedShape | None:
    """`body` and `solid` joined along the faces they share (see the module docstring); None when they do not simply
    meet along faces."""
    skin, added = faces_of(body.shape), faces_of(solid.shape)
    shared = [(t, on) for t in added if (on := _lies_on(t, skin))]
    if not shared:
        return None
    cover = [t for t, _ in shared]
    kept: list[tuple] = []  # (face, tags)
    covered = 0.0
    touched = {FaceKey(f): f for _, on in shared for f in on}
    try:
        for f in skin:
            tags = body.table.faces.get(FaceKey(f), frozenset())
            if FaceKey(f) not in touched:
                kept.append((f, tags))
                continue
            for piece in faces_of(nd_split(f, *(e for t in cover for e in edges_of(t))).Shape()):
                if _lies_on(piece, cover):
                    covered += surface_props(piece).Mass()
                else:
                    kept.append((piece, tags))
    except BooleanFailed:
        return None
    slack = SEW * sum(edge_length(e) for t in cover for e in edges_of(t))
    if abs(covered - sum(surface_props(t).Mass() for t in cover)) > slack:
        return None  # part of a shared face lies off the body's skin
    kept += [(t, solid.table.faces.get(FaceKey(t), frozenset())) for t in added if not any(t.IsSame(c) for c in cover)]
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

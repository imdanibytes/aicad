"""`resin.PryNotch` built (its `applied_by`): boxes cut out of the edge between the face on the build plate and a side."""
import numpy as np
from OCP.BRep import BRep_Tool
from OCP.BRepBuilderAPI import BRepBuilderAPI_MakeFace, BRepBuilderAPI_MakePolygon
from OCP.BRepPrimAPI import BRepPrimAPI_MakePrism
from OCP.gp import gp_Pnt, gp_Vec

from aicad.core.graph import ModelError
from aicad.kernel.faces import FaceKey, faces_of, plane_normal, vertices_of
from aicad.kernel.feature_apply import face_set, local_frame
from aicad.kernel.op_guards import cut
from aicad.kernel.ops import compound
from aicad.kernel.tagged import TaggedShape
from aicad.kits.resin.kernel.way_under import OnPlate
from aicad.kits.resin.resin_settings import FILLS, opening
from aicad.refs.tags import Tag, TagTable

PAST = 1.0  # mm: how far the box starts outside the part
SQUARE = 1e-6
FOOT = 4.0  # mm: what is left of the side's edge on the plate, between its corner and the first notch


def apply(feature, body: TaggedShape | None, datums: dict, roles: dict, drilled: dict | None) -> TaggedShape:
    if body is None:
        raise ModelError(f"needs a body to cut the notch into, at {feature.plate}", path=feature.path, code="needs-body",
                         source=feature._source)
    plate, side = (local_frame(body, datums, ref, feature, roles) for ref in (feature.plate, feature.side))
    down, out = np.asarray(plate.n, float), np.asarray(side.n, float)
    if abs(down @ out) > SQUARE:
        raise ModelError(f"PryNotch's side, {feature.side}, must stand square to the face on the build plate, "
                         f"{feature.plate}", path=feature.path, code="bad-feature-args", source=feature._source)
    along, (wide, deep, high) = np.cross(down, out), feature.size
    face = np.asarray(side.point(0, 0), float)
    edge = face + ((np.asarray(plate.point(0, 0), float) - face) @ down) * down
    ends = [float(np.dot(BRep_Tool.Pnt_s(v).Coord(), along))
            for key in face_set(body, feature.side, feature, roles) for v in vertices_of(key.face)]
    near, far = min(ends), max(ends)
    edge += ((near + far) / 2 - edge @ along + feature.shift) * along  # the middle of the side
    reach = far - near - wide - 2 * FOOT  # from the first notch's middle to the last's
    count = feature.notches or (2 if reach > wide else 1)
    if count > 1 and reach / (count - 1) <= wide:
        raise ModelError(f"PryNotch count={count} notches {wide:g}mm wide run into each other along {feature.side}, "
                         f"{far - near:.3g}mm long", path=feature.path, code="bad-feature-args", source=feature._source)
    boxes, places = [], np.linspace(-reach / 2, reach / 2, count) if count > 1 else (0.0,)
    if feature.fill:
        laid = OnPlate(body.shape, -down)
        over = [laid.outline([edge + (at + x) * along - y * out for x, y in
                              ((-wide / 2, 0), (wide / 2, 0), (wide / 2, deep), (-wide / 2, deep))]) for at in places]
        high = opening(high, feature.fill, laid.tall(over, 0.0, high + feature.fill * (1 + 1 / FILLS)).max())
    for at in places:
        base = BRepBuilderAPI_MakePolygon()
        start = edge + (at - wide / 2) * along
        for x, z in ((-deep, -high), (PAST, -high), (PAST, PAST), (-deep, PAST)):
            base.Add(gp_Pnt(*map(float, start + x * out + z * down)))
        base.Close()
        outline = BRepBuilderAPI_MakeFace(base.Wire(), True).Face()
        boxes.append(TaggedShape(BRepPrimAPI_MakePrism(outline, gp_Vec(*map(float, wide * along))).Shape(), TagTable({})))
    tool = compound(boxes).shape
    tags = {}
    for face in faces_of(tool):
        n = np.asarray(plane_normal(face), float)
        role = "end" if abs(n @ along) > 0.5 else "roof" if n @ down < -0.5 else "back" if n @ out < -0.5 else None
        tags[FaceKey(face)] = frozenset() if role is None else frozenset({Tag(feature, role)})
    return cut(body, TaggedShape(tool, TagTable(tags)), feature)

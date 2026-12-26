"""`resin.PryNotch` built (its `applied_by`): a box cut out of the edge between the face on the build plate and a side."""
import numpy as np
from OCP.BRepBuilderAPI import BRepBuilderAPI_MakeFace, BRepBuilderAPI_MakePolygon
from OCP.BRepPrimAPI import BRepPrimAPI_MakePrism
from OCP.gp import gp_Pnt, gp_Vec

from aicad.core.graph import ModelError
from aicad.kernel.faces import FaceKey, faces_of, plane_normal
from aicad.kernel.feature_apply import local_frame
from aicad.kernel.op_guards import cut
from aicad.kernel.tagged import TaggedShape
from aicad.refs.tags import Tag, TagTable

PAST = 1.0  # mm: how far the box starts outside the part
SQUARE = 1e-6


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
    middle = np.asarray(side.point(0, 0), float)
    edge = middle + ((np.asarray(plate.point(0, 0), float) - middle) @ down) * down + feature.shift * along
    base = BRepBuilderAPI_MakePolygon()
    for x, z in ((-deep, -high), (PAST, -high), (PAST, PAST), (-deep, PAST)):
        base.Add(gp_Pnt(*map(float, edge + x * out + z * down - wide / 2 * along)))
    base.Close()
    box = BRepPrimAPI_MakePrism(BRepBuilderAPI_MakeFace(base.Wire(), True).Face(), gp_Vec(*map(float, wide * along))).Shape()
    tags = {}
    for face in faces_of(box):
        n = np.asarray(plane_normal(face), float)
        role = "end" if abs(n @ along) > 0.5 else "roof" if n @ down < -0.5 else "back" if n @ out < -0.5 else None
        tags[FaceKey(face)] = frozenset() if role is None else frozenset({Tag(feature, role)})
    return cut(body, TaggedShape(box, TagTable(tags)), feature)

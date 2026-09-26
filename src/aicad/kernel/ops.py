"""Tagged primitives and operations. Every op returns a new TaggedShape."""
from OCP.BRepAlgoAPI import BRepAlgoAPI_Cut, BRepAlgoAPI_Fuse
from OCP.BRepFilletAPI import BRepFilletAPI_MakeFillet
from OCP.BRepPrimAPI import BRepPrimAPI_MakeBox, BRepPrimAPI_MakeCylinder
from OCP.gp import gp_Ax2, gp_Dir, gp_Pnt
from OCP.ShapeUpgrade import ShapeUpgrade_UnifySameDomain
from OCP.TopAbs import TopAbs_FACE
from OCP.TopoDS import TopoDS_Edge

from aicad.kernel.faces import FaceKey, centroid, faces_of, is_planar
from aicad.kernel.history import propagate
from aicad.kernel.tagged import KernelOpError, TaggedShape
from aicad.refs.tags import Tag, TagTable

Vec = tuple[float, float, float]


def _new(shape, path: str, roles: dict) -> TaggedShape:
    faces = {FaceKey(f): frozenset() for f in faces_of(shape)}
    for role, face in roles.items():
        faces[FaceKey(face)] = frozenset({Tag(path, role)})
    return TaggedShape(shape, TagTable(faces))


def box(path: str, dx: float, dy: float, dz: float, at: Vec = (0, 0, 0)) -> TaggedShape:
    """Axis-aligned box from `at`. Roles by outward normal:
    top +Z, bottom -Z, front -Y, back +Y, left -X, right +X."""
    mb = BRepPrimAPI_MakeBox(gp_Pnt(*at), dx, dy, dz)
    shape = mb.Shape()
    # OCCT names faces differently (its "Front" is +X); map to ours explicitly.
    roles = {
        "top": mb.TopFace(), "bottom": mb.BottomFace(),
        "front": mb.LeftFace(), "back": mb.RightFace(),
        "left": mb.BackFace(), "right": mb.FrontFace(),
    }
    return _new(shape, path, roles)


def cylinder(path: str, r: float, h: float, at: Vec = (0, 0, 0), axis: Vec = (0, 0, 1)) -> TaggedShape:
    """Cylinder with its base centred on `at`. Roles: side, bottom (at `at`), top."""
    shape = BRepPrimAPI_MakeCylinder(gp_Ax2(gp_Pnt(*at), gp_Dir(*axis)), r, h).Shape()
    roles = {}
    for face in faces_of(shape):
        if not is_planar(face):
            roles["side"] = face
        else:
            offset = sum((c - a) * n for c, a, n in zip(centroid(face), at, axis))
            roles["bottom" if abs(offset) < 1e-9 else "top"] = face
    return _new(shape, path, roles)


def cut(target: TaggedShape, tool: TaggedShape, path: str) -> TaggedShape:
    op = BRepAlgoAPI_Cut(target.shape, tool.shape)
    if not op.IsDone():
        raise KernelOpError(path, "boolean cut failed")
    table = propagate(target.table.union(tool.table), op, op.Shape(), path)
    return TaggedShape(op.Shape(), table)


def fuse(a: TaggedShape, b: TaggedShape, path: str) -> TaggedShape:
    """Union, then merge coplanar faces so one logical surface is one face."""
    op = BRepAlgoAPI_Fuse(a.shape, b.shape)
    if not op.IsDone():
        raise KernelOpError(path, "boolean fuse failed")
    table = propagate(a.table.union(b.table), op, op.Shape(), path)
    unify = ShapeUpgrade_UnifySameDomain(op.Shape(), True, True, True)
    unify.Build()
    table = propagate(table, unify.History(), unify.Shape(), path)
    return TaggedShape(unify.Shape(), table)


def fillet(target: TaggedShape, edges: list[TopoDS_Edge], r: float, path: str) -> TaggedShape:
    """Round `edges`. New faces are tagged `<path>.faces`."""
    op = BRepFilletAPI_MakeFillet(target.shape)
    for edge in edges:
        op.Add(r, edge)
    op.Build()
    if not op.IsDone():
        raise KernelOpError(path, f"fillet r={r} failed")
    extra = {
        FaceKey(g): {Tag(path, "faces")}
        for edge in edges
        for g in op.Generated(edge)
        if g.ShapeType() == TopAbs_FACE
    }
    return TaggedShape(op.Shape(), propagate(target.table, op, op.Shape(), path, extra))

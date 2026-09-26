"""Tagged primitives and operations. Every op returns a new TaggedShape."""
from OCP.BRepAlgoAPI import BRepAlgoAPI_Cut, BRepAlgoAPI_Fuse
from OCP.BRepFilletAPI import BRepFilletAPI_MakeFillet
from OCP.BRepOffsetAPI import BRepOffsetAPI_MakeThickSolid
from OCP.BRepPrimAPI import BRepPrimAPI_MakeBox, BRepPrimAPI_MakeCylinder
from OCP.collections import List_TopoDS_Shape
from OCP.gp import gp_Ax2, gp_Dir, gp_Pnt
from OCP.ShapeUpgrade import ShapeUpgrade_UnifySameDomain
from OCP.TopAbs import TopAbs_FACE, TopAbs_VERTEX
from OCP.TopExp import TopExp_Explorer
from OCP.TopoDS import TopoDS, TopoDS_Edge

from aicad.kernel.faces import FaceKey, centroid, faces_of, is_planar, volume
from aicad.kernel.history import propagate
from aicad.kernel.tagged import KernelOpError, TaggedShape
from aicad.refs.faceset import FaceSet
from aicad.refs.tags import Tag, TagTable

Vec = tuple[float, float, float]


def _shape_or_raise(op, path: str, message: str):
    """Run `op.Build()` if present, then fetch `op.Shape()`, translating a
    raw OCCT failure (not-done flag or exception) into `KernelOpError`. Some
    builders (e.g. `ShapeUpgrade_UnifySameDomain`) have no `IsDone()`."""
    build = getattr(op, "Build", None)
    is_done = getattr(op, "IsDone", None)
    try:
        if build is not None:
            build()
        if is_done is not None and not is_done():
            raise KernelOpError(path, message)
        return op.Shape()
    except KernelOpError:
        raise
    except Exception as err:
        raise KernelOpError(path, message) from err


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
    shape = _shape_or_raise(op, path, "boolean cut failed")
    table = propagate(target.table.union(tool.table), op, shape, path)
    return TaggedShape(shape, table)


def fuse(a: TaggedShape, b: TaggedShape, path: str) -> TaggedShape:
    """Union, then merge coplanar faces so one logical surface is one face."""
    op = BRepAlgoAPI_Fuse(a.shape, b.shape)
    shape = _shape_or_raise(op, path, "boolean fuse failed")
    table = propagate(a.table.union(b.table), op, shape, path)
    unify = ShapeUpgrade_UnifySameDomain(shape, True, True, True)
    unify_shape = _shape_or_raise(unify, path, "coplanar-face merge failed")
    table = propagate(table, unify.History(), unify_shape, path)
    return TaggedShape(unify_shape, table)


def _corner_faces(op, edges: list[TopoDS_Edge]) -> set:
    """Vertex-blend faces at the ends of filleted edges, keyed by `FaceKey`."""
    keys = set()
    for edge in edges:
        explorer = TopExp_Explorer(edge, TopAbs_VERTEX)
        while explorer.More():
            vertex = TopoDS.Vertex(explorer.Current())
            for g in op.Generated(vertex):
                if g.ShapeType() == TopAbs_FACE:
                    keys.add(FaceKey(g))
            explorer.Next()
    return keys


def fillet(target: TaggedShape, edges: list[TopoDS_Edge], r: float, path: str) -> TaggedShape:
    """Round `edges`. New faces, including vertex-blend corner faces, are
    tagged `<path>.faces`."""
    op = BRepFilletAPI_MakeFillet(target.shape)
    for edge in edges:
        op.Add(r, edge)
    shape = _shape_or_raise(op, path, f"fillet r={r} failed")
    extra = {
        FaceKey(g): {Tag(path, "faces")}
        for edge in edges
        for g in op.Generated(edge)
        if g.ShapeType() == TopAbs_FACE
    }
    for key in _corner_faces(op, edges):
        extra.setdefault(key, set()).add(Tag(path, "faces"))
    return TaggedShape(shape, propagate(target.table, op, shape, path, extra))


def shell(target: TaggedShape, openings: FaceSet, thickness: float, path: str) -> TaggedShape:
    """Hollow inward by `thickness`, removing `openings`.

    New inner faces are tagged `<path>.inner.<role>` after the outer face they
    offset from; the ring left where an opening was is tagged `<path>.rim`.
    OCCT reports an opening as *modified into* the rim, so openings are passed
    as `consumed`: their tags end here and resolve empty, attributed to `path`.
    """
    removed = List_TopoDS_Shape()
    for key in openings:
        removed.Append(key.face)
    op = BRepOffsetAPI_MakeThickSolid()
    op.MakeThickSolidByJoin(target.shape, removed, -thickness, 1e-3)
    shape = _shape_or_raise(op, path, f"shell thickness={thickness} failed")
    generated_any = any(True for f in faces_of(target.shape) for _ in op.Generated(f))
    if not generated_any or volume(shape) >= volume(target.shape):
        raise KernelOpError(path, f"shell thickness={thickness} did not hollow the solid")
    opening_keys = set(openings)
    extra: dict[FaceKey, set[Tag]] = {}
    for key, tags in target.table.faces.items():
        if key in opening_keys:
            images, new_tags = op.Modified(key.face), {Tag(path, "rim")}
        else:
            images, new_tags = op.Generated(key.face), {Tag(path, f"inner.{t.role}") for t in tags}
        for image in images:
            if image.ShapeType() == TopAbs_FACE:
                extra.setdefault(FaceKey(image), set()).update(new_tags)
    table = propagate(target.table, op, shape, path, extra, consumed=opening_keys)
    return TaggedShape(shape, table)

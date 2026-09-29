"""Face identity and geometry queries over OpenCascade shapes."""
from OCP.Bnd import Bnd_Box
from OCP.BRepAdaptor import BRepAdaptor_Surface
from OCP.BRepBndLib import BRepBndLib
from OCP.BRepBuilderAPI import BRepBuilderAPI_MakeVertex
from OCP.BRepClass import BRepClass_FaceClassifier
from OCP.BRepExtrema import BRepExtrema_DistShapeShape
from OCP.BRepCheck import BRepCheck_Analyzer
from OCP.BRepGProp import BRepGProp
from OCP.collections import IndexedMap_TopoDS_Shape_TopTools_ShapeMapHasher as ShapeMap
from OCP.GeomAbs import GeomAbs_Plane
from OCP.GProp import GProp_GProps
from OCP.gp import gp_Pnt
from OCP.TopAbs import TopAbs_EDGE, TopAbs_FACE, TopAbs_OUT, TopAbs_REVERSED, TopAbs_SOLID, TopAbs_VERTEX
from OCP.TopExp import TopExp
from OCP.TopoDS import TopoDS, TopoDS_Edge, TopoDS_Face, TopoDS_Shape, TopoDS_Solid, TopoDS_Vertex

from aicad.errors import AicadError


class FaceKey:
    """Hashable face identity. Two keys are equal when the faces are the same
    topological face (orientation ignored), which is what tag tracking needs."""

    __slots__ = ("face",)

    def __init__(self, face: TopoDS_Face):
        self.face = face

    def __hash__(self) -> int:
        return hash(self.face)

    def __eq__(self, other: object) -> bool:
        return isinstance(other, FaceKey) and self.face.IsSame(other.face)


def faces_of(shape: TopoDS_Shape) -> list[TopoDS_Face]:
    return _unique(shape, TopAbs_FACE, TopoDS.Face)


def edges_of(shape: TopoDS_Shape) -> list[TopoDS_Edge]:
    return _unique(shape, TopAbs_EDGE, TopoDS.Edge)


def vertices_of(shape: TopoDS_Shape) -> list[TopoDS_Vertex]:
    return _unique(shape, TopAbs_VERTEX, TopoDS.Vertex)


def solids_of(shape: TopoDS_Shape) -> list[TopoDS_Solid]:
    return _unique(shape, TopAbs_SOLID, TopoDS.Solid)


def edges_of_keys(keys) -> list[TopoDS_Edge]:
    """Unique edges of the faces behind `keys` (FaceKeys), deduped by `IsSame`."""
    edges = ShapeMap()
    for key in keys:
        TopExp.MapShapes_s(key.face, TopAbs_EDGE, edges)
    return [TopoDS.Edge(edges.FindKey(i)) for i in range(1, edges.Extent() + 1)]


def _unique(shape, kind, cast):
    """Sub-shapes of `kind`, deduped by `IsSame` (not by hash), in explorer order."""
    found = ShapeMap()
    TopExp.MapShapes_s(shape, kind, found)
    return [cast(found.FindKey(i)) for i in range(1, found.Extent() + 1)]


def _props(face: TopoDS_Face) -> GProp_GProps:
    props = GProp_GProps()
    BRepGProp.SurfaceProperties_s(face, props)
    return props


def area(face: TopoDS_Face) -> float:
    return _props(face).Mass()


def centroid(face: TopoDS_Face) -> tuple[float, float, float]:
    c = _props(face).CentreOfMass()
    return (c.X(), c.Y(), c.Z())


def is_planar(face: TopoDS_Face) -> bool:
    return BRepAdaptor_Surface(face).GetType() == GeomAbs_Plane


def plane_normal(face: TopoDS_Face) -> tuple[float, float, float]:
    """Outward unit normal of a planar face."""
    surface = BRepAdaptor_Surface(face)
    if surface.GetType() != GeomAbs_Plane:
        raise AicadError("plane_normal() needs a planar face", code="not-planar")
    plane = surface.Plane()
    d = plane.Axis().Direction()
    sign = -1.0 if face.Orientation() == TopAbs_REVERSED else 1.0
    if not plane.Position().Direct():
        # A left-handed plane (OCCT's chamfer builder makes them) has its
        # surface normal, X x Y, opposite to its axis.
        sign = -sign
    return (sign * d.X(), sign * d.Y(), sign * d.Z())


def is_valid(shape: TopoDS_Shape) -> bool:
    return BRepCheck_Analyzer(shape).IsValid()


def volume(shape: TopoDS_Shape) -> float:
    props = GProp_GProps()
    BRepGProp.VolumeProperties_s(shape, props)
    return props.Mass()


def bounds(shape: TopoDS_Shape) -> tuple[float, float, float, float, float, float]:
    """Axis-aligned bounds (xmin, ymin, zmin, xmax, ymax, zmax)."""
    box = Bnd_Box()
    BRepBndLib.Add_s(shape, box)
    lo, hi = box.CornerMin(), box.CornerMax()
    return (lo.X(), lo.Y(), lo.Z(), hi.X(), hi.Y(), hi.Z())


def shared_edges(keys_a, keys_b) -> list[TopoDS_Edge]:
    """Edges that lie on both face sets (by `IsSame`)."""
    b_edges = ShapeMap()
    for key in keys_b:
        TopExp.MapShapes_s(key.face, TopAbs_EDGE, b_edges)
    return [e for e in edges_of_keys(keys_a) if b_edges.Contains(e)]


def pierced_at(face: TopoDS_Face, walls, point, radius: float, tol: float = 1e-6) -> bool:
    """Whether a hole passes through the planar `face` at `point` (on its
    plane): `point` is off the face's material, and an edge the face shares
    with one of the hole wall faces `walls` (`FaceKey`s) runs within
    `radius` of it. Never raises: a failed query is `False`."""
    try:
        p = gp_Pnt(*point)
        if BRepClass_FaceClassifier(face, p, tol).State() != TopAbs_OUT:
            return False
        vertex = BRepBuilderAPI_MakeVertex(p).Vertex()
        for edge in shared_edges([FaceKey(face)], walls):
            dist = BRepExtrema_DistShapeShape(vertex, edge)
            if dist.IsDone() and dist.Value() <= radius + tol:
                return True
        return False
    except Exception:  # an OCCT failure: not shown to pass through
        return False

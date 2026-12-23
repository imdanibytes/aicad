"""Face identity and geometry queries over OpenCascade shapes."""
from OCP.BOPTools import BOPTools_AlgoTools3D
from OCP.Bnd import Bnd_Box
from OCP.BRep import BRep_Tool
from OCP.BRepAdaptor import BRepAdaptor_Curve, BRepAdaptor_Surface
from OCP.BRepBndLib import BRepBndLib
from OCP.BRepBuilderAPI import BRepBuilderAPI_MakeVertex
from OCP.BRepClass import BRepClass_FaceClassifier
from OCP.BRepClass3d import BRepClass3d_SolidClassifier
from OCP.BRepExtrema import BRepExtrema_DistShapeShape
from OCP.BRepCheck import BRepCheck_Analyzer
from OCP.BRepGProp import BRepGProp
from OCP.collections import IndexedMap_TopoDS_Shape_TopTools_ShapeMapHasher as ShapeMap
from OCP.GeomAbs import (
    GeomAbs_Circle, GeomAbs_Cone, GeomAbs_Cylinder, GeomAbs_Ellipse, GeomAbs_Line, GeomAbs_Plane, GeomAbs_Sphere,
    GeomAbs_Torus,
)
from OCP.GProp import GProp_GProps
from OCP.IntTools import IntTools_Context
from OCP.gp import gp_Dir, gp_Lin, gp_Pnt, gp_Pnt2d
from OCP.TopAbs import TopAbs_EDGE, TopAbs_FACE, TopAbs_IN, TopAbs_OUT, TopAbs_REVERSED, TopAbs_SHELL, TopAbs_SOLID, TopAbs_VERTEX
from OCP.TopExp import TopExp
from OCP.TopoDS import TopoDS, TopoDS_Edge, TopoDS_Face, TopoDS_Shape, TopoDS_Shell, TopoDS_Solid, TopoDS_Vertex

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


def shells_of(shape: TopoDS_Shape) -> list[TopoDS_Shell]:
    return _unique(shape, TopAbs_SHELL, TopoDS.Shell)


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
    """OCCT's default-accuracy volume: fast, and exact only on an analytic
    shape (`is_analytic`). A number the user reads comes from
    `volume_props`."""
    props = GProp_GProps()
    BRepGProp.VolumeProperties_s(shape, props)
    return props.Mass()


# OCCT's default-accuracy volume integration is exact on planes, cylinders,
# cones, spheres and tori bounded by lines, circles and ellipses (float
# rounding: within 4e-14 of bodies to 4.8e11mm3). On a freeform (BSpline,
# offset, swept...) face it is not: on the ops fuzz's filleted chamfer it
# was off by 8e-4 of the body (1.6mm3 of 2026mm3), on a filleted drafted D
# shape by 1.8e-8. Nor on analytic faces trimmed by a BSpline edge (where
# two cylinders meet, say): on a pipe tee of r20 and r19.5 pipes it was off
# by 1.3e-5 of the body (2.5mm3). Such a shape is integrated at a requested
# relative accuracy of `EXACT_EPS`, which converged there to 1e-11mm3
# (about 10 times slower: 0.05-0.1s on those bodies). OCCT's adaptive
# estimate is not a guarantee: on a box with its fillets converted to
# BSplines it was 4.7e-10 off the closed form. Used by every volume, mass,
# area and centre the user reads (`measure`, `mass`, `query`, the overlaps
# of `no_interference` and `fits`); the boolean guards integrate tool-sized
# shapes at their own accuracy (`ops._guard_volume`).
ANALYTIC = (GeomAbs_Plane, GeomAbs_Cylinder, GeomAbs_Cone, GeomAbs_Sphere, GeomAbs_Torus)
ANALYTIC_EDGES = (GeomAbs_Line, GeomAbs_Circle, GeomAbs_Ellipse)
EXACT_EPS = 1e-10


# An area's default integration is exact on the same surfaces but the
# torus: on a fillet's torus faces it was off by 1.3e-7 of the face (a
# body's volume across them stayed within 4e-16). A BSpline edge spoils it
# as it does a volume (1.6e-5 of the pipe tee's area).
AREA_ANALYTIC = (GeomAbs_Plane, GeomAbs_Cylinder, GeomAbs_Cone, GeomAbs_Sphere)


def is_analytic(*shapes: TopoDS_Shape, kinds=ANALYTIC) -> bool:
    """Every face of `shapes` is a plane, cylinder, cone, sphere or torus
    (or of `kinds`), and every edge a line, circle or ellipse (a degenerate
    edge, a sphere's pole, has no curve and is skipped): where OCCT's
    default-accuracy integration is exact."""
    return (all(BRepAdaptor_Surface(f).GetType() in kinds for s in shapes for f in faces_of(s))
            and all(BRep_Tool.Degenerated_s(e) or BRepAdaptor_Curve(e).GetType() in ANALYTIC_EDGES
                    for s in shapes for e in edges_of(s)))


def exact_volume(shape: TopoDS_Shape) -> float:
    """The volume at a requested relative accuracy of `EXACT_EPS`."""
    return volume_props(shape, exact=True).Mass()


def volume_props(shape: TopoDS_Shape, exact: bool | None = None) -> GProp_GProps:
    """Volume properties (`Mass()` the volume, `CentreOfMass()`): at OCCT's
    default accuracy on an analytic shape, else to `EXACT_EPS` (above).
    `exact` forces one or the other."""
    props = GProp_GProps()
    if exact is None:
        exact = not is_analytic(shape)
    if exact:
        BRepGProp.VolumeProperties_s(shape, props, EXACT_EPS)
    else:
        BRepGProp.VolumeProperties_s(shape, props)
    return props


def surface_props(shape: TopoDS_Shape) -> GProp_GProps:
    """Area properties (`Mass()` the area, `CentreOfMass()` its centre), as
    `volume_props`: OCCT's default accuracy is off on a freeform face by
    about as much for an area (3e-7 of a face on the filleted D shape),
    and on a torus too (`AREA_ANALYTIC`), so such a shape is integrated to
    `EXACT_EPS`. For areas and centres the user reads; `area` and
    `centroid` stay fast for the kernel's own use."""
    props = GProp_GProps()
    if is_analytic(shape, kinds=AREA_ANALYTIC):
        BRepGProp.SurfaceProperties_s(shape, props)
    else:
        BRepGProp.SurfaceProperties_s(shape, props, EXACT_EPS)
    return props


def bounds(shape: TopoDS_Shape) -> tuple[float, float, float, float, float, float]:
    """Axis-aligned bounds (xmin, ymin, zmin, xmax, ymax, zmax)."""
    box = Bnd_Box()
    BRepBndLib.Add_s(shape, box)
    lo, hi = box.CornerMin(), box.CornerMax()
    return (lo.X(), lo.Y(), lo.Z(), hi.X(), hi.Y(), hi.Z())


def extent_along(shape: TopoDS_Shape, origin, n) -> tuple[float, float]:
    """`(lo, hi)`: the least and greatest signed distance of `shape`'s
    points from the plane through `origin` with unit normal `n`, from its
    own geometry (`bounds_in` that plane's coordinates, never a mesh or a
    tolerance). A face split by the plane has `lo < 0 < hi`."""
    from OCP.gp import gp_Ax3, gp_Dir

    b = bounds_in(shape, gp_Ax3(gp_Pnt(*origin), gp_Dir(*n)))
    return b[2], b[5]


def bounds_in(shape: TopoDS_Shape, axes) -> tuple[float, float, float, float, float, float]:
    """`shape`'s tight bounds (xmin, ymin, zmin, xmax, ymax, zmax) in the coordinates of `axes` (a `gp_Ax3`): of the
    shape moved there, its geometry shared, never copied (#172)."""
    from OCP.gp import gp_Trsf
    from OCP.TopLoc import TopLoc_Location

    trsf = gp_Trsf()
    trsf.SetTransformation(axes)  # world -> `axes`
    box = Bnd_Box()
    BRepBndLib.AddOptimal_s(shape.Moved(TopLoc_Location(trsf)), box, False, False)
    lo, hi = box.CornerMin(), box.CornerMax()
    return lo.X(), lo.Y(), lo.Z(), hi.X(), hi.Y(), hi.Z()


def signed_volume(shape: TopoDS_Shape) -> float:
    """The volume an inside-out check reads: OCCT's default accuracy, and where that reads none or less on a freeform
    shape, again to `volume_props`' exact accuracy: the default integration read a revolved B-spline band (the tire's
    ply, 7.35e5mm3) as -5.7e4mm3 (OCCT-150)."""
    v = volume(shape)
    return v if v > 0 else volume_props(shape, exact=True).Mass()


def sound_solid(shape: TopoDS_Shape) -> bool:
    """Whether `shape` is one valid solid, not inside out: what every op's result is before it is kept (OCCT can
    report success and hand back a bare shell, several solids, or one of negative volume)."""
    return is_valid(shape) and len(solids_of(shape)) == 1 and signed_volume(shape) > 0


def shared_edges(keys_a, keys_b) -> list[TopoDS_Edge]:
    """Edges that lie on both face sets (by `IsSame`)."""
    b_edges = ShapeMap()
    for key in keys_b:
        TopExp.MapShapes_s(key.face, TopAbs_EDGE, b_edges)
    return [e for e in edges_of_keys(keys_a) if b_edges.Contains(e)]


SMOOTH_ANGLE = 1e-9  # rad: two faces whose normals along their shared edge agree this closely meet smoothly


def _normal_along(face: TopoDS_Face, edge: TopoDS_Edge, t: float):
    """`face`'s outward unit normal at parameter fraction `t` along `edge`
    (one of its edges), from the edge's curve on the face."""
    from OCP.BRepAdaptor import BRepAdaptor_Curve2d
    from OCP.BRepLProp import BRepLProp_SLProps

    curve2d = BRepAdaptor_Curve2d(edge, face)
    first, last = curve2d.FirstParameter(), curve2d.LastParameter()
    uv = curve2d.Value(first + (last - first) * t)
    props = BRepLProp_SLProps(BRepAdaptor_Surface(face), uv.X(), uv.Y(), 1, 1e-9)
    if not props.IsNormalDefined():
        return None
    d = props.Normal()
    sign = -1.0 if face.Orientation() == TopAbs_REVERSED else 1.0
    return (sign * d.X(), sign * d.Y(), sign * d.Z())


def smooth_edges(shape: TopoDS_Shape, edges, angle: float = SMOOTH_ANGLE) -> set:
    """The edges among `edges` (of `shape`) whose two faces meet smoothly:
    their outward normals agree (within `angle`, default `SMOOTH_ANGLE`) at both ends and
    the middle of the edge. Such an edge is no corner (a split's crease
    between two pieces still in one plane, a tangent join), whatever
    continuity flag it carries. Decided by the two faces' geometry, so the
    crease of a piece a draft tilted is a real edge again. Returned as a
    `ShapeMap` (test with `.Contains(edge)`)."""
    import math

    from OCP.collections import IndexedDataMap_TopoDS_Shape_List_TopoDS_Shape_TopTools_ShapeMapHasher as AncestorMap

    from aicad.kernel.history import shapes_of  # history imports this module

    ancestors = AncestorMap()
    TopExp.MapShapesAndAncestors_s(shape, TopAbs_EDGE, TopAbs_FACE, ancestors)
    out = ShapeMap()
    for edge in edges:
        if not ancestors.Contains(edge):
            continue
        faces = [TopoDS.Face(f) for f in shapes_of(ancestors.FindFromKey(edge))]
        unique = []
        for f in faces:
            if not any(f.IsSame(g) for g in unique):
                unique.append(f)
        if len(unique) != 2:
            continue
        a, b = unique
        smooth = True
        for t in (0.0, 0.5, 1.0):
            na, nb = _normal_along(a, edge, t), _normal_along(b, edge, t)
            if na is None or nb is None:
                smooth = False
                break
            dot = sum(x * y for x, y in zip(na, nb))
            cross = (na[1] * nb[2] - na[2] * nb[1], na[2] * nb[0] - na[0] * nb[2], na[0] * nb[1] - na[1] * nb[0])
            if math.atan2(math.sqrt(sum(c * c for c in cross)), dot) > angle:
                smooth = False
                break
        if smooth:
            out.Add(edge)
    return out


def pierced_at(face: TopoDS_Face, walls, point, radius: float, tol: float = 1e-6) -> bool:
    """Whether a hole passes through the planar `face` at `point` (on its
    plane): `point` is off the face's material, and an edge the face shares
    with one of the hole wall faces `walls` (`FaceKey`s) runs within
    `radius` of it. An OCCT failure propagates: the caller reports it as a
    kernel error (`KernelOpError`), not as a verdict on the face."""
    p = gp_Pnt(*point)
    if BRepClass_FaceClassifier(face, p, tol).State() != TopAbs_OUT:
        return False
    vertex = BRepBuilderAPI_MakeVertex(p).Vertex()
    for edge in shared_edges([FaceKey(face)], walls):
        dist = BRepExtrema_DistShapeShape(vertex, edge)
        if dist.IsDone() and dist.Value() <= radius + tol:
            return True
    return False


class SafeIntersector:
    """`IntCurvesFace_ShapeIntersector`'s interface (`Load`, `Perform`, `IsDone`, `NbPnt`, `WParameter`, `State`,
    `Face`, `Pnt`, `UParameter`, `VParameter`) over one shape, with a fallback: where OCCT's intersector throws on a face (Standard_NullObject on a
    skin trimmed by a boolean, the freeform mouse's inner wall, OCCT-472), the line is intersected face by face by
    `BRepIntCurveSurface_Inter`, which classifies its hits in the faces another way."""

    def __init__(self):
        from OCP.IntCurvesFace import IntCurvesFace_ShapeIntersector  # noqa: PLC0415

        self._fast = IntCurvesFace_ShapeIntersector()
        self._hits = None  # the fallback's (w, state, face, point), when the last Perform fell back
        self._shape = None
        self._tol = 1e-7

    def Load(self, shape, tol: float) -> None:  # noqa: N802 (OCCT's name)
        self._shape, self._tol = shape, tol
        self._fast.Load(shape, tol)

    def Perform(self, line, lo: float, hi: float) -> None:  # noqa: N802
        self._hits = None
        try:
            self._fast.Perform(line, lo, hi)
        except Exception:  # noqa: BLE001 (OCCT's Standard_Failure family)
            from OCP.BRepIntCurveSurface import BRepIntCurveSurface_Inter  # noqa: PLC0415

            hits = []
            inter = BRepIntCurveSurface_Inter()
            inter.Init(self._shape, line, self._tol)
            while inter.More():
                if lo <= inter.W() <= hi:
                    hits.append((inter.W(), inter.State(), inter.Face(), inter.Pnt(), inter.U(), inter.V()))
                inter.Next()
            self._hits = sorted(hits, key=lambda h: h[0])

    def IsDone(self) -> bool:  # noqa: N802
        return True if self._hits is not None else self._fast.IsDone()

    def NbPnt(self) -> int:  # noqa: N802
        return len(self._hits) if self._hits is not None else self._fast.NbPnt()

    def WParameter(self, i: int) -> float:  # noqa: N802
        return self._hits[i - 1][0] if self._hits is not None else self._fast.WParameter(i)

    def State(self, i: int):  # noqa: N802
        return self._hits[i - 1][1] if self._hits is not None else self._fast.State(i)

    def Face(self, i: int):  # noqa: N802
        return self._hits[i - 1][2] if self._hits is not None else self._fast.Face(i)

    def Pnt(self, i: int):  # noqa: N802
        return self._hits[i - 1][3] if self._hits is not None else self._fast.Pnt(i)

    def UParameter(self, i: int) -> float:  # noqa: N802
        return self._hits[i - 1][4] if self._hits is not None else self._fast.UParameter(i)

    def VParameter(self, i: int) -> float:  # noqa: N802
        return self._hits[i - 1][5] if self._hits is not None else self._fast.VParameter(i)


# the rays `ray_inside` counts crossings along: directions off every axis, so no two meet a face of a part built square
# to its axes edge-on. The first three run in round numbers, as parts do (5mm along the second is 4mm across: a round
# boss's rim), and those after them don't
RAYS = ((0.6, 0.48, 0.64), (-0.48, 0.64, 0.6), (0.64, -0.6, 0.48),
        (0.3719, 0.7853, -0.4951), (-0.7127, -0.3331, 0.6173), (0.5437, -0.4289, -0.7214))
CLEAN = 3  # rays that must agree


def point_inside(face) -> tuple | None:
    """`(point, (u, v))`: a point OpenCascade finds inside `face`, however thin; None where it finds none."""
    p, uv = gp_Pnt(), gp_Pnt2d()
    if BOPTools_AlgoTools3D.PointInFace_s(face, p, uv, IntTools_Context()) != 0:
        return None
    return p, (uv.X(), uv.Y())


def ray_inside(rays, p) -> bool | None:
    """Whether the point `p` lies inside the solid `rays` (an `IntCurvesFace_ShapeIntersector` loaded with it) holds:
    its crossings along the first `CLEAN` of `RAYS` that meet no face at its boundary, counted (an odd count: inside).
    None when they disagree, too few are clean or the point lies on a face: no clean count, for OCCT's solid classifier
    to decide. That classifier spends 0.27s a point on a skin a boolean cut slits into (the freeform mouse's shell,
    OCCT-471), where a ray takes about 1ms, and can call a point deep in a solid out of it (OCCT-1111)."""
    odd: list[int] = []
    for d in RAYS:
        rays.Perform(gp_Lin(gp_Pnt(*map(float, p)), gp_Dir(*d)), 0.0, 1e12)
        if not rays.IsDone():
            return None
        met = range(1, rays.NbPnt() + 1)
        if any(rays.WParameter(i) < 1e-6 for i in met):
            return None
        if all(rays.State(i) == TopAbs_IN for i in met):
            odd.append(len(met) % 2)
            if len(odd) == CLEAN:
                break
    return odd[0] == 1 if len(odd) == CLEAN and len(set(odd)) == 1 else None


class InSolid:
    """One solid asked where it is: whether it holds a point (`inside`) and where a line enters and leaves it
    (`crossings`). Loaded once, so ask one of these for every point and line of a solid."""

    def __init__(self, shape):
        self.shape = shape
        self.box = Bnd_Box()
        BRepBndLib.Add_s(shape, self.box, False)
        self.box.Enlarge(1e-3)
        self.rays = SafeIntersector()
        self.rays.Load(shape, 1e-7)
        self._classifier = None  # made when a point's rays first give no clean count

    def inside(self, p) -> bool:
        """Whether the solid holds `p`: by its rays' crossings (`ray_inside`), else by OCCT's solid classifier. A point
        off its box is outside, never asked (OCCT-045: a solid loaded as a hole in space calls every such point IN)."""
        point = gp_Pnt(*map(float, p))
        if self.box.IsOut(point):
            return False
        found = ray_inside(self.rays, p)
        if found is not None:
            return found
        if self._classifier is None:
            self._classifier = BRepClass3d_SolidClassifier(self.shape)
        self._classifier.Perform(point, 1e-6)
        return self._classifier.State() == TopAbs_IN

    def hits(self, p, d, lo: float = -1e7, hi: float = 1e7, tol: float = 1e-6) -> list[float]:
        """The parameters in [lo, hi] along the line through `p` along the unit vector `d` where it meets the solid's
        skin, ascending, each once (a seam two faces share is met in both), a graze among them."""
        line = gp_Lin(gp_Pnt(*map(float, p)), gp_Dir(*map(float, d)))
        if self.box.IsOut(line):
            return []
        self.rays.Perform(line, lo, hi)
        met: list[float] = []
        for w in sorted(self.rays.WParameter(i) for i in range(1, self.rays.NbPnt() + 1)):
            if not met or w - met[-1] > tol:
                met.append(w)
        return met

    def crossings(self, p, d, lo: float = -1e7, hi: float = 1e7, tol: float = 1e-6) -> list[float]:
        """Those of `hits` where the line passes between material and air, so they alternate: it enters at one and
        leaves at the next. A graze along a cylinder's side and a seam are none: each stretch between two meetings is
        asked at its middle, never counted."""
        met = [w for w in self.hits(p, d, lo, hi, tol) if w - lo > tol and hi - w > tol]
        ends = [lo, *met, hi]
        within = [self.inside(tuple(c + (a + b) / 2 * e for c, e in zip(p, d))) for a, b in zip(ends, ends[1:])]
        return [w for w, before, after in zip(met, within, within[1:]) if before != after]

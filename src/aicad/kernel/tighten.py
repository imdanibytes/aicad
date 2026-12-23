"""Tighten the loose edges OCCT's thick solid can leave (spec §5.2, M2
decision 2026-10-01: the shell strategy).

`BRepOffsetAPI_MakeThickSolid` sometimes hands back a valid solid with an
edge whose 3D curve stops short of its vertices, the gap covered by an
edge and vertex tolerance of tenths of a millimetre (`ops.LOOSE_EDGE`). In
every case found (the ops fuzz, seeds 1-9) the edge is a line along a
cone's inner offset where it meets the rolled face at the cone's foot:

- both vertices lie on the line (the right places);
- the rolled face's pcurve runs vertex to vertex;
- the line and the cone's pcurve (a line in the cone's parameters, the
  same parameter for parameter) stop short of them, at both ends.

So the geometry is right and only the edge's parameter range is wrong.
`tighten_loose_edges` fixes exactly that and nothing else: for each loose
edge the op made, it extends the 3D curve (and each pcurve that follows it
parameter for parameter) to the vertices' own parameters on the curve, then
has OCCT reparametrize the pcurves that already span the vertices
(`BRepLib::SameRange`, `SameParameter`) and recompute the tolerances from
the geometry. No surface, face or vertex moves, so the op's history (and
every tag from it) is untouched.

It only acts when the evidence says the edge is merely mis-ranged, and
refuses (returns why) otherwise: a vertex off the curve's line, a pcurve
that neither spans the vertices nor follows the curve, a seam, an edge the
input already had. Whatever it does, the caller then measures the result
itself: `edge_gap` (how far the curve and each pcurve really are from each
other and from the vertices, never the tolerance flags), validity, and the
volume, which must not change.
"""
from OCP.BRep import BRep_Builder, BRep_Tool
from OCP.BRepAdaptor import BRepAdaptor_Curve, BRepAdaptor_Curve2d, BRepAdaptor_Surface
from OCP.BRepLib import BRepLib
from OCP.collections import IndexedDataMap_TopoDS_Shape_List_TopoDS_Shape_TopTools_ShapeMapHasher as AncestorMap
from OCP.collections import IndexedMap_TopoDS_Shape_TopTools_ShapeMapHasher as ShapeMap
from OCP.ElSLib import ElSLib
from OCP.GCPnts import GCPnts_AbscissaPoint
from OCP.GeomAdaptor import GeomAdaptor_Curve
from OCP.GeomAbs import GeomAbs_Cone
from OCP.GeomAPI import GeomAPI_ProjectPointOnCurve
from OCP.gp import gp_Vec2d
from OCP.ShapeFix import ShapeFix_ShapeTolerance
from OCP.TopAbs import TopAbs_EDGE, TopAbs_FACE, TopAbs_VERTEX
from OCP.TopExp import TopExp
from OCP.TopoDS import TopoDS, TopoDS_Compound, TopoDS_Edge, TopoDS_Vertex

from aicad.kernel.history import shapes_of
from aicad.kernel.common import edge_faces as faces_of_edges

# A vertex this far off the edge's curve (mm) is not "on its line": the
# edge is not merely mis-ranged, and is left loose. The vertices found lie
# within 1e-15 of it.
ON_CURVE = 1e-7

# Samples along an edge when comparing its 3D curve with a pcurve.
SAMPLES = 40


def loose_edges(shape, limit: float) -> list[TopoDS_Edge]:
    """Every edge of `shape` whose tolerance is above `limit`, loosest
    first (so what is done, and said, first never depends on map order)."""
    edges = ShapeMap()
    TopExp.MapShapes_s(shape, TopAbs_EDGE, edges)
    out = []
    for i in range(1, edges.Extent() + 1):
        edge = TopoDS.Edge(edges.FindKey(i))
        if BRep_Tool.Tolerance_s(edge) > limit:
            out.append(edge)
    return sorted(out, key=lambda e: -BRep_Tool.Tolerance_s(e))


def _vertices(edge):
    first, last = TopoDS_Vertex(), TopoDS_Vertex()
    TopExp.Vertices_s(edge, first, last)  # in the edge's own (forward) sense: first at the range's start
    return first, last


def edge_gap(shape, edge, ancestors: AncestorMap | None = None) -> float:
    """How loose `edge` of `shape` really is (mm), measured, not read from
    its tolerance: the largest of each vertex's distance to the 3D curve's
    end, each pcurve's end (on its face's surface) to the vertex, and the 3D
    curve against each pcurve at `SAMPLES` + 1 points of their common
    parameter. A degenerate edge (a cone's apex, a sphere's pole) has no
    curve to stand off: 0. `ancestors` (edge to faces, of `shape`) saves
    mapping them again for each edge."""
    if BRep_Tool.Degenerated_s(edge):
        return 0.0
    curve = BRepAdaptor_Curve(edge)
    a, b = curve.FirstParameter(), curve.LastParameter()
    first, last = _vertices(edge)
    ends = [(BRep_Tool.Pnt_s(v), t) for v, t in ((first, a), (last, b)) if not v.IsNull()]
    worst = max((p.Distance(curve.Value(t)) for p, t in ends), default=0.0)
    for face in shapes_of((faces_of_edges(shape) if ancestors is None else ancestors).FindFromKey(edge)):
        face = TopoDS.Face(face)
        surface, pcurve = BRepAdaptor_Surface(face, False), BRepAdaptor_Curve2d(edge, face)
        on = lambda t: surface.Value(pcurve.Value(t).X(), pcurve.Value(t).Y())  # noqa: E731
        for k in range(SAMPLES + 1):
            t = a + (b - a) * k / SAMPLES
            worst = max(worst, on(t).Distance(curve.Value(t)))
        for (p, _), t in zip(ends, (pcurve.FirstParameter(), pcurve.LastParameter())):
            worst = max(worst, on(t).Distance(p))
    return worst


def _extend(edge, faces, builder: BRep_Builder) -> str | None:
    """Extend `edge`'s range to its vertices (see the module docstring), or
    say why not; nothing is changed unless every check passes."""
    curve3d = BRep_Tool.Curve_s(edge, 0.0, 0.0)
    if curve3d is None:
        return "it has no 3D curve"
    a, b = BRep_Tool.Range_s(edge)
    first, last = _vertices(edge)
    if first.IsNull() or last.IsNull() or first.IsSame(last):
        return "it is open or closed on one vertex"
    points, params = [BRep_Tool.Pnt_s(first), BRep_Tool.Pnt_s(last)], []
    for p, near in zip(points, (a, b)):
        proj = GeomAPI_ProjectPointOnCurve(p, curve3d)
        if proj.NbPoints() == 0:
            return "a vertex does not project onto its curve"
        i = min(range(1, proj.NbPoints() + 1), key=lambda k: abs(proj.Parameter(k) - near))
        if proj.Distance(i) > ON_CURVE:
            return f"a vertex is {proj.Distance(i):.3g}mm off its curve"
        params.append(proj.Parameter(i))
    t1, t2 = params
    if not t1 < t2:
        return "its vertices are out of order on its curve"
    # each end moves only across the gap the edge's tolerance already covers (measured along the
    # curve; the move is bounded by the edge's tolerance, and OCCT keeps vertex tolerance at or above it):
    # further would stretch or cut the edge over geometry nobody built. Not only outward: in
    # the loose shells found the line overshoots one vertex while stopping short of the other
    # (`shell_leaves_a_loose_edge`: 0.077mm in at the start, 0.29mm out at the end, tolerance 0.31mm)
    tolerance = BRep_Tool.Tolerance_s(edge)
    adaptor = GeomAdaptor_Curve(curve3d)
    for end, (p, q) in (("start", (a, t1)), ("end", (b, t2))):
        lo, hi = min(p, q), max(p, q)
        reach = GCPnts_AbscissaPoint.Length_s(adaptor, lo, hi) if hi > lo else 0.0
        if reach > tolerance:
            return (f"its {end} vertex lies {reach:.3g}mm along its curve from the curve's {end}, more than its "
                    f"{tolerance:.3g}mm tolerance covers")
    curve = BRepAdaptor_Curve(edge)
    follow = []  # faces whose pcurve follows the 3D curve parameter for parameter: extended with it
    for face in faces:
        if BRep_Tool.IsClosed_s(edge, face):
            return "it is a seam"
        surface, pcurve = BRepAdaptor_Surface(face, False), BRepAdaptor_Curve2d(edge, face)
        on = lambda t: surface.Value(pcurve.Value(t).X(), pcurve.Value(t).Y())  # noqa: E731
        pa, pb = pcurve.FirstParameter(), pcurve.LastParameter()
        if max(on(pa).Distance(points[0]), on(pb).Distance(points[1])) <= ON_CURVE:
            continue  # spans the vertices already: reparametrized below
        same = abs(pa - a) <= 1e-9 and abs(pb - b) <= 1e-9 and all(
            on(a + (b - a) * k / SAMPLES).Distance(curve.Value(a + (b - a) * k / SAMPLES)) <= ON_CURVE
            for k in range(SAMPLES + 1))
        if not same:
            return "a face's pcurve neither spans its vertices nor follows its curve"
        geom2d = BRep_Tool.CurveOnSurface_s(edge, face, 0.0, 0.0)
        if geom2d is None or geom2d.FirstParameter() > t1 or geom2d.LastParameter() < t2:
            return "a face's pcurve cannot be extended to its vertices"
        follow.append(face)
    for face in follow:
        builder.Range(edge, face, t1, t2)
    builder.Range(edge, t1, t2, True)
    builder.SameRange(edge, False)
    builder.SameParameter(edge, False)
    # BRep_Builder only ever raises a tolerance: set them outright, from the geometry below
    fix = ShapeFix_ShapeTolerance()
    for shape in (edge, first, last):
        fix.SetTolerance(shape, ON_CURVE)
    BRepLib.SameRange_s(edge, ON_CURVE)
    BRepLib.SameParameter_s(edge, ON_CURVE)  # reparametrizes the spanning pcurves; sets the tolerance it needs
    return None


def seat_on_cones(shape) -> None:
    """Put right, in place, the edges of `shape` whose curve on a cone stands off the edge along the cone:
    `ShapeUpgrade_UnifySameDomain` moves a face's curves to its neighbour's cone by the distance between the two along
    their axis, not along the slope, and widens the edge's tolerance over the gap (OCCT-1033: 0.08mm at 5 degrees,
    6mm at 40). Call it on what a merge of faces made, never on a shape something else holds."""
    builder, seated = BRep_Builder(), []
    for edge in loose_edges(shape, ON_CURVE):
        moved = False
        for face in shapes_of(faces_of_edges(shape).FindFromKey(edge)):
            face = TopoDS.Face(face)
            surface = BRepAdaptor_Surface(face, False)
            if surface.GetType() != GeomAbs_Cone or BRep_Tool.IsClosed_s(edge, face):
                continue
            curve, flat = BRepAdaptor_Curve(edge), BRepAdaptor_Curve2d(edge, face)
            middle = (curve.FirstParameter() + curve.LastParameter()) / 2
            off = ElSLib.Parameters_s(surface.Cone(), curve.Value(middle))[1] - flat.Value(middle).Y()
            if abs(off) > ON_CURVE:
                on = BRep_Tool.CurveOnSurface_s(edge, face, 0.0, 0.0)
                builder.UpdateEdge(edge, on.Translated(gp_Vec2d(0.0, off)), face, ON_CURVE)
                moved = True
        if moved:
            seated.append(edge)
    fix = ShapeFix_ShapeTolerance()
    for edge in seated:
        for sub in (edge, *(v for v in _vertices(edge) if not v.IsNull())):
            fix.SetTolerance(sub, ON_CURVE)
        builder.SameParameter(edge, False)
        BRepLib.SameParameter_s(edge, ON_CURVE)  # sets the tolerance the edge needs
    if seated:
        BRepLib.UpdateTolerances_s(shape, False)


def tighten_loose_edges(before, after, limit: float) -> str | None:
    """Tighten, in place, every edge of `after` looser than `limit` (the op
    made them: an edge `before` has too is left alone). Returns None when
    each was extended to its vertices, else why one could not be (the
    shape may then be partly tightened; the caller refuses it anyway).
    The caller measures the result (`edge_gap`, validity, volume)."""
    edges = loose_edges(after, limit)
    if not edges:
        return None
    theirs = ShapeMap()
    TopExp.MapShapes_s(before, TopAbs_EDGE, theirs)
    TopExp.MapShapes_s(before, TopAbs_VERTEX, theirs)
    for edge in edges:
        first, last = _vertices(edge)
        if theirs.Contains(edge) or any(not v.IsNull() and theirs.Contains(v) for v in (first, last)):
            return "it is shared with the solid being shelled"
    faces_of_edge = faces_of_edges(after)
    faces_of_vertex = AncestorMap()
    TopExp.MapShapesAndAncestors_s(after, TopAbs_VERTEX, TopAbs_FACE, faces_of_vertex)
    builder = BRep_Builder()
    around = TopoDS_Compound()
    builder.MakeCompound(around)
    seen = ShapeMap()
    for edge in edges:
        why = _extend(edge, [TopoDS.Face(f) for f in shapes_of(faces_of_edge.FindFromKey(edge))], builder)
        if why:
            return why
        for v in _vertices(edge):
            for face in shapes_of(faces_of_vertex.FindFromKey(v)):
                if not seen.Contains(face):
                    seen.Add(face)
                    builder.Add(around, face)
    # the vertices were reset to ON_CURVE: raise each to what its edges need, on the faces around
    # them only. Those faces can share edges and vertices with `before` (the input, which may be
    # used again): UpdateTolerances must not loosen one of them, so any it raised is put back and
    # the edge is left loose (refused)
    shared = []
    for kind in (TopAbs_EDGE, TopAbs_VERTEX):
        found = ShapeMap()
        TopExp.MapShapes_s(around, kind, found)
        for i in range(1, found.Extent() + 1):
            sub = found.FindKey(i)
            if theirs.Contains(sub):
                shared.append((sub, _tolerance(sub)))
    BRepLib.UpdateTolerances_s(around, False)
    raised = [(sub, was) for sub, was in shared if _tolerance(sub) > was]
    if raised:
        fix = ShapeFix_ShapeTolerance()
        for sub, was in raised:
            fix.SetTolerance(sub, was, sub.ShapeType())  # that shape only, not an edge's vertices
        return "tightening it would loosen an edge or vertex the solid being shelled already had"
    return None


def _tolerance(shape) -> float:
    """The tolerance of an edge or vertex."""
    return BRep_Tool.Tolerance_s(TopoDS.Edge(shape) if shape.ShapeType() == TopAbs_EDGE else TopoDS.Vertex(shape))

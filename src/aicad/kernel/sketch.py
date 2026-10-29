"""The planar face of a sketch, with each boundary edge remembered by its key
(spec §3.4, §5.2 "Operation tags").

`sketch_face(kind, dims, frame)` builds the face in `frame`'s (u, v) plane,
centred on its origin (a path is drawn relative to it), from one wire whose
edges are made one at a time. `BRepBuilderAPI_MakeWire` may copy an edge as
it joins it to the wire (it does for every edge after the first), so each
key is mapped to the edge the builder reports for it (`Edge()`, the image
of the edge last added): the edge actually in the wire and the face, which
is what a sweep's `Generated(edge)` is asked about. A side is therefore
named by its key, never by edge order or geometry.

Sizes are validated by the DSL (`core.sketch`, `invalid-sketch`); this
module assumes a valid sketch and only reports a builder failure."""
import math
from collections.abc import Mapping
from dataclasses import dataclass, field
from functools import cached_property

from OCP.BRepBuilderAPI import BRepBuilderAPI_MakeEdge, BRepBuilderAPI_MakeFace, BRepBuilderAPI_MakeWire
from OCP.BRepOffsetAPI import BRepOffsetAPI_MakeOffset
from OCP.GC import GC_MakeArcOfCircle, GC_MakeSegment
from OCP.GeomAbs import GeomAbs_Arc, GeomAbs_Intersection
from OCP.GeomAPI import GeomAPI_Interpolate
from OCP.TopAbs import TopAbs_WIRE
from OCP.TopExp import TopExp_Explorer
from OCP.collections import Array1_gp_Vec, HArray1_bool, HArray1_double, HArray1_gp_Pnt
from OCP.gp import gp_Ax2, gp_Circ, gp_Dir, gp_Elips, gp_Pln, gp_Pnt, gp_Vec
from OCP.TopLoc import TopLoc_Location
from OCP.TopoDS import TopoDS, TopoDS_Edge, TopoDS_Face

from aicad.core.sketch import inradius_of
from aicad.errors import AicadError
from aicad.kernel.faces import bounds, edges_of
from aicad.kernel.frames import Frame

Key = str | int | None
Point2 = tuple[float, float]


@dataclass(frozen=True, eq=False)
class SketchFace:
    """A sketch's face, its boundary edges by key (a circle's one edge under
    `None`), and the frame it was built in."""

    face: TopoDS_Face
    edges: Mapping[Key, TopoDS_Edge]
    frame: Frame
    # `(kind, dims)` of a rect or circle, which `ops.extrude` builds as the
    # OCCT box or cylinder primitive (M2a Task 4), else None
    primitive: tuple[str, Mapping[str, float]] | None = None
    # the closed-form inradius (`core.sketch.inradius_of`), None for a `points` polygon or a path
    closed_inradius: float | None = field(default=None, repr=False)
    # a path's convex arcs, `(key, radius, "fillet" | "arc")`: an inward taper shrinks each to a point at its radius
    convex_arcs: tuple = field(default=(), repr=False)

    @cached_property
    def inradius(self) -> float:
        """The radius of the largest circle inside the section, in mm: the
        half-width at which an inward taper closes it (spec §3.4, §5.5). The
        closed form where the sketch kind has one; for a `points` polygon
        or a path (M2b Task 2b), found by bisection (to 1e-4 mm) on inward
        offsets of its boundary (`BRepOffsetAPI_MakeOffset`), the first
        offset at which the section changes shape (`_offset_inradius`): a
        path's convex arc or fillet of radius r collapses at r."""
        if self.closed_inradius is not None:
            return self.closed_inradius
        return _offset_inradius(self.face)

    def moved(self, trsf) -> "SketchFace":
        """This sketch carried by the rigid motion `trsf`: the face and each
        keyed edge move by the same location, so the keyed edges are still
        the (moved) face's own edges."""
        loc = TopLoc_Location(trsf)
        return SketchFace(
            TopoDS.Face(self.face.Moved(loc)),
            {k: TopoDS.Edge(e.Moved(loc)) for k, e in self.edges.items()},
            self.frame.transformed(trsf),
            self.primitive,
            self.closed_inradius,
            self.convex_arcs,
        )

    @property
    def closing_arc(self) -> tuple | None:
        """`(key, radius, noun)` of the convex arc (a path's fillet or arc)
        whose vanishing is where an inward taper closes the section: the
        smallest, when the inradius is its radius (to the bisection's
        1e-4 mm); None when the section closes some other way."""
        if not self.convex_arcs:
            return None
        smallest = min(self.convex_arcs, key=lambda arc: arc[1])
        return smallest if abs(self.inradius - smallest[1]) <= 2e-4 + 1e-9 * smallest[1] else None


def _wires_and_edges(face: TopoDS_Face, d: float, join) -> tuple[int, int] | None:
    """`(wires, edges)` of `face`'s boundary offset `d` mm inward with the
    corner `join`; None when OCCT cannot make that offset."""
    try:
        op = BRepOffsetAPI_MakeOffset(face, join)
        op.Perform(-d)
        if not op.IsDone():
            return None
        shape = op.Shape()
        if shape.IsNull():
            return 0, 0
        return len(_wires_of(shape)), len(edges_of(shape))
    except Exception:
        return None


def _wires_of(shape) -> list:
    out, explorer = [], TopExp_Explorer(shape, TopAbs_WIRE)
    while explorer.More():
        out.append(explorer.Current())
        explorer.Next()
    return out


def _offset_keeps_its_shape(face: TopoDS_Face, d: float, edges: int) -> bool:
    """Whether `face`'s boundary offset `d` mm inward is still one wire of
    its `edges` edges: no edge has collapsed, no neck pinched it in two, it
    has not vanished. With sharp (mitred) corners, as a draft keeps them
    (`GeomAbs_Intersection`); where OCCT cannot mitre the offset (seen on a
    dumbbell), with round corners (`GeomAbs_Arc`), which only tells one
    wire from several or none."""
    mitred = _wires_and_edges(face, d, GeomAbs_Intersection)
    if mitred is not None:
        return mitred == (1, edges)
    rounded = _wires_and_edges(face, d, GeomAbs_Arc)
    return rounded is not None and rounded[0] == 1


def _offset_inradius(face: TopoDS_Face, tol: float = 1e-4) -> float:
    """`SketchFace.inradius` of a face with no closed form (a `points`
    polygon): the first inward offset at which its section changes shape,
    to `tol` by bisection between 0 and half the face's largest bounding
    extent. For a convex polygon whose edges all shrink together that is
    where it vanishes, its inradius; otherwise the first topological event
    of the mitred offset, where a tapered side would collapse or a neck
    pinch the section in two (an L's arms vanish at their half-width, a
    dumbbell pinches at its neck's), and where the taper is taken to close
    (M2b Task 2, fix round 1). The value returned is the largest offset
    seen to keep the shape. The edges are counted on the offset at `tol`,
    not on the face: OCCT's offset of a spline splits it into several
    edges at any distance (the mouse's base outline: 4 edges, 7 offset)."""
    edges = len(edges_of(face))
    first = _wires_and_edges(face, tol, GeomAbs_Intersection)
    if first is not None and first[0] == 1:
        edges = first[1]
    x0, y0, z0, x1, y1, z1 = bounds(face)
    lo, hi = 0.0, max(x1 - x0, y1 - y0, z1 - z0) / 2
    while hi - lo > tol:
        mid = (lo + hi) / 2
        if _offset_keeps_its_shape(face, mid, edges):
            lo = mid
        else:
            hi = mid
    return lo


def _pnt(frame: Frame, p: Point2) -> gp_Pnt:
    return gp_Pnt(*frame.point(p[0], p[1]))


def _line(frame: Frame, a: Point2, b: Point2) -> TopoDS_Edge:
    return BRepBuilderAPI_MakeEdge(_pnt(frame, a), _pnt(frame, b)).Edge()


def _arc(frame: Frame, a: Point2, mid: Point2, b: Point2) -> TopoDS_Edge:
    return BRepBuilderAPI_MakeEdge(GC_MakeArcOfCircle(_pnt(frame, a), _pnt(frame, mid), _pnt(frame, b)).Value()).Edge()


# mm: points closer than this are one to GeomAPI_Interpolate, whose constructor then throws; the DSL refuses
# spline points closer than `core.sketch_path.SPLINE_GAP` (1e-6mm), so only a hand-made entry can reach that
_INTERPOLATE_TOL = 1e-7


def _vec(frame: Frame, d: Point2) -> gp_Vec:
    """An in-plane direction (u, v) as a world vector."""
    return gp_Vec(*(d[0] * a + d[1] * b for a, b in zip(frame.u, frame.v)))


def _spline_edge(frame: Frame, entry: tuple, owner: str) -> TopoDS_Edge:
    """A `"spline"` path segment, `(key, "spline", points, t0, t1)`: the
    B-spline `GeomAPI_Interpolate` makes through its points, with the end
    tangents given (both at once with `Load(t0, t1)`; one alone through the
    per-point form, the other ends unconstrained). The tangents are unit
    and not rescaled (`Scale=False`): the parameters are chord lengths, so
    unit is already their size, and `Scale=True` lengthens one end's
    unevenly, bulging the curve off its points' path (OCCT-040)."""
    key, _, points, t0, t1, *shared = entry
    try:
        curve = _interpolate(frame, points, t0, t1, shared[0] if shared else None)
    except Exception as err:  # Standard_Failure from the constructor (points within _INTERPOLATE_TOL) or Perform
        raise AicadError(f"{owner}.side[{key}]: the kernel could not interpolate this spline ({type(err).__name__}): "
                         f"two of its points may be closer than {_INTERPOLATE_TOL:g}mm", code="feature-failed") from err
    if curve is None:
        raise AicadError(f"{owner}.side[{key}]: the kernel could not interpolate this spline", code="feature-failed")
    return BRepBuilderAPI_MakeEdge(curve).Edge()


def _interpolate(frame: Frame, points, t0, t1, at=None):
    """`GeomAPI_Interpolate`'s curve through `points` with the end tangents
    given (`_spline_edge`), at the parameters `at` (a loft's shared ones:
    `evaluate._shared_params`) or its own chord lengths, or None when it is
    not done."""
    pts = HArray1_gp_Pnt(1, len(points))
    for i, p in enumerate(points):
        pts.SetValue(i + 1, _pnt(frame, p))
    if at is None:
        interp = GeomAPI_Interpolate(pts, False, _INTERPOLATE_TOL)
    else:
        par = HArray1_double(1, len(at))
        for i, t in enumerate(at):
            par.SetValue(i + 1, float(t))
        interp = GeomAPI_Interpolate(pts, par, False, _INTERPOLATE_TOL)
    if t0 is not None and t1 is not None:
        interp.Load(_vec(frame, t0), _vec(frame, t1), False)
    elif t0 is not None or t1 is not None:
        tangents, given = Array1_gp_Vec(1, len(points)), HArray1_bool(1, len(points))
        for i in range(1, len(points) + 1):
            tangents.SetValue(i, gp_Vec(0, 0, 0))
            given.SetValue(i, False)
        for i, t in ((1, t0), (len(points), t1)):
            if t is not None:
                tangents.SetValue(i, _vec(frame, t))
                given.SetValue(i, True)
        interp.Load(tangents, given, False)
    interp.Perform()
    return interp.Curve() if interp.IsDone() else None


def _path_edge(frame: Frame, entry: tuple, owner: str) -> TopoDS_Edge:
    """One segment of a `path` sketch (`core.sketch_path`: `(key, "line",
    (a, b))`, `(key, "arc", (a, mid, b), centre, radius, ccw)` or `(key,
    "spline", points, t0, t1)`), as `GC_MakeSegment`, a three-point
    `GC_MakeArcOfCircle` or a `GeomAPI_Interpolate` B-spline (`_spline_edge`);
    a failure is named by the side the segment sweeps (`owner.side[key]`)."""
    if entry[1] == "spline":
        return _spline_edge(frame, entry, owner)
    points = [_pnt(frame, p) for p in entry[2]]
    curve = GC_MakeSegment(*points) if entry[1] == "line" else GC_MakeArcOfCircle(*points)
    if not curve.IsDone():
        raise AicadError(f"{owner}.side[{entry[0]}]: the kernel could not make this path segment's {entry[1]} edge",
                         code="feature-failed")
    return BRepBuilderAPI_MakeEdge(curve.Value()).Edge()


def _polygon(points) -> list[tuple[Key, Point2, Point2]]:
    pts = [(float(u), float(v)) for u, v in points]
    return [(i, pts[i], pts[(i + 1) % len(pts)]) for i in range(len(pts))]


def _edges(
    kind: str, dims: Mapping[str, object], frame: Frame, owner: str = "sketch",
) -> list[tuple[Key, TopoDS_Edge]]:
    """The boundary edges in order, counterclockwise about `frame.n`."""
    if kind == "rect":
        a, b = float(dims["du"]) / 2, float(dims["dv"]) / 2
        corners = {"-v": ((-a, -b), (a, -b)), "+u": ((a, -b), (a, b)), "+v": ((a, b), (-a, b)), "-u": ((-a, b), (-a, -b))}
        return [(k, _line(frame, *ends)) for k, ends in corners.items()]
    if kind == "circle":
        return [(None, BRepBuilderAPI_MakeEdge(gp_Circ(frame.ax2(), float(dims["r"]))).Edge())]
    if kind == "ellipse":  # gp_Elips's major axis is its x: along v when dv is the longer, then trimmed to start on +u
        a, b = float(dims["du"]) / 2, float(dims["dv"]) / 2
        if a >= b:
            return [(None, BRepBuilderAPI_MakeEdge(gp_Elips(frame.ax2(), a, b)).Edge())]
        ax = gp_Ax2(gp_Pnt(*frame.origin), gp_Dir(*frame.n), gp_Dir(*frame.v))
        return [(None, BRepBuilderAPI_MakeEdge(gp_Elips(ax, b, a), -math.pi / 2, 3 * math.pi / 2).Edge())]
    if kind == "slot":
        r = float(dims["width"]) / 2
        a = float(dims["length"]) / 2 - r
        if dims.get("along") == "v":  # the same slot turned 90deg: its round ends at ±v
            return [
                ("+u", _line(frame, (r, -a), (r, a))),
                ("+v", _arc(frame, (r, a), (0.0, a + r), (-r, a))),
                ("-u", _line(frame, (-r, a), (-r, -a))),
                ("-v", _arc(frame, (-r, -a), (0.0, -a - r), (r, -a))),
            ]
        return [
            ("-v", _line(frame, (-a, -r), (a, -r))),
            ("+u", _arc(frame, (a, -r), (a + r, 0.0), (a, r))),
            ("+v", _line(frame, (a, r), (-a, r))),
            ("-u", _arc(frame, (-a, r), (-a - r, 0.0), (-a, -r))),
        ]
    if kind == "polygon":
        return [(k, _line(frame, a, b)) for k, a, b in _polygon(dims["points"])]
    if kind == "stroke":  # `Sketch.stroke`: its outline's edges under its own keys
        return [(key, _line(frame, a, b)) for key, (_, a, b) in zip(dims["keys"], _polygon(dims["points"]))]
    if kind == "d_shape":
        r = float(dims["d"]) / 2
        flat = float(dims["across_flat"]) - r  # the flat's v: across_flat above the circle's -v edge
        half = math.sqrt(max(r * r - flat * flat, 0.0))
        return [
            ("arc", _arc(frame, (-half, flat), (0.0, -r), (half, flat))),
            ("flat", _line(frame, (half, flat), (-half, flat))),
        ]
    if kind == "path":
        return [(entry[0], _path_edge(frame, entry, owner)) for entry in dims["segments"]]
    if kind == "spline":  # a closed periodic spline: one edge, no seam
        pts = HArray1_gp_Pnt(1, len(dims["points"]))
        for i, p in enumerate(dims["points"]):
            pts.SetValue(i + 1, _pnt(frame, p))
        if "params" in dims:  # a loft's shared parameters (`evaluate._shared_params`)
            par = HArray1_double(1, len(dims["params"]))
            for i, t in enumerate(dims["params"]):
                par.SetValue(i + 1, float(t))
            interp = GeomAPI_Interpolate(pts, par, True, _INTERPOLATE_TOL)
        else:
            interp = GeomAPI_Interpolate(pts, True, _INTERPOLATE_TOL)
        interp.Perform()
        if not interp.IsDone():
            raise AicadError(f"{owner}: the kernel could not interpolate its closed spline", code="feature-failed")
        return [(None, BRepBuilderAPI_MakeEdge(interp.Curve()).Edge())]
    raise AicadError(f"unknown sketch kind {kind!r}", code="feature-failed")


def _numbers(value) -> list[float]:
    """Every number in a sketch's `dims` value (a size, a point, a path segment's entries), nested."""
    if isinstance(value, bool):
        return []
    if isinstance(value, (int, float)):
        return [float(value)]
    if isinstance(value, (list, tuple)):
        return [x for item in value for x in _numbers(item)]
    return []


def _check_far(kind: str, dims: Mapping[str, object], frame: Frame, owner: str) -> None:
    """OCCT-050's guard (batch 10, fuzz B21): refuse a sketch whose plane's origin or any size lies beyond
    `SIZE_LIMIT` from the origin, or is not finite. `BRepBuilderAPI_MakeFace(plane, wire, True)` segfaults on a
    35mm circle 1e200mm out (a DragChain of a 2e291mm stroke), and raises at 1e50mm: no part is that large."""
    from aicad.parts.data import SIZE_LIMIT  # pure Python; imported here, as the kernel's other catalog reads are

    numbers = list(frame.origin) + [x for v in dims.values() for x in _numbers(v)]
    worst = max((abs(x) if math.isfinite(x) else math.inf for x in numbers), default=0.0)
    if worst > SIZE_LIMIT.value:
        where = "not finite" if math.isinf(worst) else f"{worst:.3g}mm from the origin"
        raise AicadError(f"{owner}: its {kind} sketch is {where}: aicad builds within {SIZE_LIMIT} (a kilometre) of "
                         f"the origin, and OpenCascade crashes on a face far past it (OCCT-050): give its parts their "
                         f"real sizes and places", code="feature-failed")


def sketch_face(kind: str, dims: Mapping[str, object], frame: Frame, owner: str = "sketch") -> SketchFace:
    """The face of a `kind` sketch (`rect`, `circle`, `slot`, `polygon`,
    `d_shape`, `path`, `ellipse`, `spline`; spec §3.4) with sizes `dims` in mm, in `frame`'s (u, v)
    plane, its normal along `frame.n`. `owner` (the sweeping feature's path)
    names a segment the kernel cannot make (`plate.rail.side[crown]`). A sketch farther out than
    `parts.data.SIZE_LIMIT` (a kilometre), or of a size not finite, is refused before OpenCascade sees it: a face
    1e200mm out segfaults it (OCCT-050, batch 10)."""
    _check_far(kind, dims, frame, owner)
    if kind == "text":
        raise AicadError(f"{owner}: a text sketch is lettering, for an Extrude only (each glyph its own face)",
                         code="bad-feature-args")
    try:
        wire = BRepBuilderAPI_MakeWire()
        edges: dict[Key, TopoDS_Edge] = {}
        for key, edge in _edges(kind, dims, frame, owner):
            wire.Add(edge)
            if not wire.IsDone():
                raise AicadError(f"{kind} sketch: edge {key!r} does not join the wire", code="feature-failed")
            edges[key] = wire.Edge()
        maker = BRepBuilderAPI_MakeFace(gp_Pln(frame.ax3()), wire.Wire(), True)
        if not maker.IsDone():
            raise AicadError(f"{kind} sketch: the wire does not bound a face", code="feature-failed")
        face = maker.Face()
    except AicadError:
        raise
    except Exception as err:
        raise AicadError(f"{kind} sketch failed: {type(err).__name__}", code="feature-failed") from err
    primitive = (kind, dict(dims)) if kind in ("rect", "circle") else None
    convex = ()
    if kind == "path":  # stored counterclockwise: an arc turning counterclockwise bulges out
        fillets = set(dims.get("fillets", ()))
        convex = tuple((e[0], e[4], "fillet" if e[0] in fillets else "arc")
                       for e in dims["segments"] if e[1] == "arc" and e[5])
    return SketchFace(face, edges, frame, primitive, inradius_of(kind, dims), convex)


def closing_depth(sf: SketchFace, taper: float) -> float | None:
    """How far from its start (mm) a `taper`-degree inward taper closes the
    section `sf`: `sf.inradius / tan(taper)`, where the sides, each moving
    in `tan(taper)` per mm, meet (spec §3.4, §5.5). None when `taper <= 0`:
    a straight or widening sweep never closes."""
    if taper <= 0:
        return None
    t = math.tan(math.radians(taper))
    return sf.inradius / t if t > 0 else math.inf  # a taper so small its tangent underflows never closes


def check_sections(feature, sections: list[SketchFace]) -> None:
    """Refuse a loft through `sections` before it is built (spec §5.5):
    two sections in one plane, or two whose faces touch or cross, are
    `feature-failed`, the cause naming both (`explain.explain_loft`: `loft
    sections 0 and 1 share a plane`, `loft sections 1 and 2 cross`).
    `sweeps` re-exports it."""
    from aicad.kernel.explain import explain_loft  # explain imports this module
    from aicad.kernel.tagged import KernelOpError

    head = "loft failed"
    try:
        cause = explain_loft(sections)
    except Exception as err:
        raise KernelOpError(feature, f"{head}: its sections could not be compared") from err
    if cause:
        raise KernelOpError(feature, head).explained(head, cause)

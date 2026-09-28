"""The planar face of a sketch, with each boundary edge remembered by its key
(spec §3.4, §5.2 "Operation tags").

`sketch_face(kind, dims, frame)` builds the face in `frame`'s (u, v) plane,
centred on its origin, from one wire whose edges are made one at a time.
`BRepBuilderAPI_MakeWire` may copy an edge as it joins it to the wire (it
does for every edge after the first), so each key is mapped to the edge the
builder reports for it (`Edge()`, the image of the edge last added): the
edge actually in the wire and the face, which is what a sweep's
`Generated(edge)` is asked about. A side is therefore named by its key,
never by edge order.

Sizes are validated by the DSL (`core.sketch`, `invalid-sketch`); this
module assumes a valid sketch and only reports a builder failure."""
import math
from collections.abc import Mapping
from dataclasses import dataclass

from OCP.BRepBuilderAPI import BRepBuilderAPI_MakeEdge, BRepBuilderAPI_MakeFace, BRepBuilderAPI_MakeWire
from OCP.GC import GC_MakeArcOfCircle
from OCP.gp import gp_Circ, gp_Pln, gp_Pnt
from OCP.TopLoc import TopLoc_Location
from OCP.TopoDS import TopoDS, TopoDS_Edge, TopoDS_Face

from aicad.errors import AicadError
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
        )


def _pnt(frame: Frame, p: Point2) -> gp_Pnt:
    return gp_Pnt(*frame.point(p[0], p[1]))


def _line(frame: Frame, a: Point2, b: Point2) -> TopoDS_Edge:
    return BRepBuilderAPI_MakeEdge(_pnt(frame, a), _pnt(frame, b)).Edge()


def _arc(frame: Frame, a: Point2, mid: Point2, b: Point2) -> TopoDS_Edge:
    return BRepBuilderAPI_MakeEdge(GC_MakeArcOfCircle(_pnt(frame, a), _pnt(frame, mid), _pnt(frame, b)).Value()).Edge()


def _polygon(points) -> list[tuple[Key, Point2, Point2]]:
    pts = [(float(u), float(v)) for u, v in points]
    return [(i, pts[i], pts[(i + 1) % len(pts)]) for i in range(len(pts))]


def _edges(kind: str, dims: Mapping[str, object], frame: Frame) -> list[tuple[Key, TopoDS_Edge]]:
    """The boundary edges in order, counterclockwise about `frame.n`."""
    if kind == "rect":
        a, b = float(dims["du"]) / 2, float(dims["dv"]) / 2
        corners = {"-v": ((-a, -b), (a, -b)), "+u": ((a, -b), (a, b)), "+v": ((a, b), (-a, b)), "-u": ((-a, b), (-a, -b))}
        return [(k, _line(frame, *ends)) for k, ends in corners.items()]
    if kind == "circle":
        return [(None, BRepBuilderAPI_MakeEdge(gp_Circ(frame.ax2(), float(dims["r"]))).Edge())]
    if kind == "slot":
        r = float(dims["width"]) / 2
        a = float(dims["length"]) / 2 - r
        return [
            ("-v", _line(frame, (-a, -r), (a, -r))),
            ("+u", _arc(frame, (a, -r), (a + r, 0.0), (a, r))),
            ("+v", _line(frame, (a, r), (-a, r))),
            ("-u", _arc(frame, (-a, r), (-a - r, 0.0), (-a, -r))),
        ]
    if kind == "polygon":
        return [(k, _line(frame, a, b)) for k, a, b in _polygon(dims["points"])]
    if kind == "d_shape":
        r = float(dims["d"]) / 2
        flat = float(dims["across_flat"]) - r  # the flat's v: across_flat above the circle's -v edge
        half = math.sqrt(max(r * r - flat * flat, 0.0))
        return [
            ("arc", _arc(frame, (-half, flat), (0.0, -r), (half, flat))),
            ("flat", _line(frame, (half, flat), (-half, flat))),
        ]
    raise AicadError(f"unknown sketch kind {kind!r}", code="feature-failed")


def sketch_face(kind: str, dims: Mapping[str, object], frame: Frame) -> SketchFace:
    """The face of a `kind` sketch (`rect`, `circle`, `slot`, `polygon`,
    `d_shape`; spec §3.4) with sizes `dims` in mm, in `frame`'s (u, v)
    plane, its normal along `frame.n`."""
    try:
        wire = BRepBuilderAPI_MakeWire()
        edges: dict[Key, TopoDS_Edge] = {}
        for key, edge in _edges(kind, dims, frame):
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
    return SketchFace(face, edges, frame, primitive)

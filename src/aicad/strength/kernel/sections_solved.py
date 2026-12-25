"""Slicing a placed part (E1 spec §3): the stations along an axis where a member is read, and each station's
regions as `aicad.strength.sections.StationSection`s: a planar face from `BRepAlgoAPI_Common` of the body with a large
plane face, its area, centroid and second moments by `BRepGProp.SurfaceProperties` (exact for the face), its class
from its loops (a circle round a concentric circle, or none: round; holes: closed, Bredt with the wall's ∮ds/t read
round it; else solid when convex or not thin, else thin open, ½∮t³/3 with the wall's inscribed circle read round
it), and the core under the walls: the face less what a mitred inward offset by the walls' thickness takes. Measured
while planning: about 4ms a slice on the probe plotter's parts (97 slices, 0.38s; 0.42s with the core); an open
wall's slice about 12ms. R2: a holed region whose outline is well under its convex hull is slotted, read open, never
Bredt's (spec §3). The core: a round's is an exact annulus (OCCT-048 refuses its offset); a
holed face's is read loop by loop (`_loops_core`: its outline offset in less each hole offset out; a round loop
offset exactly, never by OpenCascade, OCCT-056 and OCCT-060, which segfaults on any inward offset of a one-edge
circle of r ≤ 1; any other one-edge loop (an ellipse) never, OCCT-062, and a curved loop's offset NURBS-converted
before it is cut; any other loop by OCCT only short of its necks and taken only at its exact offset area, OCCT-036
and OCCT-061), never offset whole (OCCT-059 segfaults on one; OCCT-053, OCCT-057, OCCT-058 offset some wrong); a
hole-free face's is its whole offset (`_core`), taken only short of a neck and at its exact offset area, "done, no
wires" past its inscribed radius an empty core (OCCT-055); and a face either reading refuses is eroded by booleans
(`_eroded`: the face less each edge's strip and each reflex corner's mitre, no offset at all), every reading's
pieces checked (`_core_ok`), never an equivalent rectangle's. aicad never retries an offset on `face.Reversed()`
(OCCT-054) nor on a loop laid turned over (OCCT-061; a circle's there, OCCT-060's inward offset in another guise)."""
import math
from dataclasses import replace

import numpy as np
from OCP.BRep import BRep_Builder, BRep_Tool
from OCP.BRepAdaptor import BRepAdaptor_Curve, BRepAdaptor_Surface
from OCP.BRepBndLib import BRepBndLib
from OCP.BRepBuilderAPI import (BRepBuilderAPI_MakeEdge, BRepBuilderAPI_MakeFace, BRepBuilderAPI_MakePolygon,
                                BRepBuilderAPI_MakeWire, BRepBuilderAPI_NurbsConvert, BRepBuilderAPI_Transform)
from OCP.BRepCheck import BRepCheck_Analyzer
from OCP.BRepClass import BRepClass_FaceClassifier
from OCP.BRepExtrema import BRepExtrema_DistShapeShape, BRepExtrema_IsVertex
from OCP.BRepGProp import BRepGProp
from OCP.BRepOffsetAPI import BRepOffsetAPI_MakeOffset
from OCP.BRepTools import BRepTools, BRepTools_WireExplorer
from OCP.Bnd import Bnd_Box
from OCP.GC import GC_MakeArcOfCircle
from OCP.GeomAbs import GeomAbs_Arc, GeomAbs_Circle, GeomAbs_Intersection, GeomAbs_Line, GeomAbs_Plane
from OCP.GProp import GProp_GProps
from OCP.TopAbs import TopAbs_IN, TopAbs_REVERSED
from OCP.TopExp import TopExp
from OCP.TopoDS import TopoDS, TopoDS_Compound
from OCP.gp import gp_Ax2, gp_Ax3, gp_Circ, gp_Dir, gp_Lin, gp_Pln, gp_Pnt, gp_Trsf, gp_Vec

from aicad.kernel.nondestructive import BooleanFailed, nd_common, nd_cut
from aicad.errors import AicadError
from aicad.kernel.faces import FaceKey, SafeIntersector, edges_of, faces_of
from aicad.core.vec import calipers
from aicad.strength.data import KT_HOLE
from aicad.strength.sections import (CONVEX, THIN, HoleRim, StationSection, _basis, effective, hull_area, make, principal,
                                     rectangle_shear, torsion, wall_circuit, walls)
from aicad.kernel.common import wires as _wires

# numeric tolerances (design choice: sampling and geometry tolerances, not sourced engineering data)
MERGE = 0.05  # mm: breakpoints closer than this are one
BIG = 1e4  # mm: the half-size of the plane face a slice is cut with
EDGE_STEP = 2.0  # mm: a boundary point every this along each edge (the extreme fibres)
ARC_POINTS = 64  # boundary points a whole circle takes at least (a Ø3's extreme fibre within 0.002mm)
CONCENTRIC = 0.01  # mm: a hole's circle centred this near its outline's is concentric (a round tube)
NUDGE = 1e-6  # mm: this far off a slice's side is beside it
CONVEX_NOISE = 1e-3  # an outline this little under its convex hull is it (its curves' chords)
WALL_STEP = 0.05  # mm: the wall's thickness read this often round each loop (at most WALL_POINTS a region)
WALL_POINTS = 600  # each against the far loop's pieces: within 0.4% of a read every 0.02mm on tubes 20 to 300mm,
# 8ms a slice (1200 points read to the far loop's points gave +5.5% on a 300 x 40 x 0.8 tube)
OPEN_POINTS = 400  # an open wall's pieces at most (each against every piece: 12ms a slice; 1200 gave the same J
# within 0.4% on the Task 2 review's angles and slotted tubes at 90ms, 150 drifted 2.5%)


def props(shape) -> tuple[float, np.ndarray, np.ndarray]:
    """`(area, centre, S)` of a face (or faces): S = ∫ r rᵀ dA about the centre, from OCCT's matrix of inertia
    I = ∫ (r²·Id − r rᵀ) dA: S = tr(I)/2·Id − I."""
    p = GProp_GProps()
    BRepGProp.SurfaceProperties_s(shape, p)
    c = p.CentreOfMass()
    m = p.MatrixOfInertia()
    inertia = np.array([[m.Value(i, j) for j in (1, 2, 3)] for i in (1, 2, 3)])
    return abs(p.Mass()), np.array((c.X(), c.Y(), c.Z())), np.trace(inertia) / 2 * np.eye(3) - inertia


def _length(shape) -> float:
    p = GProp_GProps()
    BRepGProp.LinearProperties_s(shape, p)
    return p.Mass()


def breakpoints(shape, axis) -> list[float]:
    """The heights along the unit `axis` where a section can change: every edge's tight extent (its ends, a horizontal
    hole's top and bottom) and every ball's, in the axis' frame, sorted, those within `MERGE` merged. A seam is no edge of the body's:
    a hole's, half way up it, is where its parameters start, and nothing changes there."""
    return _heights(shape, axis)[0]


def _heights(shape, axis) -> tuple[list[float], list[float]]:
    """`(breakpoints, waists)`: `breakpoints`' heights, and those at the middle of each closed curve across the axis (a
    hole's rim), where the section it cuts is least."""
    trsf = gp_Trsf()
    trsf.SetTransformation(gp_Ax3(gp_Pnt(0, 0, 0), gp_Dir(*axis)))
    local = BRepBuilderAPI_Transform(shape, trsf, True).Shape()
    seams = {FaceKey(e) for f in faces_of(local) for e in edges_of(f) if BRep_Tool.IsClosed_s(e, f)}
    edges = [e for e in edges_of(local) if FaceKey(e) not in seams and not BRep_Tool.Degenerated_s(e)]
    bounds = {FaceKey(e) for e in edges}
    unbounded = [f for f in faces_of(local) if not any(FaceKey(e) in bounds for e in edges_of(f))]  # a ball, a ring
    hs, waists = [], []
    for e in (*edges, *unbounded):
        box = Bnd_Box()
        BRepBndLib.AddOptimal_s(e, box, False, False)
        lo, hi = box.CornerMin().Z(), box.CornerMax().Z()
        hs += [lo, hi]
        if hi - lo > MERGE and BRep_Tool.IsClosed_s(e):
            waists.append((lo + hi) / 2)

    def merged(values):
        out: list[float] = []
        for h in sorted(values):
            if not out or h - out[-1] > MERGE:
                out.append(h)
        return out

    return merged(hs), merged(waists)


def stations(shape, axis, n: int = 10) -> list[tuple[float, float]]:
    """`(s, w)`: a station at the middle of each interval between breakpoints, each interval longer than the span / n
    cut into equal parts, and the length `w` it stands for: every piece of a box-built part, however thin, has one. A
    hole's middle, where it leaves the least section, has one of its own, as wide as the others there or as the room
    round it."""
    bp, waists = _heights(shape, axis)
    step = (bp[-1] - bp[0]) / n
    out = []

    def cut(a, b):
        k = max(1, math.ceil((b - a) / step - 1e-9))
        out.extend((a + (b - a) * (i + 0.5) / k, (b - a) / k) for i in range(k))

    for a, b in zip(bp, bp[1:]):
        for h in waists:
            half = min(step / 2, h - a, b - h)
            if half > MERGE:
                if h - half - a > MERGE:
                    cut(a, h - half)
                    a = h - half
                end = h + half if b - h - half > MERGE else b
                out.append(((a + end) / 2, end - a))
                a = end
        if b - a > MERGE:
            cut(a, b)
    return out


def _edge_points(edge) -> list:
    """Points along `edge`: every `EDGE_STEP`, a circle's at least `ARC_POINTS` a turn, a curve's at least 16 (the
    extreme fibres of a small round)."""
    c = BRepAdaptor_Curve(edge)
    k = max(2, int(_length(edge) / EDGE_STEP) + 1)
    u0, u1 = c.FirstParameter(), c.LastParameter()
    if c.GetType() == GeomAbs_Circle:
        k = max(k, math.ceil(ARC_POINTS * abs(u1 - u0) / (2 * math.pi)))
    elif c.GetType() != GeomAbs_Line:
        k = max(k, 16)
    return [(p.X(), p.Y(), p.Z()) for p in (c.Value(u0 + (u1 - u0) * i / k) for i in range(k + 1))]


def _boundary(face) -> list:
    """Points along every edge of `face` (`_edge_points`)."""
    pts = []
    for e in edges_of(face):
        pts += _edge_points(e)
    return pts


def _circle(wire) -> tuple[float, np.ndarray] | None:
    """`(diameter, centre)` of a wire that is one circle, else None."""
    edges = edges_of(wire)
    if len(edges) != 1:
        return None
    c = BRepAdaptor_Curve(edges[0])
    if c.GetType() != GeomAbs_Circle:
        return None
    o = c.Circle().Location()
    return 2 * c.Circle().Radius(), np.array((o.X(), o.Y(), o.Z()))


def _points(wire, step: float) -> np.ndarray:
    """Points every about `step` along a wire, in order round it (each edge from its start as the wire runs), the
    first of each piece: piece i runs to point i + 1, the last back to the first."""
    pts = []
    walk = BRepTools_WireExplorer(wire)
    while walk.More():
        e = walk.Current()
        c = BRepAdaptor_Curve(e)
        k = max(4, math.ceil(_length(e) / step))
        u0, u1 = c.FirstParameter(), c.LastParameter()
        if e.Orientation() == TopAbs_REVERSED:
            u0, u1 = u1, u0
        for i in range(k):
            p = c.Value(u0 + (u1 - u0) * i / k)
            pts.append((p.X(), p.Y(), p.Z()))
        walk.Next()
    return np.asarray(pts)


def _circuit(wires) -> float:
    """A closed region's ∮ds/t (Bredt, `wall_circuit`): each loop as pieces every about `WALL_STEP` (at most
    `WALL_POINTS` in all), each wall read to the nearest other loop's pieces."""
    step = max(WALL_STEP, sum(_length(w) for w in wires) / WALL_POINTS)
    return wall_circuit([(p, np.roll(p, -1, axis=0)) for p in (_points(w, step) for w in wires)])


def _wall(wire, normal) -> tuple[np.ndarray, np.ndarray]:
    """An open region's wall read round its outline (`walls`): `(ds, t)`, a piece every about `WALL_STEP` (at most
    `OPEN_POINTS`), seen along `normal`."""
    a, b = _basis(normal)
    flat = _points(wire, max(WALL_STEP, _length(wire) / OPEN_POINTS)) @ np.c_[a, b]
    return walls(flat, np.roll(flat, -1, axis=0))


def _offset(face, t: float, join=GeomAbs_Intersection):
    """`face` offset by `t` (negative: inward) in its plane with the corner `join`, or None when OCCT will not
    (OCCT-048, OCCT-036)."""
    try:
        made = BRepOffsetAPI_MakeOffset(face, join)
        made.Perform(t)
        return made.Shape() if made.IsDone() else None
    except Exception:  # builtin-ok: OCCT refuses some offsets (Standard_Failure); the caller reads the loops alone
        return None


def _faces_of_wires(shape) -> list:
    out = []
    for wire in _wires(shape):
        f = BRepBuilderAPI_MakeFace(wire, True)
        if f.IsDone():
            out.append(f.Face())
    return out


def _normal(face) -> np.ndarray:
    """A planar face's unit normal (its plane's axis, turned for a REVERSED face)."""
    ax = BRepAdaptor_Surface(face).Plane().Axis().Direction()
    return np.array((ax.X(), ax.Y(), ax.Z())) * (-1.0 if face.Orientation() == TopAbs_REVERSED else 1.0)


def _runs(wire) -> list:
    """Each edge of `wire` in the order it runs: `(edge, curve, u0, u1)`, travelling from u0 to u1."""
    out = []
    walk = BRepTools_WireExplorer(wire)
    while walk.More():
        e = walk.Current()
        c = BRepAdaptor_Curve(e)
        u0, u1 = c.FirstParameter(), c.LastParameter()
        out.append((e, c, *((u1, u0) if e.Orientation() == TopAbs_REVERSED else (u0, u1))))
        walk.Next()
    return out


def _along(c, u0: float, u1: float, k: int) -> list:
    """`k + 1` points along an edge's curve from u0 to u1, each with its unit tangent in the direction of travel."""
    p, v = gp_Pnt(), gp_Vec()
    sign = 1.0 if u1 >= u0 else -1.0
    out = []
    for u in np.linspace(u0, u1, k + 1):
        c.D1(float(u), p, v)
        d = np.array((v.X(), v.Y(), v.Z())) * sign
        out.append((np.array((p.X(), p.Y(), p.Z())), d / (np.linalg.norm(d) or 1.0)))
    return out


def _turning(wire, normal) -> tuple[float, list]:
    """One loop as it runs, read about `normal`: `(sense, pieces)`, `sense` +1 when the loop runs
    counter-clockwise round its own region about `normal` (its whole turning +2π), else −1, and each piece
    `(edge, curve, u0, u1, turning, least radius, turn at its end)`: a curved edge's turning along it (0 for a line),
    the tightest radius it bends at (a line's inf), and the corner's turn φ from it to the next piece; each angle
    signed with `sense` so that + bends round the loop's own region, whichever way the wire runs or its face lies."""
    a, b = _basis(normal)  # a x b = normal: an angle read in (a, b) turns about normal
    flat = np.c_[a, b]
    pieces = []
    for e, c, u0, u1 in _runs(wire):
        kind = c.GetType()
        samples = _along(c, u0, u1, 1 if kind == GeomAbs_Line else TURN_SAMPLES)
        p, d = np.array([q for q, _ in samples]) @ flat, np.array([v for _, v in samples]) @ flat
        steps = np.arctan2(d[:-1, 0] * d[1:, 1] - d[:-1, 1] * d[1:, 0], np.sum(d[:-1] * d[1:], axis=1))
        if kind == GeomAbs_Line:
            radius = math.inf
        elif kind == GeomAbs_Circle:
            radius = c.Circle().Radius()
        else:  # each step's chord over its turn
            chords = np.linalg.norm(np.diff(p, axis=0), axis=1)
            bent = np.abs(steps) > 1e-12
            radius = float(np.min(chords[bent] / np.abs(steps[bent]))) if bent.any() else math.inf
        pieces.append((e, c, u0, u1, float(np.sum(steps)), radius, d[0], d[-1]))
    corners = [math.atan2(p[7][0] * q[6][1] - p[7][1] * q[6][0], float(p[7] @ q[6])) for p, q in
               zip(pieces, pieces[1:] + pieces[:1])]
    sense = 1.0 if sum(p[4] for p in pieces) + sum(corners) >= 0 else -1.0
    return sense, [(e, c, u0, u1, sense * along, radius, sense * corner)
                   for (e, c, u0, u1, along, radius, _, _), corner in zip(pieces, corners)]


def _loop_area(wire, normal, t: float, join=GeomAbs_Intersection, pieces=None) -> float:
    """The exact area of one loop's region offset in by `t` (out when negative) with the corner `join`,
    while no feature of it collapses (`_necked`): A − t·P + t²·C, C each corner's tan(φ/2) (φ/2 where `GeomAbs_Arc`
    rounds it: a reflex corner offset in, a convex one out) plus half each curved edge's turning; `_offset_area`'s,
    read from the loop alone, whichever way it runs or its face lies (OCCT-056); `pieces` its `_turning`, if read."""
    pieces = pieces if pieces is not None else _turning(wire, normal)[1]
    c = sum(along / 2 + (corner / 2 if join == GeomAbs_Arc and corner * t < 0 else math.tan(corner / 2))
            for _, _, _, _, along, _, corner in pieces)
    return props(BRepBuilderAPI_MakeFace(wire, True).Face())[0] - t * _length(wire) + c * t * t


def _necked(wire, t: float, grow: bool, normal, pieces=None) -> bool:
    """Whether offsetting one loop by `t` (out when `grow`) passes a neck, where its
    exact area (`_loop_area`) no longer holds and OpenCascade has offset loops wrong (OCCT-061): a curved edge bending
    round the material the offset eats tighter than `t` (a fillet that collapses), or two edges not next to each
    other within 2t across that material (a dumbbell's neck, a U's arm), unless the nearest point of either is a
    corner convex in the material (or smooth: a fillet's ends), which no wall's offset reaches from inside. `pieces`
    its `_turning`, if read."""
    pieces = pieces if pieces is not None else _turning(wire, normal)[1]
    side = -1.0 if grow else 1.0
    if any(side * along > 0 and radius <= t for _, _, _, _, along, radius, _ in pieces):
        return True
    edges = [p[0] for p in pieces]
    if len(edges) < 4:
        return False
    convex = [TopExp.LastVertex_s(e, True) for e, *_, corner in pieces if side * corner >= -1e-9]
    boxes = []
    for e in edges:
        box = Bnd_Box()
        BRepBndLib.Add_s(e, box)
        box.Enlarge(t)
        boxes.append(box)
    face = None
    for i in range(len(edges)):
        for j in range(i + 2, len(edges) - (1 if i == 0 else 0)):
            if boxes[i].IsOut(boxes[j]):
                continue
            d = BRepExtrema_DistShapeShape(edges[i], edges[j])
            if not d.IsDone():
                return True
            if d.Value() > 2 * t:
                continue
            for k in range(1, d.NbSolution() + 1):
                if any(d.SupportTypeShape1(k) == BRepExtrema_IsVertex and d.SupportOnShape1(k).IsSame(v) or
                       d.SupportTypeShape2(k) == BRepExtrema_IsVertex and d.SupportOnShape2(k).IsSame(v)
                       for v in convex):
                    continue
                a, b = d.PointOnShape1(k), d.PointOnShape2(k)
                face = face or BRepBuilderAPI_MakeFace(wire, True).Face()
                mid = gp_Pnt((a.X() + b.X()) / 2, (a.Y() + b.Y()) / 2, (a.Z() + b.Z()) / 2)
                inside = BRepClass_FaceClassifier(face, mid, 1e-7).State() == TopAbs_IN
                if inside != grow:  # the gap is material the offset eats: inside an outline, outside a hole
                    return True
    return False


def _disc(centre, radius: float, normal):
    """The region of a circle of `radius` about `centre`, square to `normal`, as a face: a round loop offset exactly,
    never by OpenCascade (OCCT-056, OCCT-060)."""
    circle = gp_Circ(gp_Ax2(gp_Pnt(*map(float, centre)), gp_Dir(*map(float, normal))), radius)
    return BRepBuilderAPI_MakeFace(BRepBuilderAPI_MakeWire(BRepBuilderAPI_MakeEdge(circle).Edge()).Wire(), True).Face()


def _rounding(pieces, t: float) -> float:
    """How much more core a loop's round-cornered offset by `t` (in; out when negative) leaves than its
    mitred one, while neither collapses: t²·Σ |tan(φ/2) − φ/2| over the corners `GeomAbs_Arc` rounds (φ·t < 0: a
    reflex corner offset in, a convex one out); `pieces` its `_turning`. OCCT-036's fallback strays from aicad's mitred
    convention by exactly this."""
    return t * t * sum(abs(math.tan(corner / 2) - corner / 2) for *_, corner in pieces if corner * t < 0)


def _eaten(pieces, t: float, join) -> bool:
    """Whether an edge of a loop's offset by `t` (in; out when negative) with the corner `join` collapses
    (comes out no longer than `NEAR`·|t|), past which its exact area (`_loop_area`) no longer holds: each edge's offset
    length is its own less t·(its turning) less t·tan(φ/2) at each end whose corner φ is mitred (nothing at a corner
    `GeomAbs_Arc` rounds: φ·t < 0). A dumbbell whose lobes' inner sides are t long, (H − n)/2 = t, keeps them under
    the mitre (+t at the neck's reflex corner, −t at the lobe's convex one) while the round corners eat them, and the
    round-cornered offset read +7.3% over the mitred core there and past it (the fuzz profile's draw)."""
    def end(corner):
        return 0.0 if join == GeomAbs_Arc and corner * t < 0 else math.tan(corner / 2)

    for k, (e, _, _, _, along, _, corner) in enumerate(pieces):
        if _length(e) - t * along - t * (end(pieces[k - 1][6]) + end(corner)) <= NEAR * abs(t):
            return True
    return False


def _loop_offset(wire, t: float, grow: bool, normal) -> list | None:
    """One loop of a face as its own face offset `t` out (`grow`, a hole) or in (an outline), as faces; or None: the
    faces of `_loop_offset_rounding`."""
    taken = _loop_offset_rounding(wire, t, grow, normal)
    return None if taken is None else taken[0]


def _loop_offset_rounding(wire, t: float, grow: bool, normal) -> tuple[list, float] | None:
    """One loop of a face as its own face offset `t` out (`grow`, a hole) or in (an outline), as faces; or None. A
    one-edge circle exactly (`_disc`: its own guard: OpenCascade segfaults on any
    inward offset of one of r ≤ 1, OCCT-060); any other one-edge loop (an ellipse) never (I6: a grown
    one-edge ellipse's offset is valid, then `BRepAlgoAPI_Cut` with it segfaults or never returns, OCCT-062), None, so
    the face is eroded (`_eroded`); a loop with a curve other than a line or an arc (a spline, a sliced thread's) taken
    NURBS-converted (which OCCT-062's cut takes; the erosion refused a modelled thread's slices the loops read). Never
    past a neck (`_necked`), and taken
    only as ONE loop whose face is valid and whose area is the exact offset area for its join (`_loop_area`, within
    `EXACT`): the mitred offset first, then the round-cornered one (OCCT-036: some outlines never mitre). a
    face OCCT offsets the wrong way (OCCT-056) fails the area and goes to `_eroded`; the loop is never laid again
    turned over, where OpenCascade offsets a necked outline into one self-crossing loop (OCCT-061). with
    the faces, how much more core they leave than the mitred offset would (`_rounding`: 0 but for the round-cornered
    one), and the round-cornered offset never where one of its edges collapses (`_eaten`)."""
    round_ = _circle(wire)
    if round_ is not None:
        r = round_[0] / 2 + (t if grow else -t)
        return ([_disc(round_[1], r, normal)] if r > 0 else []), 0.0
    edges = edges_of(wire)
    if len(edges) == 1:  # one edge and no circle (an ellipse): never offset (OCCT-062), the face eroded
        return None
    curved = any(BRepAdaptor_Curve(e).GetType() not in (GeomAbs_Line, GeomAbs_Circle) for e in edges)
    _, pieces = _turning(wire, normal)
    if _necked(wire, t, grow, normal, pieces):
        return None
    face = BRepBuilderAPI_MakeFace(wire, True).Face()
    area = props(face)[0]
    inward = -t if grow else t
    for join in (GeomAbs_Intersection, GeomAbs_Arc):
        if join == GeomAbs_Arc and _eaten(pieces, inward, join):  # its exact area no longer holds
            continue
        out = _offset(face, -inward, join)
        if out is None or len(_wires(out)) != 1:
            continue
        loops = _faces_of_wires(out)
        if len(loops) != 1 or not BRepCheck_Analyzer(loops[0]).IsValid():
            continue
        expected = _loop_area(wire, normal, inward, join, pieces)
        if abs(props(loops[0])[0] - expected) <= EXACT * max(area, expected):
            # an offset curve (of a spline, a thread's helix sliced) as B-splines before any boolean takes it: OCCT-062's
            # grown ellipse, NURBS-converted, cut where the offset curve itself segfaulted or hung
            taken = [TopoDS.Face(BRepBuilderAPI_NurbsConvert(loops[0], True).Shape())] if curved else loops
            return taken, (_rounding(pieces, inward) if join == GeomAbs_Arc else 0.0)
    return None


def _cut(pieces: list, cutters: list) -> list:
    """`pieces` (faces) less every one of `cutters`, as faces."""
    left = []
    for piece in pieces:
        for cutter in cutters:
            piece = nd_cut(piece, cutter).Shape()
        left += faces_of(piece)
    return left


def _loops_core(face, t: float) -> list | None:
    """A holed face's core (its first reading): its outline offset in by `t`, less each hole offset out by `t`, as
    `(area, centre, S, +1)` per piece left; [] when the walls fill it; None when a loop will not offset (a neck, or
    OCCT's offset is not the exact one, or a one-edge loop that is no circle: `_loop_offset`) or the
    pieces fail `_core_ok`. a round loop (a disc's outline, a drilled hole) is offset exactly (`_disc`),
    never by OpenCascade (OCCT-060 segfaulted on every round hole of r ≤ 1mm laid turned over, a
    printed bar's Ø2 bore); `_loop_offset` guards it itself, sends a one-edge ellipse's loop to the
    erosion and NURBS-converts a curved loop's offset before the cut (OCCT-062). None too where the
    round-cornered offsets taken (OCCT-036's fallback) leave more than `ROUNDED` of the core over the mitred
    convention's (`_rounding`): the erosion reads it mitred."""
    normal = _normal(face)
    outer = BRepTools.OuterWire_s(face)
    taken = _loop_offset_rounding(outer, t, False, normal)
    if taken is None:
        return None
    pieces, rounded = taken
    for w in _wires(face):
        if w.IsSame(outer):
            continue
        taken = _loop_offset_rounding(w, t, True, normal)
        if taken is None:
            return None
        pieces, rounded = _cut(pieces, taken[0]), rounded + taken[1]
    pieces = [f for f in pieces if props(f)[0] > 1e-9]
    if rounded > ROUNDED * sum(props(f)[0] for f in pieces):  # the round corners stray from the mitred core: eroded
        return None
    return [(*props(f), 1.0) for f in pieces] if _core_ok(face, t, pieces) else None


def _sector(circle, u0: float, u1: float, t: float, plane) -> list:
    """An arc of `circle` from u0 to u1 swept `t` either side along its radius, as faces: an annular sector, a sector
    from the centre where the arc is tighter than `t`, a whole circle's as two halves."""
    lo, hi = min(u0, u1), max(u0, u1)
    if hi - lo >= 2 * math.pi - 1e-9:
        return _sector(circle, lo, lo + math.pi, t, plane) + _sector(circle, lo + math.pi, lo + 2 * math.pi, t, plane)
    ax, rho = circle.Position(), circle.Radius()
    o, x, y = (np.array((d.X(), d.Y(), d.Z())) for d in (circle.Location(), ax.XDirection(), ax.YDirection()))

    def at(r, u):
        return gp_Pnt(*(o + r * (math.cos(u) * x + math.sin(u) * y)))

    wire = BRepBuilderAPI_MakeWire()
    wire.Add(BRepBuilderAPI_MakeEdge(gp_Circ(ax, rho + t), lo, hi).Edge())
    if rho > t:
        wire.Add(BRepBuilderAPI_MakeEdge(at(rho + t, hi), at(rho - t, hi)).Edge())
        wire.Add(BRepBuilderAPI_MakeEdge(gp_Circ(ax, rho - t), lo, hi).Edge())
        wire.Add(BRepBuilderAPI_MakeEdge(at(rho - t, lo), at(rho + t, lo)).Edge())
    else:
        wire.Add(BRepBuilderAPI_MakeEdge(at(rho + t, hi), gp_Pnt(*o)).Edge())
        wire.Add(BRepBuilderAPI_MakeEdge(gp_Pnt(*o), at(rho + t, lo)).Edge())
    return [BRepBuilderAPI_MakeFace(plane, wire.Wire(), True).Face()]


def _polygon(points, plane):
    made = BRepBuilderAPI_MakePolygon()
    for p in points:
        made.Add(gp_Pnt(*map(float, p)))
    made.Close()
    return BRepBuilderAPI_MakeFace(plane, made.Wire(), True).Face()


def _arcs(c, u0: float, u1: float) -> list:
    """An edge's curve from u0 to u1 as lines and arcs, each `(curve, u0, u1)`: a line or an arc as itself, any other
    curve (an ellipse, a spline) as `CURVE_STEPS` arcs each through its ends and its middle (straight where those
    are in line): the curve within O(h⁴), where its chords stray O(h²) and many more pieces slow the boolean (512
    chords of an ellipse took 27s, 64 arcs 0.1s)."""
    if c.GetType() in (GeomAbs_Line, GeomAbs_Circle):
        return [(c, u0, u1)]
    out = []
    us = np.linspace(u0, u1, 2 * CURVE_STEPS + 1)
    for a, m, b in zip(us[0:-1:2], us[1::2], us[2::2]):
        p, q, r = (c.Value(float(u)) for u in (a, m, b))
        arc = GC_MakeArcOfCircle(p, q, r)
        bent = arc.IsDone() and arc.Value().BasisCurve().Radius() < 1e4 * p.Distance(r)  # else as good as straight
        edge = BRepBuilderAPI_MakeEdge(arc.Value()).Edge() if bent else BRepBuilderAPI_MakeEdge(p, r).Edge()
        piece = BRepAdaptor_Curve(edge)
        out.append((piece, piece.FirstParameter(), piece.LastParameter()))
    return out


def _cutters(face, t: float, joins: bool = False) -> list:
    """What `t` of walls take from a face, as faces on its plane: each edge swept `t` either side (a line's
    rectangle, an arc's annular sector, any other curve as arcs, `_arcs`) and, at each corner
    reflex in the material, the mitre's kite (the corner, its two edges' normals at t, and where those offsets meet),
    and with `joins` a disc of t at each join of a curve's arcs (`_eroded`'s second pass; on a modelled
    thread's many curves they made the boolean run for minutes). Their union with the face is exactly what a mitred
    offset takes (aicad's convention)."""
    surface = BRepAdaptor_Surface(face).Plane()
    plane = gp_Pln(surface.Location(), surface.Axis().Direction())
    n = _normal(face)
    outer = BRepTools.OuterWire_s(face)
    out = []
    for w in _wires(face):
        sense, pieces = _turning(w, n)
        side = sense * (1.0 if w.IsSame(outer) else -1.0)  # +1: the material lies left of the wire as it runs
        ends = []  # each piece's (first point, first tangent, last tangent), as the wire runs
        for _, c, u0, u1, _, _, _ in pieces:
            arcs = _arcs(c, u0, u1)
            for k, (c, u0, u1) in enumerate(arcs):
                (p, d0), (q, d1) = _along(c, u0, u1, 1)
                if k and joins:  # a disc of t at each join of a curve's arcs, inside what t of walls take
                    # (every point within t of the loop): the arcs' tangents jump a little there, and a sliced ellipse's
                    # B-spline left slivers between their strips (a 0.22 x 0.11 hole at walls 1 read two of 0.042mm²)
                    out.append(_disc(p, t, n))
                if c.GetType() == GeomAbs_Circle:
                    out += _sector(c.Circle(), u0, u1, t, plane)
                elif np.linalg.norm(q - p) >= 1e-9:
                    m = np.cross(n, d0) * t
                    out.append(_polygon([p - m, q - m, q + m, p + m], plane))
                else:
                    continue
                ends.append((p, d0, d1))
        for k, (_, _, last) in enumerate(ends):
            v, first, _ = ends[(k + 1) % len(ends)]
            if side * math.atan2(float(np.cross(last, first) @ n), float(last @ first)) < -1e-9:
                m1, m2 = side * np.cross(n, last), side * np.cross(n, first)  # into the material
                out.append(_polygon([v, v + t * m1, v + t * (m1 + m2) / (1 + float(m1 @ m2)), v + t * m2], plane))
    return out


def _eroded(face, t: float) -> list | None:
    """The core under `t` of walls as the face less `_cutters` (booleans, no offset: exact past a neck or a
    pinch, where OpenCascade's offsets go wrong or crash, OCCT-053, OCCT-057 to OCCT-061), as `(area, centre, S, +1)`
    per piece; None when no boolean's pieces pass `_core_ok`. One cut with every cutter a tool first; where its pieces
    fail the check (an ellipse 12 x 5 with a hole, walls of 5.2 to 6: a piece left where many cutters overlap), the
    same with a `FUZZY` value, then one cutter at a time (each read it right); where none passes, all again with a
    disc of t at each join of a curve's arcs (a sliced ellipse's B-spline left slivers between its arcs'
    strips; only then, and for at most `JOIN_CURVES` curves: on a modelled thread's many the discs slow the boolean to
    minutes)."""
    for joins in (False, True):
        got = _erode(face, t, joins)
        if got is not None:
            return got
    return None


def _erode(face, t: float, joins: bool) -> list | None:
    """`_eroded`'s three booleans with `_cutters(face, t, joins)`, or None."""
    try:
        cutters = _cutters(face, t, joins)
    except Exception:  # builtin-ok: a cutter OCCT will not build (Standard_Failure); refused by the caller
        return None
    curves = sum(BRepAdaptor_Curve(e).GetType() not in (GeomAbs_Line, GeomAbs_Circle) for e in edges_of(face))
    if joins and not 0 < curves <= JOIN_CURVES:  # no curve, nothing new; many, minutes of booleans: refused
        return None
    for fuzzy in (0.0, FUZZY, None):
        try:
            if fuzzy is None:
                pieces = _cut([face], cutters)
            else:
                pieces = faces_of(nd_cut(face, *cutters, fuzzy=fuzzy or None).Shape())
        except BooleanFailed:  # the next way, else refused
            continue
        pieces = [f for f in pieces if props(f)[0] > 1e-9]
        if _core_ok(face, t, pieces):
            return [(*props(f), 1.0) for f in pieces]
    return None


def _least_core(face, t: float) -> float:
    """The least core `t` of walls can leave a face, as though no two walls overlapped: its area less t·P (each
    wall's strip), t²·tan(|φ|/2) for each corner reflex in the material (its mitre) and t²·|turning|/2 for each edge
    curving round the walls (its widening)."""
    n = _normal(face)
    outer = BRepTools.OuterWire_s(face)
    extra = 0.0
    for w in _wires(face):
        _, pieces = _turning(w, n)
        side = 1.0 if w.IsSame(outer) else -1.0  # the material lies inside an outline, outside a hole
        for _, _, _, _, along, _, corner in pieces:
            extra += (math.tan(abs(corner) / 2) if side * corner < 0 else 0.0) + (
                abs(along) / 2 if side * along < 0 else 0.0)
    return props(face)[0] - t * sum(_length(w) for w in _wires(face)) - t * t * extra


def _core_ok(face, t: float, pieces: list) -> bool:
    """Whether `pieces` (faces) can be the face's core under `t` of walls: each valid; nothing in them
    nearer than `t` to any of the face's loops (a cutter or a hole's grown loop dropped leaves a hole's loop inside
    them, or a wall uncut); and their area between `_least_core` and the face's own (a piece dropped)."""
    if not all(BRepCheck_Analyzer(f).IsValid() for f in pieces):
        return False
    whole, area = props(face)[0], sum(props(f)[0] for f in pieces)
    if area > whole + EXACT * whole or area < _least_core(face, t) - EXACT * whole:
        return False
    if not pieces:
        return True
    compound = TopoDS_Compound()
    builder = BRep_Builder()
    builder.MakeCompound(compound)
    for f in pieces:
        builder.Add(compound, f)
    for w in _wires(face):
        d = BRepExtrema_DistShapeShape(compound, w)
        if not d.IsDone() or d.Value() < t * (1 - NEAR) - 1e-7:
            return False
    return True


def _annulus_core(d_out: float, d_in: float, centre, normal, t: float) -> list:
    """A round's core under `t` of walls, exact: the annulus between D − 2t and d + 2t about its centre ([] when the
    walls fill it: D − d ≤ 4t)."""
    big, small = d_out - 2 * t, (d_in + 2 * t) if d_in > 0 else 0.0
    if big <= small:
        return []
    n = np.asarray(normal, float) / np.linalg.norm(normal)
    S = math.pi * (big ** 4 - small ** 4) / 64 * (np.eye(3) - np.outer(n, n))
    return [(math.pi / 4 * (big ** 2 - small ** 2), np.asarray(centre, float), S, 1.0)]


def _loops_apart(wires, gap: float = 0.0) -> bool:
    """Whether every two of `wires` lie more than `gap` apart (`BRepExtrema_DistShapeShape`; at 0, that no two touch
    or cross: OCCT-057's grown hole poking out of its outline's loop)."""
    for i, a in enumerate(wires):
        for b in wires[i + 1:]:
            d = BRepExtrema_DistShapeShape(a, b)
            if not d.IsDone() or d.Value() <= gap + APART:
                return False
    return True


def _core(face, t: float) -> list | None:
    """The core under `t` of walls of a hole-free face: the face offset inward, as `(area, centre, S, +1)` loops; []
    when the walls fill it; None when OCCT could not offset it, or its offset may not be the core: an outline that
    necks at `t` (`_necked`), a loop whose face is invalid (OCCT-053's cross themselves), two loops
    touching or crossing (`_loops_apart`, OCCT-057), loops whose area `_plausible` refuses, or pieces `_core_ok`
    refuses (every reading is checked). A holed face is never offset whole
    (OCCT-059 segfaults on one valid holed face): `region` reads it loop by loop (`_loops_core`), and `_core` refuses
    to be asked (m12/m24: its holed-face guards, `_pinched` and "done, no wires", were unreachable since
    C3, and tests calling it on holed faces walked OCCT-059's path in pytest's own process)."""
    if len(_wires(face)) > 1:
        raise ValueError("_core reads a hole-free face: a holed face is read loop by loop (_loops_core), "
                         "OCCT-059")  # builtin-ok: a caller's bug, never a user's
    if _necked(BRepTools.OuterWire_s(face), t, False, _normal(face)):
        return None
    try:
        made = BRepOffsetAPI_MakeOffset(face, GeomAbs_Intersection)
        made.Perform(-t)
        if not made.IsDone():
            return None
        loops = []
        for wire in _wires(made.Shape()):
            f = BRepBuilderAPI_MakeFace(wire, True)
            if f.IsDone():
                if not BRepCheck_Analyzer(f.Face()).IsValid():  # OCCT-053: its wrong loops cross themselves
                    return None
                loops.append((f.Face(), wire))
    except Exception:  # builtin-ok: OCCT refuses some offsets; the caller erodes the face (`_eroded`)
        return None
    if not _loops_apart([w for _, w in loops]):  # OCCT-057: loops that touch or cross are not one face's
        return None
    out = [(*props(f), 1.0) for f, _ in loops]
    return out if _plausible(face, t, out) and _core_ok(face, t, [f for f, _ in loops]) else None


TURN_SAMPLES = 16  # tangents read along each edge for its turning (each step well under π on any slice's edge)
EXACT = 1e-3  # x the face's area: how far a reading's area may stray from the exact one (`_offset_area`, `_loop_area`),
# exact while nothing collapses (to 1e-3mm² against booleans); only hole-free faces short of a neck are
# offset whole and only loops short of theirs, so this absorbs numerics, and anything else (an edge or a neck
# collapsing) is eroded (aicad's tolerance; batch C's 0.03·t·P + t² took OCCT-057's single loop 4.8%
# too big)
APART = 1e-6  # mm: two loops nearer than this touch (OCCT's confusion is 1e-7)
NEAR = 1e-3  # x t: how much nearer than t to a face's loop a core may come (`_core_ok`; a curve's arcs in `_cutters`
# stray from it far less at `CURVE_STEPS`; aicad's tolerance)
ROUNDED = 1e-2  # x the core: how much more core the round-cornered offsets `_loops_core` takes (OCCT-036's fallback)
# may leave than aicad's mitred convention (`_rounding`) before the face is eroded instead (aicad's
# tolerance: C3 recorded the two conventions at most 0.8% apart on its dumbbells, the fuzz profile's draw 7.3%)
FUZZY = 1e-6  # mm: the fuzzy value `_eroded`'s second boolean takes (OCCT's confusion is 1e-7; aicad's choice)
CURVE_STEPS = 64  # arcs a curved edge other than a line or an arc takes in `_cutters` (an ellipse's, a spline's)
JOIN_CURVES = 2  # curved edges at most for `_eroded`'s second pass, a disc at each join of their arcs (aicad's choice:
# a sliced ellipse is one; a modelled thread's slice, 9 or 10, ran its boolean for minutes)


def _offset_area(face, t: float) -> float:
    """A mitred inward offset's area by `t` while no feature collapses: A − t·P + t²·C, C each corner's tan(φ/2) (φ
    its turn, + where the material is convex: a square's four 1s, a square hole's four −1s) plus half each curved
    edge's turning (a disc's π, a round hole's −π): the exact area of a polygon's offset, and of a round's."""
    area = props(face)[0]
    perimeter = sum(_length(w) for w in _wires(face))
    surface = BRepAdaptor_Surface(face)
    if surface.GetType() != GeomAbs_Plane:  # a slice is planar; any other face's offset is read without corners
        return area - t * perimeter
    ax = surface.Plane().Axis().Direction()
    n = np.array((ax.X(), ax.Y(), ax.Z())) * (-1.0 if face.Orientation() == TopAbs_REVERSED else 1.0)
    corners = 0.0
    for w in _wires(face):
        walk = BRepTools_WireExplorer(w, face)
        ends = []
        while walk.More():
            e = walk.Current()
            c = BRepAdaptor_Curve(e)
            rev = e.Orientation() == TopAbs_REVERSED
            p, v = gp_Pnt(), gp_Vec()
            ts = []
            for u in np.linspace(c.FirstParameter(), c.LastParameter(), TURN_SAMPLES + 1):
                c.D1(float(u), p, v)
                ts.append(np.array((v.X(), v.Y(), v.Z())) * (-1.0 if rev else 1.0))
            if rev:
                ts = ts[::-1]
            along = sum(math.atan2(float(np.cross(a, b) @ n), float(a @ b)) for a, b in zip(ts, ts[1:]))
            ends.append((ts[0], ts[-1], along))
            walk.Next()
        for k, (_, last, along) in enumerate(ends):
            first = ends[(k + 1) % len(ends)][0]
            corners += along / 2 + math.tan(math.atan2(float(np.cross(last, first) @ n), float(last @ first)) / 2)
    return area - t * perimeter + corners * t * t


def _plausible(face, t: float, loops: list) -> bool:
    """R2 (OCCT-053, OCCT-057): whether an inward offset's loops `(area, centre, S, sign)` are the face's core by their
    area: their net area within `EXACT` of the face's area from `_offset_area` (the face's area less t·P plus its
    corners' exact t² term; P every loop's perimeter), exact while nothing collapses. OCCT can report a silently wrong
    loop (on holed faces, which are never offset whole: a disc r20 with a 4 x 4 hole at (3, 2), t 0.5,
    one wire of 391.79mm² where the core is about 1170; an r10 hole 5mm off centre past its pinch; a slot past its
    pinch, one valid loop of 438.75 for 418.69): such a result is refused. `_core` asks it of a hole-free face, its
    necks refused before (`_necked`, C3). (batch C's 0.03·t·P + t² took OCCT-057's single loop; C3: a
    hole-free face kept Task 5's 0.2·t·P + 8t² about A − t·P while a refusal fell to its equivalent rectangle.)"""
    net = sum(sign * a for a, _, _, sign in loops)
    expected, band = _offset_area(face, t), EXACT * props(face)[0]
    if expected <= 0:
        return net <= band
    return abs(net - expected) <= band


def _slotted(outer, normal) -> bool:
    """R2: whether a holed region's outline is slotted: its own face fills less than `CONVEX` of its convex hull (a
    tube's or a plate's outline fills it)."""
    f = BRepBuilderAPI_MakeFace(outer, True).Face()
    return not _convex(f, props(f)[0], normal)


def _convex(face, area: float, normal) -> bool:
    """Whether a single-loop region fills `CONVEX` of its convex hull (seen along `normal`)."""
    a, b = _basis(normal)
    pts = np.array(_boundary(face))
    return area >= CONVEX * hull_area(np.c_[pts @ a, pts @ b])


RECTANGLE = 1e-6  # x its area: a line-edged, hole-free region within this of its least bounding rectangle is one


def _rectangle(face, area: float, normal) -> bool:
    """R3 (spec §2): whether a region is a plain rectangle, Roark's exact case: no hole, every edge a line, and its
    area its least bounding rectangle's (rotating calipers over its hull's edges): a turned one is, a trapezoid (four
    vertices too) not."""
    if len(_wires(face)) != 1 or any(BRepAdaptor_Curve(e).GetType() != GeomAbs_Line for e in edges_of(face)):
        return False
    a, b = _basis(normal)
    pts = np.array(_boundary(face))
    least = min((across * along for across, along in calipers(np.c_[pts @ a, pts @ b])), default=math.inf)
    return abs(least - area) <= RECTANGLE * area


def _sides(face, normal) -> tuple[np.ndarray, np.ndarray]:
    """The boundary of a slice's `face` as short straight sides (n x 2 x 2, in `_basis(normal)`'s axes) and the unit way out of the
    metal at each."""
    axes = np.stack(_basis(normal), axis=1)
    sides = np.concatenate([np.stack((p[:-1], p[1:]), axis=1) for p in (np.array(_edge_points(e)) @ axes for e in edges_of(face))])
    sides = sides[np.linalg.norm(sides[:, 1] - sides[:, 0], axis=1) > 1e-9]
    run = sides[:, 1] - sides[:, 0]
    out = np.c_[run[:, 1], -run[:, 0]] / np.linalg.norm(run, axis=1)[:, None]
    probe = sides.mean(axis=1) + NUDGE * out  # in the metal where the sides to its right are odd
    y0, y1 = sides[:, 0, 1], sides[:, 1, 1]
    spans = (y0 > probe[:, 1, None]) != (y1 > probe[:, 1, None])
    with np.errstate(divide="ignore", invalid="ignore"):
        at = sides[:, 0, 0] + (probe[:, 1, None] - y0) / (y1 - y0) * run[:, 0]
    odd = np.sum(spans & (at > probe[:, 0, None]), axis=1) % 2 == 1
    return sides, np.where(odd[:, None], -out, out)


def _hole_rims(face, normal, hits) -> list[HoleRim]:
    """The edges of the holes in a slice's `face` (3D points): a hole is air across which two sides of the section face each other and
    which metal closes both ways along the member (`hits`, the body's intersector): the stress has to go round it. Air that runs
    out of the body (a tube's bore, a channel's inside) disturbs nothing. The stress rises as beside an ellipse
    (Inglis: 1 + 2 a/b) as wide across the member as the sides stand apart and as long as the air is, at most a round hole's
    `KT_HOLE`."""
    if len(_wires(face)) == 1 and _hulled(face, normal):
        return []
    sides, out = _sides(face, normal)
    middle, run = sides.mean(axis=1), sides[:, 1] - sides[:, 0]
    # how far from each side's middle, straight out, the nearest other side is
    turned = np.c_[-out[:, 1], out[:, 0]]
    gap = np.full(len(sides), np.inf)
    for i in range(len(sides)):
        to = sides[:, 0] - middle[i]
        a, b = to @ turned[i], (to + run) @ turned[i]
        cross = (a > 0) != (b > 0)
        cross[i] = False
        far = to[cross] @ out[i] + a[cross] / (a[cross] - b[cross]) * (run[cross] @ out[i])
        far = far[far > NUDGE]
        gap[i] = far.min() if len(far) else np.inf
    axes, on = np.stack(_basis(normal), axis=1), _boundary(face)[0]
    lift = np.asarray(normal, float) * float(np.dot(on, normal))
    found: dict = {}  # by where in the air: its length along the member, or None where it runs out
    rims: dict = {}
    for i in np.nonzero(np.isfinite(gap))[0]:
        w = float(gap[i])
        at = middle[i] + out[i] * w / 2
        key = tuple(np.round(at / max(w / 8, MERGE)).astype(int))
        if key not in found:
            found[key] = _air(hits, axes @ at + lift, normal)
        if found[key] is not None:
            kt = min(1 + (KT_HOLE.value - 1) * w / found[key], KT_HOLE.value)
            rims.setdefault(round(kt, 2), []).extend(axes @ p + lift for p in sides[i])
    return [HoleRim(tuple(map(tuple, points)), (0.0, 0.0, 0.0), kt, kt) for kt, points in rims.items()]


def _air(hits, at, normal) -> float | None:
    """How long the air at the point `at` is along `normal`, between metal both ways (None: it runs out of the body)."""
    hits.Perform(gp_Lin(gp_Pnt(*at), gp_Dir(*normal)), -math.inf, math.inf)
    ways = [hits.WParameter(k) for k in range(1, hits.NbPnt() + 1)]
    before, after = [w for w in ways if w < 0], [w for w in ways if w > 0]
    return min(after) - max(before) if before and after else None


def _hulled(face, normal) -> bool:
    """Whether the outline is its own convex hull: no air stands between two of its sides."""
    a, b = _basis(normal)
    pts = np.array(_boundary(face))
    return hull_area(np.c_[pts @ a, pts @ b]) <= (1 + CONVEX_NOISE) * props(face)[0]


def region(face, normal, walls_t: float = 0.0, phi: float = 1.0, name: str = "", source: str | None = None,
           rims: list = ()) -> StationSection:
    """One region of a slice as a `Section`: its integrals, its class and J, its effective section under `walls_t` of
    walls and a core of stiffness share `phi` (`name` the part it is a slice of and `source` its line, for a
    refusal). R3 (spec §2): J is the warping solve's (`aicad.strength.kernel.warping`, with its C_w and shear centre) on every
    region but a plain rectangle (`_rectangle`: Roark's, exact enough), a circle or an annulus (πd⁴/32, exact); the
    class still names its `kind`, which its other readings take (the core, the plate bands). Where the solve raises,
    J is the class rule's and `j_source` says so and why (R3 plan Decision 7). `rims`: its holes' edges (`_hole_rims`), which
    only the body it is a slice of tells."""
    area, c, S = props(face)
    wires = _wires(face)
    outer = BRepTools.OuterWire_s(face)
    perimeter = _length(outer)
    inner = [w for w in wires if not w.IsSame(outer)]
    _, i2, _, _ = principal(S, normal)
    circle_out = _circle(outer)
    circles_in = [_circle(w) for w in inner]
    if circle_out is not None and len(inner) <= 1 and all(
            ci is not None and float(np.linalg.norm(ci[1] - circle_out[1])) <= CONCENTRIC for ci in circles_in):
        d_in = circles_in[0][0] if circles_in else 0.0
        kind = "round"
        rule_j = lambda: torsion("round", area, perimeter, i2, round_d=(circle_out[0], d_in))  # noqa: E731
        rule = "πd⁴/32 (a circle or an annulus: exact)"
    elif inner and _slotted(outer, normal):
        # R2 (spec §3): an outline well under its convex hull with a hole in it is a slotted section (a drawn T-slot
        # profile's bore), no closed cell: open, never Bredt's (a drawn 40 x 40 read closed at 7.61cm⁴, at least
        # 2.56x its own J by a Prandtl solve and 4.0x item's 1.88: the feasibility study §2.3). R3: its J is the
        # solve's (2.93cm⁴ bored); R2's hold to its open wall (3.27, 10 to 11.5% over it) is only the fallback's
        kind = "open"
        rule_j = lambda: torsion("open", area, perimeter, i2, wall=_wall(outer, normal))  # noqa: E731
        rule = "the open wall's ½∮t³/3"
    elif inner:
        kind = "closed"

        def rule_j():
            oa, _, oS = props(BRepBuilderAPI_MakeFace(outer, True).Face())
            _, oi2, _, _ = principal(oS, normal)
            median = (perimeter + sum(_length(w) for w in inner)) / 2
            own = 0.0  # each hole's own J (its circle's, else its equivalent rectangle's: a square tube's square hole)
            for w, ci in zip(inner, circles_in):
                ha, _, hS = props(BRepBuilderAPI_MakeFace(w, True).Face())
                _, hi2, _, _ = principal(hS, normal)
                own += torsion("round", ha, 0.0, hi2, round_d=(ci[0], 0.0)) if ci is not None else torsion(
                    "solid", ha, 0.0, hi2)
            return torsion("closed", area, perimeter, i2, outer=(oa, oi2), enclosed=(2 * oa - area) / 2,
                           median=median, circuit=_circuit(wires), holes_j=own,
                           outer_j=None if circle_out is None else torsion("round", oa, perimeter, oi2,
                                                                           round_d=(circle_out[0], 0.0)))
        rule = "the closed cell's Bredt (at most its outline's solid J less its holes')"
    else:
        kind = "open" if perimeter ** 2 / area > THIN and not _convex(face, area, normal) else "solid"
        rule_j = lambda: torsion(kind, area, perimeter, i2,  # noqa: E731
                                 wall=_wall(outer, normal) if kind == "open" else None)
        rule = "the open wall's ½∮t³/3" if kind == "open" else "Roark's equivalent rectangle"
    area_eff, S_eff, how = area, S, ""
    if phi < 1.0 and walls_t > 0:
        if kind == "round":
            core, how = _annulus_core(circle_out[0], circles_in[0][0] if circles_in else 0.0, circle_out[1], normal,
                                      walls_t), "annulus"
        else:  # a holed face loop by loop (never offset whole: OCCT-059), a hole-free one whole; else eroded
            core, how = (_loops_core(face, walls_t), "loops") if inner else (_core(face, walls_t), "offset")
            if core is None:
                core, how = _eroded(face, walls_t), "erosion"
            if core is None:  # never an equivalent rectangle's: it means nothing but for a rectangle (OCCT-048)
                raise _unread(name, source, walls_t, c, normal)
        area_eff, S_eff = effective(S, area, core, phi, c)
    # the class rule's J is read only where it is used (an exact case, or the fallback): an open wall's read round its
    # loop (`_wall`) cost the router's tip loop about 6s that the solve would discard
    cw = shear_centre = None
    twist = 0.0
    if kind == "round":
        j, j_source = rule_j(), rule
        twist = circle_out[0] / 2
    elif kind == "solid" and _rectangle(face, area, normal):
        short = math.sqrt(12 * i2 / area)
        twist = rule_j() * rectangle_shear(area / short, short)
        j, j_source = rule_j(), "Roark's rectangle (a plain rectangle: exact enough)"
    else:
        from aicad.strength.kernel.warping import solve_section

        try:
            solved = solve_section(face, normal, area)
        except Exception as e:  # noqa: BLE001 - Decision 7, any failure of the conversion or the solver falls back
            why = " ".join(f"{type(e).__name__}: {e}".split())
            j, j_source = rule_j(), f"the class rule, {rule} (the solve failed: {why[:160]})"
        else:
            j, cw, j_source = solved.j, solved.cw, solved.source
            shear_centre = tuple(float(v) for v in c + np.asarray(solved.shear_centre))
    sec = make(area, c, normal, S, kind, j, area_eff, S_eff, _boundary(face), len(inner), rims)
    return replace(sec, core=how, j_source=j_source, cw=cw, shear_centre=shear_centre, twist=twist)


def _unread(name: str, source: str | None, walls_t: float, centre, normal) -> AicadError:
    """A section whose core under its walls no reading takes (neither its loops' offsets nor the face's
    erosion passes its checks), refused rather than read as its equivalent rectangle's; the fix is the profile's
    infill at its most, 1 (`[fdm] infill`, `fdm_settings._bad_infill`: over 0 and at most 1), which reads the section solid, no core."""
    at = ", ".join(f"{v:.3g}" for v in np.asarray(centre, float))
    along = ", ".join(f"{v:.3g}" for v in np.asarray(normal, float))
    return AicadError(f"the core under its {walls_t:.3g}mm walls cannot be read at its section through ({at}) square "
                      f"to ({along}): neither OpenCascade's offset of each of its loops nor aicad's erosion of the "
                      f"face (by booleans) passes its checks (OCCT-036, OCCT-048, OCCT-059 to OCCT-061 in "
                      f"docs/occt-issues.md), and an equivalent rectangle's core means nothing for this "
                      f"section; read it solid with the profile's [fdm] infill = 1", path=name or None,
                      source=source, code="feature-failed")


def slice_regions(shape, axis, s: float, walls_t: float = 0.0, phi: float = 1.0, name: str = "",
                  source: str | None = None) -> list[StationSection]:
    """The regions of `shape` (placed, world) on the plane `s` along the unit `axis`, each a `Section` (`name` the
    part's and `source` its line, for a refusal)."""
    a = np.asarray(axis, float)
    plane = BRepBuilderAPI_MakeFace(gp_Pln(gp_Pnt(*(s * a)), gp_Dir(*a)), -BIG, BIG, -BIG, BIG).Face()
    common = nd_common(shape, plane)
    hits = SafeIntersector()
    hits.Load(shape, 1e-6)
    return [region(f, a, walls_t, phi, name, source, _hole_rims(f, a, hits)) for f in faces_of(common.Shape())]

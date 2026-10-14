"""Slicing a placed part (E1 spec §3, Task 2): the stations along an axis where a member is read, and each station's
regions as `aicad.structure.sections.Section`s: a planar face from `BRepAlgoAPI_Common` of the body with a large
plane face, its area, centroid and second moments by `BRepGProp.SurfaceProperties` (exact for the face), its class
from its loops (a circle round a concentric circle, or none: round; holes: closed, Bredt with the wall's ∮ds/t read
round it; else solid when convex or not thin, else thin open, ½∮t³/3 with the wall's inscribed circle read round it),
and the core under the walls by a 2D inward offset of the face (`BRepOffsetAPI_MakeOffset`, the walls' thickness;
OCCT-048: it refuses a face whose hole is concentric, so a round's core is an exact annulus and a refused holed
face's core its outline offset in less its holes offset out). Measured while planning: about 4ms a slice on the
probe plotter's parts (97 slices, 0.38s; 0.42s with the core); an open wall's slice about 12ms. R2: a holed region
whose outline is well under its convex hull is slotted, read open, never Bredt's (spec §3); an offset whose loops
are not the face's core (OCCT-053: silently wrong) is refused and read loop by loop; aicad never retries an offset on
`face.Reversed()` (OCCT-054: it offsets a hole loop the wrong way), and reads "not done" and "done, no wires" past a
face's inscribed radius alike, as an empty core (OCCT-055)."""
import math
from dataclasses import replace

import numpy as np
from OCP.BRep import BRep_Tool
from OCP.BRepAdaptor import BRepAdaptor_Curve
from OCP.BRepAlgoAPI import BRepAlgoAPI_Common, BRepAlgoAPI_Cut
from OCP.BRepBndLib import BRepBndLib
from OCP.BRepBuilderAPI import BRepBuilderAPI_MakeFace, BRepBuilderAPI_Transform
from OCP.BRepGProp import BRepGProp
from OCP.BRepOffsetAPI import BRepOffsetAPI_MakeOffset
from OCP.BRepTools import BRepTools, BRepTools_WireExplorer
from OCP.Bnd import Bnd_Box
from OCP.GeomAbs import GeomAbs_Circle, GeomAbs_Intersection, GeomAbs_Line
from OCP.GProp import GProp_GProps
from OCP.TopAbs import TopAbs_REVERSED, TopAbs_WIRE
from OCP.TopExp import TopExp_Explorer
from OCP.TopoDS import TopoDS
from OCP.gp import gp_Ax3, gp_Dir, gp_Pln, gp_Pnt, gp_Trsf

from aicad.kernel.faces import edges_of, faces_of, vertices_of
from aicad.structure.sections import (CONVEX, THIN, Section, _basis, effective, hull_area, make, principal, torsion,
                                     wall_circuit, walls)

# numeric tolerances (design choice: sampling and geometry tolerances, not sourced engineering data)
MERGE = 0.05  # mm: breakpoints closer than this are one
BIG = 1e4  # mm: the half-size of the plane face a slice is cut with
EDGE_STEP = 2.0  # mm: a boundary point every this along each edge (the extreme fibres)
ARC_POINTS = 64  # boundary points a whole circle takes at least (a Ø3's extreme fibre within 0.002mm)
CONCENTRIC = 0.01  # mm: a hole's circle centred this near its outline's is concentric (a round tube)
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


def _wires(shape) -> list:
    out = []
    explorer = TopExp_Explorer(shape, TopAbs_WIRE)
    while explorer.More():
        out.append(TopoDS.Wire(explorer.Current()))
        explorer.Next()
    return out


def breakpoints(shape, axis) -> list[float]:
    """The heights along the unit `axis` where a section can change: every vertex's and every edge's tight extent
    (a horizontal hole's top and bottom), in the axis' frame, sorted, those within `MERGE` merged."""
    trsf = gp_Trsf()
    trsf.SetTransformation(gp_Ax3(gp_Pnt(0, 0, 0), gp_Dir(*axis)))
    local = BRepBuilderAPI_Transform(shape, trsf, True).Shape()
    hs = [BRep_Tool.Pnt_s(v).Z() for v in vertices_of(local)]
    for e in edges_of(local):
        box = Bnd_Box()
        BRepBndLib.AddOptimal_s(e, box, False, False)
        hs += [box.CornerMin().Z(), box.CornerMax().Z()]
    hs.sort()
    out: list[float] = []
    for h in hs:
        if not out or h - out[-1] > MERGE:
            out.append(h)
    return out


def stations(shape, axis, n: int = 10) -> list[tuple[float, float]]:
    """`(s, w)`: a station at the middle of each interval between breakpoints, each interval longer than the span / n
    cut into equal parts, and the length `w` it stands for: every piece of a box-built part, however thin, has one."""
    bp = breakpoints(shape, axis)
    step = (bp[-1] - bp[0]) / n
    out = []
    for a, b in zip(bp, bp[1:]):
        k = max(1, math.ceil((b - a) / step - 1e-9))
        out += [(a + (b - a) * (i + 0.5) / k, (b - a) / k) for i in range(k)]
    return out


def _boundary(face) -> list:
    """Points along every edge of `face`: every `EDGE_STEP`, a circle's at least `ARC_POINTS` a turn, a curve's at
    least 16 (the extreme fibres of a small round)."""
    pts = []
    for e in edges_of(face):
        c = BRepAdaptor_Curve(e)
        k = max(2, int(_length(e) / EDGE_STEP) + 1)
        u0, u1 = c.FirstParameter(), c.LastParameter()
        if c.GetType() == GeomAbs_Circle:
            k = max(k, math.ceil(ARC_POINTS * abs(u1 - u0) / (2 * math.pi)))
        elif c.GetType() != GeomAbs_Line:
            k = max(k, 16)
        for i in range(k + 1):
            p = c.Value(u0 + (u1 - u0) * i / k)
            pts.append((p.X(), p.Y(), p.Z()))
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


def _offset(face, t: float):
    """`face` offset by `t` (negative: inward) in its plane, or None when OCCT will not (OCCT-048)."""
    try:
        made = BRepOffsetAPI_MakeOffset(face, GeomAbs_Intersection)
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


def _loops_core(face, t: float) -> list | None:
    """The core of a holed face OCCT will not offset whole (OCCT-048): its outline offset in by `t`, less each hole
    offset out by `t`, as `(area, centre, S, +1)` per piece left; [] when the walls fill it; None when even a loop
    alone will not offset."""
    outer = BRepTools.OuterWire_s(face)
    shrunk = _offset(BRepBuilderAPI_MakeFace(outer, True).Face(), -t)
    if shrunk is None:
        return None
    pieces = _faces_of_wires(shrunk)
    for w in _wires(face):
        if w.IsSame(outer):
            continue
        grown = _offset(BRepBuilderAPI_MakeFace(w, True).Face(), t)
        if grown is None:
            return None
        cutters = _faces_of_wires(grown)
        left = []
        for piece in pieces:
            for cutter in cutters:
                piece = BRepAlgoAPI_Cut(piece, cutter).Shape()
            left += faces_of(piece)
        pieces = left
    out = []
    for f in pieces:
        area, c, S = props(f)
        if area > 1e-9:
            out.append((area, c, S, 1.0))
    return out


def _annulus_core(d_out: float, d_in: float, centre, normal, t: float) -> list:
    """A round's core under `t` of walls, exact: the annulus between D − 2t and d + 2t about its centre ([] when the
    walls fill it: D − d ≤ 4t)."""
    big, small = d_out - 2 * t, (d_in + 2 * t) if d_in > 0 else 0.0
    if big <= small:
        return []
    n = np.asarray(normal, float) / np.linalg.norm(normal)
    S = math.pi * (big ** 4 - small ** 4) / 64 * (np.eye(3) - np.outer(n, n))
    return [(math.pi / 4 * (big ** 2 - small ** 2), np.asarray(centre, float), S, 1.0)]


def _core(face, t: float) -> list | None:
    """The core under `t` of walls: the face offset inward, as `(area, centre, S, sign)` loops, each loop's sign +1 for
    an outline and -1 for a hole inside one (a loop with a point inside a larger outline); [] when the walls fill the
    face, None when OCCT could not offset it."""
    from OCP.BRepClass import BRepClass_FaceClassifier
    from OCP.TopAbs import TopAbs_IN

    try:
        made = BRepOffsetAPI_MakeOffset(face, GeomAbs_Intersection)
        made.Perform(-t)
        if not made.IsDone():
            return None
        loops = []
        for wire in _wires(made.Shape()):
            f = BRepBuilderAPI_MakeFace(wire, True)
            if f.IsDone():
                loops.append((f.Face(), wire))
    except Exception:  # builtin-ok: OCCT refuses some offsets; the caller falls back to the equivalent rectangle
        return None
    loops.sort(key=lambda fw: -props(fw[0])[0])
    out, outlines = [], []
    for f, wire in loops:
        point = BRep_Tool.Pnt_s(vertices_of(wire)[0])
        inside = any(BRepClass_FaceClassifier(o, point, 1e-6).State() == TopAbs_IN for o in outlines)
        if not inside:
            outlines.append(f)
        area, c, S = props(f)
        out.append((area, c, S, -1.0 if inside else 1.0))
    return out if _plausible(face, t, out) else None


def _plausible(face, t: float, loops: list) -> bool:
    """R2 (OCCT-053): whether an inward offset's loops are the face's core: their net area within 0.2·t·P + 8t² of
    the face's area less t·P (P every loop's perimeter: an offset by t removes about that). OCCT can report a
    silently wrong single loop (a disc r20 with a 4 x 4 hole at (3, 2), t 0.5: one wire of 391.79mm² where the core is
    about 1170): `_core` then read a section 2.29x too stiff; such a result is refused and `_loops_core` reads it."""
    area = props(face)[0]
    perimeter = sum(_length(w) for w in _wires(face))
    expected = area - t * perimeter
    net = sum(sign * a for a, _, _, sign in loops)
    if expected <= 0:
        return net <= 0.2 * t * perimeter + 8 * t * t
    return abs(net - expected) <= 0.2 * t * perimeter + 8 * t * t


def _rect_core(area: float, S, normal, centre, t: float) -> list:
    """The equivalent rectangle's core (its area and smaller I give b x h; the core (b − 2t) x (h − 2t) on the same
    axes), when OCCT's offset fails: [] when the walls fill it."""
    i1, i2, e1, e2 = principal(S, normal)
    h = math.sqrt(12 * i2 / area)  # its thickness along e1 (the smaller I, about e2, is ∫(r·e1)²)
    b = area / h  # its width along e2
    cb, ch = b - 2 * t, h - 2 * t
    if cb <= 0 or ch <= 0:
        return []
    e1, e2 = np.asarray(e1), np.asarray(e2)
    S_core = (cb * ch ** 3 / 12) * np.outer(e1, e1) + (ch * cb ** 3 / 12) * np.outer(e2, e2)
    return [(cb * ch, np.asarray(centre), S_core, 1.0)]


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


def region(face, normal, walls_t: float = 0.0, phi: float = 1.0) -> Section:
    """One region of a slice as a `Section`: its integrals, its class and J, its effective section under `walls_t` of
    walls and a core of stiffness share `phi`."""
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
        kind, j = "round", torsion("round", area, perimeter, i2, round_d=(circle_out[0], d_in))
    elif inner and _slotted(outer, normal):
        # R2 (spec §3): an outline well under its convex hull with a hole in it is a slotted section (a drawn T-slot
        # profile's bore), no closed cell: held to its open wall's J, never Bredt's (a drawn 40 x 40 read closed at
        # 7.61cm⁴, at least 2.56x its own J by a Prandtl solve and 4.0x item's 1.88: the feasibility study §2.3)
        kind = "open"
        j = torsion(kind, area, perimeter, i2, wall=_wall(outer, normal))
    elif inner:
        oa, oc, oS = props(BRepBuilderAPI_MakeFace(outer, True).Face())
        _, oi2, _, _ = principal(oS, normal)
        median = (perimeter + sum(_length(w) for w in inner)) / 2
        polar = 0.0  # what the holes take from the outline's solid J: each hole's own J (its circle's, else its
        # equivalent rectangle's: a square tube's square hole) and its area moved to the outline's centroid
        for w, ci in zip(inner, circles_in):
            ha, hc, hS = props(BRepBuilderAPI_MakeFace(w, True).Face())
            _, hi2, _, _ = principal(hS, normal)
            own = torsion("round", ha, 0.0, hi2, round_d=(ci[0], 0.0)) if ci is not None else torsion(
                "solid", ha, 0.0, hi2)
            polar += own + ha * float(np.sum((hc - oc) ** 2))
        kind = "closed"
        j = torsion(kind, area, perimeter, i2, outer=(oa, oi2), enclosed=(2 * oa - area) / 2, median=median,
                    circuit=_circuit(wires), hole_polar=polar,
                    outer_j=None if circle_out is None else torsion("round", oa, perimeter, oi2,
                                                                    round_d=(circle_out[0], 0.0)))
    else:
        kind = "open" if perimeter ** 2 / area > THIN and not _convex(face, area, normal) else "solid"
        j = torsion(kind, area, perimeter, i2, wall=_wall(outer, normal) if kind == "open" else None)
    area_eff, S_eff, how = area, S, ""
    if phi < 1.0 and walls_t > 0:
        if kind == "round":
            core, how = _annulus_core(circle_out[0], circles_in[0][0] if circles_in else 0.0, circle_out[1], normal,
                                      walls_t), "annulus"
        else:
            core, how = _core(face, walls_t), "offset"
            if core is None and inner:
                core, how = _loops_core(face, walls_t), "loops"
            if core is None:
                core, how = _rect_core(area, S, normal, c, walls_t), "rectangle"
        area_eff, S_eff = effective(S, area, core, phi, c)
    sec = make(area, c, normal, S, kind, j, area_eff, S_eff, _boundary(face), len(inner),
               [p for w in inner for p in _boundary(w)])
    return replace(sec, core=how) if how else sec


def slice_regions(shape, axis, s: float, walls_t: float = 0.0, phi: float = 1.0) -> list[Section]:
    """The regions of `shape` (placed, world) on the plane `s` along the unit `axis`, each a `Section`."""
    a = np.asarray(axis, float)
    plane = BRepBuilderAPI_MakeFace(gp_Pln(gp_Pnt(*(s * a)), gp_Dir(*a)), -BIG, BIG, -BIG, BIG).Face()
    common = BRepAlgoAPI_Common(shape, plane)
    return [region(f, a, walls_t, phi) for f in faces_of(common.Shape())]

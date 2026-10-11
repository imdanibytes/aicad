"""Slicing a placed part (E1 spec §3, Task 2): the stations along an axis where a member is read, and each station's
regions as `aicad.structure.sections.Section`s: a planar face from `BRepAlgoAPI_Common` of the body with a large
plane face, its area, centroid and second moments by `BRepGProp.SurfaceProperties` (exact for the face), its class
from its loops (one circle: round; holes: closed; else solid or thin open by perimeter²/area), and the core under the
walls by a 2D inward offset of the face (`BRepOffsetAPI_MakeOffset`, the walls' thickness). Measured while planning:
about 4ms a slice on the probe plotter's parts (97 slices, 0.38s; 0.42s with the core)."""
import math

import numpy as np
from OCP.BRep import BRep_Tool
from OCP.BRepAdaptor import BRepAdaptor_Curve
from OCP.BRepAlgoAPI import BRepAlgoAPI_Common
from OCP.BRepBndLib import BRepBndLib
from OCP.BRepBuilderAPI import BRepBuilderAPI_MakeFace, BRepBuilderAPI_Transform
from OCP.BRepGProp import BRepGProp
from OCP.BRepOffsetAPI import BRepOffsetAPI_MakeOffset
from OCP.BRepTools import BRepTools
from OCP.Bnd import Bnd_Box
from OCP.GeomAbs import GeomAbs_Circle, GeomAbs_Intersection
from OCP.GProp import GProp_GProps
from OCP.TopAbs import TopAbs_WIRE
from OCP.TopExp import TopExp_Explorer
from OCP.TopoDS import TopoDS
from OCP.gp import gp_Ax3, gp_Dir, gp_Pln, gp_Pnt, gp_Trsf

from aicad.kernel.faces import edges_of, faces_of, vertices_of
from aicad.structure.sections import THIN, Section, effective, make, principal, torsion

MERGE = 0.05  # mm: breakpoints closer than this are one
BIG = 1e4  # mm: the half-size of the plane face a slice is cut with
EDGE_STEP = 2.0  # mm: a boundary point every this along each edge (the extreme fibres)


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
    pts = []
    for e in edges_of(face):
        c = BRepAdaptor_Curve(e)
        k = max(2, int(_length(e) / EDGE_STEP) + 1)
        u0, u1 = c.FirstParameter(), c.LastParameter()
        for i in range(k + 1):
            p = c.Value(u0 + (u1 - u0) * i / k)
            pts.append((p.X(), p.Y(), p.Z()))
    return pts


def _circle_d(wire) -> float | None:
    """The diameter of a wire that is one circle, else None."""
    edges = edges_of(wire)
    if len(edges) != 1:
        return None
    c = BRepAdaptor_Curve(edges[0])
    return 2 * c.Circle().Radius() if c.GetType() == GeomAbs_Circle else None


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
    return out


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


def region(face, normal, walls_t: float = 0.0, phi: float = 1.0) -> Section:
    """One region of a slice as a `Section`: its integrals, its class and J, its effective section under `walls_t` of
    walls and a core of stiffness share `phi`."""
    area, c, S = props(face)
    wires = _wires(face)
    outer = BRepTools.OuterWire_s(face)
    perimeter = _length(outer)
    inner = [w for w in wires if not w.IsSame(outer)]
    _, i2, _, _ = principal(S, normal)
    d_out = _circle_d(outer)
    d_in = [_circle_d(w) for w in inner]
    if d_out is not None and len(inner) <= 1 and all(d is not None for d in d_in):
        kind, j = "round", torsion("round", area, perimeter, i2, round_d=(d_out, d_in[0] if d_in else 0.0))
    elif inner:
        oa, _, oS = props(BRepBuilderAPI_MakeFace(outer, True).Face())
        _, oi2, _, _ = principal(oS, normal)
        median = (perimeter + sum(_length(w) for w in inner)) / 2
        kind = "closed"
        j = torsion(kind, area, perimeter, i2, outer=(oa, oi2), enclosed=(2 * oa - area) / 2, median=median)
    else:
        kind = "open" if perimeter ** 2 / area > THIN else "solid"
        j = torsion(kind, area, perimeter, i2)
    area_eff, S_eff = area, S
    if phi < 1.0 and walls_t > 0:
        core = _core(face, walls_t)
        if core is None:
            core = _rect_core(area, S, normal, c, walls_t)
        area_eff, S_eff = effective(S, area, core, phi, c)
    return make(area, c, normal, S, kind, j, area_eff, S_eff, _boundary(face), len(inner),
                [p for w in inner for p in _boundary(w)])


def slice_regions(shape, axis, s: float, walls_t: float = 0.0, phi: float = 1.0) -> list[Section]:
    """The regions of `shape` (placed, world) on the plane `s` along the unit `axis`, each a `Section`."""
    a = np.asarray(axis, float)
    plane = BRepBuilderAPI_MakeFace(gp_Pln(gp_Pnt(*(s * a)), gp_Dir(*a)), -BIG, BIG, -BIG, BIG).Face()
    common = BRepAlgoAPI_Common(shape, plane)
    return [region(f, a, walls_t, phi) for f in faces_of(common.Shape())]

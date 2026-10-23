"""R3 feasibility (solver, item A): an OCCT planar face as a shapely polygon in its own plane, and a warping solve
of it with sectionproperties. Probe code, not aicad's: arcs discretised by a chord tolerance, other curves by 64
pieces an edge, each wire walked in order (BRepTools_WireExplorer) and its orientation taken from the edge's."""
import math
import time

import numpy as np
from OCP.BRepAdaptor import BRepAdaptor_Curve
from OCP.BRepTools import BRepTools, BRepTools_WireExplorer
from OCP.GeomAbs import GeomAbs_Circle, GeomAbs_Line
from OCP.TopAbs import TopAbs_REVERSED

from aicad.kernel.sections import _wires
from aicad.structure.sections import _basis

CHORD = 0.005  # mm: an arc's chord may stand this far off it (sagitta), at least 8 pieces a whole circle


def _ring(wire, a, b, chord=CHORD):
    pts = []
    walk = BRepTools_WireExplorer(wire)
    while walk.More():
        e = walk.Current()
        c = BRepAdaptor_Curve(e)
        u0, u1 = c.FirstParameter(), c.LastParameter()
        if e.Orientation() == TopAbs_REVERSED:
            u0, u1 = u1, u0
        kind = c.GetType()
        if kind == GeomAbs_Line:
            k = 1
        elif kind == GeomAbs_Circle:
            r = c.Circle().Radius()
            step = 2 * math.acos(max(-1.0, 1 - chord / r)) if chord < r else math.pi / 4
            k = max(2, math.ceil(abs(u1 - u0) / min(step, math.pi / 4)))
        else:
            k = 64
        for i in range(k):
            p = c.Value(u0 + (u1 - u0) * i / k)
            q = np.array((p.X(), p.Y(), p.Z()))
            pts.append((float(q @ a), float(q @ b)))
        walk.Next()
    return pts


def polygon(face, normal, chord=CHORD):
    """The face as a shapely Polygon in (a, b) = `_basis(normal)` coordinates, made valid and oriented."""
    from shapely.geometry import Polygon
    from shapely.geometry.polygon import orient

    a, b = _basis(np.asarray(normal, float))
    outer = BRepTools.OuterWire_s(face)
    holes = [w for w in _wires(face) if not w.IsSame(outer)]
    poly = Polygon(_ring(outer, a, b, chord), [_ring(w, a, b, chord) for w in holes])
    if not poly.is_valid:
        poly = poly.buffer(0)
    return orient(poly)


def warping(poly, mesh_area: float, centred=True):
    """sectionproperties on `poly` at `mesh_area` (mm², the largest triangle): J, C_w (Γ), the shear centre (relative
    to the centroid), the elements, and the wall time of mesh + geometric + warping (s)."""
    from shapely import affinity
    from sectionproperties.analysis import Section
    from sectionproperties.pre.geometry import Geometry

    if centred:
        c = poly.centroid
        poly = affinity.translate(poly, -c.x, -c.y)
    t = time.perf_counter()
    g = Geometry(geom=poly)
    g.create_mesh(mesh_sizes=[mesh_area])
    tm = time.perf_counter() - t
    s = Section(g)
    s.calculate_geometric_properties()
    s.calculate_warping_properties()
    dt = time.perf_counter() - t
    cx, cy = s.get_c()
    sx, sy = s.get_sc()
    return dict(j=s.get_j(), cw=s.get_gamma(), sc=(sx - cx, sy - cy), elements=len(s.elements), time=dt,
                mesh_time=tm, area=s.get_area())


def converged(poly, rel=0.01, start=None, factor=0.5, steps=8, centred=True):
    """Halve the mesh area from `start` (default the area/50) until J moves under rel/4 between steps; each step's
    reading, the last (finest) taken as the reference. Returns (rows, the first row within `rel` of the finest)."""
    area = poly.area
    m = start or area / 50
    rows = []
    for _ in range(steps):
        rows.append(dict(mesh=m, **warping(poly, m, centred)))
        if len(rows) >= 3 and abs(rows[-1]["j"] / rows[-2]["j"] - 1) < rel / 10:
            break
        m *= factor
    ref = rows[-1]["j"]
    first = next(r for r in rows if abs(r["j"] / ref - 1) <= rel)
    return rows, first

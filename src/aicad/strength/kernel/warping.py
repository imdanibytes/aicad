"""The warping-function section solve (R3 spec §2, plan Task 5): a slice's J, its warping constant C_w and its shear
centre by `sectionproperties` (Prandtl-Saint-Venant by finite elements: the research's named, peer-reviewed method,
JOSS), where `aicad.strength.kernel.sections_solved.region` would otherwise choose J by the slice's class. The feasibility study
(`docs/sources/research_notes/Router stiffness R3/r3_feasibility_solver.md` §A) measured why: on
textbook shapes the class rules land within −6 to +2% of the solve, but on the router's real slices 0.71 to 1.73x,
the unsafe misses non-rectangular regions read "solid" through Roark's equivalent rectangle (+73% on y.bed) and the
drawn T-slot's open wall (+10 to 11.5%).

The face to a polygon (`polygon`, the study's `occ_poly`): each wire walked in order (`BRepTools_WireExplorer`), a
line by its ends, an arc in pieces whose sagitta is at most `CHORD` (at least eight a whole turn), any other curve in
`CURVE_PIECES`, in the slicing plane's (a, b) = `structure.sections._basis(normal)`; made valid (`buffer(0)`) and
oriented. The study's areas agreed with OCCT's to 0.02% at its 5µm; the plan's 10µm moves a Ø3 hole's area 0.9% and
a section's J far less, and halves the boundary's vertices (which bound the mesh from below: a 1024-gon disc meshed
in 5204 elements, 2.7s).

The solve (`_solve`): meshed at a largest triangle of A/`MESH` (A/200: R3 Task 5's review solved all 111 of the
router's solved sections at both, and A/200 read 0 to +0.32% over A/400, 18s faster on a cold store; J converges from
above, so a coarse mesh errs stiff by at most that; study A1's 241 sections agreed as closely), then sectionproperties'
geometric and warping analyses, single-threaded (R3 plan: dense work under `threadpool_limits(1)`; threadpoolctl is
the plan's Task 2 dependency, and without it the solve runs as it is). Measured here on 3.14: a 40 x 10 rectangle
within 0.01% of Roark's, a 100 x 1 strip within 0.6% of bt³/3 (0.04% of Roark's end-corrected form), 0.33 to 0.37s
at 600 to 650 elements; the import 0.6s warm, 2.4s cold, paid only by a build that solves a section.

The store (`_lookup`): a result is stored (`aicad.kernel.solve_store`, `sections/`) and memoised in-process by the
normalised polygon and `version()`, the solver's version string (aicad's rule, sectionproperties' version, the
chord, the mesh): its centroid at the origin, snapped to `PRECISION` (1µm), mirror-folded (of the polygon and its
three mirrors through the centroid, the least WKB), and the canonical polygon is what is solved, so a moved or
mirrored slice reads the very same J and C_w (a mirror flips only the shear centre's offset, mapped back). J and C_w
are invariant under both; an in-plane turn is not folded (a different key, the same J to the mesh's error).

The callers (`region`) fall back to the class rule, labelled, where `solve_section` raises (R3 plan Decision 7): the
conversion's own refusals (`SolveFailed`: more than one polygon after making it valid, an area off OCCT's, rings that
touch, which crash the mesher: `_apart`) or the solver's."""
import functools
import math
import time
from dataclasses import dataclass
from importlib.metadata import version as _dist_version

import numpy as np
from OCP.BRepAdaptor import BRepAdaptor_Curve
from OCP.BRepTools import BRepTools, BRepTools_WireExplorer
from OCP.GeomAbs import GeomAbs_Circle, GeomAbs_Line
from OCP.TopAbs import TopAbs_REVERSED, TopAbs_WIRE
from OCP.TopExp import TopExp_Explorer
from OCP.TopoDS import TopoDS

from aicad.kernel import solve_store
from aicad.strength.sections import _basis

CHORD = 0.01  # mm: an arc's pieces stand at most this far off it (sagitta; the plan's figure, the study used 0.005)
CURVE_PIECES = 64  # pieces a curved edge other than an arc takes (an ellipse's, a spline's: the study's)
MESH = 200  # the largest triangle is the section's area over this: A/200 agrees with A/400 to 0.32% and errs stiff by
# at most that (Task 5's review, the router's 111 solved sections, 18s faster cold); the controller's call, recorded
# in the R3 Outcome (the spec's §2 says A/400)
PRECISION = 1e-3  # mm: the normalised polygon's grid (1µm; spec §2)
AREA_MATCH = 2e-2  # x the face's area: how far the polygon's area may stray from OCCT's (aicad's choice: the chord
# takes 0.84% of a Ø3 round's area, so a small D-shaped pin's outline stays in; a broken conversion is far past it)
RULE = "aicad-warping-1"  # aicad's own part of the key: bump it when the polygon or the normalisation changes

_memo: dict = {}  # key -> the canonical solve's (j, cw, scx, scy, elements): identical stations share one lookup
spent = {"solves": 0, "seconds": 0.0, "cpu": 0.0}  # this process's solves (store misses), their wall and CPU time: a
# cold store's cost


class SolveFailed(Exception):
    """The face could not be made the polygon the solve needs (its words say why); the caller falls back."""


@dataclass(frozen=True)
class _Solved:
    """A section's warping solve: its torsion constant `j` (mm⁴), warping constant `cw` (mm⁶, about the shear
    centre), `shear_centre` the shear centre's offset from the centroid (mm, world: along the slicing plane's a and
    b), `mesh` the elements it was solved on, and `source` in words (the solver, its version, the mesh)."""

    j: float
    cw: float
    shear_centre: tuple
    mesh: int
    source: str


@functools.cache
def version() -> str:
    """The solver's version string, part of every key: aicad's rule, sectionproperties' and its mesher cytriangle's
    versions (read from their metadata, no import), the chord and the mesh."""
    return (f"{RULE}|sectionproperties {_solver()}|cytriangle {_dist_version('cytriangle')}|chord {CHORD:g}mm|"
            f"mesh A/{MESH}")


@functools.cache
def _solver() -> str:
    """sectionproperties' version, from its metadata (no import; read once a process)."""
    return _dist_version("sectionproperties")


def _ring(wire, a, b) -> list:
    """A wire's points in order, in (a, b) coordinates: a line by its start, an arc by pieces of sagitta ≤ `CHORD`, any
    other curve by `CURVE_PIECES`."""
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
            step = 2 * math.acos(1 - CHORD / r) if CHORD < r else math.pi / 4
            k = max(2, math.ceil(abs(u1 - u0) / min(step, math.pi / 4)))
        else:
            k = CURVE_PIECES
        for i in range(k):
            p = c.Value(u0 + (u1 - u0) * i / k)
            q = np.array((p.X(), p.Y(), p.Z()))
            pts.append((float(q @ a), float(q @ b)))
        walk.Next()
    return pts


def polygon(face, normal):
    """The planar `face` as a shapely Polygon in (a, b) = `_basis(normal)` coordinates, valid and oriented;
    `SolveFailed` where making it valid leaves other than one polygon."""
    from shapely.geometry import Polygon
    from shapely.geometry.polygon import orient

    a, b = _basis(np.asarray(normal, float))
    outer = BRepTools.OuterWire_s(face)
    holes = []
    walk = TopExp_Explorer(face, TopAbs_WIRE)
    while walk.More():
        w = TopoDS.Wire(walk.Current())
        if not w.IsSame(outer):
            holes.append(_ring(w, a, b))
        walk.Next()
    poly = Polygon(_ring(outer, a, b), holes)
    if not poly.is_valid:
        poly = poly.buffer(0)
    if poly.geom_type != "Polygon" or poly.is_empty:
        raise SolveFailed(f"its outline is not one polygon once made valid ({poly.geom_type})")
    return orient(poly)


def _traced(loop) -> list:
    """A traced loop's points in order (`aicad.kits.cnc.frame_data.Outline`'s segments): a line by its start, an arc
    ("ccw" or "cw" from `a0` to `a1`, degrees) by pieces of sagitta ≤ `CHORD`, as `_ring` walks an OCCT wire."""
    pts = []
    for seg in loop:
        if seg[0] == "line":
            pts.append(tuple(map(float, seg[1])))
            continue
        _, (cx, cy), r, a0, a1, turn = seg
        sweep = (a1 - a0) % 360.0 if turn == "ccw" else -((a0 - a1) % 360.0)
        sweep = sweep or (360.0 if turn == "ccw" else -360.0)  # a whole circle: its start is its end
        step = 2 * math.acos(1 - CHORD / r) if CHORD < r else math.pi / 4
        k = max(2, math.ceil(abs(math.radians(sweep)) / min(step, math.pi / 4)))
        for i in range(k):
            t = math.radians(a0 + sweep * i / k)
            pts.append((cx + r * math.cos(t), cy + r * math.sin(t)))
    return pts


def outline_polygon(outer, holes=()):
    """A traced outline (a catalogue profile's, `frame_data.OUTLINES`, or a fixture's) as the shapely
    Polygon a slice's face becomes (`polygon`): its arcs at the same chord, valid and oriented."""
    from shapely.geometry import Polygon
    from shapely.geometry.polygon import orient

    poly = Polygon(_traced(outer), [_traced(h) for h in holes])
    if not poly.is_valid:
        poly = poly.buffer(0)
    if poly.geom_type != "Polygon" or poly.is_empty:
        raise SolveFailed(f"its outline is not one polygon once made valid ({poly.geom_type})")
    return orient(poly)


CATALOGUE_MESH = 2000  # a catalogue outline's mesh (A/2000): solved once, not per build, so finer than a slice's;
# within 0.2% of the research's 0.1mm² solves on the six Misumi profiles, where A/200 read 0.3 to 1.0% stiff


def solve_outline(outer, holes=(), mesh: float = CATALOGUE_MESH) -> _Solved:
    """A traced outline's warping solve (`outline_polygon`), fresh (never the store's: the catalogue's
    data are made from it once, `tools/solve_extrusions.py`, and tested against it), at A/`mesh`; its shear centre's
    offset in the outline's own axes."""
    poly = outline_polygon(outer, holes)
    canonical, (mx, my) = normalised(poly)
    _apart(canonical)
    j, cw, scx, scy, n = _solve(canonical, mesh)
    return _Solved(j, max(float(cw), 0.0), (mx * scx, my * scy), n,
                  f"the warping solve (sectionproperties {_solver()}, mesh A/{mesh:g}: {n} elements)")


def normalised(poly) -> tuple:
    """`(canonical, (sx, sy))`: `poly` with its centroid at the origin, snapped to `PRECISION`, and of it and its three
    mirrors through the centroid the one with the least WKB (each normalised: its rings' start and order fixed),
    `(sx, sy)` the mirror taken (each ±1; the canonical is (sx·x, sy·y) of the centred polygon)."""
    import shapely
    from shapely import affinity

    c = poly.centroid
    centred = affinity.translate(poly, -c.x, -c.y)
    best = None
    for sx, sy in ((1, 1), (-1, 1), (1, -1), (-1, -1)):
        m = centred if (sx, sy) == (1, 1) else affinity.scale(centred, sx, sy, origin=(0, 0))
        m = shapely.set_precision(m, PRECISION).normalize()
        if m.geom_type != "Polygon" or m.is_empty:
            raise SolveFailed(f"its outline is not one polygon on a {PRECISION * 1e3:g}µm grid ({m.geom_type})")
        k = m.wkb
        if best is None or k < best[0]:
            best = (k, m, (sx, sy))
    return best[1], best[2]


def _apart(poly) -> None:
    """`SolveFailed` where any two of the polygon's rings meet: a hole touching its outline or another hole at a point
    is a valid polygon (shapely's rule) on which Triangle (cytriangle 3.0.2, sectionproperties' mesher) segfaults,
    killing the build (the fuzz's find: an Ø4.6 hole touching a notched outline's corner). Read on the canonical
    polygon, the 1µm grid the mesher is given."""
    rings = [poly.exterior, *poly.interiors]
    for i, r in enumerate(rings):
        for k, s in enumerate(rings[i + 1:], i + 1):
            if r.intersects(s):
                what = "its outline" if i == 0 else "another hole"
                raise SolveFailed(f"a hole touches {what} on a {PRECISION * 1e3:g}µm grid (a mesh there crashes)")


def _solve(poly, mesh: float | None = None) -> tuple:
    """`(j, cw, scx, scy, elements)` of `poly` by sectionproperties at a largest triangle of A/`mesh` (`MESH`): the
    shear centre's offset from the centroid in the polygon's own coordinates."""
    from sectionproperties.analysis import Section, fea
    from sectionproperties.pre.geometry import Geometry

    try:
        from threadpoolctl import threadpool_limits
    except ImportError:  # the plan's Task 2 declares it; until then, as sectionproperties runs
        limits = None
    else:
        limits = threadpool_limits(1)
    try:
        g = Geometry(geom=poly)
        g.create_mesh(mesh_sizes=[poly.area / (mesh or MESH)])
        s = Section(g)
        s.calculate_geometric_properties()
        s.calculate_warping_properties()
        cx, cy = s.get_c()
        sx, sy = s.get_sc()
        return float(s.get_j()), float(s.get_gamma()), float(sx - cx), float(sy - cy), len(s.elements)
    finally:
        # sectionproperties keeps every triangle's shape functions for the process's life, by its corners: of no use
        # past this mesh, and gigabytes over a machine of many sections
        getattr(fea, "__shape_function_cached").cache_clear()
        if limits is not None:
            limits.unregister()


def _lookup(canonical) -> tuple:
    """The canonical polygon's solve: in-process, else the store, else solved and stored."""
    key = solve_store.digest(version(), canonical.wkb)
    hit = _memo.get(key)
    if hit is None:
        got = solve_store.get("sections", key)
        if got is not None and all(k in got for k in ("j", "cw", "scx", "scy", "elements")):
            hit = (float(got["j"]), float(got["cw"]), float(got["scx"]), float(got["scy"]), int(got["elements"]))
        else:
            t, c = time.perf_counter(), time.process_time()
            hit = _solve(canonical)
            spent["solves"] += 1
            spent["seconds"] += time.perf_counter() - t
            spent["cpu"] += time.process_time() - c
            j, cw, scx, scy, n = hit
            solve_store.put("sections", key, {"j": j, "cw": cw, "scx": scx, "scy": scy, "elements": n})
        _memo[key] = hit
    return hit


def solve_section(face, normal, area: float | None = None) -> _Solved:
    """The warping solve of a planar slice `face` square to `normal` (its J, C_w and shear centre, `_Solved`), stored
    by its normalised polygon; `area` the face's own (OCCT's), checked against the polygon's. Raises where the
    conversion refuses (`SolveFailed`) or the solver does, J not positive and finite among it: the caller falls back
    (R3 plan Decision 7)."""
    poly = polygon(face, normal)
    if area is not None and abs(poly.area - area) > AREA_MATCH * area:
        raise SolveFailed(f"its polygon's area {poly.area:.4g}mm² is off the face's {area:.4g}")
    canonical, (mx, my) = normalised(poly)
    _apart(canonical)
    j, cw, scx, scy, n = _lookup(canonical)
    if not (math.isfinite(j) and j > 0):
        raise SolveFailed(f"the solve's J is {j:.3g}mm⁴")
    a, b = _basis(np.asarray(normal, float))
    offset = mx * scx * a + my * scy * b  # the canonical is the centred polygon mirrored by (mx, my): mapped back
    return _Solved(j, max(float(cw), 0.0), tuple(float(v) for v in offset), n,
                  f"the warping solve (sectionproperties {_solver()}, mesh A/{MESH}: {n} "
                  f"elements)")

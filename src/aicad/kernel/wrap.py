"""Wrap a flat sketch onto a curved face (freeform round two, 2026-10-28): `Wrap(sketch, onto=face, depth=, cut=)`.

The tire had no way to draw a pattern flat and lay it on its tread or sidewall (its findings, 3 and 4): text on a
sidewall, sipes in a block. Here a sketch's (x, y) are lengths along the face, from an anchor:

- x runs along the face's u, y along its v, each by arc length: x along the u line through the anchor, y along its
  v line (`_ArcMap`, tabulated at `TABLE` points and inverted by interpolation). On a cylinder or a cone's band this
  is the face unrolled; on a doubly curved face (or a revolved face away from the anchor's radius) lengths stretch,
  and the build says by how much (`stretch`, the `wrap-stretch` note). x runs the way that reads from outside the
  face (against u where the face is reversed).
- each sketch edge is sampled (`SAMPLES` points, at its own parameters), each point mapped into the face's (u, v),
  and the points refitted as one 2D B-spline on the surface (`Geom2dAPI_Interpolate`); a corner's point is shared by
  its two edges, so the wires close.
- the solid is the wrapped outline on the surface moved `BEHIND` (0.05mm) back from the face and on the surface
  moved `depth` out (an add) or in (a cut), both `Geom_OffsetSurface`s carrying the same 2D curves, joined by the
  ruled faces between each pair of edges (every ruling along the face's normal at its point), sewn.

Faces: `top` (the far face: a raised pattern's top, a sunk one's floor) and `side`. Refused: a face that is not one
face, an anchor or a point of the sketch off the face (`off-face`, naming the point; past a trimmed face's
boundary too), a wrap whose solid does not close
(a depth past a concave face's radius)."""
import math
from collections.abc import Hashable

import numpy as np
from OCP.BRep import BRep_Tool
from OCP.BRepAdaptor import BRepAdaptor_Curve, BRepAdaptor_Surface
from OCP.BRepBuilderAPI import (
    BRepBuilderAPI_MakeEdge,
    BRepBuilderAPI_MakeFace,
    BRepBuilderAPI_MakeWire,
    BRepBuilderAPI_Sewing,
)
from OCP.BRepFill import BRepFill
from OCP.BRepLib import BRepLib
from OCP.BRepTools import BRepTools, BRepTools_WireExplorer
from OCP.collections import HArray1_double, HArray1_gp_Pnt2d
from OCP.Geom import Geom_OffsetSurface, Geom_RectangularTrimmedSurface
from OCP.GeomAbs import GeomAbs_C2
from OCP.GeomConvert import GeomConvert_ApproxSurface
from OCP.Geom2dAPI import Geom2dAPI_Interpolate
from OCP.gp import gp_Pnt, gp_Pnt2d, gp_Vec
from OCP.ShapeFix import ShapeFix_Face, ShapeFix_Solid
from OCP.TopAbs import TopAbs_IN, TopAbs_ON, TopAbs_REVERSED, TopAbs_SHELL, TopAbs_WIRE
from OCP.TopExp import TopExp_Explorer
from OCP.TopoDS import TopoDS
from OCP.BRepClass import BRepClass_FaceClassifier

from aicad.kernel.faces import FaceKey, faces_of, is_valid, volume, volume_props
from aicad.kernel.tagged import KernelOpError, TaggedShape
from aicad.refs.tags import Tag, TagTable
from aicad.kernel.common import xyz_array as _v

TABLE = 400  # points along each of the anchor's u and v lines, for the arc-length maps
SAMPLES = 16  # points along a sketch edge (a line: 8)
BEHIND = 0.05  # mm: the solid starts this far behind the face, into what it joins (or out of what it cuts)
ON_FACE = 1e-7  # the face classifier's tolerance, in the face's parameters
MARGIN = 0.05  # the fitted offset patches reach this fraction of the pattern's (u, v) size past it each way
FIT = 1e-5  # mm: how far a fitted offset patch may stray from the true offset
VOLUME_TOL = 1e-3  # of the pattern's volume: how far the body's change may be from the material (`joined`)


class _ArcMap:
    """Arc length along one parameter of a surface from the anchor, and back: `length(t)`, `param(s)`."""

    def __init__(self, surface, fixed: float, lo: float, hi: float, anchor: float, along_u: bool):
        self.ts = np.linspace(lo, hi, TABLE)
        pts = [_v(surface.Value(t, fixed) if along_u else surface.Value(fixed, t)) for t in self.ts]
        steps = [0.0] + [float(np.linalg.norm(b - a)) for a, b in zip(pts, pts[1:])]
        self.s = np.cumsum(steps)
        self.s -= float(np.interp(anchor, self.ts, self.s))

    def param(self, s: float) -> float:
        return float(np.interp(s, self.s, self.ts, left=math.nan, right=math.nan))

    def speed(self, t: float) -> float:
        return float(np.interp(t, self.ts[1:], np.diff(self.s) / np.diff(self.ts)))


class Mapping:
    """A face's sketch-to-(u, v) map from its anchor (the module's docstring)."""

    def __init__(self, face, at: tuple[float, float]):
        self.face = face
        self.surface = BRep_Tool.Surface_s(face)
        u0, u1, v0, v1 = BRepTools.UVBounds_s(face)
        self.flip = -1.0 if face.Orientation() == TopAbs_REVERSED else 1.0
        self.bounds = (u0, u1, v0, v1)
        cu, cv = (u0 + u1) / 2, (v0 + v1) / 2
        span_u = self._grow(u0, u1, periodic=self.surface.IsUPeriodic(), period="U")
        span_v = self._grow(v0, v1, periodic=self.surface.IsVPeriodic(), period="V")
        mu = _ArcMap(self.surface, cv, *span_u, cu, along_u=True)
        mv = _ArcMap(self.surface, cu, *span_v, cv, along_u=False)
        self.u_anchor = mu.param(self.flip * at[0])
        self.v_anchor = mv.param(at[1])
        if math.isnan(self.u_anchor) or math.isnan(self.v_anchor):
            raise ValueError(f"the anchor at={at} lies off the face")  # builtin-ok: wrap() rewords it
        self.mu = _ArcMap(self.surface, self.v_anchor, *span_u, self.u_anchor, along_u=True)
        self.mv = _ArcMap(self.surface, self.u_anchor, *span_v, self.v_anchor, along_u=False)
        self.ref_u = self.mu.speed(self.u_anchor)  # |dS/du| at the anchor: lengths along u there
        self.stretch = 0.0

    def _grow(self, lo: float, hi: float, periodic: bool, period: str) -> tuple[float, float]:
        """The parameter range the maps tabulate: the face's, or a whole turn round a periodic surface."""
        if periodic:
            p = self.surface.UPeriod() if period == "U" else self.surface.VPeriod()
            mid = (lo + hi) / 2
            return mid - p / 2, mid + p / 2
        return lo, hi

    def _inside(self, u: float, v: float) -> bool:
        """Whether (u, v) lies on the face (in or on its boundary), a periodic parameter brought into the face's
        range first."""
        u0, u1, v0, v1 = self.bounds
        if self.surface.IsUPeriodic():
            u = u0 + (u - u0) % self.surface.UPeriod()
        if self.surface.IsVPeriodic():
            v = v0 + (v - v0) % self.surface.VPeriod()
        return BRepClass_FaceClassifier(self.face, gp_Pnt2d(u, v), ON_FACE).State() in (TopAbs_IN, TopAbs_ON)

    def uv(self, x: float, y: float) -> tuple[float, float]:
        u = self.mu.param(self.flip * x)
        v = self.mv.param(y)
        if math.isnan(u) or math.isnan(v):
            raise ValueError(f"the sketch's point ({x:.4g}, {y:.4g})mm lies off the face")  # builtin-ok
        if not self._inside(u, v):  # within the surface's range but past the face's own boundary (a trimmed face)
            raise ValueError(f"the sketch's point ({x:.4g}, {y:.4g})mm lies off the face")  # builtin-ok
        # lengths along u at this v against the anchor's: a revolved face's circles grow with their radius
        p = gp_Pnt()
        du, dv = gp_Vec(), gp_Vec()
        self.surface.D1(u, v, p, du, dv)
        if self.ref_u > 1e-12:
            self.stretch = max(self.stretch, abs(du.Magnitude() / self.ref_u - 1.0) if abs(y) > 1e-9 else 0.0)
        return u, v


def _sketch_wires(face) -> list:
    """`face`'s wires, the outer first."""
    outer = BRepTools.OuterWire_s(face)
    out = [outer]
    explorer = TopExp_Explorer(face, TopAbs_WIRE)
    while explorer.More():
        w = TopoDS.Wire(explorer.Current())
        if not w.IsSame(outer):
            out.append(w)
        explorer.Next()
    return out


def _outlines(sketch_face, lean: float, depth: float) -> tuple[list, list]:
    """The flat `sketch_face`'s wires (the outer first), each its edges in order (an edge of no length left out), as
    they lie `BEHIND` the face and `depth` off it, leaning in `lean` (a taper's tangent) per mm off the face: each
    the sketch's outline offset into the face by that height's lean (`lettering.inset_wire`, one edge per edge, each
    run as its own is; out by BEHIND·lean behind the face), so the outline is the sketch's where the face is."""
    from aicad.kernel.lettering import _legs, _poles, inset_wire  # noqa: PLC0415

    near, far = [], []
    for wire in _sketch_wires(sketch_face):
        walk = BRepTools_WireExplorer(wire, sketch_face)
        edges = []
        while walk.More():
            edges.append(walk.Current())
            walk.Next()
        edges = [e for e in edges if any(t is not None for t in _legs(_poles(e)[1]))]
        if lean:
            near.append(inset_wire(wire, sketch_face, (0.0, 0.0, 1.0), -BEHIND * lean, np.zeros(3)))
            far.append(inset_wire(wire, sketch_face, (0.0, 0.0, 1.0), depth * lean, np.zeros(3)))
        else:
            near.append(edges)
            far.append(edges)
    return near, far


def _uv_curves(wires: list, mapping: Mapping) -> list[list]:
    """Each wire (its edges in order, in the XY plane) as a list of 2D B-splines on the face, every curve running
    the wire's way."""
    out = []
    for edges in wires:
        curves = []
        for edge in edges:
            c = BRepAdaptor_Curve(edge)
            a, b = c.FirstParameter(), c.LastParameter()
            count = 8 if c.GetType().name == "GeomAbs_Line" else SAMPLES
            ts = [a + (b - a) * k / (count - 1) for k in range(count)]
            if edge.Orientation() == TopAbs_REVERSED:
                ts = ts[::-1]
            pts = HArray1_gp_Pnt2d(1, count)
            prm = HArray1_double(1, count)
            for k, t in enumerate(ts, start=1):
                p = c.Value(t)
                pts.SetValue(k, gp_Pnt2d(*mapping.uv(p.X(), p.Y())))
                prm.SetValue(k, (k - 1) / (count - 1))
            fit = Geom2dAPI_Interpolate(pts, prm, False, 1e-9)
            fit.Perform()
            if not fit.IsDone():
                raise ValueError("a sketch edge could not be laid on the face")  # builtin-ok
            curves.append(fit.Curve())
        out.append(curves)
    return out


def _face_on(surface, wires2d: list, head: str, feature):
    """The face on `surface` bounded by `wires2d` (2D curves on it), its 3D curves built."""
    made = None
    for curves in wires2d:
        maker = BRepBuilderAPI_MakeWire()
        for c in curves:
            edge = BRepBuilderAPI_MakeEdge(c, surface).Edge()
            BRepLib.BuildCurves3d_s(edge, 1e-7)
            maker.Add(edge)
        if not maker.IsDone():
            raise KernelOpError(feature, f"{head}: a wrapped outline does not close on the face")
        if made is None:
            made = BRepBuilderAPI_MakeFace(surface, maker.Wire(), True)
        else:
            made.Add(maker.Wire())
    fix = ShapeFix_Face(made.Face())
    fix.FixOrientation()
    fix.Perform()
    return fix.Face()


def _edges_in_order(face) -> list:
    out = []
    for wire in _sketch_wires(face):
        walk = BRepTools_WireExplorer(wire, face)
        while walk.More():
            out.append(walk.Current())
            walk.Next()
    return out


def wrap_tool(feature: Hashable, target_face, sketch_faces: list, depth: float, cut: bool, at: tuple,
              head: str, lean: float = 0.0) -> tuple[TaggedShape, float]:
    """The solid of a wrap of `sketch_faces` (flat, in the XY plane) onto `target_face`, raised `depth` off it (or
    sunk, `cut`), tagged `top` and `side`, its sides leaning in `lean` per mm off the face (a taper's tangent); and the largest
    stretch of lengths along u (the module's docstring)."""
    try:
        outlines = [_outlines(f, lean, depth) for f in sketch_faces]
    except ValueError as err:  # an inset past a cusp
        raise KernelOpError(feature, f"{head}: the pattern is too sharp for its taper ({err})") from None
    try:
        mapping = Mapping(target_face, at)
        laid = [(_uv_curves(near, mapping), _uv_curves(far, mapping)) for near, far in outlines]
    except ValueError as err:
        raise KernelOpError(feature, f"{head}: {err}", code="off-face") from None
    out_sign = mapping.flip  # the surface's own normal is outward on a forward face
    behind, ahead = (-BEHIND, depth) if not cut else (BEHIND, -depth)
    base = mapping.surface
    box = _uv_box([c for pair in laid for wires in pair for curves in wires for c in curves], mapping)
    near = _offset(base, out_sign * behind, box)
    far = _offset(base, out_sign * ahead, box)
    top, side = Tag(feature, "top"), Tag(feature, "side")
    solids, tables = [], {}
    for near_2d, far_2d in laid:
        lo = _face_on(near, near_2d, head, feature)
        hi = _face_on(far, far_2d, head, feature)
        sides = []
        for a, b in zip(_edges_in_order(lo), _edges_in_order(hi)):
            try:
                sides.append(BRepFill.Face_s(a, b))
            except Exception as err:
                raise KernelOpError(feature, f"{head}: a wrapped side could not be built") from err
        sewing = BRepBuilderAPI_Sewing(1e-5)
        for f in [lo, hi, *sides]:
            sewing.Add(f)
        sewing.Perform()
        shells = []
        explorer = TopExp_Explorer(sewing.SewedShape(), TopAbs_SHELL)
        while explorer.More():
            shells.append(TopoDS.Shell(explorer.Current()))
            explorer.Next()
        if len(shells) != 1 or sewing.NbFreeEdges():
            raise KernelOpError(feature, f"{head}: a wrapped piece's faces did not close ({sewing.NbFreeEdges()} "
                                         "free edges)")
        solid = ShapeFix_Solid().SolidFromShell(shells[0])
        if not is_valid(solid) or volume(solid) <= 0:
            raise KernelOpError(feature, f"{head}: a wrapped piece is not a valid solid (a depth past the face's "
                                         "own radius, or an outline crossing itself on it)", code="invalid-solid")
        hi_key = FaceKey(sewing.Modified(hi) if sewing.IsModified(hi) else hi)
        for f in faces_of(solid):
            tables[FaceKey(f)] = frozenset({top if FaceKey(f) == hi_key else side})
        solids.append(solid)
    from aicad.kernel.ops import compound  # noqa: PLC0415  (ops builds on this module's neighbours)

    shape = solids[0] if len(solids) == 1 else compound([TaggedShape(s, TagTable({})) for s in solids]).shape
    return TaggedShape(shape, TagTable(tables)), mapping.stretch


def _uv_box(curves: list, mapping: Mapping) -> tuple[float, float, float, float]:
    """The (u, v) box round the 2D `curves` with `MARGIN` of its size each way (within a bounded surface's own)."""
    us, vs = [], []
    for c in curves:
        for k in range(17):
            p = c.Value(c.FirstParameter() + (c.LastParameter() - c.FirstParameter()) * k / 16)
            us.append(p.X())
            vs.append(p.Y())
    du, dv = (max(us) - min(us)) * MARGIN + 1e-6, (max(vs) - min(vs)) * MARGIN + 1e-6
    lo_u, hi_u, lo_v, hi_v = mapping.surface.Bounds()
    u0, u1 = min(us) - du, max(us) + du
    v0, v1 = min(vs) - dv, max(vs) + dv
    if not mapping.surface.IsUPeriodic():
        u0, u1 = max(u0, lo_u), min(u1, hi_u)
    if not mapping.surface.IsVPeriodic():
        v0, v1 = max(v0, lo_v), min(v1, hi_v)
    return u0, u1, v0, v1


def _offset(surface, d: float, box: tuple):
    """`surface` moved `d` along its normal, in the same (u, v): the elementary surface it is when it is one (a
    cylinder's is a cylinder), else a B-spline fitted to the offset over `box` (`GeomConvert_ApproxSurface`, to
    `FIT`): an offset surface's booleans ran 25s a glyph-row on the tire's sidewall, the fitted patch's a few."""
    offset = Geom_OffsetSurface(surface, d)
    plain = offset.Surface()
    if plain is not None and not isinstance(plain, Geom_OffsetSurface):
        return plain
    trimmed = Geom_RectangularTrimmedSurface(offset, *box)
    approx = GeomConvert_ApproxSurface(trimmed, FIT, GeomAbs_C2, GeomAbs_C2, 9, 9, 100, 1)
    if approx.IsDone() and approx.HasResult() and approx.MaxError() <= FIT:
        return approx.Surface()
    return offset


def joined(body: TaggedShape, tool: TaggedShape, cut: bool, feature: Hashable, head: str) -> TaggedShape:
    """`body` with the wrap's `tool` fused on (or cut out), guarded by volume as a helical sweep is
    (`helix._check`): the result within the two, and the body changed by the material (the tool less what lies in
    the body, or what does), from two exact body volumes, within `VOLUME_TOL` of the tool. The boolean guard's own
    defect boolean (the tool against the result, `ops._require_sound`) meets the pattern's faces lying on the
    result's: same-domain faces on a torus or a B-spline, 25s a row of glyphs on the tire's sidewall, where this is
    one boolean of the tool against the body and two volumes."""
    from aicad.kernel import ops  # noqa: PLC0415
    from aicad.kernel import op_guards
    from aicad.kernel.helix import _material  # noqa: PLC0415

    def sound(before, tool_shape, after, feature_, what, pave=None):
        op_guards._require_within(before, tool_shape, after, feature_, what)

    result = op_guards.cut(body, tool, feature, sound=sound) if cut else ops.fuse(body, tool, feature, sound=sound)
    material = _material(body, tool, cut, feature)
    vt = volume_props(tool.shape, exact=True).Mass()
    change = volume_props(result.shape, exact=True).Mass() - volume_props(body.shape, exact=True).Mass()
    change = -change if cut else change
    tol = VOLUME_TOL * vt
    if material <= tol and abs(change) <= tol:
        what = "cuts nothing: the pattern lies off the body" if cut else "adds nothing: the pattern lies inside the body"
        raise KernelOpError(feature, f"{head}: the wrap {what}", code="no-effect")
    if abs(change - material) > tol:
        raise KernelOpError(feature, f"{head}: volume guard: the body changed by {change:.4g}mm3, the pattern's "
                                     f"material is {material:.4g}mm3 (within {tol:.3g}mm3)")
    return result


def on_face(face, point) -> bool:
    """Whether `point` (x, y, z) lies on `face` (in, or on its boundary)."""
    return BRepClass_FaceClassifier(face, gp_Pnt(*point), 1e-6).State() in (TopAbs_IN, TopAbs_ON)


def surface_type(face) -> str:
    return BRepAdaptor_Surface(face).GetType().name.removeprefix("GeomAbs_")

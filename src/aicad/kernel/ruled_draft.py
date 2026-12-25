"""Draft on curved faces (freeform round two, 2026-10-28): `Draft` of a face that OCCT's `DraftAngle` cannot tilt.

OCCT drafts planes, cylinders and cones; the side of a spline outline's extrude (a surface of linear extrusion) fails
(OCCT-161), so the drill's housing was drafted by the taper of its outline, and a curved face added later (a scoop in
the grip) could not be drafted at all (its findings, 7). A face that is **ruled along the pull** (every line through it
along the neutral plane's normal `n` stays on it: its normal is square to `n` everywhere) can be drafted without OCCT:

- its two rims, the edges at its ends along `n`, each at one height `h` over the neutral plane, are offset in their
  plane by `|h|·tan(angle)` into the material (out of it for a negative angle): `Geom_OffsetCurve` of the low rim's
  curve, and of the same curve moved to the high rim, so the two offsets keep the rim's parameter and every ruling
  between them stands exactly `angle` off `n`;
- the drafted face is the ruled face between the two offsets (`ruled_face`);
- a face across a rim off the neutral plane (a boss's top, a pocket's floor) must be a plane square to `n`; it is
  rebuilt with the offset edges in place of the old ones (`_rebuilt_cap`);
- the faces are sewn back into one solid with every other face of the body.

The faces drafted together must run round a smooth loop: each ruling edge shared with another drafted face, the two
tangent there (the offsets of tangent curves meet), or a periodic face's seam. A face whose ruling runs on into a face
not drafted, or meets another at a sharp corner, is refused: OCCT drafts a loop of planes and cylinders with corners.

Tags: each drafted face keeps its own and gains `Tag(feature, "faces")`; every other face keeps its own, a rebuilt cap
too. Checked after: one valid solid, and every drafted face's normal standing `angle` off the neutral plane's, read at
7 x 7 points (`ANGLE_TOL`)."""
import math
from collections.abc import Hashable

import numpy as np
from OCP.BRep import BRep_Tool
from OCP.BRepAdaptor import BRepAdaptor_Curve, BRepAdaptor_Curve2d
from OCP.BRepBuilderAPI import (
    BRepBuilderAPI_MakeEdge,
    BRepBuilderAPI_MakeFace,
    BRepBuilderAPI_MakeWire,
    BRepBuilderAPI_Sewing,
)
from OCP.BRepFill import BRepFill_Generator
from OCP.GeomAbs import GeomAbs_C1
from OCP.GeomConvert import GeomConvert_ApproxCurve
from OCP.BRepTools import BRepTools, BRepTools_WireExplorer
from OCP.Geom import Geom_Circle, Geom_Line, Geom_OffsetCurve, Geom_TrimmedCurve
from OCP.GeomAPI import GeomAPI_ProjectPointOnCurve
from OCP.gp import gp_Dir, gp_Pnt, gp_Vec
from OCP.ShapeFix import ShapeFix_Face, ShapeFix_Solid
from OCP.TopAbs import TopAbs_SHELL, TopAbs_WIRE
from OCP.TopExp import TopExp_Explorer
from OCP.TopoDS import TopoDS

from aicad.kernel import explain, surfaces
from aicad.kernel.faces import FaceKey, edges_of, extent_along, faces_of, is_planar, plane_normal, sound_solid
from aicad.kernel.history import shapes_of
from aicad.kernel.tagged import KernelOpError, TaggedShape
from aicad.refs.tags import Tag
from aicad.kernel.common import xyz_array as _v

FLAT = 1e-6  # mm: a rim lies at one height when its extent along n is within this
ALONG = 1e-6  # the sine of the angle by which a face's normal may lean off square to n and still be ruled along it
TANGENT = 1e-5  # rad: two drafted faces meet tangent along a ruling within this
SEW = 1e-6  # mm
FIT = 1e-7  # mm: how far an offset rim fitted as a B-spline may stray from the true offset
ANGLE_TOL = 0.01  # deg: each drafted face's normal reads `angle` off square to n within this


def ruled_along(face, n) -> bool:
    """Whether `face`'s normal is square to `n` everywhere (7 x 7 points): it is then ruled along `n`, a general
    cylinder over a curve in a plane square to `n`."""
    n = np.asarray(n, float)
    for u, v in surfaces.samples_uv(face, 7):
        _, normal = surfaces.normal(face, u, v)
        if normal is None:
            continue
        if abs(float(np.dot(normal, n))) > ALONG:
            return False
    return True


def _is_ruling(edge, n) -> bool:
    """A straight edge along `n` (a ruling of a face ruled along it)."""
    c = BRepAdaptor_Curve(edge)
    a, b = c.FirstParameter(), c.LastParameter()
    p = [_v(c.Value(a + (b - a) * k / 4)) for k in range(5)]
    d = p[-1] - p[0]
    size = float(np.linalg.norm(d))
    if size < 1e-9:
        return False
    d /= size
    if abs(abs(float(np.dot(d, n))) - 1) > 1e-9:
        return False
    return all(float(np.linalg.norm(np.cross(q - p[0], d))) < 1e-7 for q in p[1:-1])


def _height(shape, neutral) -> tuple[float, float]:
    return extent_along(shape, neutral.origin, neutral.n)


class _Face:
    """One face to draft: its rims (edges at one height), its rulings, and its outward normal at a point."""

    def __init__(self, label: str, key: FaceKey, neutral, n, feature, head: str):
        self.label, self.key, self.face = label, key, key.face
        self.rims: list[tuple[float, object]] = []  # (height, edge)
        self.rulings: list = []
        for edge in edges_of(self.face):
            if BRep_Tool.Degenerated_s(edge):
                continue
            if BRep_Tool.IsClosed_s(edge, self.face):
                if _is_ruling(edge, n):
                    continue  # a periodic face's seam
            if _is_ruling(edge, n):
                self.rulings.append(edge)
                continue
            lo, hi = _height(edge, neutral)
            if hi - lo > FLAT:
                raise KernelOpError(feature, f"{head}: {label} has an edge that is not at one height along the pull "
                                             f"(it spans {hi - lo:.3g}mm): only a face whose two ends lie square to "
                                             "the pull can be drafted this way")
            self.rims.append(((lo + hi) / 2, edge))
        heights = sorted({round(h, 6) for h, _ in self.rims})
        if len(heights) != 2:
            raise KernelOpError(feature, f"{head}: {label} has {len(heights)} rim heights along the pull, where a "
                                         "face ruled along it has two (its foot and its head)")
        self.lo, self.hi = heights

    def outward(self, edge, t: float):
        """The face's outward normal at the point of `edge` at `t`."""
        uv = BRepAdaptor_Curve2d(edge, self.face).Value(t)
        _, normal = surfaces.normal(self.face, uv.X(), uv.Y())
        return normal


def offset_edge(curve, first: float, last: float, d: float, n: gp_Dir):
    """The edge on `curve`'s offset by `d` (`Geom_OffsetCurve` about `n`) over [first, last], fitted as a B-spline to
    `FIT`: the ruled face converts an offset curve to a B-spline itself, loosely (a sharp spline nose, the mouse's
    base, read 0.1deg off its draft). Fitted tangent, not to the curvature: a cubic spline's offset has a step in its
    curvature at each knot, which a smoother fit chased with ever more spans and missed (#257)."""
    trimmed = Geom_TrimmedCurve(curve, first, last)
    if not d:
        return BRepBuilderAPI_MakeEdge(trimmed, first, last).Edge()
    if isinstance(curve, (Geom_Line, Geom_Circle)):  # its offset is one too: beside it, or about the same centre
        p, along = gp_Pnt(), gp_Vec()
        curve.D1(first, p, along)
        out = along.Normalized().Crossed(gp_Vec(n)) * d
        if isinstance(curve, Geom_Line):
            return BRepBuilderAPI_MakeEdge(curve.Translated(out), first, last).Edge()
        circle = curve.Circ()
        grown = circle.Radius() + d * (1 if out.Dot(gp_Vec(circle.Location(), p)) * d > 0 else -1)
        if grown > 0:
            return BRepBuilderAPI_MakeEdge(Geom_Circle(circle.Position(), grown), first, last).Edge()
    offset = Geom_OffsetCurve(trimmed, d, n)
    approx = GeomConvert_ApproxCurve(offset, FIT, GeomAbs_C1, 400, 9)
    if approx.IsDone() and approx.HasResult() and approx.MaxError() <= FIT:
        fitted = approx.Curve()
        return BRepBuilderAPI_MakeEdge(fitted, fitted.FirstParameter(), fitted.LastParameter()).Edge()
    return BRepBuilderAPI_MakeEdge(offset, first, last).Edge()


def ruled_face(foot, head):
    """The face ruled from the edge `foot` to the edge `head`: a plane between two lines, a cone or a cylinder between two arcs about
    one axis (`BRepFill.Face_s` makes a B-spline of each, on which a G2 fillet's blends meet up to 8deg off tangent)."""
    maker = BRepFill_Generator()
    for edge in (foot, head):
        maker.AddWire(BRepBuilderAPI_MakeWire(edge).Wire())
    maker.Perform()
    [face] = faces_of(maker.Shell())
    return face


def _moved(curve, by):
    return curve.Translated(gp_Vec(*by))


def _rebuilt_cap(face, replace: dict):
    """A planar cap `face` with each of its edges in `replace` (`FaceKey`-like `IsSame` match) swapped for its offset
    edge, wire by wire in order; its other wires kept."""
    surface = BRep_Tool.Surface_s(face)
    wires = []
    explorer = TopExp_Explorer(face, TopAbs_WIRE)
    while explorer.More():
        wires.append(TopoDS.Wire(explorer.Current()))
        explorer.Next()
    outer = BRepTools.OuterWire_s(face)
    built = []
    for wire in wires:
        maker = BRepBuilderAPI_MakeWire()
        walk = BRepTools_WireExplorer(wire, face)
        while walk.More():
            edge = walk.Current()
            found = next((new for old, new in replace if old.IsSame(edge)), None)
            maker.Add(edge if found is None else found)
            walk.Next()
        if not maker.IsDone():
            return None
        built.append((wire.IsSame(outer), maker.Wire()))
    built.sort(key=lambda w: not w[0])
    made = BRepBuilderAPI_MakeFace(surface, built[0][1], True)
    for _, wire in built[1:]:
        made.Add(wire)
    if not made.IsDone():
        return None
    fix = ShapeFix_Face(made.Face())
    fix.FixOrientation()
    fix.Perform()
    out = fix.Face()
    # keep the cap's own side: its normal as before
    if np.dot(plane_normal(out), plane_normal(face)) < 0:
        out = TopoDS.Face(out.Reversed())
    return out


def ruled_draft(target: TaggedShape, labelled: list[tuple[str, FaceKey]], angle: float, neutral, feature: Hashable,
                ancestors, head: str) -> tuple[TaggedShape, dict]:
    """`target` with each face in `labelled` (each ruled along the neutral plane's normal) drafted `angle` degrees
    about the neutral plane (the module's docstring). Returns the result and each drafted face's image."""
    n = np.array(neutral.n, float)
    ndir = gp_Dir(*neutral.n)
    named = {key: label for label, key in labelled}
    faces = [_Face(label, key, neutral, n, feature, head) for label, key in labelled]
    for f in faces:
        for edge in f.rulings:
            others = [TopoDS.Face(o) for o in shapes_of(ancestors.FindFromKey(edge)) if not o.IsSame(f.face)]
            for other in others:
                if FaceKey(other) not in named:
                    name = explain.face_name(target.table, other) or "an untagged face"
                    raise KernelOpError(feature, f"{head}: {f.label} runs on into {name}, which is not drafted: a "
                                                 "curved face is drafted with the faces round its whole outline (name "
                                                 "them all), or Split it there first")
                c = surfaces.continuity(f.face, other, [edge])
                if c is not None and c.angle[0] == c.angle[0] and math.radians(c.angle[0]) > TANGENT:
                    raise KernelOpError(feature, f"{head}: {f.label} meets {named[FaceKey(other)]} at a sharp "
                                                 f"corner ({c.angle[0]:.3g}deg): their offsets would not meet; round "
                                                 "the corner, or draft a loop of planes and cylinders (OCCT's route)")
    tan = math.tan(math.radians(abs(angle)))
    sign = 1.0 if angle > 0 else -1.0  # > 0: into the material
    replace: dict[FaceKey, list] = {}  # a cap's FaceKey -> [(old edge, new edge)]
    drafted: dict[FaceKey, object] = {}
    for f in faces:
        lo_edges = [e for h, e in f.rims if round(h, 6) == f.lo]
        hi_edges = [e for h, e in f.rims if round(h, 6) == f.hi]
        if len(lo_edges) != 1 or len(hi_edges) != 1:
            raise KernelOpError(feature, f"{head}: {f.label} has {len(lo_edges)} edges at its foot and "
                                         f"{len(hi_edges)} at its head, where this draft takes one each")
        lo_edge, hi_edge = lo_edges[0], hi_edges[0]
        c = BRepAdaptor_Curve(lo_edge)
        first, last = c.FirstParameter(), c.LastParameter()
        base = BRep_Tool.Curve_s(lo_edge, 0.0, 1.0)
        rise = (f.hi - f.lo) * n
        top = _moved(base, tuple(rise))
        mid = (first + last) / 2
        q = top.Value(mid)
        hc = BRepAdaptor_Curve(hi_edge)
        proj = GeomAPI_ProjectPointOnCurve(q, BRep_Tool.Curve_s(hi_edge, 0.0, 1.0), hc.FirstParameter(),
                                           hc.LastParameter())
        if not proj.NbPoints() or proj.LowerDistance() > 1e-6:
            raise KernelOpError(feature, f"{head}: {f.label}'s head is not its foot moved along the pull")
        # which way Geom_OffsetCurve's positive offset goes, against the face's outward normal
        p, d1 = gp_Pnt(), gp_Vec()
        base.D1(mid, p, d1)
        offset_dir = np.cross(_v(d1), n)
        outward = f.outward(lo_edge, mid)
        if outward is None:
            raise KernelOpError(feature, f"{head}: {f.label} has no normal at its foot")
        out_sign = 1.0 if float(np.dot(offset_dir, outward)) > 0 else -1.0
        # into the material is against the outward normal; the offset grows with the distance from the neutral plane
        d_lo = -out_sign * sign * abs(f.lo) * tan
        d_hi = -out_sign * sign * abs(f.hi) * tan
        if f.lo < -FLAT and f.hi > FLAT:
            raise KernelOpError(feature, f"{head}: the neutral plane crosses {f.label}: Split it there first")
        new_lo = offset_edge(base, first, last, d_lo, ndir)
        new_hi = offset_edge(top, first, last, d_hi, ndir)
        try:
            face = ruled_face(new_lo, new_hi)
        except Exception as err:
            raise KernelOpError(feature, f"{head}: {f.label}'s drafted face could not be built") from err
        drafted[f.key] = face
        for old, new, h in ((lo_edge, new_lo, f.lo), (hi_edge, new_hi, f.hi)):
            if abs(h) <= FLAT:
                continue  # on the neutral plane: the edge stays
            caps = [TopoDS.Face(o) for o in shapes_of(ancestors.FindFromKey(old)) if not o.IsSame(f.face)]
            for cap in caps:
                ok = is_planar(cap) and abs(abs(float(np.dot(plane_normal(cap), n))) - 1) < 1e-9
                if not ok:
                    name = explain.face_name(target.table, cap) or "an untagged face"
                    raise KernelOpError(feature, f"{head}: {f.label} meets {name} at its "
                                                 f"{'head' if h == f.hi else 'foot'}, which is not a plane square to "
                                                 "the pull: draft before you round or shape that edge")
                replace.setdefault(FaceKey(cap), []).append((old, new))
    rebuilt = {}
    for key, pairs in replace.items():
        cap = _rebuilt_cap(key.face, pairs)
        if cap is None:
            raise KernelOpError(feature, f"{head}: a face across the drafted faces' rims could not be rebuilt")
        rebuilt[key] = cap
    sewing = BRepBuilderAPI_Sewing(SEW)
    sources = []
    for face in faces_of(target.shape):
        key = FaceKey(face)
        made = drafted.get(key) or rebuilt.get(key) or face
        sources.append((key, made))
        sewing.Add(made)
    sewing.Perform()
    shells = []
    explorer = TopExp_Explorer(sewing.SewedShape(), TopAbs_SHELL)
    while explorer.More():
        shells.append(TopoDS.Shell(explorer.Current()))
        explorer.Next()
    if len(shells) != 1 or sewing.NbFreeEdges():
        raise KernelOpError(feature, f"{head}: the drafted faces did not close the solid ({sewing.NbFreeEdges()} "
                                     "free edges)")
    solid = ShapeFix_Solid().SolidFromShell(shells[0])
    if not sound_solid(solid):
        raise KernelOpError(feature, f"{head}: the drafted solid is not valid", code="invalid-solid")
    in_solid = {FaceKey(f): f for f in faces_of(solid)}

    def image(face):
        out = sewing.Modified(face)
        face = TopoDS.Face(out) if not out.IsNull() else face
        return in_solid.get(FaceKey(face), face)

    table: dict[FaceKey, set] = {k: set() for k in in_solid}
    images = {}
    for key, made in sources:
        img = FaceKey(image(made))
        if img not in table:
            raise KernelOpError(feature, f"{head}: a face was lost sewing the draft")
        tags = set(target.table.faces.get(key, frozenset()))
        if key in drafted:
            tags.add(Tag(feature, "faces"))
            images[key] = img
        table[img] |= tags
    _require_drafted(images, named, angle, n, feature, head)
    out = TaggedShape(solid, target.table.advance({k: frozenset(v) for k, v in table.items()}, feature),
                      target.frames)
    return out, images


def _require_drafted(images: dict, named: dict, angle: float, n, feature, head: str) -> None:
    """Every drafted face's normal stands `angle` off square to the pull (its sine against n), read at 7 x 7 points,
    within `ANGLE_TOL`; else `feature-failed`, naming the face."""
    for key, img in images.items():
        worst = 0.0
        for u, v in surfaces.samples_uv(img.face, 7):
            _, normal = surfaces.normal(img.face, u, v)
            if normal is None:
                continue
            lean = math.degrees(math.asin(max(-1.0, min(1.0, abs(float(np.dot(normal, n)))))))
            worst = max(worst, abs(lean - abs(angle)))
        if worst > ANGLE_TOL:
            raise KernelOpError(feature, f"{head}: {named[key]} came out {worst:.3g}deg off a {abs(angle):g}deg "
                                         "draft")

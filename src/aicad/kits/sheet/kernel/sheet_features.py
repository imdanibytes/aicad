"""The sheet-metal features' geometry (`aicad.kits.sheet.features`): a `Flange`'s bend and leg, fused to the sheet off one of
its edge faces, and `Louvres`' hoods, pressed out of a face (spec 2026-10-27 §1, §2).

**A flange** is built in its edge's own frame: `n` the edge face's outward normal (the way the flange leaves), `d`
the `toward` face's (the way it bends), `e` along the edge. The bend's axis runs along `e`, `radius` beyond the
`toward` face and on the edge face's plane; the section (an annulus sector from the edge face, `angle` round, then
the leg along the sector's end tangent) is swept along `e` over the flange's width. Its faces are tagged by where
they lie in the section, so `inner`, `outer`, `end` and `side` are exact whatever the angle. A flange whose solid
runs into the sheet anywhere but the edge face is refused, naming the overlap's place: two flanges meeting at a
corner, a leg folded back into the sheet.

**A louvre** is a triangular hood, `width` across and rising from its hinge to `height` at its open edge, `length`
long, shelled to the sheet's thickness with its two ends closed, fused on the face; the sheet under it is cut open
between the ends. Each louvre is placed by its `at` offset in the face's frame (nominal, as a `Holes`' is).

`apply` is the sheet process's `features` hook (`aicad.process.Process.features`): the kernel applies each of the
kit's features by it (`aicad.kernel.feature_apply`)."""
import math

import numpy as np
from OCP.BRep import BRep_Tool
from OCP.BRepBuilderAPI import BRepBuilderAPI_MakeEdge, BRepBuilderAPI_MakeFace, BRepBuilderAPI_MakePolygon, \
    BRepBuilderAPI_MakeWire
from OCP.BRepPrimAPI import BRepPrimAPI_MakePrism
from OCP.GC import GC_MakeArcOfCircle
from OCP.gp import gp_Pnt, gp_Vec

from aicad.kernel.faces import FaceKey, area, centroid, faces_of, is_planar, plane_normal, vertices_of, volume
from aicad.kernel.evaluate import Frame
from aicad.kernel.frames import face_frame
from aicad.kernel.nondestructive import nd_common, nd_cut, nd_fuse
from aicad.kernel.ops import _tagged_tool, fuse
from aicad.kernel.op_guards import _shape_or_raise, cut
from aicad.kernel.tagged import KernelOpError, TaggedShape
from aicad.refs.tags import Tag, TagTable
from aicad.kernel.common import np_unit as _unit
from aicad.kernel.feature_apply import face_set, local_frame
from aicad.core.graph import ModelError
from aicad.kit import KitError
from aicad.kits.sheet import sheet_rules as rules
from aicad.kits.sheet.features import Corner, Embosses, ExtrudedHoles, Flange, Hem, Jog, Louvres, Perforation

TOL = 1e-4  # mm: a face this near a plane lies on it
CLASH = 1e-3  # mm³: a flange sharing more volume than this with the sheet runs into it


def _points(face) -> np.ndarray:
    return np.array([(p.X(), p.Y(), p.Z()) for p in (BRep_Tool.Pnt_s(v) for v in vertices_of(face))], float)


def _xyz(p) -> str:
    return "(" + ", ".join(f"{c:.1f}" for c in p) + ")"


def _one_plane(found, feature, what: str):
    faces = [key.face for key in found]
    if len(faces) != 1:
        raise KernelOpError(feature, f"{what} names {len(faces)} faces; it must name one planar face of the sheet")
    if not is_planar(faces[0]):
        raise KernelOpError(feature, f"{what} is curved; it must be a planar face of the sheet", code="not-planar")
    return faces[0]


class EdgeFrame:
    """A flange's edge, read off its faces: `n` (out of the edge), `d` (the way the flange bends), `e` (along the
    edge, signed as the edge face's frame's u, or its v when the edge runs along v), the edge face's plane offset
    along `n` (`c`), the sheet's faces' offsets along `d` (`d0` far, `d1` the `toward` face), the edge's span along
    `e` (`e0`, `e1`) and the sheet's thickness `t`."""

    def __init__(self, edge_face, toward_face, feature):
        self.n = _unit(plane_normal(edge_face))
        self.d = _unit(plane_normal(toward_face))
        if abs(float(self.n @ self.d)) > 1e-6:
            raise KernelOpError(feature, f"{feature.toward} is not square to {feature.edge}: toward= names the face "
                                         f"of the sheet beside the edge, on the side the flange bends to")
        frame = face_frame(edge_face)
        pts = _points(edge_face)
        cross = _unit(np.cross(self.n, self.d))
        u, v = np.asarray(frame.u, float), np.asarray(frame.v, float)
        axis = u if abs(float(u @ cross)) >= abs(float(v @ cross)) else v
        self.e = cross if float(axis @ cross) > 0 else -cross
        self.c = float(np.mean(pts @ self.n))
        along_d, along_e = pts @ self.d, pts @ self.e
        self.d0, self.d1 = float(along_d.min()), float(along_d.max())
        self.e0, self.e1 = float(along_e.min()), float(along_e.max())
        self.t = self.d1 - self.d0
        toward_at = float(np.mean(_points(toward_face) @ self.d))
        if abs(toward_at - self.d1) > TOL or self.t <= TOL:
            raise KernelOpError(feature, f"{feature.toward} does not meet {feature.edge}: toward= names the face of "
                                         f"the sheet beside the edge, on the side the flange bends to")
        strip = self.t * (self.e1 - self.e0)
        if abs(area(edge_face) - strip) > 0.01 * strip:
            raise KernelOpError(feature, f"{feature.edge} is not a plain strip the sheet's thickness wide "
                                         f"({area(edge_face):.2f}mm² against {self.t:.3g} x {self.e1 - self.e0:.3g}mm): "
                                         f"a flange bends off a straight edge of the sheet")

    def point(self, x: float, y: float, z: float) -> gp_Pnt:
        """The point `x` along n, `y` along d and `z` along e from the bend's axis at the edge's `-u` end."""
        p = x * self.n + y * self.d + z * self.e
        return gp_Pnt(*map(float, p))


def leg_of(feature, t: float, r: float) -> float:
    """The straight leg past the bend: `length`, or from `height` (`t + r·(1 - cos a) + leg·sin a`), or an outline's
    reach along the leg (its sketch's top)."""
    if getattr(feature, "outline", None) is not None:
        return _outline_span(feature)[3]
    if feature.length is not None:
        return feature.length
    a = math.radians(feature.angle)
    leg = (feature.height - t - r * (1 - math.cos(a))) / math.sin(a)
    if leg <= TOL:
        least = t + r * (1 - math.cos(a))
        raise KernelOpError(feature, f"Flange height {feature.height:g}mm leaves no leg past the bend: the sheet "
                                     f"({t:.3g}mm) and the bend (r {r:.3g}mm) take {least:.3g}mm")
    return leg


def radius_of(feature, t: float) -> float:
    """A flange's inside radius: its own, else `[sheet] radius` (read when it recorded), else the thickness; a closed
    `Hem`'s `HEM_CLOSED` x the thickness."""
    if isinstance(feature, Hem) and feature.closed:
        return rules.HEM_CLOSED * t
    return feature.radius if feature.radius is not None else t


def rise_of(feature, t: float, r: float) -> float:
    """A `Jog`'s rise, the straight between its two bends: `(offset - (2r + t)(1 - cos a)) / sin a`."""
    a = math.radians(feature.angle)
    least = (2 * r + t) * (1 - math.cos(a))
    rise = (feature.offset - least) / math.sin(a)
    if rise <= TOL:
        raise KernelOpError(feature, f"Jog offset {feature.offset:g}mm leaves no rise between its bends: two "
                                     f"{feature.angle:g}deg bends of r {r:.3g}mm in {t:.3g}mm sheet step "
                                     f"{least:.3g}mm on their own")
    return rise


def segments_of(feature, t: float, r: float) -> list[tuple[float, float, str]]:
    """`(signed angle in deg, the leg past the bend, the leg's role)` of each bend of `feature`, in order: a flange's
    one bend toward `toward` (its leg the flange's own); a `Jog`'s bend toward it with its rise, then back."""
    if isinstance(feature, Jog):
        return [(feature.angle, rise_of(feature, t, r), "rise"), (-feature.angle, feature.length, "leg")]
    return [(feature.angle, leg_of(feature, t, r), "leg")]


def flange(body: TaggedShape, edge, toward, feature) -> TaggedShape:
    """`body` with `feature`'s flange fused on (the module's docstring); `edge` and `toward` the faces its refs name."""
    edge_face = _one_plane(edge, feature, f"Flange edge {feature.edge}")
    toward_face = _one_plane(toward, feature, f"Flange toward {feature.toward}")
    f = EdgeFrame(edge_face, toward_face, feature)
    t = f.t
    r = radius_of(feature, t)
    a0, a1 = f.e0 + feature.ends[0], f.e1 - feature.ends[1]
    if a1 - a0 <= TOL:
        raise KernelOpError(feature, f"Flange ends {feature.ends[0]:g}mm and {feature.ends[1]:g}mm leave no flange: "
                                     f"the edge is {f.e1 - f.e0:.3g}mm long")
    shape, roles = _flange_solid(f, t, r, segments_of(feature, t, r), a0, a1, feature)
    new = _tagged(shape, feature, roles)
    clash = _clash(body.shape, shape)
    if clash is not None:
        raise KernelOpError(feature, f"the flange runs into the sheet: {clash[0]:.3g}mm³ of it lies in the body "
                                     f"about {_xyz(clash[1])}; inset it (ends=), shorten it, or bend it the other way")
    if feature.relief is not None:
        reliefs = []
        depth = r + t
        for inset, lo, hi in ((feature.ends[0], a0 - feature.relief, a0), (feature.ends[1], a1, a1 + feature.relief)):
            if inset <= TOL:
                continue
            reliefs.append(_box(f, -depth, TOL, f.d0 - f.d1 - TOL, TOL, lo, hi))
        if reliefs:
            from aicad.kernel.ops import compound

            tool = _tagged_tool(compound([TaggedShape(s, TagTable({})) for s in reliefs]).shape,
                                Tag(feature, "relief"))
            body = cut(body, tool, feature)
    return fuse(body, new, feature)


def _clash(body, shape):
    """`(volume, centre)` of what `shape` shares with `body` past `CLASH`, else None."""
    common = nd_common(body, shape).Shape()
    shared = volume(common)
    if shared <= CLASH:
        return None
    from aicad.kernel.faces import bounds

    b = bounds(common)
    return shared, ((b[0] + b[3]) / 2, (b[1] + b[4]) / 2, (b[2] + b[5]) / 2)


def _rot(v, a: float) -> tuple:
    c, s = math.cos(a), math.sin(a)
    return (v[0] * c - v[1] * s, v[0] * s + v[1] * c)


def _add(p, v, k: float = 1.0) -> tuple:
    return (p[0] + k * v[0], p[1] + k * v[1])


def _march(t: float, r: float, segments) -> list[dict]:
    """The flange's section in (x along n from the edge face, y along d from the toward face), as pieces in order:
    each bend an annulus sector (`kind` "bend": its centre, its two radii, the angles it runs between, its four
    corners) and each leg a quad (`kind` "leg": its four corners, `role` the leg's, its `inner` (toward side) and
    `outer` lines and its `end`). The section starts at the edge face (x = 0, y from -t to 0) running along +x, its
    toward side +y; a bend of positive angle turns it toward its toward side about a centre `r` beyond it."""
    p_in, p_out = (0.0, 0.0), (0.0, -t)
    tau, nu = (1.0, 0.0), (0.0, 1.0)
    pieces = []
    for angle, leg, role in segments:
        a = math.radians(angle)
        if a > 0:
            c = _add(p_in, nu, r)
            r_in, r_out = r, r + t  # the toward side on the inside
        else:
            c = _add(p_out, nu, -r)
            r_in, r_out = r + t, r  # the far side on the inside
        tau2, nu2 = _rot(tau, a), _rot(nu, a)
        if a > 0:
            q_in, q_out = _add(c, nu2, -r_in), _add(c, nu2, -r_out)
        else:
            q_in, q_out = _add(c, nu2, r_in), _add(c, nu2, r_out)
        mid_nu = _rot(nu, a / 2)
        sgn = -1.0 if a > 0 else 1.0
        pieces.append({"kind": "bend", "c": c, "r": (min(r_in, r_out), max(r_in, r_out)), "corners":
                       (p_in, p_out, q_out, q_in), "mid": (_add(c, mid_nu, sgn * r_in), _add(c, mid_nu, sgn * r_out)),
                       "from": _add((0.0, 0.0), nu, sgn), "to": _add((0.0, 0.0), nu2, sgn), "sign": 1 if a > 0 else -1})
        e_in, e_out = _add(q_in, tau2, leg), _add(q_out, tau2, leg)
        pieces.append({"kind": "leg", "role": role, "corners": (q_in, q_out, e_out, e_in), "inner": (q_in, e_in),
                       "outer": (q_out, e_out), "end": (e_in, e_out), "tau": tau2, "nu": nu2, "length": leg})
        p_in, p_out, tau, nu = e_in, e_out, tau2, nu2
    return pieces


def _outline_span(feature) -> tuple:
    """`(u0, u1, v0, v1)`: the outline sketch's box in the leg's frame (mm)."""
    from aicad.kernel.evaluate import Frame
    from aicad.kernel.sketch import sketch_face

    o = feature.outline
    sf = sketch_face(o.kind, o.dims, Frame((0.0, 0.0, 0.0), (1.0, 0.0, 0.0), (0.0, 1.0, 0.0), (0.0, 0.0, 1.0)),
                     owner=str(feature))
    from aicad.kernel.faces import bounds

    b = bounds(sf.face)
    if b[4] <= TOL:
        raise KernelOpError(feature, "Flange outline= lies under its root (v <= 0): a leg's outline runs along +v, "
                                     "away from the bend")
    return b[0], b[3], b[1], b[4]


def _flange_solid(f: EdgeFrame, t: float, r: float, segments, a0: float, a1: float, feature):
    """`(solid, (pieces, f, a0, a1))`: the flange swept from `a0` to `a1` along e, each bend and each leg its own prism
    fused (so an end is a bend's sector and a leg's strip, which a corner tab bends off), the last leg cut to the
    flange's `outline` when it has one; `pieces` its section (`_march`), for `_tagged`."""
    pieces = _march(t, r, segments)

    def P(xy, z=a0):
        return f.point(f.c + xy[0], f.d1 + xy[1], z)

    def prism(edges):
        wire = BRepBuilderAPI_MakeWire()
        for edge in edges:
            wire.Add(edge)
        face = BRepBuilderAPI_MakeFace(wire.Wire(), True).Face()
        return BRepPrimAPI_MakePrism(face, gp_Vec(*map(float, (a1 - a0) * f.e))).Shape()

    def line(a, b):
        return BRepBuilderAPI_MakeEdge(P(a), P(b)).Edge()

    def arc(a, m, b):
        return BRepBuilderAPI_MakeEdge(GC_MakeArcOfCircle(P(a), P(m), P(b)).Value()).Edge()

    solids = []
    for i, piece in enumerate(pieces):
        if piece["kind"] == "bend":
            p_in, p_out, q_out, q_in = piece["corners"]
            m_in, m_out = piece["mid"]
            solids.append(prism([line(p_in, p_out), arc(p_out, m_out, q_out), line(q_out, q_in),
                                 arc(q_in, m_in, p_in)]))
        else:
            q_in, q_out, e_out, e_in = piece["corners"]
            leg = prism([line(q_in, q_out), line(q_out, e_out), line(e_out, e_in), line(e_in, q_in)])
            if i == len(pieces) - 1 and getattr(feature, "outline", None) is not None:
                leg = _outlined(leg, piece, f, a0, a1, feature, P)
            solids.append(leg)
    shape = solids[0]
    for other in solids[1:]:
        shape = nd_fuse(shape, other).Shape()
    return shape, (pieces, f, a0, a1)


def _outlined(leg, piece, f: EdgeFrame, a0: float, a1: float, feature, P):
    """The last leg's prism cut to `feature.outline`: the sketch's prism through the sheet, in the leg's frame (origin
    at the root's middle on its inner face, u along e, v along the leg)."""
    from aicad.kernel.evaluate import Frame
    from aicad.kernel.sketch import sketch_face

    q_in = piece["corners"][0]
    mid = (a0 + a1) / 2
    origin = np.array([P(q_in, mid).X(), P(q_in, mid).Y(), P(q_in, mid).Z()])
    tau = piece["tau"][0] * f.n + piece["tau"][1] * f.d
    nu = piece["nu"][0] * f.n + piece["nu"][1] * f.d
    n = np.cross(f.e, tau)
    frame = Frame(tuple(map(float, origin + 2 * TOL * nu)), tuple(map(float, f.e)), tuple(map(float, tau)),
                  tuple(map(float, n)))
    o = feature.outline
    try:
        sf = sketch_face(o.kind, o.dims, frame, owner=str(feature))
    except Exception as err:
        raise KernelOpError(feature, f"Flange outline= did not build: {err}") from err
    depth = f.t + 4 * TOL
    tool = BRepPrimAPI_MakePrism(sf.face, gp_Vec(*map(float, -depth * nu))).Shape()
    cut_leg = nd_common(leg, tool).Shape()
    if volume(cut_leg) <= CLASH:
        raise KernelOpError(feature, "Flange outline= leaves no leg: its sketch lies outside the leg's root span "
                                     "and the leg's length")
    return cut_leg


def _on_segment(p2, seg, tol: float = 1e-4) -> bool:
    (ax, ay), (bx, by) = seg
    dx, dy = bx - ax, by - ay
    span = math.hypot(dx, dy)
    if span < 1e-12:
        return False
    cross = abs(dx * (p2[1] - ay) - dy * (p2[0] - ax)) / span
    along = ((p2[0] - ax) * dx + (p2[1] - ay) * dy) / span
    return cross < tol and -tol < along < span + tol


def _in_sector(p2, piece) -> bool:
    c = piece["c"]
    rho = math.hypot(p2[0] - c[0], p2[1] - c[1])
    lo, hi = piece["r"]
    if not lo - 1e-4 < rho < hi + 1e-4:
        return False
    # within the angle the sector sweeps: between its two radial directions
    w = (p2[0] - c[0], p2[1] - c[1])
    d0, d1 = piece["from"], piece["to"]
    cross0 = d0[0] * w[1] - d0[1] * w[0]
    cross1 = w[0] * d1[1] - w[1] * d1[0]
    return piece["sign"] * cross0 > -1e-6 * rho and piece["sign"] * cross1 > -1e-6 * rho


def _tagged(shape, feature, found) -> TaggedShape:
    """The flange's solid with its faces tagged (`Flange`'s roles) and the planar ones' nominal frames: each face by
    where it lies in the section (`_march`)."""
    from OCP.BRepAdaptor import BRepAdaptor_Surface
    from OCP.GeomAbs import GeomAbs_Cylinder

    pieces, f, a0, a1 = found
    legs = [p for p in pieces if p["kind"] == "leg"]
    last = legs[-1]
    root = (pieces[0]["corners"][0], pieces[0]["corners"][1])
    faces, frames = {}, {}

    def section(point):
        q = np.asarray(point, float)
        w = q - (f.c * f.n + f.d1 * f.d)
        return (float(w @ f.n), float(w @ f.d)), float(q @ f.e)

    for face in faces_of(shape):
        key = FaceKey(face)
        tag = None
        if not is_planar(face):
            surface = BRepAdaptor_Surface(face)
            along = surface.GetType() == GeomAbs_Cylinder and abs(
                abs(float(np.asarray([surface.Cylinder().Axis().Direction().X(),
                                      surface.Cylinder().Axis().Direction().Y(),
                                      surface.Cylinder().Axis().Direction().Z()]) @ f.e)) - 1) < 1e-6
            tag = Tag(feature, "bend" if along else "end")
        else:
            n = np.asarray(plane_normal(face), float)
            (x, y), at_e = section(centroid(face))
            if abs(abs(float(n @ f.e)) - 1) < 1e-6:  # an end: a leg's strip is its side, a bend's sector its bend
                bend = any(p["kind"] == "bend" and _in_sector((x, y), p) for p in pieces)
                tag = (Tag(feature, "bend") if bend else
                       Tag(feature, "side", key="-u" if abs(at_e - a0) < abs(at_e - a1) else "+u"))
            elif _on_segment((x, y), root):
                tag = None
            elif _on_segment((x, y), last["inner"]):
                tag = Tag(feature, "inner")
            elif _on_segment((x, y), last["outer"]):
                tag = Tag(feature, "outer")
            elif any(_on_segment((x, y), p["inner"]) or _on_segment((x, y), p["outer"]) for p in legs[:-1]):
                tag = Tag(feature, "rise")
            else:
                tag = Tag(feature, "end")
        faces[key] = frozenset() if tag is None else frozenset({tag})
        if tag is not None and tag.role not in ("bend", "rise") and is_planar(face):
            frames.setdefault(tag, face_frame(face))
    return TaggedShape(shape, TagTable(faces), frames)


def _box(f: EdgeFrame, x0, x1, y0, y1, z0, z1):
    """A box in the edge's frame: `x` along n from the edge face, `y` along d from the toward face, `z` along e."""
    base = BRepBuilderAPI_MakePolygon()
    for x, y in ((x0, y0), (x1, y0), (x1, y1), (x0, y1)):
        base.Add(f.point(f.c + x, f.d1 + y, z0))
    base.Close()
    face = BRepBuilderAPI_MakeFace(base.Wire(), True).Face()
    return BRepPrimAPI_MakePrism(face, gp_Vec(*map(float, (z1 - z0) * f.e))).Shape()


# --- louvres ------------------------------------------------------------------------------------------------------


def _sheet_thickness(body_shape, frame: Frame, feature) -> float:
    """The sheet's thickness under the louvres: the material along -n from the first louvre's centre that stands on
    the sheet (else the face's centre), to the first exit."""
    for u, v in [*_offsets(feature, frame), (0.0, 0.0)]:
        try:
            return _material_under(body_shape, Frame(frame.point(u, v), frame.u, frame.v, frame.n), feature)
        except KernelOpError:
            continue
    raise KernelOpError(feature, f"there is no sheet under {feature.face} where its louvres are, to read its "
                                 f"thickness")


def _material_under(body_shape, frame: Frame, feature) -> float:
    """The material along -n from `frame`'s origin, to the first exit."""
    from OCP.BRepPrimAPI import BRepPrimAPI_MakeCylinder
    from OCP.gp import gp_Ax2, gp_Dir

    o, n = np.asarray(frame.origin, float), np.asarray(frame.n, float)
    probe = 0.05
    depth = 1000.0
    cyl = BRepPrimAPI_MakeCylinder(gp_Ax2(gp_Pnt(*map(float, o + TOL * n)), gp_Dir(*map(float, -n))), probe,
                                   depth).Shape()
    from aicad.kernel.faces import solids_of

    pieces = solids_of(nd_common(body_shape, cyl).Shape())
    if not pieces:
        raise KernelOpError(feature, f"there is no sheet under {feature.face}'s centre to read its thickness")
    best = None
    for piece in pieces:
        pts = _points(piece)
        reach = (pts - o) @ -n
        lo, hi = float(reach.min()), float(reach.max())
        if lo < 10 * TOL and (best is None or hi > best):
            best = hi
    if best is None:
        raise KernelOpError(feature, f"there is no sheet under {feature.face}'s centre to read its thickness")
    return best


def louvres(body: TaggedShape, frame: Frame, feature) -> TaggedShape:
    """`body` with `feature`'s louvres pressed out of the face `frame` is on (the module's docstring)."""
    t = _sheet_thickness(body.shape, frame, feature)
    w, h, length = feature.width, feature.height, feature.length
    if h <= t * 1.05:
        raise KernelOpError(feature, f"Louvres height {h:g}mm is no more than the sheet ({t:.3g}mm): the hood would "
                                     f"have no opening")
    if length <= 2 * t + TOL:
        raise KernelOpError(feature, f"Louvres length {length:g}mm leaves nothing between its two ends "
                                     f"({t:.3g}mm each)")
    rise = math.hypot(w, h)
    lift = t * rise / w  # the inner slope's drop at the open edge: the hood's roof t thick
    slip = lift * w / h  # and its start's shift from the hinge
    if lift >= h or slip >= w:
        raise KernelOpError(feature, f"Louvres width {w:g}mm and height {h:g}mm leave no room under a {t:.3g}mm hood")
    hoods, slots = [], []
    for u, v in _offsets(feature, frame):
        loc = _louvre_frame(frame, feature.opening, u, v)
        outer = _prism(loc, [(-w / 2, 0), (w / 2, 0), (w / 2, h)], -length / 2, length / 2)
        inner = _prism(loc, [(-w / 2 + slip, -TOL), (w / 2 + TOL, -TOL), (w / 2 + TOL, h - lift)],
                       -length / 2 + t, length / 2 - t)
        hoods.append(nd_cut(outer, inner).Shape())
        slots.append(_prism(loc, [(-w / 2 + slip, -t - 1), (w / 2, -t - 1), (w / 2, TOL), (-w / 2 + slip, TOL)],
                            -length / 2 + t, length / 2 - t))
    from aicad.kernel.ops import compound

    tool = _tagged_tool(compound([TaggedShape(s, TagTable({})) for s in slots]).shape, Tag(feature, "slot"))
    body = cut(body, tool, feature)
    new = [_tagged_tool(s, Tag(feature, "hood")) for s in hoods]
    return fuse(body, new if len(new) > 1 else new[0], feature)


def _louvre_frame(frame: Frame, opening: str, u: float, v: float):
    """`(origin, x, y, z)`: a louvre's own axes, x toward its open edge, y along its length, z out of the face."""
    o = np.asarray(frame.point(u, v), float)
    axes = {"+u": np.asarray(frame.u, float), "-u": -np.asarray(frame.u, float),
            "+v": np.asarray(frame.v, float), "-v": -np.asarray(frame.v, float)}
    x = axes[opening]
    z = np.asarray(frame.n, float)
    return o, x, np.cross(z, x), z


def _prism(loc, section, y0: float, y1: float):
    """The prism of `section` ((x, z) points in the louvre's axes) from `y0` to `y1` along its length."""
    o, x, y, z = loc
    poly = BRepBuilderAPI_MakePolygon()
    for px, pz in section:
        poly.Add(gp_Pnt(*map(float, o + px * x + y0 * y + pz * z)))
    poly.Close()
    face = BRepBuilderAPI_MakeFace(poly.Wire(), True).Face()
    return BRepPrimAPI_MakePrism(face, gp_Vec(*map(float, (y1 - y0) * y))).Shape()


# --- round two: corners and forming tools (spec 2026-10-28) -------------------------------------------------------


def _faces_of_tag(body: TaggedShape, feature, role: str, key=None) -> list:
    return [k.face for k, tags in body.table.faces.items()
            if any(t.feature is feature and t.role == role and (key is None or t.key == key) for t in tags)]


def _plane(face):
    return np.asarray(plane_normal(face), float), np.asarray(centroid(face), float)


def _half_space(n, p, size: float):
    """The solid box beyond the plane through `p`, on its `n` side, `size` across each way: a half-space to trim by."""
    n = _unit(n)
    helper = np.array([1.0, 0.0, 0.0]) if abs(n[0]) < 0.9 else np.array([0.0, 1.0, 0.0])
    u = _unit(np.cross(n, helper))
    v = np.cross(n, u)
    poly = BRepBuilderAPI_MakePolygon()
    for su, sv in ((-1, -1), (1, -1), (1, 1), (-1, 1)):
        poly.Add(gp_Pnt(*map(float, p + size * (su * u + sv * v))))
    poly.Close()
    face = BRepBuilderAPI_MakeFace(poly.Wire(), True).Face()
    return BRepPrimAPI_MakePrism(face, gp_Vec(*map(float, size * n))).Shape()


def _run_on(side_face, toward_n, toward_p, keep_n, keep_p, keep_off: float, size: float, feature, what: str,
            short: str | None = None):
    """A leg's run-on past its end `side_face`: the face's prism along its normal, as far as the plane (`keep_p`,
    `keep_n`) offset `keep_off` along `keep_n` lets it, the part on `keep_n`'s side kept. `short` is the refusal when
    the plane lies behind the end but the face does face it (the gap asked for leaves no run-on)."""
    n, c = _plane(side_face)
    facing = abs(float(n @ toward_n)) > 0.2
    reach = float((toward_p - c) @ toward_n) / float(n @ toward_n) if facing else -1.0
    if reach <= TOL:
        if facing and short is not None and reach > -float(feature.gap) - TOL:
            raise KernelOpError(feature, short)
        raise KernelOpError(feature, f"{what} does not reach the other flange: {feature.a} and {feature.b} must be "
                                     f"bent off two edges of the sheet that meet at a corner, toward the same side")
    long = BRepPrimAPI_MakePrism(side_face, gp_Vec(*map(float, (reach + size / 8) * n))).Shape()
    kept = nd_common(long, _half_space(keep_n, keep_p + keep_off * _unit(keep_n), size)).Shape()
    if kept is None or volume(kept) <= CLASH:
        raise KernelOpError(feature, f"{what} leaves nothing past its end: the flanges do not meet at a corner")
    return kept


def corner(body: TaggedShape, feature) -> TaggedShape:
    """`body` with `feature`'s corner closed (`aicad.kits.sheet.features.Corner`): each flange's leg run on past its end toward
    the other, the bends left at their edges; `relief` a round relief at the corner."""
    from aicad.kernel.faces import bounds

    a, b = feature.a, feature.b
    ends = {}
    for f in (a, b):
        for key in ("-u", "+u"):
            got = [x for x in _faces_of_tag(body, f, "side", key) if is_planar(x)]
            if got:
                ends[(id(f), key)] = max(got, key=area)
    pairs = [(float(np.linalg.norm(_plane(ends[(id(a), ka)])[1] - _plane(ends[(id(b), kb)])[1])), ka, kb)
             for ka in ("-u", "+u") for kb in ("-u", "+u") if (id(a), ka) in ends and (id(b), kb) in ends]
    if not pairs:
        raise KernelOpError(feature, f"{a} and {b} have no ends left to run on (a corner already closed?)")
    _, ka, kb = min(pairs)
    sa, sb = ends[(id(a), ka)], ends[(id(b), kb)]
    outer = {}
    for f in (a, b):
        for role in ("outer", "inner"):
            faces = [x for x in _faces_of_tag(body, f, role) if is_planar(x)]
            if not faces:
                raise KernelOpError(feature, f"{f} has no {role} face left to run its corner to")
            outer[(id(f), role)] = _plane(max(faces, key=area))
    box = bounds(body.shape)
    size = 4 * float(np.linalg.norm(np.array(box[3:]) - np.array(box[:3]))) + 10
    n_ao, p_ao = outer[(id(a), "outer")]
    n_ai, p_ai = outer[(id(a), "inner")]
    n_bo, p_bo = outer[(id(b), "outer")]
    g = feature.gap
    if feature.kind == "overlap":
        run_a = _run_on(sa, n_bo, p_bo, -n_bo, p_bo, 0.0, size, feature, f"{a}'s leg")
        run_b = _run_on(sb, n_ai, p_ai + g * n_ai, n_ai, p_ai, g, size, feature, f"{b}'s leg",
                        f"gap={g:g}mm leaves {b}'s leg nothing to run on: {a}'s inside face is nearer its end than "
                        f"that (an overlap corner's gap is under the bend's inside radius; a gap that wide is an open "
                        f"corner: leave the Corner out, or make it a mitre)")
    else:  # mitre: each to the other's outside, cut on the plane between their outer faces
        m = n_ao - n_bo
        if float(np.linalg.norm(m)) < 1e-6:
            raise KernelOpError(feature, f"{a} and {b} are parallel: a mitre needs two flanges at an angle")
        m = _unit(m)
        p_m = _corner_line_point(n_ao, p_ao, n_bo, p_bo)
        run_a = _run_on(sa, n_bo, p_bo, m, p_m, g / 2, size, feature, f"{a}'s leg")
        run_b = _run_on(sb, n_ao, p_ao, -m, p_m, g / 2, size, feature, f"{b}'s leg")
        run_a = nd_common(run_a, _half_space(-n_bo, p_bo, size)).Shape()
        run_b = nd_common(run_b, _half_space(-n_ao, p_ao, size)).Shape()
    for run, what in ((run_a, a), (run_b, b)):
        clash = _clash(body.shape, run)
        if clash is not None:
            raise KernelOpError(feature, f"{what}'s run-on at the corner runs into the sheet: {clash[0]:.3g}mm³ about "
                                         f"{_xyz(clash[1])}; give gap= more, or swap a= and b=")
    shared = _clash(run_a, run_b)
    if shared is not None:
        raise KernelOpError(feature, f"the two run-ons meet at the corner ({shared[0]:.3g}mm³ about "
                                     f"{_xyz(shared[1])}); give gap= more")
    tag = Tag(feature, "faces")
    if feature.relief is not None:
        body = cut(body, _tagged_tool(_corner_relief(body, feature), Tag(feature, "relief")), feature)
    return fuse(body, [_tagged_tool(run_a, tag), _tagged_tool(run_b, tag)], feature)


def _corner_line_point(n1, p1, n2, p2) -> np.ndarray:
    """A point on the line where the planes (n1, p1) and (n2, p2) meet."""
    d = np.cross(n1, n2)
    a = np.array([n1, n2, d])
    rhs = np.array([float(n1 @ p1), float(n2 @ p2), float(d @ p1)])
    return np.linalg.solve(a, rhs)


def _corner_relief(body: TaggedShape, feature):
    """The round relief's cylinder: `feature.relief` across, at the point the two bends' axes pass nearest, through
    the sheet and the bends up to where the legs start."""
    from OCP.BRepAdaptor import BRepAdaptor_Surface
    from OCP.BRepPrimAPI import BRepPrimAPI_MakeCylinder
    from OCP.GeomAbs import GeomAbs_Cylinder
    from OCP.gp import gp_Ax2, gp_Dir

    axes = []
    for f in (feature.a, feature.b):
        cyl = [BRepAdaptor_Surface(x).Cylinder() for x in _faces_of_tag(body, f, "bend")
               if BRepAdaptor_Surface(x).GetType() == GeomAbs_Cylinder]
        if not cyl:
            raise KernelOpError(feature, f"{f} has no bend left for a corner relief")
        c = cyl[0]
        radii = sorted({round(x.Radius(), 6) for x in cyl})
        loc, d = c.Location(), c.Axis().Direction()
        axes.append((np.array([loc.X(), loc.Y(), loc.Z()]), np.array([d.X(), d.Y(), d.Z()]), radii))
    (o1, d1, radii), (o2, d2, _) = axes
    n = np.cross(d1, d2)
    if float(np.linalg.norm(n)) < 1e-6:
        raise KernelOpError(feature, "the two flanges' bends are parallel: no corner between them")
    n = _unit(n)
    w = o1 - o2
    b = float(d1 @ d2)
    s = (b * float(d2 @ w) - float(d1 @ w)) / (1 - b * b)
    t_ = (float(d2 @ w) - b * float(d1 @ w)) / (1 - b * b)
    p = ((o1 + s * d1) + (o2 + t_ * d2)) / 2
    r_in = radii[0]
    t = (radii[-1] - radii[0]) if len(radii) > 1 else r_in
    legs = [x for x in _faces_of_tag(body, feature.a, "inner") if is_planar(x)]
    if legs and float((np.asarray(centroid(legs[0]), float) - p) @ n) < 0:
        n = -n
    depth = r_in + t + 0.05
    start = p - depth * n
    return BRepPrimAPI_MakeCylinder(gp_Ax2(gp_Pnt(*map(float, start)), gp_Dir(*map(float, n))), feature.relief / 2,
                                    depth).Shape()


def _offsets(feature, frame) -> list:
    """`feature.at` as (u, v) on `frame`: an `xyz` resolved on the face (as `Holes`' are)."""
    from aicad.core.xyz import PartPoint
    from aicad.kernel.evaluate import uv_of

    at = feature.at if isinstance(feature.at, list) else [feature.at]
    return [uv_of(item, frame, str(feature.face), feature.path, feature) if isinstance(item, PartPoint) else item
            for item in at]


def _round_frustum(base, n, r1: float, r2: float, h: float):
    """The solid from a circle of radius `r1` at `base` to one of `r2`, `h` on along the unit `n`."""
    from OCP.BRepPrimAPI import BRepPrimAPI_MakeCone, BRepPrimAPI_MakeCylinder
    from OCP.gp import gp_Ax2, gp_Dir

    axes = gp_Ax2(gp_Pnt(*map(float, base)), gp_Dir(*map(float, n)))
    if abs(r1 - r2) < TOL:  # OCCT makes no cone of two equal circles
        return BRepPrimAPI_MakeCylinder(axes, r1, h).Shape()
    return BRepPrimAPI_MakeCone(axes, r1, r2, h).Shape()


def rounded_rect(length: float, width: float, r: float) -> list:
    """A rectangle centred on (0, 0), its corners rounded to `r` (0: sharp), as `[(from, to, on the arc or None)]`,
    counterclockwise: its sides, and its corners' arcs by a point half way round each."""
    a, b = length / 2, width / 2
    k = r * (1 - math.sqrt(0.5))
    ends = [((a, r - b), (a, b - r)), ((a - r, b), (r - a, b)), ((-a, b - r), (-a, r - b)), ((r - a, -b), (a - r, -b))]
    mids = [(a - k, b - k), (k - a, b - k), (k - a, k - b), (a - k, k - b)]
    out = []
    for i, (side, mid) in enumerate(zip(ends, mids)):
        out.append((*side, None))
        if r > 0:
            out.append((side[1], ends[(i + 1) % 4][0], mid))
    return out


def _rect_frustum(base, u, v, n, size1, size2, r: float, h: float, feature):
    """The solid from the rectangle `size1` at `base` to `size2`, `h` on along `n`, the corners of both rounded to
    `r`."""
    from OCP.BRepBuilderAPI import BRepBuilderAPI_MakeWire
    from OCP.BRepOffsetAPI import BRepOffsetAPI_ThruSections

    loft = BRepOffsetAPI_ThruSections(True, True)
    for size, dz in ((size1, 0.0), (size2, h)):
        def at(p, dz=dz):
            return gp_Pnt(*map(float, base + p[0] * u + p[1] * v + dz * n))

        wire = BRepBuilderAPI_MakeWire()
        for p, q, mid in rounded_rect(*size, r):
            wire.Add((BRepBuilderAPI_MakeEdge(at(p), at(q)) if mid is None else
                      BRepBuilderAPI_MakeEdge(GC_MakeArcOfCircle(at(p), at(mid), at(q)).Value())).Edge())
        loft.AddWire(wire.Wire())
    return _shape_or_raise(loft, feature, "the emboss's rectangular boss could not be built")


def embosses(body: TaggedShape, frame: Frame, feature) -> TaggedShape:
    """`body` with `feature`'s bosses pressed out of the face `frame` is on: each the frustum of its base (`d`, or
    `size`) to its top, its walls at `angle`, less the hollow under it, whose top and walls lie the sheet's thickness
    in from the frustum's."""
    t = _sheet_thickness(body.shape, frame, feature)
    h, height = feature.height, abs(feature.height)
    lean, sine = 1 / math.tan(math.radians(feature.angle)), math.sin(math.radians(feature.angle))
    n = np.asarray(frame.n, float)
    u, v = np.asarray(frame.u, float), np.asarray(frame.v, float)
    s = 1.0 if h > 0 else -1.0
    sizes = (feature.d, feature.d) if feature.d is not None else feature.size
    named = f"d {feature.d:g}mm" if feature.d is not None else f"size {sizes[0]:g} x {sizes[1]:g}mm"
    corner = feature.radius or 0.0

    def solid(o, z0: float, z1: float, wall: float, r: float):
        """The boss's outline moved in by `wall`, square to its walls, from `z0` to `z1` over the face at `o`."""
        inset = [z * lean + wall / sine for z in (z0, z1)]
        least = min(sizes) - 2 * max(inset)
        if least <= TOL:
            raise KernelOpError(feature, f"Embosses {named}, {height:g}mm high at {feature.angle:g}deg in {t:.3g}mm "
                                         f"sheet: its walls meet before its top")
        if 2 * r > least - TOL:
            raise KernelOpError(feature, f"Embosses {named}, {height:g}mm high at {feature.angle:g}deg: corners of "
                                         f"radius {corner:g}mm do not fit its top, {least:.3g}mm across: at most "
                                         f"{least / 2 - TOL:.3g}mm")
        base, up = o + s * z0 * n, s * n
        if feature.d is not None:
            return _round_frustum(base, up, *(feature.d / 2 - i for i in inset), z1 - z0)
        return _rect_frustum(base, u, v, up, *(tuple(x - 2 * i for x in sizes) for i in inset), r, z1 - z0, feature)

    outers, inners = [], []
    for du, dv in _offsets(feature, frame):
        o = np.asarray(frame.point(du, dv), float)
        base = o if h > 0 else o - t * n  # the face it rises from
        outers.append(solid(base, 0.0, height, 0.0, corner))
        inners.append(solid(base, -t - TOL * 20, height - t, t, max(0.0, corner - t / sine)))
    from aicad.kernel.ops import compound

    out = []
    for shape in outers:
        faces = {}
        for face in faces_of(shape):
            tag = Tag(feature, "wall")
            if is_planar(face):
                c = np.asarray(centroid(face), float)
                if abs(abs(float(np.asarray(plane_normal(face)) @ n)) - 1) < 1e-6 and abs(
                        float((c - np.asarray(frame.origin)) @ n) - (h if h > 0 else -t + h)) < 1e-3:
                    tag = Tag(feature, "top")
            faces[FaceKey(face)] = frozenset({tag})
        out.append(TaggedShape(shape, TagTable(faces)))
    body = fuse(body, out if len(out) > 1 else out[0], feature)
    tool = _tagged_tool(compound([TaggedShape(x, TagTable({})) for x in inners]).shape, Tag(feature, "wall"))
    return cut(body, tool, feature)


def collar_sizes(feature, t: float) -> tuple[float, float, float]:
    """`(D, H, d0)` of an extruded hole in sheet `t` thick: the collar's mean diameter, its height from the sheet's
    far face, and the blank's pre-pierced hole by the hole-flanging rule (`sheet_rules.pre_pierce`)."""
    big_d = feature.d + t
    big_h = feature.height + t
    return big_d, big_h, rules.pre_pierce(big_d, big_h, t, t)


def extruded_holes(body: TaggedShape, frame: Frame, feature) -> TaggedShape:
    """`body` with `feature`'s collars drawn out of the face `frame` is on: each a tube `d` inside and the sheet's
    thickness thick, from the sheet's far face to `height` over the face, its bore through."""
    from OCP.BRepPrimAPI import BRepPrimAPI_MakeCylinder
    from OCP.gp import gp_Ax2, gp_Dir

    from aicad.kernel.ops import compound

    t = _sheet_thickness(body.shape, frame, feature)
    n = np.asarray(frame.n, float)
    tubes, bores = [], []
    for du, dv in _offsets(feature, frame):
        o = np.asarray(frame.point(du, dv), float)
        base = o - (t - TOL) * n
        ax = gp_Ax2(gp_Pnt(*map(float, base)), gp_Dir(*map(float, n)))
        tubes.append(BRepPrimAPI_MakeCylinder(ax, feature.d / 2 + t, feature.height + t - TOL).Shape())
        low = o - (t + 0.1) * n
        bores.append(BRepPrimAPI_MakeCylinder(gp_Ax2(gp_Pnt(*map(float, low)), gp_Dir(*map(float, n))),
                                              feature.d / 2, feature.height + t + 0.2).Shape())
    new = [_tagged_tool(x, Tag(feature, "collar")) for x in tubes]
    body = fuse(body, new if len(new) > 1 else new[0], feature)
    tool = _tagged_tool(compound([TaggedShape(x, TagTable({})) for x in bores]).shape, Tag(feature, "wall"))
    return cut(body, tool, feature)


def pierce(body: TaggedShape, frame: Frame, feature) -> TaggedShape:
    """The blank's share of `feature`'s extruded holes (`unfold.formless`): each pre-pierced hole `d0` through the
    sheet, its wall tagged the feature's `wall`."""
    from OCP.BRepPrimAPI import BRepPrimAPI_MakeCylinder
    from OCP.gp import gp_Ax2, gp_Dir

    from aicad.kernel.ops import compound

    t = _sheet_thickness(body.shape, frame, feature)
    _, _, d0 = collar_sizes(feature, t)
    if d0 <= 0.1:
        raise KernelOpError(feature, f"ExtrudedHoles {feature.d:g}mm, {feature.height:g}mm high in {t:.3g}mm sheet "
                                     f"leaves no pre-pierced hole (d0 {d0:.3g}mm): the collar is too tall to draw")
    n = np.asarray(frame.n, float)
    holes = []
    for du, dv in _offsets(feature, frame):
        o = np.asarray(frame.point(du, dv), float)
        low = o - (t + 0.1) * n
        holes.append(BRepPrimAPI_MakeCylinder(gp_Ax2(gp_Pnt(*map(float, low)), gp_Dir(*map(float, n))), d0 / 2,
                                              t + 0.2).Shape())
    tool = _tagged_tool(compound([TaggedShape(x, TagTable({})) for x in holes]).shape, Tag(feature, "wall"))
    return cut(body, tool, feature)


def perforation(body: TaggedShape, frame: Frame, feature) -> TaggedShape:
    """`body` with `feature`'s field of holes: the sheet under its rectangle cut out and put back as one face with
    every hole an inner wire, swept through the thickness (spec 2026-10-28 §3: at scale, no boolean per hole)."""
    from OCP.BRepBuilderAPI import BRepBuilderAPI_MakeEdge as Edge
    from OCP.gp import gp_Ax2, gp_Circ, gp_Dir

    (cu, cv), = _offsets(feature, frame)
    # the window a little past the field's rectangle, so a hole whole inside it but touching its edge (a field a
    # whole number of pitches across) is not tangent to the window's side: a face whose inner wire touches its outer
    # one is no valid face (`MakeFace.Add` does not check), and the fuse of its prism no valid solid
    grow = min(0.1, (feature.pitch - feature.d) / 4)
    lu, lv = feature.size[0] / 2 + grow, feature.size[1] / 2 + grow
    corners = [(cu + su * lu, cv + sv * lv) for su, sv in ((-1, -1), (1, -1), (1, 1), (-1, 1))]
    t = None
    for u, v in [(cu, cv), *[((cu + x) / 2, (cv + y) / 2) for x, y in corners]]:
        got = _material_under(body.shape, Frame(frame.point(u, v), frame.u, frame.v, frame.n), feature)
        if t is not None and abs(got - t) > 1e-3:
            raise KernelOpError(feature, f"the sheet under {feature.face}'s perforation is not one thickness "
                                         f"({t:.3g} and {got:.3g}mm): keep its field on one flat panel")
        t = got
    n = np.asarray(frame.n, float)
    poly = BRepBuilderAPI_MakePolygon()
    for u, v in corners:
        poly.Add(gp_Pnt(*frame.point(u, v)))
    poly.Close()
    maker = BRepBuilderAPI_MakeFace(poly.Wire(), True)
    down = gp_Dir(*map(float, -n))
    for du, dv in feature.centres():
        c = gp_Circ(gp_Ax2(gp_Pnt(*frame.point(cu + du, cv + dv)), down), feature.d / 2)
        maker.Add(BRepBuilderAPI_MakeWire(Edge(c).Edge()).Wire())
    face = maker.Face()
    slab = BRepPrimAPI_MakePrism(face, gp_Vec(*map(float, -t * n))).Shape()
    window = BRepPrimAPI_MakePrism(BRepBuilderAPI_MakeFace(poly.Wire(), True).Face(),
                                   gp_Vec(*map(float, -t * n))).Shape()
    sides = {}
    for f in faces_of(slab):
        sides[FaceKey(f)] = frozenset() if is_planar(f) else frozenset({Tag(feature, "wall")})
    body = cut(body, TaggedShape(window, TagTable({FaceKey(f): frozenset() for f in faces_of(window)})), feature)
    return fuse(body, TaggedShape(slab, TagTable(sides)), feature)


def apply(feature, body: TaggedShape | None, datums: dict, roles: dict) -> TaggedShape:
    """`body` after one of the sheet kit's features (the sheet process's `features` hook): a `Flange` (a `Hem`, a
    `Jog`) bent off its edge face, `Louvres`, `Embosses`, `ExtrudedHoles` or a `Perforation` pressed into a face's
    frame, a `Corner` closed; each needs the sheet it is made on (`needs-body`)."""
    if body is None:
        what = ("" if not isinstance(feature, (Flange, Louvres)) else
                f" to {'bend' if isinstance(feature, Flange) else 'press'} "
                f"{feature.edge if isinstance(feature, Flange) else feature.face}")
        raise ModelError(f"needs an existing sheet{what}", path=feature.path, code="needs-body",
                         source=feature._source)
    if isinstance(feature, Flange):
        return flange(body, face_set(body, feature.edge, feature, roles), face_set(body, feature.toward, feature,
                                                                                    roles), feature)
    if isinstance(feature, Corner):
        return corner(body, feature)
    ops = {Louvres: louvres, Embosses: embosses, ExtrudedHoles: extruded_holes, Perforation: perforation}
    op = next((ops[cls] for cls in type(feature).__mro__ if cls in ops), None)  # a subclass as its base
    if op is None:
        raise KitError(f"the sheet kit has no operation for a {type(feature).__name__} (apply takes a Flange, Corner, "
                       f"Louvres, Embosses, ExtrudedHoles or Perforation, or a subclass of one)", path=feature.path)
    return op(body, local_frame(body, datums, feature.face, feature, roles), feature)

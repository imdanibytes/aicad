"""The sheet-metal features' geometry (`aicad.core.sheet`): a `Flange`'s bend and leg, fused to the sheet off one of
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
between the ends. Each louvre is placed by its `at` offset in the face's frame (nominal, as a `Holes`' is)."""
import math

import numpy as np
from OCP.BRep import BRep_Tool
from OCP.BRepBuilderAPI import BRepBuilderAPI_MakeEdge, BRepBuilderAPI_MakeFace, BRepBuilderAPI_MakePolygon, \
    BRepBuilderAPI_MakeWire
from OCP.BRepPrimAPI import BRepPrimAPI_MakePrism
from OCP.GC import GC_MakeArcOfCircle
from OCP.gp import gp_Pnt, gp_Vec

from aicad.kernel.faces import FaceKey, area, centroid, faces_of, is_planar, plane_normal, vertices_of, volume
from aicad.kernel.frames import Frame, face_frame
from aicad.kernel.nondestructive import nd_common
from aicad.kernel.ops import _tagged_tool, cut, fuse
from aicad.kernel.tagged import KernelOpError, TaggedShape
from aicad.refs.tags import Tag, TagTable

TOL = 1e-4  # mm: a face this near a plane lies on it
CLASH = 1e-3  # mm³: a flange sharing more volume than this with the sheet runs into it


def _unit(v) -> np.ndarray:
    v = np.asarray(v, float)
    return v / float(np.linalg.norm(v))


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
    """The straight leg past the bend: `length`, or from `height` (`t + r·(1 - cos a) + leg·sin a`)."""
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
    """A flange's inside radius: its own, else `[sheet] radius` (read when it recorded), else the thickness."""
    return feature.radius if feature.radius is not None else t


def flange(body: TaggedShape, edge, toward, feature) -> TaggedShape:
    """`body` with `feature`'s flange fused on (the module's docstring); `edge` and `toward` the faces its refs name."""
    edge_face = _one_plane(edge, feature, f"Flange edge {feature.edge}")
    toward_face = _one_plane(toward, feature, f"Flange toward {feature.toward}")
    f = EdgeFrame(edge_face, toward_face, feature)
    t = f.t
    r = radius_of(feature, t)
    leg = leg_of(feature, t, r)
    a0, a1 = f.e0 + feature.ends[0], f.e1 - feature.ends[1]
    if a1 - a0 <= TOL:
        raise KernelOpError(feature, f"Flange ends {feature.ends[0]:g}mm and {feature.ends[1]:g}mm leave no flange: "
                                     f"the edge is {f.e1 - f.e0:.3g}mm long")
    shape, roles = _flange_solid(f, t, r, leg, feature.angle, a0, a1)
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
    op = nd_common(body, shape)
    if not op.IsDone():
        return None
    common = op.Shape()
    shared = volume(common)
    if shared <= CLASH:
        return None
    from aicad.kernel.faces import bounds

    b = bounds(common)
    return shared, ((b[0] + b[3]) / 2, (b[1] + b[4]) / 2, (b[2] + b[5]) / 2)


def _section(t: float, r: float, leg: float, angle: float) -> dict:
    """The flange's section in (x along n, y along d), the bend's axis at the origin: its corner points by name."""
    s, e = math.radians(-90.0), math.radians(angle - 90.0)
    big = r + t
    tau = (-math.sin(e), math.cos(e))
    mid = (s + e) / 2

    def at(rho, phi):
        return (rho * math.cos(phi), rho * math.sin(phi))

    c, f = at(big, e), at(r, e)
    return {"A": at(r, s), "B": at(big, s), "Bm": at(big, mid), "C": c, "D": (c[0] + leg * tau[0], c[1] + leg * tau[1]),
            "E": (f[0] + leg * tau[0], f[1] + leg * tau[1]), "F": f, "Am": at(r, mid)}


def _flange_solid(f: EdgeFrame, t: float, r: float, leg: float, angle: float, a0: float, a1: float):
    """`(solid, (points, f, a0, a1, caps))`: the flange swept from `a0` to `a1` along e, the bend and the leg as two
    prisms fused (so each end is two faces: the bend's sector and the leg's strip, which a corner tab bends off), and
    the middle point of each planar face of its section by role (`root` the face on the edge, untagged) and of each
    end's two pieces (`caps`), for `_tagged`."""
    from OCP.BRepAlgoAPI import BRepAlgoAPI_Fuse

    p = _section(t, r, leg, angle)
    oy = f.d1 + r  # the axis, beyond the toward face

    def P(name, z=a0):
        x, y = p[name]
        return f.point(f.c + x, oy + y, z)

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

    bend = prism([line("A", "B"), arc("B", "Bm", "C"), line("C", "F"), arc("F", "Am", "A")])
    straight = prism([line("C", "D"), line("D", "E"), line("E", "F"), line("F", "C")])
    op = BRepAlgoAPI_Fuse(bend, straight)
    if not op.IsDone():
        raise KernelOpError("flange", "the flange's bend and leg did not join")
    mid = (a0 + a1) / 2

    def middle(*names, z=mid):
        pts = [P(n, z) for n in names]
        return tuple(sum(getattr(q, c)() for q in pts) / len(pts) for c in ("X", "Y", "Z"))

    roles = {"outer": middle("C", "D"), "inner": middle("E", "F"), "end": middle("D", "E"),
             "root": middle("A", "B")}
    caps = {"leg": middle("C", "D", "E", "F", z=0.0), "bend": middle("A", "B", "Bm", "Am", z=0.0)}
    return op.Shape(), (roles, f, a0, a1, caps)


def _tagged(shape, feature, found) -> TaggedShape:
    """The flange's solid with its faces tagged (`Flange`'s roles) and the planar ones' nominal frames."""
    roles, f, a0, a1, caps = found
    faces, frames = {}, {}
    for face in faces_of(shape):
        key = FaceKey(face)
        tag = None
        if not is_planar(face):
            tag = Tag(feature, "bend")
        else:
            n = np.asarray(plane_normal(face), float)
            c = np.asarray(centroid(face), float)
            if abs(abs(float(n @ f.e)) - 1) < 1e-6:  # an end: the leg's strip is its side, the bend's sector its bend
                at_end = float(c @ f.e)
                flat = c - at_end * f.e
                near = min(caps, key=lambda k: float(np.linalg.norm(flat - _off_e(caps[k], f))))
                tag = (Tag(feature, "side", key="-u" if abs(at_end - a0) < abs(at_end - a1) else "+u")
                       if near == "leg" else Tag(feature, "bend"))
            else:
                near = min(roles, key=lambda role: float(np.linalg.norm(c - np.asarray(roles[role]))))
                if near != "root":
                    tag = Tag(feature, near)
        faces[key] = frozenset() if tag is None else frozenset({tag})
        if tag is not None and tag.role != "bend" and is_planar(face):
            frames[tag] = face_frame(face)
    return TaggedShape(shape, TagTable(faces), frames)


def _off_e(point, f: EdgeFrame) -> np.ndarray:
    """`point` with its part along the edge taken out."""
    p = np.asarray(point, float)
    return p - float(p @ f.e) * f.e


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
    for u, v in [*feature.at, (0.0, 0.0)]:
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
    op = nd_common(body_shape, cyl)
    if not op.IsDone():
        raise KernelOpError(feature, "could not read the sheet's thickness under the louvres' face")
    from aicad.kernel.faces import solids_of

    pieces = solids_of(op.Shape())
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
    for u, v in feature.at:
        loc = _louvre_frame(frame, feature.opening, u, v)
        outer = _prism(loc, [(-w / 2, 0), (w / 2, 0), (w / 2, h)], -length / 2, length / 2)
        inner = _prism(loc, [(-w / 2 + slip, -TOL), (w / 2 + TOL, -TOL), (w / 2 + TOL, h - lift)],
                       -length / 2 + t, length / 2 - t)
        from aicad.kernel.nondestructive import nd_cut

        hood = nd_cut(outer, inner)
        hoods.append(hood.Shape())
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

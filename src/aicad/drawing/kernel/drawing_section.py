"""Sections (M9 spec §3, ISO 128-40, ISO 128-50): a made part's shop-frame body cut on an axis plane, the side toward
the viewer taken away (a half-space box, as `render`'s section cuts: `render._half_space`), the rest projected with
no hidden lines, and the cut faces (the result's planar faces lying in the plane, within 1e-6mm) hatched, their
outer and inner wires projected as the hatch's loops. Kernel.

- `to_shop(sec, frame)`: a `Section` as given (its plane and offset in the part's own axes and coordinates, as the
  model reads them: `drawing()`'s and `--section`'s) turned into the shop frame, its view name lower-cased; the given
  plane kept in `own` so that refusals name both (`part x = 30mm (shop y = 70mm)`). One already turned is returned as
  it is.
- `section_axes(plane, parent)`: how a section on `plane` (`x`, `y`, `z`) is seen from its parent view: looking -X,
  +Y or -Z (the `right`, `front` and `top` views' directions), turned as ISO 5456-2 turns a view about its parent's
  edge (so it can sit in projection with it), the side of the parent it is seen from, and the cut line's 2D trace and
  viewing direction on the parent. A plane the parent sees face on is refused (`bad-drawing-args`).
- `section(shape, sec, ...)`: the `SectionView`: the view (`A–A`, its hatches at `angle`), the parent's `CutMark`
  and the side. A plane that misses the body is refused, naming the body's extent. The cut is of a copy
  (`BRepBuilderAPI_Copy`): the body is never cut in place, nor its sub-shapes, which a pattern's instances share.
- `section_annotations(sites, axes, plane, at, direction)`: the holes' centre lines in the section. A hole the plane
  runs along its axis (within 1e-6mm) draws its axis and its thread sectioned (ISO 6410-1: thin major lines, a wide
  end line); one the plane runs along off its axis draws only its thread's lines, at the chord the plane cuts from
  the major diameter (never full width inside the hatch), and nothing when the plane misses the thread. A hole the
  plane cuts across (seen end on, the plane within its depth) draws its centre cross and, within the thread's
  length, its thread circle, visible (the cut opens it). The others lie behind the cut face or were taken away, and
  a section draws no hidden lines."""
import math
from dataclasses import dataclass, replace

import numpy as np
from OCP.BRepAdaptor import BRepAdaptor_Curve, BRepAdaptor_Surface
from OCP.BRepAlgoAPI import BRepAlgoAPI_Cut
from OCP.BRepBuilderAPI import BRepBuilderAPI_Copy
from OCP.BRepTools import BRepTools, BRepTools_WireExplorer
from OCP.GCPnts import GCPnts_QuasiUniformDeflection
from OCP.GeomAbs import GeomAbs_Circle, GeomAbs_Plane
from OCP.TopAbs import TopAbs_FACE, TopAbs_REVERSED, TopAbs_WIRE
from OCP.TopExp import TopExp_Explorer
from OCP.TopoDS import TopoDS

from aicad.drawing.decl import PLANES, Section, mm, refused
from aicad.drawing.model import Hatch, View2D, canonical
from aicad.drawing.sheet import CutMark
from aicad.errors import AicadError
from aicad.drawing.kernel.drawing_views import (
    DEFLECTION,
    VIEWS,
    project,
    site_lines,
    to_view,
    view_axes,
)

LOOK = {"x": (-1.0, 0.0, 0.0), "y": (0.0, 1.0, 0.0), "z": (0.0, 0.0, -1.0)}  # the right, front and top directions
PITCH = 3.0  # mm on the sheet (ISO 128-50)
IN_PLANE = 1e-6


@dataclass(frozen=True)
class SectionView:
    """A section: its `view` (named and labelled `A–A`, hatched), its `direction` and `up` (as `VIEWS` gives a
    view's), the side of its parent it is seen from (`sheet.SEEN`), and its `mark` on the parent."""

    view: View2D
    direction: tuple
    up: tuple
    seen: str
    mark: CutMark


def section_axes(plane: str, parent: str) -> tuple:
    """`(direction, up, seen, along, look, normal)` of a section on `plane` drawn from the view `parent`: the
    section's own direction and up, the side of the parent it is seen from, and on the parent (2D, unit) the cut
    line's direction, the viewing direction, and the plane's normal (where the trace lies: `at` times it)."""
    if plane not in PLANES:
        raise refused(f"a section's plane is one of {', '.join(PLANES)} (a shop-frame axis plane), got {plane!r}")
    if parent not in VIEWS:
        raise refused(f"a section's view is one of {', '.join(VIEWS)}, got {parent!r}")
    e = np.eye(3)[PLANES.index(plane)]
    pdir, pup = VIEWS[parent]
    r, u, n = view_axes(pdir, pup)
    if abs(float(e @ n)) > 1e-9:
        edge_on = [v for v, (d, _) in VIEWS.items() if v != "iso" and abs(float(e @ np.asarray(d, float))) < 1e-9]
        raise refused(f"a section on plane {plane} cannot be drawn from {parent}, which sees the plane face on: its "
                      f"cut line shows only in a view that sees it edge on ({', '.join(edge_on)})")
    d = np.asarray(LOOK[plane])
    dr, du = float(d @ r), float(d @ u)
    if abs(dr) > 0.5:
        seen, up = ("right" if dr < 0 else "left"), tuple(float(c) for c in pup)
    else:
        seen = "above" if du < 0 else "below"  # turned about the parent's edge: its right stays the parent's
        up = tuple(float(c) * (1.0 if du < 0 else -1.0) + 0.0 for c in pdir)
    er, eu = float(e @ r), float(e @ u)
    return tuple(float(c) for c in d), up, seen, (-eu, er), (dr, du), (er, eu)


def _bounds(shape) -> tuple:
    from aicad.kernel.explain import bounds

    return bounds(shape)


def _wire_points(wire, face, axes) -> tuple:
    """A wire's points in order (each edge sampled at `DEFLECTION`, a circle evenly), in the view's 2D axes."""
    pts = []
    ex = BRepTools_WireExplorer(TopoDS.Wire(wire), face)
    while ex.More():
        edge = ex.Current()
        c = BRepAdaptor_Curve(edge)
        t0, t1 = c.FirstParameter(), c.LastParameter()
        if c.GetType() == GeomAbs_Circle:
            r = c.Circle().Radius()
            step = 2 * math.acos(max(-1.0, 1 - DEFLECTION / r)) if r > DEFLECTION else math.pi / 4
            n = max(8, math.ceil((t1 - t0) / step))
            ts = [t0 + (t1 - t0) * k / n for k in range(n + 1)]
            q = [c.Value(t) for t in ts]
        else:
            got = GCPnts_QuasiUniformDeflection(c, DEFLECTION)
            q = [got.Value(k) for k in range(1, got.NbPoints() + 1)] if got.IsDone() else [c.Value(t0), c.Value(t1)]
        q = [to_view((p.X(), p.Y(), p.Z()), axes) for p in q]
        if edge.Orientation() == TopAbs_REVERSED:
            q.reverse()
        if pts and math.dist(pts[-1], q[0]) < 1e-9:
            q = q[1:]
        pts += q
        ex.Next()
    if pts and math.dist(pts[0], pts[-1]) > 1e-9:
        pts.append(pts[0])
    return tuple(pts)


def cut_faces(shape, axis: int, at: float) -> list:
    """The planar faces of `shape` lying in the plane `axis` = `at` (within `IN_PLANE`)."""
    out = []
    ex = TopExp_Explorer(shape, TopAbs_FACE)
    while ex.More():
        f = TopoDS.Face(ex.Current())
        ex.Next()
        if BRepAdaptor_Surface(f).GetType() != GeomAbs_Plane:
            continue
        b = _bounds(f)
        if b[axis + 3] - b[axis] < IN_PLANE and abs(b[axis] - at) < IN_PLANE:
            out.append(f)
    return out


def hatches(faces, axes, angle: float, pitch: float = PITCH) -> list:
    """Each face's `Hatch`: its outer wire, then its inner ones, projected."""
    out = []
    for f in faces:
        outer = BRepTools.OuterWire_s(f)
        loops = [_wire_points(outer, f, axes)]
        ex = TopExp_Explorer(f, TopAbs_WIRE)
        while ex.More():
            w = ex.Current()
            ex.Next()
            if not w.IsSame(outer):
                loops.append(_wire_points(w, f, axes))
        out.append(Hatch(tuple(loop for loop in loops if len(loop) >= 4), angle, pitch))
    return out


def to_shop(sec: Section, frame) -> Section:
    """`sec` in `frame`, the shop frame (the module docstring); refused (`bad-drawing-args`) for a plane that is no
    axis or an offset that is no finite length."""
    if not isinstance(sec, Section) or sec.own is not None:
        return sec
    if sec.plane not in PLANES:
        raise refused(f"section {sec.label}: its plane is one of {', '.join(PLANES)} (the part's own axes), got "
                      f"{sec.plane!r}")
    try:
        at = mm(sec.at)
    except (TypeError, ValueError):
        at = math.nan
    if not math.isfinite(at):
        raise refused(f"section {sec.label}: its at= is a length (mm, in the part's own coordinates), got {sec.at!r}")
    j = PLANES.index(sec.plane)
    rot = np.array(frame.rotation, float)
    i = int(np.argmax(np.abs(rot[:, j])))
    sign = 1.0 if rot[i, j] > 0 else -1.0
    shift = float(frame.shift[i])
    view = sec.view.strip().lower() if isinstance(sec.view, str) else sec.view
    return replace(sec, plane=PLANES[i], at=sign * at + shift + 0.0, view=view, own=(sec.plane, at, sign, shift))


def own_text(sec: Section, at: float | None = None) -> str:
    """`sec`'s plane as the user gave it and in the shop frame (`part x = 30mm (shop y = 70mm)`), or the shop frame's
    alone for a section given in it; `at` another shop offset on that axis to name the same way."""
    shop_at = mm(sec.at) if at is None else at
    if sec.own is None:
        return f"{sec.plane} = {shop_at:g}mm"
    plane, _, sign, shift = sec.own
    return f"part {plane} = {(shop_at - shift) * sign + 0.0:g}mm (shop {sec.plane} = {shop_at:g}mm)"


def section(shape, sec: Section, *, angle: float = 45.0, path: str | None = None) -> SectionView:
    """`sec` of `shape` (in its shop frame; `sec` turned into it by `to_shop`, or given in it): the module
    docstring's `SectionView`."""
    from aicad.kernel.render_scene import _half_space

    try:
        direction, up, seen, along, look, normal = section_axes(sec.plane, sec.view)
    except AicadError as err:
        if sec.own is None:
            raise
        raise refused(f"section {sec.label} on plane {own_text(sec)}: {err.message}", path) from None
    k = PLANES.index(sec.plane)
    at = mm(sec.at)
    box = _bounds(shape)
    if not box[k] + IN_PLANE < at < box[k + 3] - IN_PLANE:
        if sec.own is None:
            span = f"{sec.plane} {box[k]:g} to {box[k + 3]:g}mm (shop frame)"
        else:
            plane, _, sign, shift = sec.own
            lo, hi = sorted(((box[k] - shift) * sign + 0.0, (box[k + 3] - shift) * sign + 0.0))
            span = f"part {plane} {lo:g} to {hi:g}mm (shop {sec.plane} {box[k]:g} to {box[k + 3]:g}mm)"
        raise refused(f"section {sec.label}: plane {own_text(sec)} misses the body, which spans {span}", path)
    half = _half_space(k, at, direction[k] > 0, box)
    # a copy first: a boolean may touch its arguments' sub-shapes (their tolerances), and pattern instances share them
    op = BRepAlgoAPI_Cut(BRepBuilderAPI_Copy(shape, True, False).Shape(), half)
    if not op.IsDone():
        raise refused(f"section {sec.label}: OpenCascade could not cut the body at {own_text(sec)}", path)
    cut = op.Shape()
    label = f"{sec.label}–{sec.label}"
    view = project(cut, direction, up, hidden=False, name=sec.label, label=label)
    axes = view_axes(direction, up)
    view = view.with_prims(hatches(cut_faces(cut, k, at), axes, angle))
    mark = CutMark(sec.label, (normal[0] * at, normal[1] * at), along, look)
    return SectionView(view, direction, up, seen, mark)


def section_annotations(sites, axes, plane: str, at: float, direction) -> list:
    """The holes' centre lines and threads in a section (the module docstring's rule), canonical."""
    k = PLANES.index(plane)
    out = []
    for s in sites:
        if abs(s.axis[k]) < 1e-6:  # side on: the plane runs along the hole
            off = abs(s.mouth[k] - at)
            if off < IN_PLANE:
                out += site_lines(s, axes, hidden=False, sectioned=True)
            elif s.thread is not None and off < s.thread[0]:  # off the axis: the thread at the cut's chord
                chord = replace(s, thread=(math.sqrt(s.thread[0] ** 2 - off ** 2), s.thread[1]))
                out += site_lines(chord, axes, hidden=False, sectioned=True, axis_line=False)
        elif abs(abs(s.axis[k]) - 1) < 1e-6:  # end on: cut across where the plane is within its depth
            depth = (at - s.mouth[k]) * s.axis[k]
            if IN_PLANE < depth < s.length - IN_PLANE:
                threaded = s.thread is not None and depth < s.thread[1] - IN_PLANE
                out += site_lines(s if threaded else replace(s, thread=None), axes, hidden=False, sectioned=True)
    return list(canonical(out))

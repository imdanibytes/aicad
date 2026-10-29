"""Lettering (the drill housing, 2026-10-27; the tire's open gap): `Extrude(Sketch.text(...), ...)`.

A text sketch is one face per glyph (OCCT's font builder through build123d's `Text`, in DejaVu from matplotlib's
fonts, so a build reads the same on every machine), laid in the sketch frame's (u, v) plane, centred on its origin and
reading along +u. Each glyph is swept as its own prism and the prisms join the body (or leave it) in one boolean.
Tags: every glyph's sketch face `start`, its far face `end`, every other face `side` (a glyph's edges have no keys).

A glyph is tapered (drafted letters for a mould, freeform round two, 2026-10-28) by aicad's own offset of its
outline (`inset_wire`), since OCCT's draft sweep (`BRepOffsetAPI_MakeDraft`) raises `Standard_OutOfRange` on some font
outlines (DejaVu's "C") and its 2D offset fails on others ("S", "D"), OCCT-200: each edge's points are moved along the
outline's inward normal (the material's side), each corner's two ends meet at the mitre of the two moved tangents,
each edge is refitted through its moved points at its own parameters (a line stays a line), and the glyph's prism is
the glyph face, the inset face moved `length` along the sweep, and the ruled face from each edge to its inset one,
sewn (`_drafted_glyph`). A stroke too thin for the inset (its inset face no longer valid) is refused, naming the
glyph."""
import importlib.util
import os
from collections.abc import Hashable
from functools import lru_cache

import numpy as np
from OCP.BRepAdaptor import BRepAdaptor_Curve
from OCP.BRepBuilderAPI import (
    BRepBuilderAPI_MakeEdge,
    BRepBuilderAPI_MakeFace,
    BRepBuilderAPI_MakeWire,
    BRepBuilderAPI_Sewing,
    BRepBuilderAPI_Transform,
)
from OCP.BRepFill import BRepFill
from OCP.BRepPrimAPI import BRepPrimAPI_MakePrism
from OCP.BRepTools import BRepTools, BRepTools_WireExplorer
from OCP.BRep import BRep_Tool
from OCP.GCPnts import GCPnts_AbscissaPoint
from OCP.Geom import Geom_TrimmedCurve
from OCP.GeomConvert import GeomConvert
from OCP.gp import gp_Ax3, gp_Dir, gp_Pln, gp_Pnt, gp_Trsf, gp_Vec
from OCP.ShapeFix import ShapeFix_Solid
from OCP.TopAbs import TopAbs_REVERSED, TopAbs_SHELL, TopAbs_WIRE
from OCP.TopExp import TopExp_Explorer
from OCP.TopoDS import TopoDS

from aicad.kernel.faces import FaceKey, area, edges_of, faces_of, is_valid, plane_normal, volume
from aicad.kernel.frames import Frame
from aicad.kernel.tagged import KernelOpError, TaggedShape
from aicad.refs.tags import Tag, TagTable

FONT_FILES = {"sans-bold": "DejaVuSans-Bold.ttf", "sans": "DejaVuSans.ttf", "serif": "DejaVuSerif.ttf",
              "mono": "DejaVuSansMono.ttf"}


def font_path(font: str) -> str:
    """The .ttf file of a `Sketch.text` font: matplotlib's copy of DejaVu (a dependency of sectionproperties)."""
    spec = importlib.util.find_spec("matplotlib")
    if spec is None or not spec.submodule_search_locations:
        raise KernelOpError("lettering", "lettering needs matplotlib's fonts (DejaVu), and matplotlib is not installed")
    path = os.path.join(list(spec.submodule_search_locations)[0], "mpl-data", "fonts", "ttf", FONT_FILES[font])
    if not os.path.exists(path):
        raise KernelOpError("lettering", f"lettering's font {path} is missing")
    return path


@lru_cache(maxsize=64)
def _glyphs_xy(text: str, size: float, font: str) -> tuple:
    """The glyph faces of `text` in the XY plane, centred on the origin, reading along +x."""
    from build123d import (
        Align,
        Text,
    )

    made = Text(text, size, font_path=font_path(font), align=(Align.CENTER, Align.CENTER))
    return tuple(f.wrapped for f in made.faces())


def glyph_faces(text: str, size: float, font: str, frame: Frame) -> list:
    """The glyph faces of `text` laid in `frame`'s (u, v) plane, centred on its origin, reading along +u."""
    trsf = gp_Trsf()
    trsf.SetTransformation(frame.ax3(), gp_Ax3())
    return [TopoDS.Face(BRepBuilderAPI_Transform(f, trsf, True).Shape()) for f in _glyphs_xy(text, size, font)]


def glyph_prism(feature: Hashable, face, frame: Frame, length: float, taper: float, direction: int,
                index: int | None, head: str) -> TaggedShape:
    """One glyph swept `length` along `direction`·n, tagged start / end / side (the module's docstring); a `taper`
    insets its far end by `length·tan(taper)` (`_drafted_glyph`)."""
    n = tuple(direction * c for c in frame.n)
    start, end, side = (Tag(feature, r, index=index) for r in ("start", "end", "side"))
    if not taper:
        op = BRepPrimAPI_MakePrism(face, gp_Vec(*(length * c for c in n)))
        op.Build()
        shape = op.Shape()
        first, last = FaceKey(TopoDS.Face(op.FirstShape())), FaceKey(TopoDS.Face(op.LastShape()))
        table = {FaceKey(f): frozenset({start if FaceKey(f) == first else end if FaceKey(f) == last else side})
                 for f in faces_of(shape)}
        return TaggedShape(shape, TagTable(table))
    import math  # noqa: PLC0415

    return _drafted_glyph(feature, face, frame, length, length * math.tan(math.radians(taper)), n,
                          (start, end, side), head)


REFINE = 4  # each span of a curved edge cut in this many before its control polygon is offset
CUSP = 0.05  # 1 + cos of the turn at a corner below which its mitre runs away (a cusp): refused


def _poles(edge) -> tuple:
    """`edge`'s curve as a B-spline over its range, in the wire's direction (reversed for a reversed edge): the curve
    and its poles (numpy)."""
    c = BRepAdaptor_Curve(edge)
    curve = GeomConvert.CurveToBSplineCurve_s(Geom_TrimmedCurve(BRep_Tool.Curve_s(edge, 0.0, 1.0),
                                                                c.FirstParameter(), c.LastParameter()))
    if curve.Degree() > 1:  # a finer control polygon lies closer to the curve: its offset closer to the true one
        knots = [curve.Knot(i) for i in range(1, curve.NbKnots() + 1)]
        for a, b in zip(knots, knots[1:]):
            for k in range(1, REFINE):
                curve.InsertKnot(a + (b - a) * k / REFINE)
    if edge.Orientation() == TopAbs_REVERSED:
        curve.Reverse()
    poles = [np.array((curve.Pole(i).X(), curve.Pole(i).Y(), curve.Pole(i).Z())) for i in range(1, curve.NbPoles() + 1)]
    return curve, poles


def _legs(poles) -> list:
    """The unit directions of a control polygon's legs, None for a leg of no length."""
    out = []
    for a, b in zip(poles, poles[1:]):
        d = b - a
        size = float(np.linalg.norm(d))
        out.append(d / size if size > 1e-12 else None)
    return out


def _mitre(n, t1, t2, d: float) -> np.ndarray:
    m1, m2 = np.cross(n, t1), np.cross(n, t2)
    turn = 1.0 + float(np.dot(m1, m2))
    if turn < CUSP:
        raise ValueError("a cusp in its outline")  # builtin-ok: _drafted_glyph names the glyph
    return d * (m1 + m2) / turn


def inset_wire(wire, face, normal, d: float, shift) -> list:
    """The edges of `wire` (of glyph `face`, whose own normal is `normal`), each moved `d` into the face, then
    translated by `shift`: one edge per edge, in the wire's order. Each edge's control polygon is offset leg by leg
    and its poles put where neighbouring offset legs meet (Tiller and Hanson's offset), its ends at the mitre with
    the next edge's: the same degree and knots, a line still a line, exact for straight legs and within d times the
    polygon's turn of the true offset elsewhere (micrometres for a mould's draft)."""
    n = np.asarray(normal, float)
    explorer = BRepTools_WireExplorer(wire, face)
    runs = []
    while explorer.More():
        edge = explorer.Current()
        curve, poles = _poles(edge)
        explorer.Next()
        legs = [t for t in _legs(poles) if t is not None]
        if not legs:
            continue  # an edge of no length
        runs.append((curve, poles, _legs(poles), legs[0], legs[-1], edge.Orientation() == TopAbs_REVERSED))
    edges = []
    for i, (curve, poles, legs, first, last, reversed_) in enumerate(runs):
        before, after = runs[i - 1][4], runs[(i + 1) % len(runs)][3]
        moved = [poles[0] + _mitre(n, before, first, d)]
        for k in range(1, len(poles) - 1):
            t1 = next((t for t in reversed(legs[:k]) if t is not None), first)
            t2 = next((t for t in legs[k:] if t is not None), last)
            moved.append(poles[k] + _mitre(n, t1, t2, d))
        moved.append(poles[-1] + _mitre(n, last, after, d))
        out = curve.Copy()
        for k, p in enumerate(moved, start=1):
            out.SetPole(k, gp_Pnt(*(p + shift)))
        if reversed_:  # back to the original's own direction, its edge reversed as the original is
            out.Reverse()
            edges.append(TopoDS.Edge(BRepBuilderAPI_MakeEdge(out).Edge().Reversed()))
        else:
            edges.append(BRepBuilderAPI_MakeEdge(out).Edge())
    return edges


def _drafted_glyph(feature: Hashable, face, frame: Frame, length: float, d: float, n: tuple, tags: tuple,
                   head: str) -> TaggedShape:
    """One glyph swept `length` along `n`, its sides drafted inward by `d` at the far end (the module's
    docstring)."""
    start, end, side = tags
    normal = np.array(plane_normal(face), float)  # the glyph face's own, its outline running round it
    shift = np.array(n, float) * length
    outer = BRepTools.OuterWire_s(face)
    wires = [outer] + [w for w in _wires(face) if not w.IsSame(outer)]
    sides, tops = [], []
    try:
        for wire in wires:
            walk = BRepTools_WireExplorer(wire, face)
            originals = []
            while walk.More():
                originals.append(walk.Current())
                walk.Next()
            inset = inset_wire(wire, face, normal, d, shift)
            maker = BRepBuilderAPI_MakeWire()
            for edge in inset:
                maker.Add(edge)
            if not maker.IsDone():
                raise ValueError("its inset outline does not close")  # builtin-ok: named below
            tops.append(maker.Wire())
            originals = [e for e in originals if any(t is not None for t in _legs(_poles(e)[1]))]
            for a, b in zip(originals, inset):  # both run their curves the same way: the rulings pair their points
                sides.append(BRepFill.Face_s(a, b))
    except ValueError as err:
        raise KernelOpError(feature, f"{head}: a glyph cannot be drafted: {err}") from None
    far = gp_Pnt(*(o + c for o, c in zip(frame.origin, shift)))
    cap = BRepBuilderAPI_MakeFace(gp_Pln(far, gp_Dir(*frame.n)), tops[0], True)
    for wire in tops[1:]:
        cap.Add(wire)
    if not cap.IsDone() or not is_valid(cap.Face()):
        raise KernelOpError(feature, f"{head}: a glyph's stroke is too thin for a {abs(d):.3g}mm inset (its drafted "
                                     "top is not a valid face): a smaller taper, or larger text")
    top = cap.Face()
    # an inset past a stroke's middle folds over itself, yet can still make a valid face: its area tells (Steiner's
    # A - P·d, to first order)
    base_area, rim = area(face), sum(GCPnts_AbscissaPoint.Length_s(BRepAdaptor_Curve(e)) for e in edges_of(face))
    expected = base_area - rim * d
    if expected < 0.25 * base_area or abs(area(top) - expected) > 0.1 * base_area:
        raise KernelOpError(feature, f"{head}: a glyph's stroke is too thin for a {abs(d):.3g}mm inset (its drafted "
                                     "top folds over itself): a smaller taper, or larger text")
    sewing = BRepBuilderAPI_Sewing(1e-6)
    for f in [face, top, *sides]:
        sewing.Add(f)
    sewing.Perform()
    shells = []
    explorer = TopExp_Explorer(sewing.SewedShape(), TopAbs_SHELL)
    while explorer.More():
        shells.append(TopoDS.Shell(explorer.Current()))
        explorer.Next()
    if len(shells) != 1 or sewing.NbFreeEdges():
        raise KernelOpError(feature, f"{head}: a drafted glyph's faces did not close ({sewing.NbFreeEdges()} free "
                                     "edges)")
    solid = ShapeFix_Solid().SolidFromShell(shells[0])
    if not is_valid(solid) or volume(solid) <= 0:
        raise KernelOpError(feature, f"{head}: a glyph's stroke is too thin for a {abs(d):.3g}mm inset (the drafted "
                                     "glyph is not a valid solid): a smaller taper, or larger text")

    def image(f):
        return sewing.Modified(f) if sewing.IsModified(f) else f

    first, last = FaceKey(image(face)), FaceKey(image(top))
    table = {FaceKey(f): frozenset({start if FaceKey(f) == first else end if FaceKey(f) == last else side})
             for f in faces_of(solid)}
    return TaggedShape(solid, TagTable(table))


def _wires(face) -> list:
    out = []
    explorer = TopExp_Explorer(face, TopAbs_WIRE)
    while explorer.More():
        out.append(TopoDS.Wire(explorer.Current()))
        explorer.Next()
    return out

"""A `Skin`'s solid (`aicad.core.freeform`): each ring one closed periodic B-spline through its points
(`GeomAPI_Interpolate`) at parameters every ring shares (`params`, OCCT-350), a tip one vertex, skinned in order by
`BRepOffsetAPI_ThruSections` (smooth, not ruled) with the rings' seams as given (`CheckCompatibility(False)`: the
constructors line ring k's point i over ring k+1's).

Faces: `start` and `end` (`FirstShape`, `LastShape`: the flat caps, absent at a tip) and `side`, every face the
rings' edges generate.

A skin with a `wall` (`Skin(..., wall=, open=)`) is built hollow in one go, with no boolean: the outer skin's faces
(less an open end's cap), the inner skin's (`inner`: its side and its caps, through the inset rings), and at each
open end the flat `rim` between the two end rings, sewn into one shell and closed into a solid. A cut of the inner
skin from the outer one gives the same solid, slower (161s on the vase before OCCT-350's fix), and OCCT's own offset
(`Shell`) cannot offset a skin's capped edge (OCCT-160).

Refused after building: an invalid solid or one of no volume (`feature-failed`)."""
import math
from collections.abc import Hashable

import numpy as np
from OCP.BRep import BRep_Tool
from OCP.BRepBuilderAPI import (
    BRepBuilderAPI_MakeEdge, BRepBuilderAPI_MakeFace, BRepBuilderAPI_MakeSolid, BRepBuilderAPI_MakeVertex,
    BRepBuilderAPI_MakeWire, BRepBuilderAPI_Sewing,
)
from OCP.BRepOffsetAPI import BRepOffsetAPI_ThruSections
from OCP.GeomAPI import GeomAPI_Interpolate
from OCP.GeomConvert import GeomConvert
from OCP.ShapeFix import ShapeFix_Solid
from OCP.TopAbs import TopAbs_SHELL
from OCP.TopExp import TopExp_Explorer
from OCP.TopoDS import TopoDS
from OCP.collections import HArray1_double, HArray1_gp_Pnt
from OCP.gp import gp_Pnt
from scipy.interpolate import make_interp_spline

from aicad.kernel.common import bspline_surface, xyz_array
from aicad.kernel.embedded import require_apart
from aicad.kernel.faces import FaceKey, faces_of
from aicad.kernel.op_guards import _kernel_errors, _shape_or_raise
from aicad.kernel.sweeps import _Names
from aicad.kernel.tagged import KernelOpError, TaggedShape
from aicad.refs.tags import Tag

_TOL = 1e-7  # GeomAPI_Interpolate's confusion distance (as `kernel.sketch`'s)
SEW_TOL = 1e-4  # mm: the rim's edges and the skins' end edges are one curve each, built twice


def params(rings: tuple) -> list[float]:
    """The parameters, 0 to 1 round a ring and back to its first point, at which every ring of a skin is
    interpolated: point i's chord-length fraction averaged over the rings (a tip has none). Each ring interpolated
    at its own chord lengths had its own knots, and ThruSections makes the rings compatible by taking all of them:
    33 rings of 48 points gave a surface of 1331 poles round, where these shared ones give 48, and a boolean or a
    volume on it ran 10 to 100 times longer."""
    full = [r for r in rings if len(r) > 1]
    n = len(full[0])
    total = [0.0] * (n + 1)
    for ring in full:
        steps = [math.dist(ring[i], ring[(i + 1) % n]) for i in range(n)]
        length = sum(steps)
        at = 0.0
        for i in range(n):
            total[i + 1] += (at + steps[i]) / length if i < n - 1 else 1.0
            at += steps[i]
    return [t / len(full) for t in total]


def ring_edge(points, at: list[float] | None = None):
    """The closed periodic B-spline edge through `points` (mm), at the parameters `at` (`params`: one more than
    the points, 0 to 1), else at its own chord lengths."""
    arr = HArray1_gp_Pnt(1, len(points))
    for i, p in enumerate(points):
        arr.SetValue(i + 1, gp_Pnt(*p))
    if at is None:
        curve = GeomAPI_Interpolate(arr, True, _TOL)
    else:
        par = HArray1_double(1, len(at))
        for i, t in enumerate(at):
            par.SetValue(i + 1, t)
        curve = GeomAPI_Interpolate(arr, par, True, _TOL)
    curve.Perform()
    if not curve.IsDone():
        raise ValueError("no periodic spline through its points")  # builtin-ok: _thru rewords it
    return BRepBuilderAPI_MakeEdge(curve.Curve()).Edge()


def _thru(feature, head: str, rings: tuple, what: str):
    """`(op, at)`: the ThruSections solid through `rings` and the parameters its rings share (`params`)."""
    op = BRepOffsetAPI_ThruSections(True, False)
    op.CheckCompatibility(False)
    at = params(rings)
    for i, ring in enumerate(rings):
        if len(ring) == 1:
            op.AddVertex(BRepBuilderAPI_MakeVertex(gp_Pnt(*ring[0])).Vertex())
            continue
        try:
            edge = ring_edge(ring, at)
        except ValueError as err:
            raise KernelOpError(feature, f"{head}: {what}ring {i}: {err}") from None
        op.AddWire(BRepBuilderAPI_MakeWire(edge).Wire())
    op.Build()
    if not op.IsDone():
        raise KernelOpError(feature, f"{head}: OCCT could not skin the {what}rings")
    return op, at


def _caps(op, rings) -> tuple:
    """The start and end cap faces of a ThruSections (None at a tip)."""
    return (None if len(rings[0]) == 1 else TopoDS.Face(op.FirstShape()),
            None if len(rings[-1]) == 1 else TopoDS.Face(op.LastShape()))


def skin(feature: Hashable, rings: tuple, inner: tuple | None = None, open: str | None = None,
         run: tuple[int, int] | None = None) -> TaggedShape:
    head = "skin failed"
    with _kernel_errors(feature, head):
        if run is not None:
            return _run_of(feature, head, rings, *run)
        op, at = _thru(feature, head, rings, "")
        caps = _caps(op, rings)
        if inner is None:
            shape = _shape_or_raise(op, feature, head, build=False)  # one valid solid of positive volume
            require_apart(shape, feature, head)
            names = _Names(feature, head, "skin")
            for face, role in zip(caps, ("start", "end")):
                if face is not None:
                    names.name(face, Tag(feature, role))
            capped = {FaceKey(f) for f in caps if f is not None}
            for face in faces_of(shape):
                if FaceKey(face) not in capped:
                    names.name(face, Tag(feature, "side"))
            return names.tagged(shape)
        return _hollow(feature, head, op, at, caps, rings, inner, open)


def _run_of(feature, head: str, rings: tuple, first: int, last: int) -> TaggedShape:
    """The solid between rings `first` and `last` of the one surface through all of `rings`: each ring's spline as
    `ring_edge` makes it (they share their knots), their poles carried along by a cubic spline at the rings' mean
    chord lengths, and that surface cut at the two rings."""
    curves = []
    for i, ring in enumerate(rings):
        try:
            curve = BRep_Tool.Curve_s(ring_edge(ring, params(rings)), 0.0, 1.0)
        except ValueError as err:
            raise KernelOpError(feature, f"{head}: ring {i}: {err}") from None
        curve = GeomConvert.CurveToBSplineCurve_s(curve)
        curve.SetNotPeriodic()
        curves.append(curve)
    poles = np.array([[xyz_array(c.Pole(j)) for j in range(1, c.NbPoles() + 1)] for c in curves])
    steps = np.linalg.norm(np.diff(poles, axis=0), axis=-1).mean(axis=1)
    at = np.concatenate([[0.0], np.cumsum(steps)])
    along = make_interp_spline(at, poles, k=min(3, len(rings) - 1))
    knots, times = np.unique(along.t, return_counts=True)
    c = curves[0]
    n = range(1, c.NbKnots() + 1)
    grid = np.concatenate([along.c, np.ones((*along.c.shape[:2], 1))], axis=-1).swapaxes(0, 1)
    surface = bspline_surface(grid, [c.Knot(i) for i in n], [c.Multiplicity(i) for i in n], knots, times, c.Degree(),
                              along.k)
    u0, u1, _, _ = surface.Bounds()
    surface.Segment(u0, u1, float(at[first]), float(at[last]))
    side = BRepBuilderAPI_MakeFace(surface, _TOL).Face()
    roles = [(side, "side")]
    for v, role in ((at[first], "start"), (at[last], "end")):
        edge = BRepBuilderAPI_MakeEdge(surface.VIso(float(v))).Edge()
        cap = BRepBuilderAPI_MakeFace(BRepBuilderAPI_MakeWire(edge).Wire(), True)
        if not cap.IsDone():
            raise KernelOpError(feature, f"{head}: its {role} ring is not flat")
        roles.append((cap.Face(), role))
    sewing = BRepBuilderAPI_Sewing(SEW_TOL)
    for face, _ in roles:
        sewing.Add(face)
    sewing.Perform()
    shape = ShapeFix_Solid().SolidFromShell(_shell_of(sewing.SewedShape()))
    _shape_or_raise(_Done(shape), feature, head, build=False)
    require_apart(shape, feature, head)
    names = _Names(feature, head, "skin")
    for face, role in roles:
        names.name(_image(feature, sewing, face, shape), Tag(feature, role))
    return names.tagged(shape)


def _shell_of(shape):
    explorer = TopExp_Explorer(shape, TopAbs_SHELL)
    return TopoDS.Shell(explorer.Current())


def _hollow(feature, head, outer, outer_at, outer_caps, rings, inner, open) -> TaggedShape:
    iop, inner_at = _thru(feature, head, inner, "inner ")
    inner_caps = _caps(iop, inner)
    if open is None:  # closed all round: the outer skin's shell with the inner one's, reversed, as its void
        maker = BRepBuilderAPI_MakeSolid(_shell_of(outer.Shape()))
        maker.Add(TopoDS.Shell(_shell_of(iop.Shape()).Reversed()))
        fix = ShapeFix_Solid(maker.Solid())
        fix.Perform()
        shape = fix.Solid()
        _shape_or_raise(_Done(shape), feature, head, build=False)
        names = _Names(feature, head, "skin")
        outer_faces = faces_of(outer.Shape())
        for face in faces_of(shape):
            if any(face.IsSame(f) for f in outer_faces):
                role = "start" if outer_caps[0] is not None and face.IsSame(outer_caps[0]) else \
                    "end" if outer_caps[1] is not None and face.IsSame(outer_caps[1]) else "side"
            else:
                role = "inner"
            names.name(face, Tag(feature, role))
        return names.tagged(shape)
    roles: list[tuple[object, str]] = []  # (face, role), in sewing order
    outer_capped = {FaceKey(f) for f in outer_caps if f is not None}
    inner_capped = {FaceKey(f) for f in inner_caps if f is not None}
    for face in faces_of(outer.Shape()):
        if FaceKey(face) not in outer_capped:
            roles.append((face, "side"))
    for face, role in zip(outer_caps, ("start", "end")):
        if face is not None and role != open:
            roles.append((face, role))
    for face in faces_of(iop.Shape()):
        key = FaceKey(face)
        if key in inner_capped and ((open == "start" and face.IsSame(inner_caps[0]))
                                    or (open == "end" and face.IsSame(inner_caps[1]))):
            continue
        roles.append((face.Reversed(), "inner"))
    if open is not None:  # the flat rim between the two end rings
        k = 0 if open == "start" else -1
        o_edge, i_edge = ring_edge(rings[k], outer_at), ring_edge(inner[k], inner_at)
        maker = BRepBuilderAPI_MakeFace(BRepBuilderAPI_MakeWire(o_edge).Wire(), True)
        maker.Add(TopoDS.Wire(BRepBuilderAPI_MakeWire(i_edge).Wire().Reversed()))
        if not maker.IsDone():
            raise KernelOpError(feature, f"{head}: the rim at its {open} is not flat (its inner ring leaves the "
                                         f"plane of the outer one)")
        roles.append((maker.Face(), "rim"))
    sewing = BRepBuilderAPI_Sewing(SEW_TOL)
    for face, _ in roles:
        sewing.Add(face)
    sewing.Perform()
    sewn = sewing.SewedShape()
    shells = []
    explorer = TopExp_Explorer(sewn, TopAbs_SHELL)
    while explorer.More():
        shells.append(TopoDS.Shell(explorer.Current()))
        explorer.Next()
    if len(shells) != 1:
        raise KernelOpError(feature, f"{head}: the hollow's faces did not sew into one closed shell ({len(shells)} "
                                     f"shells): the inner rings may cross the outer skin; a thinner wall")
    solid = BRepBuilderAPI_MakeSolid(shells[0]).Solid()
    fix = ShapeFix_Solid(solid)
    fix.Perform()
    shape = fix.Solid()
    _shape_or_raise(_Done(shape), feature, head, build=False)
    names = _Names(feature, head, "skin")
    for face, role in roles:
        names.name(_image(feature, sewing, face, shape), Tag(feature, role))
    return names.tagged(shape)


def _image(feature, sewing, face, shape):
    """The face of the solid that `face` became when sewn."""
    modified = sewing.Modified(face)
    target = modified if not modified.IsNull() else face
    for f in faces_of(shape):
        if f.IsSame(target):
            return f
    raise KernelOpError(feature, "skin failed: a sewn face is missing from the solid")


class _Done:
    """A made shape, as `_shape_or_raise` takes a builder."""

    def __init__(self, shape):
        self._shape = shape

    def IsDone(self) -> bool:
        return True

    def Shape(self):
        return self._shape

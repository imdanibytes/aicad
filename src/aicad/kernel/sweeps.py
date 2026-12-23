"""History-tagging cores of the M2b sweeps (spec §3.4, §5.2): a tapered
prism, a revolve and a loft. Each names every face of its solid from the
OCCT builder's own history and raises `feature-failed` when the history
leaves a face unnamed, names one twice, or a keyed sketch edge sweeps
other than the expected number of faces, as `ops._prism` does: there is no
geometric fallback.

The routes, and why (the spike):
- `tapered_prism` sweeps the sketch with `BRepPrimAPI_MakePrism` (named as
  `ops._prism` names it), then tilts every side with one
  `BRepOffsetAPI_DraftAngle` about the sketch plane. `LocOpe_DPrism` (the
  route spec §5.2 first named) rounds every corner that moves outward (a vertex sweeps a
  cone no key names) and splits a tapered circle's cone in three; a ruled
  `ThruSections` to an offset wire names every face but gives a tapered
  flat side as a B-spline, not a plane. A tapered circle is the cone
  primitive instead (`BRepPrimAPI_MakeCone`, M2 decision 2026-09-29):
  DraftAngle's drafted cone fails once it narrows below ~1/21 of its radius.
- `revolve` builds with `BRepPrimAPI_MakeRevol` and reads each side from
  its sweep (`Revol().Shape(edge)`): at 360deg `MakeRevol.Generated`
  reports an edge perpendicular to the axis as deleted, though its face
  (a disc or an annulus) is in the solid.
- `loft` is `BRepOffsetAPI_ThruSections`, keyed through `GeneratedFace`,
  its wires ordered by key; its planar sides, which OCCT always makes as
  B-splines, are rebuilt as planes by a recorded substitution.
"""
import math
from collections.abc import Hashable

from OCP.BOPAlgo import BOPAlgo_SelfIntersect
from OCP.BRep import BRep_Builder, BRep_Tool
from OCP.BRepAdaptor import BRepAdaptor_Curve, BRepAdaptor_Surface
from OCP.BRepAlgoAPI import BRepAlgoAPI_Check
from OCP.BRepBuilderAPI import (
    BRepBuilderAPI_MakeEdge, BRepBuilderAPI_MakeFace, BRepBuilderAPI_MakeSolid, BRepBuilderAPI_MakeWire,
    BRepBuilderAPI_Sewing, BRepBuilderAPI_Transform,
)
from OCP.BRepCheck import BRepCheck_Analyzer
from OCP.BRepFill import BRepFill_TypeOfContact
from OCP.BRepLib import BRepLib
from OCP.BRepOffsetAPI import BRepOffsetAPI_DraftAngle, BRepOffsetAPI_MakePipeShell, BRepOffsetAPI_ThruSections
from OCP.BRepPrimAPI import BRepPrimAPI_MakeRevol
from OCP.BRepTools import BRepTools, BRepTools_ReShape, BRepTools_WireExplorer
from OCP.Geom import Geom_Plane
from OCP.GeomAbs import GeomAbs_BSplineSurface, GeomAbs_Cylinder, GeomAbs_Line, GeomAbs_Plane, GeomAbs_SurfaceOfExtrusion
from OCP.GeomLProp import GeomLProp_SLProps
from OCP.collections import IndexedDataMap_TopoDS_Shape_List_TopoDS_Shape_TopTools_ShapeMapHasher as AncestorMap
from OCP.gp import gp_Ax1, gp_Ax2, gp_Dir, gp_Pln, gp_Pnt, gp_Trsf, gp_Vec
from OCP.ShapeFix import ShapeFix_Shape, ShapeFix_Solid
from OCP.TopAbs import TopAbs_EDGE, TopAbs_FACE, TopAbs_FORWARD, TopAbs_REVERSED
from OCP.TopExp import TopExp
from OCP.TopoDS import TopoDS, TopoDS_Edge, TopoDS_Face, TopoDS_Iterator, TopoDS_Wire

from aicad.kernel.faces import (
    FaceKey, centroid, edges_of, faces_of, is_planar, is_valid, plane_normal, shells_of, solids_of, volume, sound_solid,

)
from aicad.kernel.frames import cap_frame, face_frame  # noqa: F401  (cap_frame: sweeps' public name for it)
from aicad.kernel.history import shapes_of
from aicad.kernel.ops import CONE_MIN_DR, _primitive_cone, _prism
from aicad.kernel.op_guards import _kernel_errors, _require_positive, _shape_or_raise
from aicad.kernel.sketch import (  # noqa: F401  (closing_depth, check_sections: sweeps' public names for them)
    SketchFace, check_sections, closing_depth, sketch_face,
)
from aicad.kernel.tagged import KernelOpError, TaggedShape
from aicad.refs.tags import Tag, TagTable


class _Names:
    """Role tags by face, each face named exactly once, all from history."""

    def __init__(self, feature: Hashable, head: str, what: str):
        self.feature, self.head, self.what = feature, head, what
        self.roles: dict[FaceKey, Tag] = {}
        self.empty: list[Tag] = []  # roles known to have no face (an edge on a revolve's axis)

    def name(self, face, tag: Tag) -> None:
        key = FaceKey(TopoDS.Face(face))
        if key in self.roles:
            raise KernelOpError(self.feature, f"{self.head}: the {self.what} history names one face both "
                                              f"{self.roles[key]} and {tag}")
        self.roles[key] = tag

    def tagged(self, shape) -> TaggedShape:
        """The solid with every face tagged, once; planar faces get their
        own face frame as their nominal frame (as `ops.extrude`'s do)."""
        solid = faces_of(shape)
        if len(solid) != len(self.roles) or any(FaceKey(f) not in self.roles for f in solid):
            named = sum(FaceKey(f) in self.roles for f in solid)
            raise KernelOpError(self.feature, f"{self.head}: the {self.what} history names {named} of its "
                                              f"{len(solid)} faces")
        table = TagTable({FaceKey(f): frozenset({self.roles[FaceKey(f)]}) for f in solid},
                         {t: self.feature for t in self.empty}, {t: (self.feature,) for t in self.empty})
        frames = {self.roles[FaceKey(f)]: face_frame(f) for f in solid if is_planar(f)}
        return TaggedShape(shape, table, frames)


def _faces(shapes) -> list:
    return [TopoDS.Face(s) for s in shapes_of(shapes) if s.ShapeType() == TopAbs_FACE]


# A herringbone's halves are sewn at this tolerance (mm): the mirror makes their middle edges identical, so only
# float rounding separates them (`_herringbone`).
SEW_TOL = 1e-6


# `BRepOffsetAPI_DraftAngle` leaves a face untouched (no image at all) for a
# draft angle below 1e-4 rad, whatever the face's size (measured):
# so a smaller taper is refused rather than built straight.
MIN_TAPER = math.degrees(1e-4)


def tapered_prism(
    feature: Hashable, sf: SketchFace, depth: float, taper: float, *, direction: int = 1, index: int | None = None,
) -> TaggedShape:
    """The sketch `sf` swept `depth` along its frame's +n (`direction=-1`:
    along −n, a cut tool), every side tilted `taper` degrees toward the
    sweep's axis, so a positive taper narrows toward `end` (spec §3.4).
    Faces: `start`, `end`, `side[key]` (a circle's one side plain `side`),
    each carrying `index`.

    Route (the M2b spike): `BRepPrimAPI_MakePrism` names the straight
    prism's faces (`ops._prism`); one `BRepOffsetAPI_DraftAngle`, neutral
    plane the sketch plane and pull direction the sweep direction, tilts
    every side by `taper`. DraftAngle reports each tilted side as
    `Generated` from its face (not `Modified`) and each cap as `Modified`;
    every face must have exactly one image in the solid.

    A tapered circle is instead the cone primitive (`_tapered_circle`,
    `ops._primitive_cone`; M2 decision 2026-09-29): exact to where it
    closes, with the same faces, tags and frames as the draft route.

    DraftAngle's limits: a taper of at most `MIN_TAPER` it
    would leave untilted, so it is refused; a result whose only faults are
    curved drafted faces failing `BRepCheck` alone is repaired when the
    repair keeps the volume and every face (`_repaired`), else refused.
    Callers check first that the taper does not close the section
    (`ops._require_open`)."""
    _require_positive(feature, depth=depth)
    if direction not in (1, -1):
        raise KernelOpError(feature, f"tapered prism direction must be 1 or -1, got {direction}")
    head = f"extrude depth={depth:g}mm taper={taper:g}deg failed"
    if taper and sf.primitive is not None and sf.primitive[0] == "circle":
        return _tapered_circle(feature, sf, depth, taper, direction, index, head)
    if taper and abs(taper) <= MIN_TAPER:
        err = KernelOpError(feature, head)
        raise err.explained(head, f"taper {taper:g}deg is too small for the kernel to tilt a face (the smallest is "
                                  f"{MIN_TAPER:.2g}deg); use 0deg or a larger taper")
    with _kernel_errors(feature, head):
        n = tuple(direction * c for c in sf.frame.n)
        prism, roles = _prism(feature, sf, tuple(depth * c for c in n), index, head)
        if taper == 0:
            names = _Names(feature, head, "prism")
            for f in faces_of(prism):
                names.name(f, roles[FaceKey(f)])
            return names.tagged(prism)
        op = BRepOffsetAPI_DraftAngle(prism)
        sides = [f for f in faces_of(prism) if roles[FaceKey(f)].role == "side"]
        if any(BRepAdaptor_Surface(face).GetType() == GeomAbs_SurfaceOfExtrusion for face in sides):
            # OCCT's DraftAngle cannot tilt a spline's side (OCCT-161): ruled sides to the offset outline when the
            # outline is smooth (tangent at every corner), else the draft sweep
            if _smooth_outline(sf):
                return _ruled_draft(feature, sf, depth, taper, n, index, head)
            return _drafted_sweep(feature, sf, depth, taper, n, index, head)
        for face in sides:
            op.Add(face, gp_Dir(*n), math.radians(taper), gp_Pln(sf.frame.ax3()))
            if not op.AddDone():
                raise KernelOpError(feature, f"{head}: {roles[FaceKey(face)]} cannot be tapered "
                                             f"({op.Status().name})")
        drafted = _shape_or_raise(op, feature, head, check=False)
        tilted = {FaceKey(image) for face in sides for image in _faces(op.Generated(face)) + _faces(op.Modified(face))}
        shape, image_of = _repaired(drafted, tilted)
        if shape is None:  # not repairable: the usual invalid-solid refusal
            _shape_or_raise(op, feature, head, build=False)
        names = _Names(feature, head, "tapered prism")
        for face in faces_of(prism):
            tag = roles[FaceKey(face)]
            images = _faces(op.Generated(face)) + _faces(op.Modified(face))
            if len(images) != 1:
                raise KernelOpError(feature, f"{head}: {tag} has {len(images)} images after tapering, expected 1")
            names.name(image_of(images[0]), tag)
        return names.tagged(shape)


def _smooth_outline(sf: SketchFace) -> bool:
    """Whether `sf` is one outline, tangent at every corner (to 1e-6 rad): each edge's offset then meets the next's."""
    from OCP.BRepTools import BRepTools_WireExplorer  # noqa: PLC0415

    if len(_wires(sf.face)) != 1:
        return False
    tangents = []
    explorer = BRepTools_WireExplorer(BRepTools.OuterWire_s(sf.face), sf.face)
    while explorer.More():
        edge = explorer.Current()
        c = BRepAdaptor_Curve(edge)
        a, b = (c.FirstParameter(), c.LastParameter())
        if edge.Orientation() == TopAbs_REVERSED:
            a, b = b, a
        sign = 1.0 if b > a else -1.0
        ends = []
        for t in (a, b):
            p, d = gp_Pnt(), gp_Vec()
            c.D1(t, p, d)
            ends.append(d.Multiplied(sign).Normalized())
        tangents.append(ends)
        explorer.Next()
    return all(tangents[i][1].Angle(tangents[(i + 1) % len(tangents)][0]) < 1e-6 for i in range(len(tangents)))


def _ruled_draft(feature: Hashable, sf: SketchFace, depth: float, taper: float, n: tuple, index: int | None,
                 head: str) -> TaggedShape:
    """A tapered prism of a smooth outline with a spline (`tapered_prism`'s route, OCCT-161): each sketch edge's side
    is the ruled face from the edge to its offset, `depth·tan(taper)` inward (outward for a negative taper) in the
    sketch plane, moved `depth` along `n`: every ruling stands exactly `taper` off `n`. A line's side is a plane, an
    arc's a cone, a spline's a ruled B-spline; the offsets of tangent edges meet, so the far edges close the far cap.
    Tags: `side[key]` each edge's ruled face, `start` the sketch face, `end` the far cap.

    Not OCCT's draft sweep of the whole outline (`_drafted_sweep`), which leaves its start and end 0.016mm apart on a
    drill housing's 20-edge outline, so the sweep does not close."""
    from OCP.BRepClass import BRepClass_FaceClassifier  # noqa: PLC0415
    from OCP.BRepFill import BRepFill  # noqa: PLC0415
    from OCP.Geom import Geom_OffsetCurve  # noqa: PLC0415
    from OCP.TopAbs import TopAbs_IN  # noqa: PLC0415

    d = depth * math.tan(math.radians(taper))  # inward
    normal = gp_Dir(*sf.frame.n)
    shift = gp_Trsf()
    shift.SetTranslation(gp_Vec(*(depth * c for c in n)))
    sides, fars = {}, []
    for key, edge in sf.edges.items():
        curve = BRep_Tool.Curve_s(edge, 0.0, 0.0)
        first, last = BRepAdaptor_Curve(edge).FirstParameter(), BRepAdaptor_Curve(edge).LastParameter()
        mid = (first + last) / 2
        far = None
        for sign in (1.0, -1.0):  # the side of the edge the face lies on: inward
            trial = Geom_OffsetCurve(curve, sign * 1e-3 * max(1.0, abs(d)), normal)
            if BRepClass_FaceClassifier(sf.face, trial.Value(mid), 1e-9).State() == TopAbs_IN:
                offset = Geom_OffsetCurve(curve, sign * d, normal) if d else curve
                far = BRepBuilderAPI_MakeEdge(offset, first, last).Edge()
                break
        if far is None:
            raise KernelOpError(feature, f"{head}: sketch edge {key!r} has no inside to taper toward")
        far = TopoDS.Edge(BRepBuilderAPI_Transform(far, shift, True).Shape())
        try:
            side = BRepFill.Face_s(edge, far)
        except Exception as err:
            raise KernelOpError(feature, f"{head}: sketch edge {key!r}'s ruled side failed") from err
        sides[FaceKey(side)] = key
        fars.append(far)
    wire = BRepBuilderAPI_MakeWire()
    for far in fars:
        wire.Add(far)
    if not wire.IsDone():
        raise KernelOpError(feature, f"{head}: the offset outline does not close")
    far_point = gp_Pnt(*(o + depth * c for o, c in zip(sf.frame.origin, n)))
    cap_op = BRepBuilderAPI_MakeFace(gp_Pln(far_point, gp_Dir(*n)), wire.Wire(), True)
    if not cap_op.IsDone():
        raise KernelOpError(feature, f"{head}: the offset outline bounds no face")
    cap = cap_op.Face()
    sewing = BRepBuilderAPI_Sewing(1e-6)
    for face in [sf.face, cap, *(k.face for k in sides)]:
        sewing.Add(face)
    sewing.Perform()
    shells = shells_of(sewing.SewedShape())
    if len(shells) != 1 or sewing.NbFreeEdges():
        raise KernelOpError(feature, f"{head}: the ruled sides did not close into a solid ({sewing.NbFreeEdges()} free "
                                     "edges)")
    solid = ShapeFix_Solid().SolidFromShell(shells[0])
    if not sound_solid(solid):
        raise KernelOpError(feature, f"{head}: the ruled draft is not one valid solid", code="invalid-solid")

    def sewn(face):
        return sewing.Modified(face) if sewing.IsModified(face) else face

    names = _Names(feature, head, "ruled draft")
    names.name(sewn(sf.face), Tag(feature, "start", index=index))
    names.name(sewn(cap), Tag(feature, "end", index=index))
    for key_face, key in sides.items():
        names.name(sewn(key_face.face), Tag(feature, "side", key=key, index=index))
    return names.tagged(solid)


def _drafted_sweep(feature: Hashable, sf: SketchFace, depth: float, taper: float, n: tuple, index: int | None,
                   head: str) -> TaggedShape:
    """A tapered prism whose outline has a spline (`tapered_prism`'s route where `DraftAngle` cannot tilt a spline's
    side, OCCT-161): `BRepOffsetAPI_MakeDraft` sweeps the outline along `n` at `taper` from it, inward for a positive
    taper (`SetDraft`), up to the plane `depth` along `n`, which it trims as the far cap; each side is the face it
    `Generated` from its sketch edge, `start` the sketch face, `end` the trimmed plane. The sides are ruled surfaces
    standing exactly `taper` off `n` (B-splines). An outline with holes, or whose sharp corner a widening taper would
    round (the sweep adds a face there no key names), is refused: give the outline rounded corners, or no spline."""
    from OCP.BRepBuilderAPI import BRepBuilderAPI_TransitionMode  # noqa: PLC0415
    from OCP.BRepOffsetAPI import BRepOffsetAPI_MakeDraft  # noqa: PLC0415

    wires = _wires(sf.face)
    if len(wires) != 1:
        raise KernelOpError(feature, head).explained(
            head, "a tapered outline with a spline cannot have holes yet (OCCT-161's way round sweeps one outline): "
                  "cut the holes with their own tapered Extrude")
    op = BRepOffsetAPI_MakeDraft(wires[0], gp_Dir(*n), math.radians(abs(taper)))
    op.SetOptions(BRepBuilderAPI_TransitionMode.BRepBuilderAPI_RightCorner, 1.0, 1.0)
    op.SetDraft(taper > 0)
    far = gp_Pnt(*(o + depth * c for o, c in zip(sf.frame.origin, n)))
    op.Perform(Geom_Plane(gp_Pln(far, gp_Dir(*n))), True)
    if not op.IsDone():
        raise KernelOpError(feature, f"{head}: the draft sweep of the spline outline failed")
    swept = op.Shape()
    names = _Names(feature, head, "draft sweep")
    sides = {}
    for key, edge in sf.edges.items():
        images = _faces(op.Generated(edge))
        if len(images) != 1:
            raise KernelOpError(feature, f"{head}: sketch edge {key!r} swept {len(images)} faces, expected 1")
        sides[FaceKey(images[0])] = key
    shell_faces = faces_of(swept)
    caps = [f for f in shell_faces if FaceKey(f) not in sides]
    if len(caps) != 1 or not is_planar(caps[0]):
        why = ("a widening taper rounds the outline's sharp corners, faces no sketch edge names: round the corners "
               "in the sketch" if taper < 0 else "the sweep did not end in one flat cap")
        raise KernelOpError(feature, head).explained(head, why)
    sewing = BRepBuilderAPI_Sewing(1e-6)
    for face in [sf.face, *shell_faces]:
        sewing.Add(face)
    sewing.Perform()
    shells = shells_of(sewing.SewedShape())
    if len(shells) != 1 or sewing.NbFreeEdges():
        raise KernelOpError(feature, f"{head}: the draft sweep did not close into a solid")
    solid = ShapeFix_Solid().SolidFromShell(shells[0])  # oriented outward (a bare MakeSolid's fillets fail BRepCheck)
    if not sound_solid(solid):
        raise KernelOpError(feature, f"{head}: the draft sweep is not one valid solid", code="invalid-solid")

    def sewn(face):
        return sewing.Modified(face) if sewing.IsModified(face) else face

    names.name(sewn(sf.face), Tag(feature, "start", index=index))
    names.name(sewn(caps[0]), Tag(feature, "end", index=index))
    for face in shell_faces:
        if FaceKey(face) in sides:
            names.name(sewn(face), Tag(feature, "side", key=sides[FaceKey(face)], index=index))
    return names.tagged(solid)


def _wires(face) -> list:
    out, it = [], TopoDS_Iterator(face)
    while it.More():
        if it.Value().ShapeType().name == "TopAbs_WIRE":
            out.append(TopoDS.Wire(it.Value()))
        it.Next()
    return out


def twisted_prism(feature: Hashable, sf: SketchFace, depth: float, twist: float, *,
                  index: int | None = None, herringbone: bool = False, direction: int = 1,
                  head: str | None = None) -> TaggedShape:
    """The sketch `sf` swept `depth` along its frame's n while turning uniformly by `twist` degrees about n
    through the frame's origin (right-handed for a positive twist): `BRepOffsetAPI_MakePipeShell` along a straight
    spine, its trihedron set by an auxiliary helix of lead depth·360/|twist| (`SetMode(aux, False,
    BRepFill_NoContact)`: CurvilinearEquivalence off, so each section is the spine's plane through the helix: exact
    and 100x faster than with it on, G2a planning). Faces from the builder's history, each named once: the swept
    face `start` (`FirstShape`), the far face `end` (`LastShape`), `side[key]` the one face `Generated` from each
    keyed sketch edge (a circle's: `side`).

    `herringbone`: the section turns `twist` over the first half of `depth` and back over the second
    (`_herringbone`), so `end` is the section unturned and each `side[key]` is two faces, one per half.

    `direction=-1` (a twisted cut's tool, `ops._cut_tool`): swept along −n instead, still turning `twist` right-handed
    about n (so left-handed about the way it goes); its failure is worded `head` (the cut's own, which names no depth
    for a through cut)."""
    if head is None:
        head = f"extrude depth={depth:g}mm twist={twist:g}deg{' herringbone' if herringbone else ''} failed"
    with _kernel_errors(feature, head):
        if herringbone:
            return _herringbone(feature, sf, depth, twist, index, head)
        op = _twist_sweep(feature, sf, depth, twist, head, direction)
        shape = _shape_or_raise(op, feature, head, build=False)
        names = _Names(feature, head, "twisted extrude")
        names.name(op.FirstShape(), Tag(feature, "start", index=index))
        names.name(op.LastShape(), Tag(feature, "end", index=index))
        for key, face in _swept_sides(feature, op, sf, head):
            names.name(face, Tag(feature, "side", key=key, index=index))
        return names.tagged(shape)


def _twist_sweep(feature: Hashable, sf: SketchFace, depth: float, twist: float, head: str, direction: int = 1):
    """`twisted_prism`'s built and closed `MakePipeShell`, swept along `direction`·n."""
    from aicad.kernel.helix import helix_wire, straight_wire  # helix builds on this module's neighbours

    f = sf.frame
    axis = tuple(direction * c for c in f.n)
    op = BRepOffsetAPI_MakePipeShell(straight_wire(f.origin, axis, depth))
    # the auxiliary helix only sets each section's angle about n: any fixed radius does (1mm); right-handed about n
    # is left-handed about −n
    op.SetMode(helix_wire(f.origin, axis, f.u, 1.0, depth * 360.0 / abs(twist), 0.0, depth,
                          right=(twist > 0) == (direction > 0)),
               False, BRepFill_TypeOfContact.BRepFill_NoContact)
    op.Add(BRepTools.OuterWire_s(sf.face), False, False)
    op.Build()
    if not op.IsDone() or not op.MakeSolid():
        raise KernelOpError(feature, f"{head}: the sweep did not close into a solid")
    return op


def _swept_sides(feature: Hashable, op, sf: SketchFace, head: str) -> list:
    """`(key, face)`: the one face `op` `Generated` from each keyed sketch edge."""
    out = []
    for key, edge in sf.edges.items():
        images = _faces(op.Generated(edge))
        if len(images) != 1:
            raise KernelOpError(feature, f"{head}: sketch edge {key!r} swept {len(images)} faces, expected 1")
        out.append((key, images[0]))
    return out


def _herringbone(feature: Hashable, sf: SketchFace, depth: float, twist: float, index: int | None,
                 head: str) -> TaggedShape:
    """A herringbone: the lower half swept turning `twist` over depth/2 (`_twist_sweep`), the upper half its
    mirror in the middle plane (a section at height z turned twist·z/(depth/2) lands at depth − z: the law turned
    back), the two shells sewn along their middle edges, which the mirror makes identical, into one solid with no
    middle face. Names: `start` the sweep's `FirstShape`, `end` its mirror, `side[key]` the `Generated` face and
    its mirror. Not one sweep along a kinked auxiliary helix: OCCT approximates every face after the kink (degree
    10, 12 spans: volumes 50x slower), nor a fuse of two sweeps (their ~160 coincident B-spline edges took 15s with
    the guards); this takes 0.1s, every face exact (fix round 1)."""
    f = sf.frame
    half = depth / 2
    op = _twist_sweep(feature, sf, half, twist, head)
    lower = op.Shape()
    mirror = gp_Trsf()
    mirror.SetMirror(gp_Ax2(gp_Pnt(*f.point(dn=half)), gp_Dir(*f.n)))
    mirrored = BRepBuilderAPI_Transform(lower, mirror, True)
    upper = mirrored.Shape()
    middle = (FaceKey(TopoDS.Face(op.LastShape())), FaceKey(TopoDS.Face(mirrored.ModifiedShape(op.LastShape()))))
    sewing = BRepBuilderAPI_Sewing(SEW_TOL)
    for face in faces_of(lower) + faces_of(upper):
        if FaceKey(face) not in middle:
            sewing.Add(face)
    sewing.Perform()
    shells = shells_of(sewing.SewedShape())
    if len(shells) != 1 or sewing.NbFreeEdges() or sewing.NbMultipleEdges():
        raise KernelOpError(feature, f"{head}: the halves did not sew into one closed shell")
    solid = BRepBuilderAPI_MakeSolid(shells[0]).Solid()
    expected = 2 * volume(lower)
    if not sound_solid(solid) or abs(volume(solid) - expected) > 1e-6 * expected:
        raise KernelOpError(feature, f"{head}: the sewn halves are not one valid solid of twice the half's volume")

    def sewn(face):
        return sewing.Modified(face) if sewing.IsModified(face) else face

    def both(face):
        return sewn(face), sewn(mirrored.ModifiedShape(face))

    names = _Names(feature, head, "herringbone")
    start, end = both(op.FirstShape())
    names.name(start, Tag(feature, "start", index=index))
    names.name(end, Tag(feature, "end", index=index))
    for key, face in _swept_sides(feature, op, sf, head):
        for image in both(face):
            names.name(image, Tag(feature, "side", key=key, index=index))
    return names.tagged(solid)


def _tapered_circle(feature: Hashable, sf: SketchFace, depth: float, taper: float, direction: int,
                    index: int | None, head: str) -> TaggedShape:
    """A tapered circle: the cone primitive (`ops._primitive_cone`, M2
    decision 2026-09-29). A taper whose radii differ by no more than
    `ops.CONE_MIN_DR` is refused, as a draft too small to tilt is."""
    dr = depth * math.tan(math.radians(taper))
    if abs(dr) <= CONE_MIN_DR:
        err = KernelOpError(feature, head)
        raise err.explained(head, f"taper {taper:g}deg changes the radius by only {abs(dr):.2g}mm over "
                                  f"{depth:g}mm, too little for the kernel to make a cone; use 0deg or a larger taper")
    names = _Names(feature, head, "cone")
    with _kernel_errors(feature, head):
        shape, roles = _primitive_cone(feature, sf, depth, taper, direction, index)
        for face in faces_of(shape):
            names.name(face, roles[FaceKey(face)])
        return names.tagged(shape)


def _repaired(shape, tilted: set) -> tuple:
    """`(shape, image_of)`: the drafted `shape` as it is when it is one
    valid solid of positive volume (`image_of` the identity); else its
    `ShapeFix_Shape` repair, taken only if the faces that fail `BRepCheck`
    on their own are all curved drafted faces (in `tilted`, the draft's
    images of the sides) and the repair is one valid solid of the same
    volume (1e-9 relative) whose every face is the repair's image of
    exactly one face of `shape` (`image_of` maps a face through the
    repair's own history, its `Context()`); else `(None, None)`.

    OCCT's `DraftAngle` sometimes returns a solid of the right volume whose
    drafted cone fails `BRepCheck` on its face alone (a D shape widened
    6deg over 32mm, not over 16mm or 64mm: the fuzz); the fix
    rebuilds only that face's parameter curves. A repair that changes the
    volume or the faces (it cut DraftAngle's narrowed circle, before
    circles became cones, to a sliver) is refused, and so is any result
    whose fault is elsewhere (a planar face, a face the draft did not
    make, or the solid as a whole)."""
    if sound_solid(shape):
        return shape, lambda face: face
    failing = [f for f in faces_of(shape) if not BRepCheck_Analyzer(f).IsValid()]
    if not failing or any(is_planar(f) or FaceKey(f) not in tilted for f in failing):
        return None, None
    fix = ShapeFix_Shape(shape)
    fix.Perform()
    fixed = fix.Shape()
    if not (is_valid(fixed) and len(solids_of(fixed)) == 1
            and abs(volume(fixed) - volume(shape)) <= 1e-9 * max(abs(volume(shape)), 1.0)):
        return None, None
    context = fix.Context()
    images = {}
    for face in faces_of(shape):
        image = context.Value(face)
        if image.IsNull() or image.ShapeType() != TopAbs_FACE:
            return None, None
        images[FaceKey(face)] = TopoDS.Face(image)
    if len({FaceKey(f) for f in images.values()}) != len(images) or \
            {FaceKey(f) for f in images.values()} != {FaceKey(f) for f in faces_of(fixed)}:
        return None, None
    return fixed, lambda face: images[FaceKey(TopoDS.Face(face))]


def revolve(
    feature: Hashable, sf: SketchFace, axis: str, angle: float, *, offset: float = 0.0, index: int | None = None,
) -> TaggedShape:
    """The sketch `sf` turned `angle` degrees (0 < angle <= 360),
    right-handed, about an axis line in its plane: the frame's `v` (axis
    "v") through `frame.point(offset, 0)`, or its `u` (axis "u") through
    `frame.point(0, offset)` (spec §3.4, M2 decision 2026-09-29). The axis
    comes from `sf`'s own frame, turn included, never from world axes.

    Faces: `side[key]`, the face each keyed edge sweeps (an edge on the
    axis sweeps none, so its `side[key]` is known with no face); `start`
    (the sketch face) and `end` (where it stops) only when `angle < 360`.
    Each side is read from the sweep itself (`MakeRevol.Revol().Shape(edge)`),
    which is complete; `MakeRevol.Generated` is not at 360deg (the M2b
    spike). The sweep's shape for an on-axis edge is null (its
    `ShapeType()` would crash OCCT, so it is only asked `IsNull()`). Where
    MakeRevol rebuilt a swept face (it does when a vertex on the axis
    leaves a cone a degenerate apex edge, `HasDegenerated()`), the sweep's
    face is not the solid's, and the side is its one image in the solid
    among `MakeRevol.Generated(edge)`; any other count is `feature-failed`.

    Frames: a planar side has its face's frame (the face-frame rule, as an
    extrude's sides). The caps follow the cap-frame rule (`cap_frame`):
    `start`'s section is the sketch frame, `end`'s the sketch frame turned
    `angle` about the axis line, each flipped when the solid lies on its +n
    side, judged from the sketch face's centroid turned a little way along
    the sweep (`_turned`)."""
    if axis not in ("u", "v"):
        raise KernelOpError(feature, f"revolve axis must be 'u' or 'v', got {axis!r}")
    if not 0 < angle <= 360:
        raise KernelOpError(feature, f"revolve angle must be in (0, 360]deg, got {angle:g}deg")
    head = f"revolve angle={_angle_text(angle)}deg failed"
    if angle < 360 and math.radians(360 - angle) <= WHOLE_TURN:
        raise KernelOpError(feature, head).explained(
            head, f"{angle:.17g}deg is within {WHOLE_TURN:g} rad of a whole turn, where the kernel closes the sweep "
                  "and its start and end are one face; use 360deg")
    f = sf.frame
    point, direction = (f.point(offset, 0), f.v) if axis == "v" else (f.point(0, offset), f.u)
    line = gp_Ax1(gp_Pnt(*point), gp_Dir(*direction))
    with _kernel_errors(feature, head):
        try:
            op = BRepPrimAPI_MakeRevol(sf.face, line, 2 * math.pi if angle == 360 else math.radians(angle))
            shape = _shape_or_raise(op, feature, head)
        except Exception as err:
            # an edge a hair off the axis can fail the sweep itself, even raising inside MakeRevol (the M2b
            # say so
            cause = None if getattr(err, "cause", None) else _near_axis(sf, point, direction)
            if cause is None:
                raise
            raise KernelOpError(feature, head).explained(head, cause) from err
        sweep = op.Revol()
        solid = {FaceKey(face) for face in faces_of(shape)}
        names = _Names(feature, head, "revolve")
        for key, edge in sf.edges.items():
            swept = sweep.Shape(edge)
            if swept.IsNull():  # an edge on the axis sweeps no face: known, with none
                _require_on_axis(feature, head, key, edge, point, direction)
                names.empty.append(Tag(feature, "side", key=key, index=index))
                continue
            if swept.ShapeType() != TopAbs_FACE:
                raise KernelOpError(feature, f"{head}: sketch edge {key!r} swept a {swept.ShapeType().name}, expected a face")
            face = TopoDS.Face(swept)
            if FaceKey(face) not in solid:
                # MakeRevol rebuilt it (a cone whose apex, a vertex on the axis, degenerates: M2b Task 3's
                # fuzz): its image in the solid is in MakeRevol's own history, `Generated`
                images = [image for image in _faces(op.Generated(edge)) if FaceKey(image) in solid]
                if len(images) != 1:
                    raise KernelOpError(feature, f"{head}: sketch edge {key!r} swept {len(images)} faces of the "
                                                 "solid, expected 1")
                face = images[0]
            _require_true_surface(feature, head, key, edge, face, point, direction)
            names.name(face, Tag(feature, "side", key=key, index=index))
        if angle < 360:
            names.name(op.FirstShape(), Tag(feature, "start", index=index))
            names.name(op.LastShape(), Tag(feature, "end", index=index))
        tagged = names.tagged(shape)
        if angle == 360:
            return tagged
        frames = dict(tagged.frames)
        inside = centroid(sf.face)
        step = min(1.0, angle / 2)  # degrees into the sweep from either cap
        end = f.transformed(_turned(line, angle))
        for role, section, turn in (("start", f, step), ("end", end, angle - step)):
            p = _point(inside, _turned(line, turn))
            solid_on_plus_n = sum((a - o) * n for a, o, n in zip(p, section.origin, section.n)) > 0
            frames[Tag(feature, role, index=index)] = cap_frame(section, solid_on_plus_n)
        return TaggedShape(tagged.shape, tagged.table, frames)


# How close (rad) to a whole turn a partial revolve may come: OCCT's MakeRevol closes a sweep within
# Precision::Angular (1e-12 rad) of 2pi, its start and end then one face (M2b Task 3's fuzz); refused
# with a margin.
WHOLE_TURN = 1e-9

# How far (mm) a straight sketch edge's ends may differ in distance from the revolve axis (or along it)
# and still be swept as a cylinder (or a flat disc or annulus): OCCT's confusion tolerance. OCCT sweeps
# an edge a little off parallel (square) as a cylinder (a plane) anyway, well past this (an edge 1mm long
# whose ends are 2e-4mm apart in radius, M2b Task 3's fuzz), changing the solid; refused.
TRUE_SURFACE = 1e-7


def _ends_about(edge, point, direction) -> tuple:
    """((z, r), (z, r)): each end of the straight `edge` along the axis
    line (`point`, unit `direction`) and its distance from it."""
    curve = BRepAdaptor_Curve(edge)
    out = []
    for t in (curve.FirstParameter(), curve.LastParameter()):
        p = curve.Value(t)
        rel = (p.X() - point[0], p.Y() - point[1], p.Z() - point[2])
        z = sum(a * b for a, b in zip(rel, direction))
        radial = [a - z * b for a, b in zip(rel, direction)]
        out.append((z, math.sqrt(sum(c * c for c in radial))))
    return tuple(out)


def _angle_text(angle: float) -> str:
    """An angle for a revolve's message head: to 12 significant digits,
    unless that reads as a whole turn it is not (359.99999999999994deg),
    then in full."""
    text = f"{angle:.12g}"
    return f"{angle:.17g}" if text == "360" and angle != 360 else text


# How far (mm) from the revolve axis an edge that is not on it may lie and still fail the sweep with no
# other cause given: the reach of the M2b Task 3 fuzz's refusals (an edge from on the axis to 1e-6 to
# 1e-5mm off it, or one 1e-7mm off it along it, failed MakeRevol itself: the Task 3 review).
NEAR_AXIS = 1e-3


def _near_axis(sf: SketchFace, point, direction) -> str | None:
    """The cause of a sweep that failed when a straight sketch edge lies
    within `NEAR_AXIS` of the axis without being on it (either end more
    than 1e-12mm off it), as `_require_on_axis` words it; None otherwise."""
    for key, edge in sf.edges.items():
        if BRepAdaptor_Curve(edge).GetType() != GeomAbs_Line:
            continue
        (_, ra), (_, rb) = _ends_about(edge, point, direction)
        if 1e-12 < max(ra, rb) <= NEAR_AXIS:
            return _off_axis_cause(key, max(ra, rb))
    return None


def _off_axis_cause(key, r: float) -> str:
    return (f"sketch edge {key} lies within {r:.2g}mm of the revolve axis without being on it, and the kernel "
            "sweeps no face from it; put it on the axis, or move it clear")


def _require_on_axis(feature, head: str, key, edge, point, direction) -> None:
    """An edge OCCT swept into nothing lies on the axis, or the solid is
    not the sketch's: `feature-failed`."""
    if BRepAdaptor_Curve(edge).GetType() != GeomAbs_Line:
        raise KernelOpError(feature, head).explained(head, f"sketch edge {key} swept no face, though it is curved")
    (_, ra), (_, rb) = _ends_about(edge, point, direction)
    if max(ra, rb) > TRUE_SURFACE:
        raise KernelOpError(feature, head).explained(head, _off_axis_cause(key, max(ra, rb)))


def _require_true_surface(feature, head: str, key, edge, face, point, direction) -> None:
    """The face a straight edge swept is the surface that edge sweeps: a
    plane only for an edge square to the axis, a cylinder only for one
    parallel to it (within `TRUE_SURFACE`); else `feature-failed`, as the
    kernel rounded a cone to the wrong surface (silent wrong geometry)."""
    if BRepAdaptor_Curve(edge).GetType() != GeomAbs_Line:
        return
    (za, ra), (zb, rb) = _ends_about(edge, point, direction)
    kind = BRepAdaptor_Surface(face).GetType()
    tilt = math.degrees(math.atan2(abs(rb - ra), abs(zb - za)))
    if kind == GeomAbs_Cylinder and abs(rb - ra) > TRUE_SURFACE:
        raise KernelOpError(feature, head).explained(
            head, f"sketch edge {key} is {tilt:.2g}deg off parallel to the revolve axis (its ends {ra:.6g}mm and "
                  f"{rb:.6g}mm from it), which the kernel sweeps as a cylinder, not a cone; draw it parallel to the "
                  "axis, or tilt it more")
    if kind == GeomAbs_Plane and abs(zb - za) > TRUE_SURFACE:
        raise KernelOpError(feature, head).explained(
            head, f"sketch edge {key} is {90 - tilt:.2g}deg off square to the revolve axis, which the kernel sweeps "
                  "as a flat face, not a cone; draw it square to the axis, or tilt it more")


def _turned(line: gp_Ax1, degrees: float) -> gp_Trsf:
    """The turn of `degrees`, right-handed, about `line`."""
    trsf = gp_Trsf()
    trsf.SetRotation(line, math.radians(degrees))
    return trsf


def _point(p, trsf: gp_Trsf) -> tuple:
    q = gp_Pnt(*p).Transformed(trsf)
    return (q.X(), q.Y(), q.Z())




def loft(feature: Hashable, sections: list[SketchFace], ruled: bool, *, keyed: bool) -> TaggedShape:
    """A solid through the sections' boundaries, in order
    (`BRepOffsetAPI_ThruSections`), each section in its own frame. Faces:
    `start` (the first section, `FirstShape`), `end` (the last,
    `LastShape`) and the sides. A two-section loft is built ruled (the same
    solid: the M2b spike).

    Refused before building (`check_sections`): two sections in one plane,
    or two that touch or cross. Each wire is given to the builder running
    the same way round along the loft (`_section_wires`); with `keyed`
    (every section has the same edge keys), each wire starts at the same
    key and runs through the keys in the same order, OCCT pairs the edges
    in that order (`CheckCompatibility(False)`: with it on, OCCT may shift a
    wire's start and so re-pair the keys), and `side[key]` is
    `GeneratedFace(edge)` of that key's edge in every section but the last:
    one face per segment of a ruled loft, one face in all for a smooth one.
    Each such face must join that key's edges in the sections it spans
    (`_require_paired`); a keyed section facing the other way along the
    loft (its keys running the other way round) is refused. Every circle
    section has its seam lined up (`_aligned_circles`): a circle has no key
    to pair, and its seam's position must not twist the loft. Without `keyed`, OCCT
    matches the wires itself and every face `Generated` from any section
    edge is plain `side`.

    After building: a loft whose sides cross each other
    (`BRepAlgoAPI_Check` finds a self-intersection) is `feature-failed`
    naming the segment, never kept; so is any other invalid result. Every
    side OCCT made as a B-spline that is planar within `PLANAR` is rebuilt
    as a true plane (`_planar_sides`), its tags carried by that recorded
    substitution. Frames: a planar side with one face has the face-frame
    rule's frame; `start` and `end` follow the cap-frame rule (`cap_frame`)
    with the first and last section's frames, flipped when the solid lies
    on their +n side (read from the cap's own outward normal)."""
    if len(sections) < 2:
        raise KernelOpError(feature, f"a loft needs at least 2 sections, got {len(sections)}")
    head = "loft failed"
    keys = list(sections[0].edges)
    if keyed and any(set(s.edges) != set(keys) for s in sections):
        raise KernelOpError(feature, f"{head}: keyed sides need every section to have the edge keys {keys}")
    check_sections(feature, sections)
    ruled = ruled or len(sections) == 2
    with _kernel_errors(feature, head):
        built = _aligned_circles(sections)
        wires, keys = _section_wires(feature, head, built, keyed)
        op = _thru(wires, ruled, keyed)
        shape = _shape_or_raise(op, feature, head, build=False, check=False)
        _require_uncrossed(feature, head, shape, wires, ruled, keyed, built, keys)
        _shape_or_raise(op, feature, head, build=False)  # one valid solid of positive volume
        names = _Names(feature, head, "loft")
        names.name(op.FirstShape(), Tag(feature, "start"))
        names.name(op.LastShape(), Tag(feature, "end"))
        if keyed:
            expected = len(built) - 1 if ruled else 1
            for key in keys:
                images = []
                for i, section in enumerate(built[:-1]):
                    image = op.GeneratedFace(section.edges[key])
                    if image.IsNull():
                        continue
                    face = TopoDS.Face(image)
                    if not any(FaceKey(face) == FaceKey(f) for f in images):
                        _require_paired(feature, head, op, face, key, built, i, ruled)
                        images.append(face)
                if len(images) != expected:
                    raise KernelOpError(feature, f"{head}: sketch edge {key!r} swept {len(images)} faces, expected {expected}")
                for image in images:
                    names.name(image, Tag(feature, "side", key=key))
        else:
            seen: set[FaceKey] = set()
            for section in built:
                for edge in section.edges.values():
                    for image in _faces(op.Generated(edge)):
                        if FaceKey(image) not in seen:
                            seen.add(FaceKey(image))
                            names.name(image, Tag(feature, "side"))
        start, end = TopoDS.Face(op.FirstShape()), TopoDS.Face(op.LastShape())
        shape, image_of = _planar_sides(feature, head, shape, {FaceKey(start), FaceKey(end)})
        rebuilt = _Names(feature, head, "loft")
        for key, tag in names.roles.items():
            rebuilt.name(image_of(key.face), tag)
        tagged = rebuilt.tagged(shape)
        counts: dict[Tag, int] = {}
        for tag in rebuilt.roles.values():
            counts[tag] = counts.get(tag, 0) + 1
        frames = {tag: frame for tag, frame in tagged.frames.items() if counts.get(tag) == 1}
        for tag, cap, section in ((Tag(feature, "start"), start, sections[0]), (Tag(feature, "end"), end, sections[-1])):
            outward = plane_normal(image_of(cap))
            solid_on_plus_n = sum(a * b for a, b in zip(outward, section.frame.n)) < 0
            frames[tag] = cap_frame(section.frame, solid_on_plus_n)
        return TaggedShape(tagged.shape, tagged.table, frames)


# How far (mm) a loft side OCCT made as a B-spline may stray from a plane and still be rebuilt as one
# (`_planar_sides`): OCCT's confusion tolerance, as `TRUE_SURFACE`.
PLANAR = 1e-7


def _thru(wires: list, ruled: bool, keyed: bool) -> BRepOffsetAPI_ThruSections:
    op = BRepOffsetAPI_ThruSections(True, ruled)
    op.CheckCompatibility(not keyed)
    for wire in wires:
        op.AddWire(wire)
    op.Build()
    return op


def _aligned_circles(sections: list[SketchFace]) -> list[SketchFace]:
    """Circle sections rebuilt with each seam lined up: a loft joins a
    circle's seam vertex to its neighbour's, so a seam turned with its
    section (a turned placement) twists the loft. Circle to circle, a
    turned circle made a hyperboloid of another volume (M2b Task 4:
    15708 for 21991mm3); rect to circle, the volume moved by 4e-4 with the
    turn and a sliver face came and went (fix round 1).

    The reference is the first section that is not a circle, its seam
    direction from its centroid to the start of its wire's first edge
    (`_cycle`), or the first section when all are circles. That direction
    is carried section by section away from the reference
    (`_transported`), and each circle's u is turned to it (kept where it
    vanishes); the
    section's own frame, turn included, still gives the caps their
    frames."""
    def is_circle(s):
        return s.primitive is not None and s.primitive[0] == "circle"

    ref = next((i for i, s in enumerate(sections) if not is_circle(s)), 0)
    seams: dict[int, tuple] = {}
    if is_circle(sections[ref]):
        seams[ref] = sections[ref].frame.u
    else:
        _, edge = _cycle(None, sections[ref])[0]
        p = BRep_Tool.Pnt_s(TopExp.FirstVertex_s(edge, True))
        c = centroid(sections[ref].face)
        seams[ref] = (p.X() - c[0], p.Y() - c[1], p.Z() - c[2])
    out = list(sections)
    for order in (range(ref + 1, len(sections)), range(ref - 1, -1, -1)):
        prev = ref
        for i in order:
            section = sections[i]
            f = section.frame
            d = _transported(seams[prev], sections[prev].frame.n, f.n)
            seams[i] = d
            prev = i
            if not is_circle(section) or sum(c * c for c in d) ** 0.5 < 1e-9:
                continue
            turn = math.degrees(math.atan2(sum(a * b for a, b in zip(d, f.v)), sum(a * b for a, b in zip(d, f.u))))
            kind, dims = section.primitive
            out[i] = sketch_face(kind, dims, f.turned(turn))
    return out


def _transported(d, n0, n1) -> tuple:
    """The direction `d` carried from a plane of normal `n0` into one of
    normal `n1` by the least turn taking `n0` to `n1` (Rodrigues, about
    n0 x n1), so a seam follows a bending loft (an arch's sections at right
    angles); where the normals are parallel or opposite, `d` projected into
    the new plane."""
    axis = (n0[1] * n1[2] - n0[2] * n1[1], n0[2] * n1[0] - n0[0] * n1[2], n0[0] * n1[1] - n0[1] * n1[0])
    sin = sum(c * c for c in axis) ** 0.5
    cos = sum(a * b for a, b in zip(n0, n1))
    if sin > 1e-9:
        k = tuple(c / sin for c in axis)
        kd = sum(a * b for a, b in zip(k, d))
        kxd = (k[1] * d[2] - k[2] * d[1], k[2] * d[0] - k[0] * d[2], k[0] * d[1] - k[1] * d[0])
        d = tuple(cos * a + sin * b + kd * (1 - cos) * c for a, b, c in zip(d, kxd, k))
    along = sum(a * b for a, b in zip(d, n1))
    return tuple(a - along * b for a, b in zip(d, n1))


def _cycle(feature, sf: SketchFace) -> list:
    """`[(key, edge)]` round the section's outer wire, in the order the
    wire runs (`BRepTools_WireExplorer`), each edge oriented as the wire
    uses it, counterclockwise about the section's n (reversed when the
    wire runs the other way, judged by the signed area of points sampled
    along it, in the frame's (u, v))."""
    wire = BRepTools.OuterWire_s(sf.face)
    explorer = BRepTools_WireExplorer(wire, sf.face)
    out = []
    while explorer.More():
        edge = TopoDS.Edge(explorer.Current())
        key = next((k for k, e in sf.edges.items() if e.IsSame(edge)), _NO_KEY)
        if key is _NO_KEY:
            raise KernelOpError(feature, "loft failed: a section's wire has an edge that is not one of its sketch's edges")
        out.append((key, edge))
        explorer.Next()
    if _signed_area(sf.frame, [e for _, e in out]) < 0:
        out = [(k, TopoDS.Edge(e.Reversed())) for k, e in reversed(out)]
    return out


_NO_KEY = object()


def _signed_area(frame, edges: list) -> float:
    """The shoelace area, in `frame`'s (u, v), of points sampled along
    `edges` in the order and direction they run: positive when they run
    counterclockwise about its n."""
    pts = []
    for edge in edges:
        curve = BRepAdaptor_Curve(edge)
        t0, t1 = curve.FirstParameter(), curve.LastParameter()
        if edge.Orientation() == TopAbs_REVERSED:
            t0, t1 = t1, t0
        for k in range(8):
            p = curve.Value(t0 + (t1 - t0) * k / 8)
            rel = (p.X() - frame.origin[0], p.Y() - frame.origin[1], p.Z() - frame.origin[2])
            pts.append((sum(a * b for a, b in zip(rel, frame.u)), sum(a * b for a, b in zip(rel, frame.v))))
    return sum(p[0] * q[1] - q[0] * p[1] for p, q in zip(pts, pts[1:] + pts[:1])) / 2


def _section_wires(feature, head: str, sections: list[SketchFace], keyed: bool) -> tuple[list, list]:
    """`(wires, keys)`: each section's outer wire rebuilt to run the same
    way round along the loft, and with `keyed` to start at the first
    section's first key and run through the keys in its order; `keys` in
    that order ([] unkeyed).

    Which way round: each wire counterclockwise about its section's n
    (`_cycle`), reversed where the loft travels along the section's −n
    and the first section's along its +n, or the other way (the travel at
    a section is from the section before it to the one after, centroid to
    centroid). A section whose plane holds that travel direction is
    refused: which way round it runs along the loft is undefined."""
    centres = [centroid(s.face) for s in sections]
    signs = []
    for i, section in enumerate(sections):
        a, b = centres[max(i - 1, 0)], centres[min(i + 1, len(sections) - 1)]
        travel = [q - p for p, q in zip(a, b)]
        along = sum(x * y for x, y in zip(travel, section.frame.n))
        if abs(along) <= 1e-9 * max(sum(c * c for c in travel) ** 0.5, 1e-300):
            raise KernelOpError(feature, head).explained(
                head, f"loft section {i}'s plane runs along the loft (it holds the direction to its neighbours), "
                      "so which way round it runs is undefined; tilt it")
        signs.append(along > 0)
    cycles = []
    for sign, section in zip(signs, sections):
        cycle = _cycle(feature, section)
        if sign != signs[0]:
            cycle = [(k, TopoDS.Edge(e.Reversed())) for k, e in reversed(cycle)]
        cycles.append(cycle)
    keys: list = []
    if keyed:
        keys = [k for k, _ in cycles[0]]
        for i, cycle in enumerate(cycles[1:], 1):
            order = [k for k, _ in cycle]
            start = next((j for j, k in enumerate(order) if type(k) is type(keys[0]) and k == keys[0]), None)
            rotated = cycle if start is None else cycle[start:] + cycle[:start]
            if start is not None and [k for k, _ in rotated] != keys and \
                    [k for k, _ in reversed(rotated[1:])] == keys[1:]:
                raise KernelOpError(feature, head).explained(
                    head, f"loft section {i} faces the other way to section 0 along the loft, so its keys run the "
                          f"other way round (section 0: {', '.join(map(str, keys))}; section {i}: "
                          f"{', '.join(map(str, order))}) and its sides cannot be paired by key; place it on a frame "
                          "facing the same way as section 0's")
            if start is None or [k for k, _ in rotated] != keys:
                raise KernelOpError(feature, head).explained(
                    head, f"loft sections 0 and {i} have the same keys in a different order round their outlines "
                          f"(section 0: {', '.join(map(str, keys))}; section {i}: {', '.join(map(str, order))}), so "
                          "their sides cannot be paired by key")
            cycles[i] = rotated
    wires = []
    builder = BRep_Builder()
    for cycle in cycles:
        wire = TopoDS_Wire()
        builder.MakeWire(wire)
        for _, edge in cycle:
            builder.Add(wire, edge)
        wire.Closed(True)
        wires.append(wire)
    return wires, keys


def _require_paired(feature, head: str, op, face, key, sections: list[SketchFace], i: int, ruled: bool) -> None:
    """The side OCCT generated from section `i`'s edge `key` joins that
    key's edge in each section it spans, else `feature-failed`: the
    builder paired the keys. A ruled loft's side is bounded by the edge
    of section `i` and of the next (read from the topology: its edges are
    the sections' own); a smooth loft rebuilds every edge, so its one side
    per key must be among what the builder's history says each section's
    `key` edge generated (`Generated(edge)`). Never matched by geometry."""
    if ruled:
        bounded = edges_of(face)
        joined = all(any(s.edges[key].IsSame(e) for e in bounded) for s in (sections[i], sections[i + 1]))
    else:
        joined = all(any(FaceKey(face) == FaceKey(g) for g in _faces(op.Generated(s.edges[key]))) for s in sections)
    if not joined:
        raise KernelOpError(feature, f"{head}: the side swept from sketch edge {key!r} of section {i} does not join "
                                     "that key's edge in the sections it spans")


def _require_uncrossed(feature, head: str, shape, wires: list, ruled: bool, keyed: bool,
                       sections: list[SketchFace], keys: list) -> None:
    """A loft whose sides cross each other (`BRepAlgoAPI_Check` finds a
    self-intersection) is `feature-failed`, naming the segment: for a
    ruled loft of more than two sections, the first pair whose own loft
    crosses; else the first and last sections. The hint says why: a keyed
    pair whose frames are not turned but whose keys sit at other places
    round them (`_keys_moved`) is twisted by its keys, not a turn. A smooth loft's sides can
    cross where its sections' corners never would: its B-spline sides
    overshoot a section (2 x 2, 2 x 2, 2 x 11mm, 2mm apart, bulged 0.056mm
    past the last: the M2b Task 4 fuzz)."""
    check = BRepAlgoAPI_Check(shape)
    if check.IsValid():
        return
    statuses = {r.GetCheckStatus() for r in check.Result()}
    if BOPAlgo_SelfIntersect not in statuses:
        raise KernelOpError(feature, f"{head}: result is not a valid solid "
                                     f"({', '.join(sorted(s.name for s in statuses))})")
    pair = (0, len(wires) - 1)
    if ruled and len(wires) > 2:
        for i in range(len(wires) - 1):
            if not BRepAlgoAPI_Check(_thru(wires[i:i + 2], True, keyed).Shape()).IsValid():
                pair = (i, i + 1)
                break
    if not ruled:  # a smooth loft of 3 or more sections (2 are always ruled)
        hint = "a smooth loft's sides curve through its sections and can overshoot them: use ruled=True"
    elif keyed and keys and _keys_moved(sections[pair[0]], sections[pair[1]], keys[0]):
        hint = (f"section {pair[1]}'s keyed edges sit at other places round it than section {pair[0]}'s, though it "
                "is not turned: pairing them by key twists the loft; key the edges alike round each section")
    elif keyed:
        hint = "a keyed loft pairs each key's edges: turn the sections less, or use sketches with different keys"
    else:
        hint = "the sections are too different for the kernel to join"
    raise KernelOpError(feature, head).explained(
        head, f"loft sides cross each other between sections {pair[0]} and {pair[1]} ({hint})")


def _keys_moved(a: SketchFace, b: SketchFace, key) -> bool:
    """Whether sections `a` and `b` are not turned from each other (`b`'s
    u, carried into `a`'s plane, is `a`'s u, to 1e-6 rad) while the edge
    `key` lies in another direction from each one's centre (its midpoint's
    angle in its own frame's (u, v) differs by more than 1e-6 rad)."""
    u = _transported(b.frame.u, b.frame.n, a.frame.n)
    turn = math.atan2(sum(x * y for x, y in zip(u, a.frame.v)), sum(x * y for x, y in zip(u, a.frame.u)))
    if abs(turn) > 1e-6:
        return False

    def angle(sf):
        curve = BRepAdaptor_Curve(sf.edges[key])
        p = curve.Value((curve.FirstParameter() + curve.LastParameter()) / 2)
        c = centroid(sf.face)
        rel = (p.X() - c[0], p.Y() - c[1], p.Z() - c[2])
        return math.atan2(sum(x * y for x, y in zip(rel, sf.frame.v)), sum(x * y for x, y in zip(rel, sf.frame.u)))

    diff = (angle(b) - angle(a) + math.pi) % (2 * math.pi) - math.pi
    return abs(diff) > 1e-6


def _planar_sides(feature, head: str, shape, caps: set) -> tuple:
    """`(shape, image_of)`: `shape` with every face but the `caps` that
    OCCT made as a B-spline yet is planar within `PLANAR` (`_plane_of`)
    rebuilt as a face on a true `Geom_Plane`, substituted with
    `BRepTools_ReShape`; `image_of` maps each face of `shape` to its face
    in the result through the substitution recorded there
    (`ReShape.Value`), never by geometry (controller decision:
    OCCT's loft sides are always B-splines, so a planar one could not be
    placed on, drafted, opened by a shell or merged with a coplanar face).

    Every straight edge all of whose faces are then planes (a planar
    side's every edge, and the cap edges between planar sides) is rebuilt
    too, as a fresh line between the same vertices, and every face
    holding one is rebuilt on its plane with the fresh edges: ThruSections
    gives those edges B-spline rulings and parameter curves on the
    B-splines, and a thick solid (`Shell`) opening such a plane side
    silently left the solid whole until they were fresh (measured, M2b
    Task 4). Other edges (a cap's arc next to a curved side) and faces are
    kept. Each rebuilt face must hold every edge within `PLANAR` of its
    plane; the result must be one valid solid whose every face is the
    image of exactly one face of `shape`; else `feature-failed`."""
    planes: dict[FaceKey, gp_Pln] = {}
    splines = set()
    for face in faces_of(shape):
        adaptor = BRepAdaptor_Surface(face)
        if adaptor.GetType() == GeomAbs_Plane:
            planes[FaceKey(face)] = adaptor.Plane()
        elif FaceKey(face) not in caps and (plane := _plane_of(face)) is not None:
            planes[FaceKey(face)] = plane
            splines.add(FaceKey(face))
    if not splines:
        return shape, lambda face: TopoDS.Face(face)
    ancestors = AncestorMap()
    TopExp.MapShapesAndAncestors_s(shape, TopAbs_EDGE, TopAbs_FACE, ancestors)
    fresh: dict[FaceKey, TopoDS_Edge] = {}  # FaceKey only as an IsSame key for the edge
    touched = set(splines)
    for i in range(1, ancestors.Extent() + 1):
        edge = TopoDS.Edge(ancestors.FindKey(i))
        faces = [FaceKey(TopoDS.Face(f)) for f in shapes_of(ancestors.FindFromIndex(i))]
        if not all(f in planes for f in faces) or not _straight(edge):
            continue
        forward = TopoDS.Edge(edge.Oriented(TopAbs_FORWARD))
        fresh[FaceKey(edge)] = BRepBuilderAPI_MakeEdge(TopExp.FirstVertex_s(forward),
                                                       TopExp.LastVertex_s(forward)).Edge()
        touched.update(faces)
    reshape = BRepTools_ReShape()
    for face in faces_of(shape):
        if FaceKey(face) not in touched:
            continue
        new = _plane_face(feature, head, face, planes[FaceKey(face)], fresh)
        reshape.Replace(face, new)
    result = reshape.Apply(shape)
    images = {}
    for face in faces_of(shape):
        image = reshape.Value(face)
        if image.IsNull() or image.ShapeType() != TopAbs_FACE:
            raise KernelOpError(feature, f"{head}: a side was lost rebuilding the planar sides")
        images[FaceKey(face)] = TopoDS.Face(image)
    if {FaceKey(f) for f in images.values()} != {FaceKey(f) for f in faces_of(result)} or \
            len({FaceKey(f) for f in images.values()}) != len(images):
        raise KernelOpError(feature, f"{head}: rebuilding the planar sides changed the loft's faces")
    if not (sound_solid(result) and BRepAlgoAPI_Check(result).IsValid()):
        raise KernelOpError(feature, f"{head}: rebuilding the planar sides made an invalid solid")
    return result, lambda face: images[FaceKey(TopoDS.Face(face))]


def _plane_face(feature, head: str, face, plane: gp_Pln, fresh: dict) -> TopoDS_Face:
    """`face` rebuilt on `plane` (the plane's natural normal is the old
    surface's, so the face keeps its orientation), its one wire's edges
    replaced by their `fresh` lines where there is one, each in the same
    orientation."""
    forward = TopoDS.Face(face.Oriented(TopAbs_FORWARD))
    wires = [w for w in _children(forward)]
    if len(wires) != 1:
        raise KernelOpError(feature, f"{head}: a loft face to rebuild has {len(wires)} wires, expected 1")
    old = TopoDS.Wire(wires[0])
    wire = TopoDS_Wire()
    builder = BRep_Builder()
    builder.MakeWire(wire)
    for child in _children(old):
        edge = TopoDS.Edge(child)
        new = fresh.get(FaceKey(edge))
        builder.Add(wire, edge if new is None else TopoDS.Edge(new.Oriented(edge.Orientation())))
    wire.Closed(True)
    wire.Orientation(old.Orientation())
    make = BRepBuilderAPI_MakeFace(Geom_Plane(plane), wire, True)
    if not make.IsDone():
        raise KernelOpError(feature, f"{head}: a planar face could not be rebuilt on its plane")
    new_face = make.Face()
    _require_on_plane(feature, head, new_face, plane)
    for edge in edges_of(new_face):
        BRepLib.BuildPCurveForEdgeOnPlane_s(edge, new_face)
    new_face.Orientation(face.Orientation())
    return new_face


def _children(shape) -> list:
    """`shape`'s direct sub-shapes, each oriented as `shape` uses it."""
    out, it = [], TopoDS_Iterator(shape)
    while it.More():
        out.append(it.Value())
        it.Next()
    return out


def _straight(edge) -> bool:
    """Whether `edge` is a straight segment between its ends: a line, or
    a curve whose points (9 along it) lie within `PLANAR` of its chord."""
    curve = BRepAdaptor_Curve(edge)
    if curve.GetType() == GeomAbs_Line:
        return True
    t0, t1 = curve.FirstParameter(), curve.LastParameter()
    a, b = curve.Value(t0), curve.Value(t1)
    chord = gp_Vec(a, b)
    length = chord.Magnitude()
    if length < 1e-9:
        return False
    for k in range(1, 8):
        p = curve.Value(t0 + (t1 - t0) * k / 8)
        if gp_Vec(a, p).Crossed(chord).Magnitude() / length > PLANAR:
            return False
    return True


def _plane_of(face) -> gp_Pln | None:
    """The plane a B-spline face lies in, within `PLANAR`, or None: the
    plane through the surface's point at the middle of its face's
    parameter range, normal to it there (so the face keeps its
    orientation), when every pole of the surface lies within `PLANAR` of
    it (a non-rational B-spline, or one with positive weights, lies in its
    poles' convex hull, so the whole surface does). Poles, not
    `GeomLib_IsPlanarSurface`, whose fit reported a bilinear patch whose
    poles are coplanar to 1e-15mm as off its plane by 1e-7 to 1e-6mm."""
    adaptor = BRepAdaptor_Surface(face, False)
    if adaptor.GetType() != GeomAbs_BSplineSurface:
        return None
    spline = adaptor.BSpline()
    rational = spline.IsURational() or spline.IsVRational()
    poles = []
    for i in range(1, spline.NbUPoles() + 1):
        for j in range(1, spline.NbVPoles() + 1):
            if rational and spline.Weight(i, j) <= 0:
                return None
            poles.append(spline.Pole(i, j))
    u0, u1, v0, v1 = BRepTools.UVBounds_s(face)
    props = GeomLProp_SLProps(spline, (u0 + u1) / 2, (v0 + v1) / 2, 1, 1e-9)
    if not props.IsNormalDefined():
        return None
    plane = gp_Pln(props.Value(), props.Normal())
    if any(plane.Distance(p) > PLANAR for p in poles):
        return None
    return plane


def _require_on_plane(feature, head: str, face, plane: gp_Pln) -> None:
    for edge in edges_of(face):
        curve = BRepAdaptor_Curve(edge)
        t0, t1 = curve.FirstParameter(), curve.LastParameter()
        for k in range(9):
            if plane.Distance(curve.Value(t0 + (t1 - t0) * k / 8)) > PLANAR:
                raise KernelOpError(feature, f"{head}: a side OCCT reports planar strays from its plane")


# --- sweeps along a spine ----------------------------------------------------------------------------------------

def scaled_section(sf: SketchFace, frame, ku: float, kv: float) -> SketchFace:
    """`sf` scaled about `frame`'s origin by `ku` along its u and `kv` along its v (both 1: itself), each keyed edge
    mapped to its image, so a guided sweep's sections keep their keys."""
    from OCP.BRepBuilderAPI import BRepBuilderAPI_GTransform
    from OCP.gp import gp_GTrsf

    if abs(ku - 1) < 1e-12 and abs(kv - 1) < 1e-12:
        return sf
    if abs(ku - kv) < 1e-12:
        trsf = gp_Trsf()
        trsf.SetScale(gp_Pnt(*frame.origin), ku)
        op = BRepBuilderAPI_Transform(sf.face, trsf, True)
    else:
        g = gp_GTrsf()
        for axis, k in ((frame.u, ku), (frame.v, kv)):
            step = gp_GTrsf()
            step.SetAffinity(gp_Ax2(gp_Pnt(*frame.origin), gp_Dir(*axis)), k)
            g = step.Multiplied(g)
        op = BRepBuilderAPI_GTransform(sf.face, g, True)
    face = TopoDS.Face(op.Shape())
    edges = {}
    for key, edge in sf.edges.items():
        images = shapes_of(op.Modified(edge))
        edges[key] = TopoDS.Edge(images[0]) if images else edge
    return SketchFace(face, edges, sf.frame)


def _pipe(spine_wire: TopoDS_Wire, sections: list, track, at_vertices: bool):
    """`BRepOffsetAPI_MakePipeShell` along `spine_wire` (corrected Frenet), built and closed into a solid: each
    section's outer wire added where it lies (`at_vertices`: at the place `track` gives its `at`), else the one
    profile at the start."""
    from OCP.BRepBuilderAPI import BRepBuilderAPI_MakeVertex

    op = BRepOffsetAPI_MakePipeShell(spine_wire)
    op.SetMode(False)
    for at, sf in sections:
        w = BRepTools.OuterWire_s(sf.face)
        if at_vertices:
            p, _ = track.at(at)
            op.Add(w, BRepBuilderAPI_MakeVertex(gp_Pnt(*p)).Vertex(), False, False)
        else:
            op.Add(w, False, False)
    op.Build()
    return op


def outline(sf: SketchFace, frame, per_edge: int = 24) -> list:
    """A section's outer loop as points (u, v) in `frame` (the spine's own there), `per_edge` along each edge."""
    out = []
    explorer = BRepTools_WireExplorer(BRepTools.OuterWire_s(sf.face))
    while explorer.More():
        curve = BRepAdaptor_Curve(explorer.Current())
        a, b = curve.FirstParameter(), curve.LastParameter()
        if explorer.Current().Orientation() == TopAbs_REVERSED:
            a, b = b, a
        for k in range(per_edge):
            p = curve.Value(a + (b - a) * k / per_edge)
            d = [c - o for c, o in zip((p.X(), p.Y(), p.Z()), frame.origin)]
            out.append((sum(x * y for x, y in zip(d, frame.u)), sum(x * y for x, y in zip(d, frame.v))))
        explorer.Next()
    return out


def sweep(feature: Hashable, spine_wire: TopoDS_Wire, sections: list[tuple[float, SketchFace]], *, closed: bool,
          keyed: bool, track=None, smooth: bool = False, end=None) -> TaggedShape:
    """A solid swept along `spine_wire` (`BRepOffsetAPI_MakePipeShell`, corrected Frenet: the profile carried by
    the least rotation). One section: the profile, at the start. Several, each `(at, face)` placed where it lies
    along the spine (`at` mm from its start; `track` reads the place): with `smooth`, one sweep through them all
    (OCCT blends a smooth law through every section: a guide's stations); else the spine is cut at each section
    and each piece swept from its section to the next (OCCT's smooth law overshoots a section held constant: 11mm
    circles at 0 and 200mm and 9mm ones at 260 and 300 bulged to 14.7mm between the first two), the last section
    held to the end, and the pieces sewn into one solid with no face between them. A closed spine makes a ring.

    Faces: `start` and `end` unless closed, and the sides: each face `Generated` by its piece's first section's
    edges, `side[key]` when `keyed`, else plain `side`. Frames: `start` and `end` by the cap-frame rule with the first
    section's frame and with `end`, the last section's as it lies where the spine ends (None: no nominal frame). A result that is not one valid solid of positive volume is `feature-failed`."""
    head = "sweep failed"
    counts = {len(s.edges) for _, s in sections}
    if len(counts) > 1:
        listed = ", ".join(f"{len(s.edges)} at {at:g}mm" for at, s in sections)
        raise KernelOpError(feature, f"{head}: its sections have different numbers of edges ({listed}): a sweep "
                                     f"blends each section's edges into the next's, one to one")
    with _kernel_errors(feature, head):
        if len(sections) == 1 or smooth:
            pieces = [(_pipe(spine_wire, sections, track, len(sections) > 1), sections[0][1])]
        else:
            stops = [at for at, _ in sections] + ([track.length] if sections[-1][0] < track.length - 1e-6 else [])
            pieces = []
            for i, (a, b) in enumerate(zip(stops, stops[1:])):
                part = sections[i:i + 2] if i + 1 < len(sections) else sections[i:i + 1]
                pieces.append((_pipe(track.piece(a, b), part, track, len(part) > 1), sections[i][1]))
        for op, _ in pieces:
            if not op.IsDone():
                raise KernelOpError(feature, f"{head}: OpenCascade could not sweep the profile along the spine")
            if not op.MakeSolid():
                raise KernelOpError(feature, f"{head}: the swept profile does not close into a solid")
        if len(pieces) == 1:
            op = pieces[0][0]
            shape = _shape_or_raise(op, feature, head, build=False)

            def image(face):
                return face
        else:
            inner = {FaceKey(TopoDS.Face(op.LastShape())) for op, _ in pieces[:-1]}
            inner |= {FaceKey(TopoDS.Face(op.FirstShape())) for op, _ in pieces[1:]}
            sewing = BRepBuilderAPI_Sewing(SEW_TOL)
            for op, _ in pieces:
                for face in faces_of(op.Shape()):
                    if FaceKey(face) not in inner:
                        sewing.Add(face)
            sewing.Perform()
            shells = shells_of(sewing.SewedShape())
            if len(shells) != 1 or sewing.NbFreeEdges() or sewing.NbMultipleEdges():
                raise KernelOpError(feature, f"{head}: its pieces, section to section, did not sew into one closed "
                                             f"shell")
            fixer = ShapeFix_Solid()
            shape = fixer.SolidFromShell(shells[0])
            expected = sum(volume(op.Shape()) for op, _ in pieces)
            if not sound_solid(shape) or abs(volume(shape) - expected) > 1e-6 * expected:
                raise KernelOpError(feature, f"{head}: its sewn pieces are not one valid solid of their volume")

            def image(face):
                return sewing.Modified(face) if sewing.IsModified(face) else face
        names = _Names(feature, head, "sweep")
        if not closed:
            names.name(image(pieces[0][0].FirstShape()), Tag(feature, "start"))
            names.name(image(pieces[-1][0].LastShape()), Tag(feature, "end"))
        for op, first in pieces:
            for key, edge in first.edges.items():
                for face in _faces(op.Generated(edge)):
                    face = TopoDS.Face(image(face))
                    if FaceKey(face) not in names.roles:
                        names.name(face, Tag(feature, "side", key=key) if keyed and key is not None
                                   else Tag(feature, "side"))
        tagged = names.tagged(shape)
        frames = dict(tagged.frames)
        for role, cap, frame in () if closed else (("start", pieces[0][0].FirstShape(), sections[0][1].frame),
                                                   ("end", pieces[-1][0].LastShape(), end)):
            if frame is not None:
                outward = plane_normal(TopoDS.Face(image(cap)))
                frames[Tag(feature, role)] = cap_frame(frame, sum(a * b for a, b in zip(outward, frame.n)) < 0)
        return TaggedShape(tagged.shape, tagged.table, frames)

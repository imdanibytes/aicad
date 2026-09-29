"""History-tagging cores of the M2b sweeps (spec §3.4, §5.2): a tapered
prism, a revolve and a loft. Each names every face of its solid from the
OCCT builder's own history and raises `feature-failed` when the history
leaves a face unnamed, names one twice, or a keyed sketch edge sweeps
other than the expected number of faces, as `ops._prism` does: there is no
geometric fallback (the M2b Task 1 spike, `docs/milestone-2b-spike.md`).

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
- `loft` is `BRepOffsetAPI_ThruSections`, keyed through `GeneratedFace`.
"""
import math
from collections.abc import Hashable

from OCP.BRepAlgoAPI import BRepAlgoAPI_Check
from OCP.BRepCheck import BRepCheck_Analyzer
from OCP.BRepOffsetAPI import BRepOffsetAPI_DraftAngle, BRepOffsetAPI_ThruSections
from OCP.BRepPrimAPI import BRepPrimAPI_MakeRevol
from OCP.BRepTools import BRepTools
from OCP.gp import gp_Ax1, gp_Dir, gp_Pln, gp_Pnt
from OCP.ShapeFix import ShapeFix_Shape
from OCP.TopAbs import TopAbs_FACE
from OCP.TopoDS import TopoDS

from aicad.kernel.faces import FaceKey, faces_of, is_planar, is_valid, solids_of, volume
from aicad.kernel.frames import face_frame
from aicad.kernel.history import shapes_of
from aicad.kernel.ops import CONE_MIN_DR, _kernel_errors, _primitive_cone, _prism, _require_positive, _shape_or_raise
from aicad.kernel.sketch import SketchFace, closing_depth  # noqa: F401  (closing_depth: sweeps' public name for it)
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


# `BRepOffsetAPI_DraftAngle` leaves a face untouched (no image at all) for a
# draft angle below 1e-4 rad, whatever the face's size (measured, M2b Task 2):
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

    DraftAngle's limits (M2b Task 2): a taper of at most `MIN_TAPER` it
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
        for face in sides:
            op.Add(face, gp_Dir(*n), math.radians(taper), gp_Pln(sf.frame.ax3()))
            if not op.AddDone():
                raise KernelOpError(feature, f"{head}: {roles[FaceKey(face)]} cannot be tapered ({op.Status().name})")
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
    6deg over 32mm, not over 16mm or 64mm: the fuzz, M2b Task 2); the fix
    rebuilds only that face's parameter curves. A repair that changes the
    volume or the faces (it cut DraftAngle's narrowed circle, before
    circles became cones, to a sliver) is refused, and so is any result
    whose fault is elsewhere (a planar face, a face the draft did not
    make, or the solid as a whole)."""
    if is_valid(shape) and volume(shape) > 0 and len(solids_of(shape)) == 1:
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
    `frame.point(0, offset)` (spec §3.4, M2 decision 2026-09-29).

    Faces: `side[key]`, the face each keyed edge sweeps (an edge on the
    axis sweeps none, so its `side[key]` has no face); `start` (the sketch
    face) and `end` (where it stops) only when `angle < 360`. Each side is
    read from the sweep itself (`MakeRevol.Revol().Shape(edge)`), which is
    complete; `MakeRevol.Generated` is not at 360deg (the M2b spike). The
    sweep's shape for an on-axis edge is null (its `ShapeType()` would
    crash OCCT, so it is only asked `IsNull()`)."""
    if axis not in ("u", "v"):
        raise KernelOpError(feature, f"revolve axis must be 'u' or 'v', got {axis!r}")
    if not 0 < angle <= 360:
        raise KernelOpError(feature, f"revolve angle must be in (0, 360]deg, got {angle:g}deg")
    head = f"revolve angle={angle:g}deg failed"
    f = sf.frame
    point, direction = (f.point(offset, 0), f.v) if axis == "v" else (f.point(0, offset), f.u)
    with _kernel_errors(feature, head):
        op = BRepPrimAPI_MakeRevol(sf.face, gp_Ax1(gp_Pnt(*point), gp_Dir(*direction)),
                                   2 * math.pi if angle == 360 else math.radians(angle))
        shape = _shape_or_raise(op, feature, head)
        sweep = op.Revol()
        names = _Names(feature, head, "revolve")
        for key, edge in sf.edges.items():
            swept = sweep.Shape(edge)
            if swept.IsNull():  # an edge on the axis sweeps no face: known, with none
                names.empty.append(Tag(feature, "side", key=key, index=index))
                continue
            if swept.ShapeType() != TopAbs_FACE:
                raise KernelOpError(feature, f"{head}: sketch edge {key!r} swept a {swept.ShapeType().name}, expected a face")
            names.name(swept, Tag(feature, "side", key=key, index=index))
        if angle < 360:
            names.name(op.FirstShape(), Tag(feature, "start", index=index))
            names.name(op.LastShape(), Tag(feature, "end", index=index))
        return names.tagged(shape)


def loft(feature: Hashable, sections: list[SketchFace], ruled: bool, *, keyed: bool) -> TaggedShape:
    """A solid through the sections' boundaries, in order
    (`BRepOffsetAPI_ThruSections`). Faces: `start` (the first section,
    `FirstShape`), `end` (the last, `LastShape`) and the sides.

    With `keyed` (every section has the same edge keys, in the same
    order), OCCT pairs the edges in the wires' own order
    (`CheckCompatibility(False)`: with it on, OCCT may shift a wire's start
    and so re-pair the keys), and `side[key]` is `GeneratedFace(edge)` of
    that key's edge in every section but the last: one face per segment of
    a ruled loft, one face in all for a smooth one. Without `keyed`, OCCT
    matches the wires itself and every face `Generated` from any section
    edge is plain `side`."""
    if len(sections) < 2:
        raise KernelOpError(feature, f"a loft needs at least 2 sections, got {len(sections)}")
    head = "loft failed"
    keys = list(sections[0].edges)
    if keyed and any(list(s.edges) != keys for s in sections):
        raise KernelOpError(feature, f"{head}: keyed sides need every section to have the edge keys {keys}")
    with _kernel_errors(feature, head):
        op = BRepOffsetAPI_ThruSections(True, ruled)
        op.CheckCompatibility(not keyed)
        for section in sections:
            op.AddWire(BRepTools.OuterWire_s(section.face))
        shape = _shape_or_raise(op, feature, head)
        if not BRepAlgoAPI_Check(shape).IsValid():
            raise KernelOpError(feature, f"{head}: result is not a valid solid")
        names = _Names(feature, head, "loft")
        names.name(op.FirstShape(), Tag(feature, "start"))
        names.name(op.LastShape(), Tag(feature, "end"))
        if keyed:
            expected = len(sections) - 1 if ruled else 1
            for key in keys:
                images = []
                for section in sections[:-1]:
                    image = op.GeneratedFace(section.edges[key])
                    if not image.IsNull() and not any(FaceKey(TopoDS.Face(image)) == FaceKey(i) for i in images):
                        images.append(TopoDS.Face(image))
                if len(images) != expected:
                    raise KernelOpError(feature, f"{head}: sketch edge {key!r} swept {len(images)} faces, expected {expected}")
                for image in images:
                    names.name(image, Tag(feature, "side", key=key))
        else:
            seen: set[FaceKey] = set()
            for section in sections:
                for edge in section.edges.values():
                    for image in _faces(op.Generated(edge)):
                        if FaceKey(image) not in seen:
                            seen.add(FaceKey(image))
                            names.name(image, Tag(feature, "side"))
        return names.tagged(shape)

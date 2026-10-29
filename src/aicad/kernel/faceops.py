"""History-tagging cores of the M2b face tools (spec §3.4 "Split and
Draft"): split faces along a plane, and draft (tilt) planar faces about a
neutral plane. Both carry every tag through the builder's own history
(`history.propagate`) and name nothing by geometric matching (the M2b Task
1 spike, `docs/milestone-2b-spike.md`).

The routes, and why (the spike):
- `split_faces` is `BRepFeat_SplitShape`, fed the edges
  `BRepAlgoAPI_Section` generates on each face from the plane: it returns
  one solid of the same volume, and each face's pieces are its
  `Modified`. (M2b Task 5 hardened it: every face must be crossed, the
  misses listed in one `no-effect`; each piece is checked to lie on its
  side; `ops.fuse` keeps the edges between pieces.) The BOP splitter (`BRepAlgoAPI_Splitter` per face, the body
  rebuilt with `BRepTools_ReShape`) was the other route: its history maps
  a face to a compound, not to its pieces, it can hand back a compound
  instead of a solid, and a plane in the face's own plane breaks the solid.
- `draft` is `BRepOffsetAPI_DraftAngle`, one `Add` per face. It reports a
  drafted face as `Generated` from its face, its neighbours as `Modified`.
  It also drafts every face joined to a drafted one by a smooth edge, and
  `SplitShape` makes the edge between two pieces of one face smooth (CN):
  so `split_faces` marks those edges as creases (C0) on its own, new,
  edges, else drafting a piece would tilt its sibling too.
"""
import math
from collections.abc import Hashable

from OCP.BRep import BRep_Builder, BRep_Tool
from OCP.BRepAlgoAPI import BRepAlgoAPI_Section
from OCP.BRepFeat import BRepFeat_SplitShape
from OCP.BRepOffsetAPI import BRepOffsetAPI_DraftAngle
from OCP.GeomAbs import GeomAbs_C0
from OCP.gp import gp_Dir, gp_Pln
from OCP.collections import IndexedDataMap_TopoDS_Shape_List_TopoDS_Shape_TopTools_ShapeMapHasher as AncestorMap
from OCP.TopAbs import TopAbs_EDGE, TopAbs_FACE
from OCP.TopExp import TopExp
from OCP.TopoDS import TopoDS, TopoDS_Compound

from aicad.kernel import explain
from aicad.kernel.faces import (
    FaceKey, centroid, edges_of, extent_along, faces_of, is_planar, is_valid, plane_normal, solids_of, volume,
)
from aicad.kernel.frames import Frame
from aicad.kernel.history import propagate, shapes_of
from aicad.kernel.ops import _kernel_errors, _shape_or_raise
from aicad.kernel.ruled_draft import _require_drafted, ruled_along, ruled_draft
from aicad.kernel.tagged import KernelOpError, TaggedShape, drop_tilted_frames
from aicad.refs.faceset import FaceSet
from aicad.refs.tags import Tag


def _side(face, plane: Frame) -> float:
    """The signed distance of `face`'s centroid from `plane`, along its n."""
    return sum((c - o) * n for c, o, n in zip(centroid(face), plane.origin, plane.n))


def _compound(shapes: list):
    builder, out = BRep_Builder(), TopoDS_Compound()
    builder.MakeCompound(out)
    for shape in shapes:
        builder.Add(out, shape)
    return out


def _require_tagged(target: TaggedShape, table, feature: Hashable, head: str) -> None:
    """The completeness guard (as `ops._prism`'s): when every face of
    `target` carried a tag, every face of the result must too; a face the
    history left untagged is `feature-failed`, never a silent loss."""
    if not all(target.table.faces.values()):
        return
    untagged = sum(1 for tags in table.faces.values() if not tags)
    if untagged:
        noun = "face" if untagged == 1 else "faces"
        raise KernelOpError(feature, f"{head}: the history leaves {untagged} {noun} untagged")


def _labelled(faces: list[tuple[str, FaceSet]]) -> list[tuple[str, FaceKey]]:
    """Every face once, with the label of the first ref naming it."""
    out, seen = [], set()
    for label, faceset in faces:
        for key in faceset:
            if key not in seen:
                seen.add(key)
                out.append((label, key))
    return out


# mm: a face is crossed by a split plane when it has points beyond this on
# both sides; a piece may reach this far onto the other side
SPLIT_TOL = 1e-6


def split_faces(target: TaggedShape, faces: list[tuple[str, FaceSet]], plane: Frame, feature: Hashable,
                at_label: str = "the split plane") -> TaggedShape:
    """Split each face in `faces` along `plane` (spec §3.4). The body's
    geometry is unchanged (its volume is checked, 1e-9 relative). Each
    piece keeps every tag of its face and gains `Tag(feature, side)` and
    `Tag(feature, side, source=t)` for each tag `t` of its face, `side`
    being `above` when its centroid lies on the plane's n side, else
    `below`; each piece is then checked to lie wholly on its side (within
    `SPLIT_TOL`), and each face to have pieces on both.

    Every face must be crossed by the plane (points beyond `SPLIT_TOL` on
    both sides; a face may be planar or curved). Those that are not are
    listed, each by its label, in one `no-effect`: `<at_label> misses
    <label> (the face lies 6mm above the plane)`, several joined by `; `.
    Any other failure, a piece on the wrong side included, is
    `feature-failed`, never a silent result."""
    head = "split failed"
    labelled = _labelled(faces)
    with _kernel_errors(feature, head):
        misses = [f"{at_label} misses {label} ({explain.explain_split_miss(key.face, plane)})"
                  for label, key in labelled if not _crossed(key.face, plane)]
        if misses:
            raise KernelOpError(feature, "; ".join(misses), code="no-effect")
        section = BRepAlgoAPI_Section(_compound([k.face for _, k in labelled]), gp_Pln(plane.ax3()), False)
        section.Approximation(True)
        section.ComputePCurveOn1(True)
        section.Build()
        if not section.IsDone():
            raise KernelOpError(feature, f"{head}: the plane's section of the faces failed")
        op = BRepFeat_SplitShape(target.shape)
        for label, key in labelled:
            edges = [TopoDS.Edge(e) for e in shapes_of(section.Generated(key.face)) if e.ShapeType() == TopAbs_EDGE]
            if not edges:
                raise KernelOpError(feature, f"{head}: the plane crosses {label}, but its section gave no edge")
            for edge in edges:
                op.Add(edge, key.face)
        shape = _shape_or_raise(op, feature, head)
        before = volume(target.shape)
        if abs(volume(shape) - before) > 1e-9 * max(before, 1.0):
            raise KernelOpError(feature, f"{head}: the split changed the body's volume")
        extra: dict[FaceKey, set[Tag]] = {}
        crease = BRep_Builder()
        for label, key in labelled:
            pieces = [TopoDS.Face(s) for s in shapes_of(op.Modified(key.face)) if s.ShapeType() == TopAbs_FACE]
            if len(pieces) < 2:
                raise KernelOpError(feature, f"{head}: the plane crosses {label}, but it gave "
                                             f"{len(pieces)} piece{'' if len(pieces) == 1 else 's'}")
            tags = target.table.faces.get(key, frozenset())
            sides = set()
            for piece in pieces:
                side = "above" if _side(piece, plane) > 0 else "below"
                _require_on_side(piece, plane, side, label, feature, head)
                sides.add(side)
                extra[FaceKey(piece)] = {Tag(feature, side)} | {Tag(feature, side, t) for t in tags}
            if sides != {"below", "above"}:
                raise KernelOpError(feature, f"{head}: every piece of {label} lies {sides.pop()} the plane")
            _crease(crease, pieces)
        table = propagate(target.table, op, shape, feature, extra)
        _require_tagged(target, table, feature, head)
    return TaggedShape(shape, table, target.frames)


def _crossed(face, plane: Frame) -> bool:
    """`face` has points beyond `SPLIT_TOL` on both sides of `plane`."""
    lo, hi = extent_along(face, plane.origin, plane.n)
    return lo < -SPLIT_TOL and hi > SPLIT_TOL


def _require_on_side(piece, plane: Frame, side: str, label: str, feature: Hashable, head: str) -> None:
    """The post-check on the centroid's classification: every point of a
    `below` piece at most `SPLIT_TOL` above the plane, of an `above` piece
    at most `SPLIT_TOL` below it; otherwise `feature-failed`."""
    lo, hi = extent_along(piece, plane.origin, plane.n)
    wrong = hi if side == "below" else -lo
    if wrong > SPLIT_TOL:
        other = "above" if side == "below" else "below"
        raise KernelOpError(feature, f"{head}: a piece of {label} named {side} reaches {wrong:.3g}mm {other} the plane")


def _crease(builder: BRep_Builder, pieces: list) -> None:
    """Mark each edge two pieces of one face share as a crease (C0), so a
    later draft of one piece does not spread to its sibling. These edges
    are the split's own, new edges: no other shape holds them."""
    for i, a in enumerate(pieces):
        a_edges = edges_of(a)
        for b in pieces[i + 1:]:
            for edge in edges_of(b):
                if any(edge.IsSame(e) for e in a_edges) and BRep_Tool.Continuity_s(edge, a, b) != GeomAbs_C0:
                    builder.Continuity(edge, a, b, GeomAbs_C0)


def _refuse_spread(op, target: TaggedShape, labelled: list[tuple[str, FaceKey]], feature: Hashable) -> None:
    """DraftAngle also tilts every face joined to a drafted one by a smooth
    (tangent) edge, and reports it `Generated` from its face (M2b fix round
    1): never tilt a face nobody named. A face outside `labelled` with a
    `Generated` image is `feature-failed`, naming the drafted face and it.
    (Its `Modified` is checked by `_refuse_tilted`, by its plane: every
    neighbour whose edges move is `Modified`, drafted or not.)"""
    named = {key for _, key in labelled}
    spread = [key for key in target.table.faces
              if key not in named and any(s.ShapeType() == TopAbs_FACE for s in shapes_of(op.Generated(key.face)))]
    if not spread:
        return

    def name(key):
        return explain.face_name(target.table, key.face) or "an untagged face"

    others = ", ".join(name(k) for k in spread)
    fillets = [k for k in spread if not is_planar(k.face)]
    if fillets:
        raise KernelOpError(feature, f"drafting {_drafted_text(labelled)} also tilts {others}: a smooth fillet "
                                     f"({', '.join(name(k) for k in fillets)}) joins it; drafting it would also tilt "
                                     "the fillet, which cannot be drafted; remove or split around the fillet first")
    raise KernelOpError(feature, f"drafting {_drafted_text(labelled)} also tilts {others}, joined to it by a "
                                 "smooth edge: draft both, or break the edge")


def _drafted_text(labelled: list[tuple[str, FaceKey]]) -> str:
    return labelled[0][0] if len(labelled) == 1 else ", ".join(label for label, _ in labelled)


def _refuse_tilted(op, target: TaggedShape, labelled: list[tuple[str, FaceKey]], oriented: dict, feature: Hashable) -> None:
    """The `Modified` half of the refusal to tilt a face nobody named (M2b
    Task 6, controller decision): for every input face not in `labelled`
    whose image survives through `Modified`, a planar face whose plane
    normal turned by more than `PARALLEL` rad is `feature-failed`, the same
    "drafting X also tilts Y". This is validation only: the image comes
    from the history, never from geometry. (No construction is known where
    DraftAngle reports a tilted face this way; it reports spread faces as
    `Generated`, `_refuse_spread`. The guard stays.) Each image is read as
    it lies in the result (`oriented`), since the history can hand it back
    reversed."""
    named = {key for _, key in labelled}
    for key, tags in target.table.faces.items():
        if key in named or not is_planar(key.face):
            continue
        before = plane_normal(key.face)
        for image in shapes_of(op.Modified(key.face)):
            if image.ShapeType() != TopAbs_FACE:
                continue
            face = oriented.get(FaceKey(TopoDS.Face(image)))
            if face is not None and is_planar(face) and _angle(before, plane_normal(face)) > PARALLEL:
                turned = math.degrees(_angle(before, plane_normal(face)))
                raise KernelOpError(
                    feature, f"drafting {_drafted_text(labelled)} also tilts "
                             f"{explain.face_name(target.table, key.face) or 'an untagged face'} "
                             f"(its plane turned {turned:.3g}deg), which was not named: draft both, or break the edge")


# mm: a face lies on one side of the neutral plane when no point of it is
# beyond this on the other side; an edge lies in the plane within it
DRAFT_TOL = 1e-6
# rad: a face is parallel to the neutral plane when their normals are this
# close; a face's image kept its plane when it turned no more than this
PARALLEL = 1e-9


def _angle(a, b) -> float:
    dot = sum(x * y for x, y in zip(a, b))
    c = (a[1] * b[2] - a[2] * b[1], a[2] * b[0] - a[0] * b[2], a[0] * b[1] - a[1] * b[0])
    return math.atan2(math.sqrt(sum(x * x for x in c)), dot)


def _dot(a, b) -> float:
    return sum(x * y for x, y in zip(a, b))


def _one_plane(a, b) -> bool:
    """Two planar faces lie in one plane (1e-9 rad in normal, facing the
    same way, and `DRAFT_TOL` in offset)."""
    na, nb = plane_normal(a), plane_normal(b)
    offset = _dot(na, tuple(p - q for p, q in zip(centroid(b), centroid(a))))
    return _angle(na, nb) <= PARALLEL and abs(offset) <= DRAFT_TOL


def _edge_faces(shape):
    ancestors = AncestorMap()
    TopExp.MapShapesAndAncestors_s(shape, TopAbs_EDGE, TopAbs_FACE, ancestors)
    return ancestors


def _neighbours(ancestors, face) -> list[tuple[object, object]]:
    """`(edge, face)` for every other face sharing an edge with `face`."""
    out = []
    for edge in edges_of(face):
        if not ancestors.Contains(edge):
            continue
        for other in shapes_of(ancestors.FindFromKey(edge)):
            if not other.IsSame(face):
                out.append((edge, TopoDS.Face(other)))
    return out


def _common_split(table, a: FaceKey, b: FaceKey):
    """The split `s` both faces are pieces of (each carrying a plain
    `Tag(s, "below" | "above")`), or None."""
    def splits(key):
        return {t.feature for t in table.faces.get(key, ()) if t.role in ("below", "above")
                and t.source is None and t.key is None}
    common = splits(a) & splits(b)
    return sorted(common, key=str)[0] if common else None


def _require_siblings_follow(target: TaggedShape, labelled: list[tuple[str, FaceKey]], neutral: Frame,
                             neutral_label: str, feature: Hashable) -> None:
    """Pieces of one face (M2b Task 6, the spike's probe 9). A drafted face
    and a neighbour in its own plane (a sibling piece of a split face, or a
    face a later fuse kept apart from it) can part only along their shared
    edge: the draft turns the face about the line where it meets the
    neutral plane, so an edge between them off that plane would tear.
    With the sibling undrafted it cannot follow the tilt (OCCT leaves an
    invalid solid); with both drafted, one plane would have to narrow two
    ways (OCCT cannot build it). Either is `feature-failed`, saying so,
    before building. The post foot's pieces meet their siblings at the
    knee, which is the neutral plane."""
    names = {key: label for label, key in labelled}
    ancestors = _edge_faces(target.shape)
    for label, key in labelled:
        if not is_planar(key.face):
            continue
        for edge, other in _neighbours(ancestors, key.face):
            okey = FaceKey(other)
            if not is_planar(other) or not _one_plane(key.face, other):
                continue
            lo, hi = extent_along(edge, neutral.origin, neutral.n)
            off = max(abs(lo), abs(hi))
            if off <= DRAFT_TOL:
                continue
            both = okey in names
            other_label = names.get(okey) or explain.face_name(target.table, other) or "an untagged face"
            split = _common_split(target.table, key, okey)
            why = ("pieces of one face tilt apart only about the edge between them" if both
                   else f"{other_label} cannot follow the tilt there")
            plane = getattr(split, "at", None)  # a `Split` node's plane; a kernel test's split is a name
            hint = "" if split is None else f" ({plane})" if plane is not None else f" ({split}'s plane)"
            tail = ", or draft before splitting" if split is not None else ""
            raise KernelOpError(
                feature, f"{label} and {other_label} lie in one plane and meet along an edge {explain.mm(off)} off "
                         f"the neutral plane {neutral_label}: {why}; draft about a plane through that edge{hint}{tail}")


def _face_at_fault(op, target: TaggedShape, labelled: list[tuple[str, FaceKey]]):
    """`(label, key, problem faces)`: the drafted face OCCT's
    `ProblematicShape()` points at (the shape itself, a face owning it, or
    one next to a face owning it) and the undrafted faces owning it; the
    first drafted face when it names none."""
    try:
        problem = op.ProblematicShape()
    except Exception:
        problem = None
    if problem is None or problem.IsNull():
        return labelled[0][0], labelled[0][1], []
    if problem.ShapeType() == TopAbs_FACE:
        owners = [TopoDS.Face(problem)]
    else:
        ancestors = AncestorMap()
        TopExp.MapShapesAndAncestors_s(target.shape, problem.ShapeType(), TopAbs_FACE, ancestors)
        owners = [TopoDS.Face(f) for f in shapes_of(ancestors.FindFromKey(problem))] if ancestors.Contains(problem) else []
    named = {key: label for label, key in labelled}
    for owner in owners:
        if FaceKey(owner) in named:
            return named[FaceKey(owner)], FaceKey(owner), [o for o in owners if FaceKey(o) not in named]
    edges = _edge_faces(target.shape)
    for label, key in labelled:
        if any(FaceKey(other) in {FaceKey(o) for o in owners} for _, other in _neighbours(edges, key.face)):
            return label, key, owners
    return labelled[0][0], labelled[0][1], owners


def _cannot_tilt(op, target: TaggedShape, labelled, angle: float, neutral: Frame, feature: Hashable, head: str,
                 status: str) -> KernelOpError:
    """The §5.5 cause of a draft OCCT could not build (or built invalid):
    the face at fault (`_face_at_fault`) and its neighbour that cannot
    follow (`explain.explain_draft`), else the faces OCCT names."""
    label, key, owners = _face_at_fault(op, target, labelled)
    cause = explain.cause_of(explain.explain_draft, target, key.face, neutral, angle)
    if cause is None and owners:
        names = [explain.face_name(target.table, o) or "an untagged face" for o in owners]
        where = f"{names[0]} meets its neighbours" if len(names) == 1 else f"{' and '.join(names)} meet"
        cause = f"its neighbours cannot follow: OCCT could not rebuild where {where} ({status})"
    text = f"{label} cannot tilt {angle:g}deg" + (f"; {cause}" if cause else f" ({status})")
    err = KernelOpError(feature, f"{head}: {text}")
    err.cause = text
    err.builder_status = f"BRepOffsetAPI_DraftAngle: {status}"
    return err


def _require_angles(images: dict[FaceKey, FaceKey], labelled, sides: dict, angle: float, neutral: Frame,
                    feature: Hashable, head: str) -> None:
    """The post-check (the loft's lesson: silent wrong geometry is the worst
    failure): each drafted face's image is a plane whose normal is its
    source's horizontal direction h (across the pull direction n) turned
    to stand `angle` from n, `s·sin(angle)·n + cos(angle)·h` (`s` +1 on the
    n side of the neutral plane, -1 on the other), within `PARALLEL`, and
    which still holds the line where the source met the neutral plane
    (`DRAFT_TOL`). Anything else is `feature-failed`, naming the face."""
    n = tuple(float(c) for c in neutral.n)
    a = math.radians(angle)
    for label, key in labelled:
        image = images[key].face
        if not is_planar(key.face):  # a cylinder OCCT made a cone: its normal read at points
            _require_drafted({key: images[key]}, {key: label}, angle, n, feature, head)
            continue
        if not is_planar(image):
            raise KernelOpError(feature, f"{head}: {label} is no longer planar after drafting")
        n0 = plane_normal(key.face)
        h = _unit(tuple(c - _dot(n0, n) * x for c, x in zip(n0, n)))
        expected = tuple(sides[key] * math.sin(a) * x + math.cos(a) * y for x, y in zip(n, h))
        got = plane_normal(image)
        on_axis = _axis_point(key.face, n0, neutral)
        off = abs(_dot(tuple(p - q for p, q in zip(on_axis, centroid(image))), got))
        if _angle(got, expected) > PARALLEL or off > DRAFT_TOL:
            actual = math.degrees(math.asin(max(-1.0, min(1.0, abs(_dot(got, n))))))
            raise KernelOpError(feature, f"{head}: {label} came out {actual:.6g}deg from the pull direction, not "
                                         f"{abs(angle):g}deg about its line on the neutral plane")


def _occt_drafts(face) -> bool:
    """Whether OCCT's `DraftAngle` tilts `face` (a plane or a cylinder; a spline prism's side it cannot, OCCT-161)."""
    from OCP.BRepAdaptor import BRepAdaptor_Surface  # noqa: PLC0415
    from OCP.GeomAbs import GeomAbs_Cylinder, GeomAbs_Plane  # noqa: PLC0415

    return BRepAdaptor_Surface(face).GetType() in (GeomAbs_Plane, GeomAbs_Cylinder)


def _unit(v):
    size = math.sqrt(_dot(v, v))
    return tuple(c / size for c in v)


def _axis_point(face, n0, neutral: Frame):
    """A point on the line where planar `face` (normal `n0`) meets the
    neutral plane: from its centroid along its own plane's steepest
    direction toward the neutral plane."""
    n = neutral.n
    d = _unit(tuple(x - _dot(n, n0) * y for x, y in zip(n, n0)))
    c = centroid(face)
    t = -_dot(tuple(p - o for p, o in zip(c, neutral.origin)), n) / _dot(d, n)
    return tuple(p + t * x for p, x in zip(c, d))


def draft(target: TaggedShape, faces: list[tuple[str, FaceSet]], angle: float, neutral: Frame, feature: Hashable,
          neutral_label: str = "the neutral plane", drafted_before=None, notes: list | None = None) -> TaggedShape:
    """Tilt each planar face in `faces` about the line where its plane meets
    the `neutral` plane (spec §3.4), so that it stands `angle` degrees from
    the pull direction `neutral.n`: a positive angle moves the face into
    the material, more with distance from the neutral plane, on whichever
    side of it the face lies (the side of its points, every one of them
    within `DRAFT_TOL` of it). The angle is set, not added to a tilt the
    face already has (M2 decision, 2026-09-29: OCCT's, and Fusion's,
    meaning): the face stands `angle` from the pull direction, leaning
    away from the neutral plane. A face already standing at `angle` is
    `no-effect`; on a face that already leans further (a taper, an
    earlier draft), a positive angle moves it outward (and, mirrored, a
    negative angle past an outward lean moves it inward), which is built
    and noted in `notes` (`(label, message)`, the `draft-reduces` warning). OCCT's convention (the M2b spike): a positive OCCT angle
    moves a face on the n side into the material, a negative one a face on
    the -n side, so each face's OCCT angle takes the sign of its side.

    Refused, each naming the face at fault by its label (`neutral_label`
    names the plane): a 0deg draft (`no-effect`); a curved face
    (`not-planar`); a face parallel to the neutral plane, or one it crosses
    (points beyond `DRAFT_TOL` on both sides: it cannot narrow away from
    the plane both ways), before building; a face that meets a neighbour
    in its own plane along an edge off the neutral plane
    (`_require_siblings_follow`); a draft that would tilt a face nobody
    named (`_refuse_spread`, `_refuse_tilted`); a draft OCCT cannot build,
    or builds invalid, with the §5.5 cause (`_cannot_tilt`); and a face
    that did not come out at `angle` (`_require_angles`). All
    `feature-failed` unless said.

    Every tag is carried through the builder's history; each drafted face
    keeps its tags and gains `Tag(feature, "faces")`. A tag whose every face
    is now tilted (drafted here, or carrying a tag `drafted_before(tag)`
    says an earlier draft gave) loses its nominal frame: the frame no
    longer lies on it."""
    head = f"draft {angle:g}deg failed"
    if angle == 0:
        raise KernelOpError(feature, "a 0deg draft changes nothing", code="no-effect")
    labelled = _labelled(faces)
    n = neutral.n
    with _kernel_errors(feature, head):
        sides: dict[FaceKey, float] = {}
        curved = [(label, key) for label, key in labelled if not is_planar(key.face)]
        for label, key in curved:
            if not ruled_along(key.face, n):
                raise KernelOpError(feature, f"{label} is curved across the pull (not ruled along it), so it has no "
                                             "line to tilt about: a doubly curved face's draft is set by the "
                                             "sections or outline it is made from (a Loft through leaning sections, "
                                             "a tapered Extrude), and the draft lint reads it", code="not-planar")
        if any(not _occt_drafts(key.face) for _, key in curved):  # OCCT tilts planes and cylinders only (OCCT-161)
            for label, key in labelled:
                if not ruled_along(key.face, n):
                    raise KernelOpError(feature, f"{label} leans off the pull, and the faces drafted with a curved "
                                                 "face must stand along it: draft it on its own")
            out, _ = ruled_draft(target, labelled, angle, neutral, feature, _edge_faces(target.shape), head)
        else:
            out = None
        for label, key in labelled if out is None else ():
            if not is_planar(key.face):  # a cylinder along the pull: no lean, never parallel to the neutral plane
                lo, hi = extent_along(key.face, neutral.origin, n)
                if lo < -DRAFT_TOL and hi > DRAFT_TOL:
                    raise KernelOpError(
                        feature, f"{neutral_label} crosses {label}; a draft narrows away from the neutral plane on "
                                 f"both sides, which one face cannot do: Split it at {neutral_label} first and draft "
                                 "the pieces")
                sides[key] = 1.0 if hi > DRAFT_TOL else -1.0
                continue
            normal = plane_normal(key.face)
            tilt = _angle(normal, n)
            if tilt <= PARALLEL or tilt >= math.pi - PARALLEL:
                raise KernelOpError(feature, f"{label} is parallel to the neutral plane {neutral_label}, so it has "
                                             "no line to tilt about")
            lo, hi = extent_along(key.face, neutral.origin, n)
            if lo < -DRAFT_TOL and hi > DRAFT_TOL:
                raise KernelOpError(
                    feature, f"{neutral_label} crosses {label}; a draft narrows away from the neutral plane on both "
                             f"sides, which one face cannot do: Split it at {neutral_label} first and draft the pieces")
            sides[key] = 1.0 if hi > DRAFT_TOL else -1.0
            lean = math.degrees(math.asin(max(-1.0, min(1.0, sides[key] * _dot(normal, n)))))
            if abs(math.radians(lean - angle)) <= PARALLEL:
                raise KernelOpError(feature, f"{label} already stands {angle:g}deg from the pull direction",
                                    code="no-effect")
            outward, inward = angle > 0 and lean > angle, angle < 0 and lean < angle
            if (outward or inward) and notes is not None:
                old, total = f"{round(lean, 4) + 0.0:g}", f"{round(lean + angle, 4) + 0.0:g}"
                moves = "outward (adds material)" if outward else "inward (removes material)"
                notes.append((label, f"{label}: already leans {old}deg from the pull direction; drafting to "
                                     f"{angle:g}deg moves it {moves}. To lean {total}deg in total, use {total}deg."))
        if out is not None:
            def done(t: Tag) -> bool:
                return (t.feature == feature and t.role == "faces") or (drafted_before is not None
                                                                         and drafted_before(t))

            return drop_tilted_frames(out, done)
        _require_siblings_follow(target, labelled, neutral, neutral_label, feature)
        op = BRepOffsetAPI_DraftAngle(target.shape)
        for label, key in labelled:
            op.Add(key.face, gp_Dir(*n), math.radians(sides[key] * angle), gp_Pln(neutral.ax3()))
            if not op.AddDone():
                raise KernelOpError(feature, f"{head}: {label} cannot be drafted ({op.Status().name})")
        op.Build()
        if not op.IsDone():
            raise _cannot_tilt(op, target, labelled, angle, neutral, feature, head, op.Status().name)
        _refuse_spread(op, target, labelled, feature)
        shape = op.Shape()
        if not is_valid(shape) or volume(shape) <= 0 or len(solids_of(shape)) != 1:
            raise _cannot_tilt(op, target, labelled, angle, neutral, feature, head, "the result is not a valid solid")
        oriented = {FaceKey(f): f for f in faces_of(shape)}  # each face as it lies in the result
        images: dict[FaceKey, FaceKey] = {}
        drafted: dict[FaceKey, set[Tag]] = {}
        for label, key in labelled:
            found = [TopoDS.Face(s) for s in shapes_of(op.Generated(key.face)) + shapes_of(op.Modified(key.face))
                     if s.ShapeType() == TopAbs_FACE]
            if len(found) != 1:
                raise KernelOpError(feature, f"{head}: {label} has {len(found)} faces after drafting, expected 1")
            images[key] = FaceKey(oriented.get(FaceKey(found[0]), found[0]))
            drafted[FaceKey(found[0])] = set(target.table.faces.get(key, frozenset())) | {Tag(feature, "faces")}
        _refuse_tilted(op, target, labelled, oriented, feature)
        _require_angles(images, labelled, sides, angle, neutral, feature, head)
        table = propagate(target.table, op, shape, feature, drafted)
        _require_tagged(target, table, feature, head)

    def is_draft(t: Tag) -> bool:
        return (t.feature == feature and t.role == "faces") or (drafted_before is not None and drafted_before(t))

    return drop_tilted_frames(TaggedShape(shape, table, target.frames), is_draft)

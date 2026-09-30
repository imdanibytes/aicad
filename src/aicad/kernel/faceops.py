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
from OCP.TopAbs import TopAbs_EDGE, TopAbs_FACE
from OCP.TopoDS import TopoDS, TopoDS_Compound

from aicad.kernel import explain
from aicad.kernel.faces import FaceKey, centroid, edges_of, extent_along, faces_of, is_planar, plane_normal, volume
from aicad.kernel.frames import Frame
from aicad.kernel.history import propagate, shapes_of
from aicad.kernel.ops import _kernel_errors, _shape_or_raise
from aicad.kernel.tagged import KernelOpError, TaggedShape
from aicad.refs.faceset import FaceSet
from aicad.refs.tags import Tag, face_label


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
    (Its `Modified` is not asked: every neighbour whose edges move is
    `Modified`, drafted or not.)"""
    named = {key for _, key in labelled}
    spread = [key for key in target.table.faces
              if key not in named and any(s.ShapeType() == TopAbs_FACE for s in shapes_of(op.Generated(key.face)))]
    if spread:
        others = ", ".join(face_label(target.table.faces[k]) or "an untagged face" for k in spread)
        raise KernelOpError(feature, f"drafting {labelled[0][0] if len(labelled) == 1 else ', '.join(l for l, _ in labelled)} "
                                     f"also tilts {others}, joined to it by a smooth edge: draft both, or break the edge")


def draft(target: TaggedShape, faces: list[tuple[str, FaceSet]], angle: float, neutral: Frame, feature: Hashable) -> TaggedShape:
    """Tilt each planar face in `faces` `angle` degrees about the line
    where its plane meets the `neutral` plane (spec §3.4): a positive angle
    moves the face into the material, more with distance from the neutral
    plane on either side. OCCT's convention (the M2b spike): with the pull
    direction `neutral.n`, a positive OCCT angle moves a face on the n side
    into the material, and a negative one a face on the −n side, so each
    face's angle takes the sign of the side its centroid lies on.

    Every tag is carried through the builder's history; each drafted face
    keeps its tags and gains `Tag(feature, "faces")`. A tag whose every face
    was drafted loses its nominal frame (the frame no longer lies on it). A
    curved face is `not-planar`, a face parallel to the neutral plane (or
    one OCCT cannot draft) `feature-failed`, each naming the label of its
    ref."""
    head = f"draft angle={angle:g}deg failed"
    labelled = _labelled(faces)
    n = neutral.n
    with _kernel_errors(feature, head):
        op = BRepOffsetAPI_DraftAngle(target.shape)
        for label, key in labelled:
            if not is_planar(key.face):
                raise KernelOpError(feature, f"draft needs planar faces, {label} is curved", code="not-planar")
            if abs(sum(a * b for a, b in zip(plane_normal(key.face), n))) > 1 - 1e-9:
                raise KernelOpError(feature, f"{head}: {label} is parallel to the neutral plane")
            sign = 1.0 if _side(key.face, neutral) >= 0 else -1.0
            op.Add(key.face, gp_Dir(*n), math.radians(sign * angle), gp_Pln(neutral.ax3()))
            if not op.AddDone():
                raise KernelOpError(feature, f"{head}: {label} cannot be drafted ({op.Status().name})")
        op.Build()
        if op.IsDone():
            _refuse_spread(op, target, labelled, feature)
        shape = _shape_or_raise(op, feature, head, build=False)
        drafted: dict[FaceKey, set[Tag]] = {}
        for label, key in labelled:
            images = [TopoDS.Face(s) for s in shapes_of(op.Generated(key.face)) + shapes_of(op.Modified(key.face))
                      if s.ShapeType() == TopAbs_FACE]
            if len(images) != 1:
                raise KernelOpError(feature, f"{head}: {label} has {len(images)} faces after drafting, expected 1")
            drafted[FaceKey(images[0])] = set(target.table.faces.get(key, frozenset())) | {Tag(feature, "faces")}
        table = propagate(target.table, op, shape, feature, drafted)
        _require_tagged(target, table, feature, head)
    tilted = {tag for tag in target.frames if table.count(tag)
              and all(k in drafted for k in table.faces_with(tag))}
    return TaggedShape(shape, table, {t: f for t, f in target.frames.items() if t not in tilted})

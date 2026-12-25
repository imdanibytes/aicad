"""Fillets, chamfers and shells on a tagged body, with the checks that a blend or a shell came out whole. Split out
of `ops`, which re-exports these names."""
from collections.abc import Hashable
from contextlib import nullcontext

from OCP.BRep import BRep_Builder, BRep_Tool
from OCP.BRepAdaptor import BRepAdaptor_Curve, BRepAdaptor_Surface
from OCP.GeomAbs import GeomAbs_Cone, GeomAbs_Cylinder, GeomAbs_Plane, GeomAbs_Sphere, GeomAbs_Torus
from OCP.BRepTools import BRepTools
from OCP.BRepFilletAPI import BRepFilletAPI_MakeChamfer, BRepFilletAPI_MakeFillet
from OCP.BRepOffsetAPI import BRepOffsetAPI_MakeThickSolid
from OCP.BRepPrimAPI import BRepPrimAPI_MakeBox
from OCP.collections import IndexedDataMap_TopoDS_Shape_List_TopoDS_Shape_TopTools_ShapeMapHasher as AncestorMap
from OCP.collections import Array1_gp_Pnt2d, List_TopoDS_Shape
from OCP.gp import gp_Ax2, gp_Dir, gp_Pnt, gp_Pnt2d
from OCP.ShapeAnalysis import ShapeAnalysis_ShapeTolerance
from OCP.TopAbs import TopAbs_EDGE, TopAbs_FACE, TopAbs_VERTEX
from OCP.TopExp import TopExp
from OCP.TopoDS import TopoDS, TopoDS_Compound, TopoDS_Edge

from aicad.kernel import edge_retry, explain, surfaces, tighten
from aicad.kernel.faces import (
    FaceKey, bounds, centroid, edges_of, faces_of, is_planar, is_valid, plane_normal, shared_edges, solids_of,
    vertices_of, volume, sound_solid,

)
from aicad.kernel.frames import Frame
from aicad.kernel.history import propagate, shapes_of
from aicad.kernel.nondestructive import BooleanFailed, nd_cut
from aicad.kernel.shell_rounds import shell_past, thin_rounds
from aicad.kernel.tagged import KernelOpError, TaggedShape
from aicad.refs.faceset import FaceSet
from aicad.refs.tags import Tag, TagTable, between
from .op_guards import _explained, kernel_errors, _retried, shape_or_raise


# The roles of a split's pieces (`DERIVED_ROLES["split"]`): the faces on
# either side of a split edge.
_PIECE_ROLES = ("below", "above")
CONFUSION = 1e-7  # mm: OpenCascade's own (`Precision::Confusion`): two lengths closer than this are one to it


def _blend_tags(op, target: TaggedShape, feature: Hashable, role: str) -> dict[FaceKey, set[Tag]]:
    """Tags for faces OCCT generated from an *edge or vertex* of `target`
    (fillet faces, vertex-blend corners, a shell's rounded inner edges). OCCT
    may generate such faces from sub-shapes the caller never passed in (e.g.
    where a new fillet runs into an old one), so every edge and vertex is
    asked. A face from the edge between faces A and B gets
    `Tag(feature, role, between(A, B))` for each tag pair; a face from a vertex
    (or from an edge with an untagged side) gets a plain `Tag(feature, role)`.
    Every OCCT list is read through `shapes_of`: Python's iterator costs a few
    ms a list, and this asks two per edge and one per vertex (about 2s for a
    chamfer on a 190-edge body, against 11ms for the chamfer itself)."""
    ancestors = AncestorMap()
    TopExp.MapShapesAndAncestors_s(target.shape, TopAbs_EDGE, TopAbs_FACE, ancestors)
    extra: dict[FaceKey, set[Tag]] = {}
    for edge in edges_of(target.shape):
        faces = [TopoDS.Face(f) for f in shapes_of(ancestors.FindFromKey(edge))]
        tag_sets = [target.table.faces.get(FaceKey(f), frozenset()) for f in faces]
        sources = {between(a, b) for a in tag_sets[0] for b in tag_sets[1]} if len(tag_sets) == 2 else set()
        for image in shapes_of(op.Generated(edge)):
            if image.ShapeType() == TopAbs_FACE:
                tags = {Tag(feature, role, src) for src in sources} or {Tag(feature, role)}
                extra.setdefault(FaceKey(image), set()).update(tags)
    for vertex in vertices_of(target.shape):
        for image in shapes_of(op.Generated(vertex)):
            if image.ShapeType() == TopAbs_FACE:
                extra.setdefault(FaceKey(image), set()).add(Tag(feature, role))
    return extra


def _explain_fillet(target: TaggedShape, edges, r: float) -> str | None:
    return explain.explain_fillet(target, edges, r)  # looked up per call, so tests can replace it


def _explain_chamfer(target: TaggedShape, edges, d: float) -> str | None:
    return explain.explain_fillet(target, edges, d, "distance")


def _explain_shell(target: TaggedShape, thickness: float, openings: FaceSet) -> str | None:
    return explain.explain_shell(target, thickness, [key.face for key in openings])


def _edge_faces(op, target: TaggedShape, feature: Hashable) -> dict[FaceKey, set[Tag]]:
    """The result of a fillet or chamfer builder `op` on `target`: every new
    face tagged `<feature>.faces`, one replacing the edge between faces A and
    B also `<feature>.face[A, B]`."""
    extra = _blend_tags(op, target, feature, "face")
    for tags in extra.values():
        tags.discard(Tag(feature, "face"))  # a sourceless blend is only one of the `faces`
        tags.add(Tag(feature, "faces"))
    return extra


def _radius_at(radii: tuple, t: float) -> float:
    """A variable fillet's radius at fraction `t` of its chain: through its `(t, r)` points, linear between two,
    else the monotone cubic (PCHIP) through them, so the radius never overshoots the points it is given."""
    ts, rs = [p[0] for p in radii], [p[1] for p in radii]
    if len(radii) == 2:
        return rs[0] + (rs[1] - rs[0]) * t
    from scipy.interpolate import PchipInterpolator

    return float(PchipInterpolator(ts, rs)(min(1.0, max(0.0, t))))


def _add_radius_law(op, edges: list[TopoDS_Edge], radii: tuple) -> None:
    """Add `edges` to a fillet builder `op` with the radius law `radii` along each contour (chain of tangent edges)
    it makes: each edge of a contour gets its stretch of the law, the stretches shared out by the edges' arc lengths
    in the contour's order (OCCT's law on a whole contour, `SetRadius(..., IinC=0)`, builds a wrong solid), sampled
    at its ends, the law's points inside it and 4 between; within an edge OCCT lays its stretch along the edge's own
    parameter (arc length on a line or an arc, near it on a spline). A closed contour (a rim all round) has no start
    or end: OCCT pulls its radius back to the start's at the seam, so a law whose ends differ is refused there
    (`_require_open_law`)."""
    from OCP.GCPnts import GCPnts_AbscissaPoint

    for edge in edges:
        if op.Contour(edge) == 0:
            op.Add(edge)
    for ic in range(1, op.NbContours() + 1):
        lengths = [GCPnts_AbscissaPoint.Length_s(BRepAdaptor_Curve(op.Edge(ic, j))) for j in range(1, op.NbEdges(ic) + 1)]
        total, at = sum(lengths), 0.0
        for j, length in enumerate(lengths, start=1):
            a, b = at / total, (at + length) / total
            at += length
            ts = sorted({a, b, *(a + (b - a) * k / 5 for k in range(1, 5)), *(t for t, _ in radii if a < t < b)})
            arr = Array1_gp_Pnt2d(1, len(ts))
            for i, t in enumerate(ts, start=1):
                arr.SetValue(i, gp_Pnt2d((t - a) / (b - a), _radius_at(radii, t)))
            op.SetRadius(arr, ic, j)


def _require_open_law(target: TaggedShape, edges: list[TopoDS_Edge], radii: tuple, feature: Hashable,
                      head: str) -> None:
    """A radius law whose ends differ needs every chain of edges open: a closed one has no start or end."""
    if abs(_radius_at(radii, 0.0) - _radius_at(radii, 1.0)) <= 1e-9:
        return
    op = BRepFilletAPI_MakeFillet(target.shape)
    for edge in edges:
        if op.Contour(edge) == 0:
            op.Add(edge)
    if any(op.Closed(ic) for ic in range(1, op.NbContours() + 1)):
        raise KernelOpError(feature, f"{head}: the edges run round a closed loop, which has no start or end for the "
                                     "radius to run between: give the law the same radius at t=0 and t=1",
                            code="feature-failed")


def fillet(target: TaggedShape, edges: list[TopoDS_Edge], r: float, feature: Hashable, *,
           trial: bool = False, g2: bool = False, radii: tuple | None = None,
           notes: list | None = None, heal: bool = False) -> TaggedShape | None:
    """Round `edges`. Every new face (including vertex-blend corners) is
    tagged `<feature>.faces`; a face rounding the edge between faces A and B is
    also tagged `<feature>.face[A, B]` (source = `between(A, B)`). A failure
    names its failing edges and the radius that works on all of them (L1,
    `_retried`); `trial` is one such retry's build: it checks the
    result and returns None, skipping the tagging, the slow part. `g2`:
    each rolling-ball face is then replaced by a curvature-continuous blend
    between its spring lines (`blends.g2_blend`), with its tags. `radii`:
    a variable radius, ((t, r), ...) along each chain (`Fillet`), whose
    smallest is `r`; a retry at a smaller `r` scales the whole law. `heal` (W4, a `Fillet`'s own, G1 at one
    radius only): where OCCT fails, round what it rounds, roll the inside edges it does not (`kernel.fillet_heal`)
    and leave the rest sharp, each named in a note; only a fillet that rounds nothing fails, as without `heal`."""
    if not edges:
        raise KernelOpError(feature, "fillet needs at least one edge, got none", code="feature-failed")
    if heal and not trial and not g2 and radii is None:
        healed = _healed(target, edges, r, feature, notes)
        if healed is not None:
            return healed
    size = f"{r:g}mm" if radii is None else "..".join(f"{x:g}" for _, x in radii) + "mm"
    head = f"fillet r={size} failed"

    if radii is not None:
        _require_open_law(target, edges, radii, feature, head)

    def again(target, edges, s, feature, trial=False):  # a retry at the smallest radius s, the law scaled
        law = None if radii is None else tuple((t, x * s / r) for t, x in radii)
        return fillet(target, edges, s, feature, trial=trial, g2=g2, radii=law, notes=notes)

    with (_retried(head, again, target, edges, r, feature, trial),
          nullcontext() if trial else _explained(head, ("feature-failed",), _explain_fillet, target, edges, r),
          kernel_errors(feature, head)):
        op = BRepFilletAPI_MakeFillet(target.shape)
        if radii is None:
            for edge in edges:
                op.Add(r, edge)
        else:
            _add_radius_law(op, edges, radii)
        shape = shape_or_raise(op, feature, head)
        if trial:
            return None
        extra = _edge_faces(op, target, feature)
        rolled = TaggedShape(shape, propagate(target.table, op, shape, feature, extra), target.frames)
        pairs = _rolled_pairs(op, target) if g2 else None
    if not g2:
        return rolled
    from aicad.kernel.blends import (  # blends builds on this module's neighbours
        fillet_faces_of,
        g2_blend,
    )

    with kernel_errors(feature, f"fillet r={size} G2 failed"):
        return g2_blend(rolled, fillet_faces_of(rolled, feature), feature, r, pairs, notes)


def _healed(target: TaggedShape, edges: list[TopoDS_Edge], r: float, feature: Hashable,
            notes: list | None) -> TaggedShape | None:
    """The fillet as OCCT builds it, else as `fillet_heal.heal` heals it, its rolled and sharp edges in `notes`
    (`fillet-rolled`, info; `fillet-sharp`, a warning); None when OCCT fails and nothing heals, so the caller fails
    with its edge report."""
    from aicad.kernel import fillet_heal  # it fuses through ops, which builds on this module

    head = f"fillet r={r:g}mm failed"
    # a ball that fills an earlier fillet of the same radius touches it along a whole arc, not at a point, and OCCT loses its
    # path (OCCT-1220); a hair bigger, it doesn't
    for ball in (r, r + CONFUSION):
        try:
            with kernel_errors(feature, head):
                op = BRepFilletAPI_MakeFillet(target.shape)
                for edge in edges:
                    op.Add(ball, edge)
                shape = shape_or_raise(op, feature, head)
                extra = _edge_faces(op, target, feature)
                return TaggedShape(shape, propagate(target.table, op, shape, feature, extra), target.frames)
        except KernelOpError as err:
            if err.code != "feature-failed":
                raise
    try:
        healed = fillet_heal.heal(target, edges, r, feature,
                                  lambda body, some: fillet(body, some, r, feature, notes=notes))
    except KernelOpError:
        return None
    if healed is None:
        return None
    if notes is not None:
        _heal_notes(healed, target, r, feature, notes)
    return healed.body


def _heal_notes(healed, target: TaggedShape, r: float, feature: Hashable, notes: list) -> None:
    """`fillet-rolled` (info) naming the edges aicad rolled, `fillet-sharp` (a warning) those left sharp, each edge
    as the L1 report names it (`edge_retry`)."""
    ancestors = AncestorMap()
    TopExp.MapShapesAndAncestors_s(target.shape, TopAbs_EDGE, TopAbs_FACE, ancestors)
    named = edge_retry.named_tags(feature)

    def text(edges: list) -> str:
        infos = [edge_retry.edge_info(e, target.table, ancestors, named, feature) for e in edges]
        shown = "; ".join(i.text() for i in infos[:edge_retry.SHOWN])
        more = len(infos) - edge_retry.SHOWN
        return shown + (f"; and {more} more" if more > 0 else "")

    if healed.rolled:
        n = len(healed.rolled)
        notes.append((feature, "fillet-rolled",
                      f"fillet r={r:g}mm: OCCT could not round {n} inside edge{'' if n == 1 else 's'}, so aicad rolled "
                      f"the ball over the faces beside {'it' if n == 1 else 'them'}, trimmed where those faces end "
                      f"(a sliver or a step under the radius is blended over, not failed on): {text(healed.rolled)}; "
                      "Fillet(..., heal=False) fails instead"))
    if healed.sharp:
        n = len(healed.sharp)
        whys = sorted({why for _, why in healed.sharp})
        notes.append((feature, "fillet-sharp",
                      f"fillet r={r:g}mm left {n} edge{'' if n == 1 else 's'} sharp, the rest rounded: "
                      f"{text([e for e, _ in healed.sharp])} ({'; '.join(whys)}); "
                      + (f"{healed.works:g}mm rounds {'it' if n == 1 else 'them'}, in a Fillet of "
                         f"{'its' if n == 1 else 'their'} own" if healed.works is not None else
                         f"no radius down to 0.01mm rounds {'it' if n == 1 else 'them'}")))


def _rolled_pairs(op, target: TaggedShape) -> dict:
    """For each face a fillet builder `op` generated from an edge of `target`: the images, in its result, of the two
    faces that met at that edge (sets of `FaceKey`): the faces whose edges are its springs (`blends.g2_blend`). A
    face it generated from a vertex (a corner patch) has none."""
    ancestors = AncestorMap()
    TopExp.MapShapesAndAncestors_s(target.shape, TopAbs_EDGE, TopAbs_FACE, ancestors)
    images: dict = {}

    def image(face) -> frozenset:
        key = FaceKey(face)
        if key not in images:
            found = {FaceKey(f) for f in shapes_of(op.Modified(face)) if f.ShapeType() == TopAbs_FACE}
            images[key] = frozenset(found or ({key} if not op.IsDeleted(face) else set()))
        return images[key]

    pairs: dict = {}
    for edge in edges_of(target.shape):
        made = [f for f in shapes_of(op.Generated(edge)) if f.ShapeType() == TopAbs_FACE]
        if not made:
            continue
        sides = [TopoDS.Face(f) for f in shapes_of(ancestors.FindFromKey(edge))]
        if len(sides) != 2:
            continue
        for f in made:
            pairs[FaceKey(TopoDS.Face(f))] = (image(sides[0]), image(sides[1]))
    return pairs


def chamfer(target: TaggedShape, edges: list[TopoDS_Edge], d: float, feature: Hashable, *,
            trial: bool = False) -> TaggedShape | None:
    """Bevel `edges` by `d` on both faces (an equal-distance chamfer). Tags
    as `fillet`: every new face `<feature>.faces`, the bevel replacing the
    edge between faces A and B also `<feature>.face[A, B]`. A failure names
    its failing edges and the distance that works on all of them (L1,
    `_retried`); `trial` is one such retry's build (see `fillet`)."""
    if not edges:
        raise KernelOpError(feature, "chamfer needs at least one edge, got none", code="feature-failed")
    head = f"chamfer d={d:g}mm failed"
    with (_retried(head, chamfer, target, edges, d, feature, trial),
          nullcontext() if trial else _explained(head, ("feature-failed",), _explain_chamfer, target, edges, d),
          kernel_errors(feature, head)):
        op = BRepFilletAPI_MakeChamfer(target.shape)
        for edge in edges:
            op.Add(d, edge)
        shape = shape_or_raise(op, feature, head)
        if trial:
            return None
        extra = _edge_faces(op, target, feature)
        return TaggedShape(shape, propagate(target.table, op, shape, feature, extra), target.frames)


def shell(target: TaggedShape, openings: FaceSet, thickness: float, feature: Hashable,
          notes: list | None = None) -> TaggedShape:
    """Hollow inward by `thickness`, removing `openings`: OCCT's join offset (`_join_shell`), else, on a freeform
    body whose kept faces all meet tangent, the smooth (simple) offset (`_smooth_shell`, OCCT-160: the join offset
    leaves a lofted B-spline body unhollowed or throws), which adds a `shell-smooth-offset` info note to `notes`.
    A join failure on a body with no freeform face is the join's error; on one the fallback refuses, the join's
    error with the fallback's reason added."""
    # A rounding thinner than the wall is hollowed past (`shell_rounds.shell_past`).
    if not openings:
        # With no faces removed OCCT does not raise: it returns a closed
        # offset (a skin or a sealed void) that is not the requested shell.
        raise KernelOpError(feature, f"shell needs at least one opening, {openings.ref} has no faces", code="feature-failed")
    _require_whole_faces(target.table, openings, feature)
    head = f"shell thickness={thickness:g}mm failed"
    if rounds := thin_rounds(target, openings, thickness):  # their inner offset vanishes: OCCT's join cannot say so
        try:
            return shell_past(target, openings, thickness, feature, head, rounds,
                              lambda plain, opened: shell(plain, opened, thickness, feature, notes))
        except KernelOpError:
            pass  # the refusal below names the rounding
    freeform = _freeform_kept(target, openings)
    if freeform:
        _require_unfolded(target, openings, thickness, feature, head)
    try:
        return _join_shell(target, openings, thickness, feature, head)
    except KernelOpError as err:
        if err.code not in ("feature-failed", "no-effect") or not freeform:
            raise
        joined = err
    result, why = _smooth_shell(target, openings, thickness, feature, head)
    if result is None:
        if joined.cause is None:
            joined.explained(head, f"OCCT's join offset fails on this freeform body (OCCT-160), and {why}")
        else:  # the join's own reason, and why the smooth offset cannot stand in for it (the fix is often there)
            joined.explained(head, f"{joined.cause}; the smooth offset that stands in for OCCT's join offset on a "
                                   f"freeform body (OCCT-160) cannot either: {why}")
        joined.code = "feature-failed"
        raise joined
    if notes is not None:
        notes.append((feature, "shell-smooth-offset",
                      f"shell thickness={thickness:g}mm built by the smooth (simple) offset: OCCT's join offset "
                      f"failed on this freeform body (OCCT-160); its walls were measured {thickness:g}mm within "
                      f"{SMOOTH_THICKNESS:.0%}" + (f"; {why}" if why else "")))
    return result


def _join_shell(target: TaggedShape, openings: FaceSet, thickness: float, feature: Hashable,
                head: str) -> TaggedShape:
    """Hollow inward by `thickness`, removing `openings`, with OCCT's join offset.

    Each new inner face is tagged `<feature>.inner[<tag>]` for every tag on the
    outer face it offsets from. At a concave outer edge OCCT inserts a rounded
    inner face generated from that *edge*; it is tagged
    `<feature>.inner[between(A, B)]` for the two faces meeting there. Faces
    generated from vertices get a plain `<feature>.inner`. The ring left where
    an opening was is tagged `<feature>.rim`. OCCT reports an opening as
    *modified into* the rim, so openings are passed as `consumed`: their tags
    end here and resolve empty, attributed to `feature`. Inner faces offset
    from a face with a nominal frame get one too (`_inner_frames`).
    """
    with (_explained(head, ("feature-failed", "no-effect"), _explain_shell, target, thickness, openings),
          kernel_errors(feature, head)):
        removed = List_TopoDS_Shape()
        for key in openings:
            removed.Append(key.face)
        op = BRepOffsetAPI_MakeThickSolid()
        op.MakeThickSolidByJoin(target.shape, removed, -thickness, SHELL_TOL)
        shape = shape_or_raise(op, feature, head)
        _require_tight(target.shape, shape, feature, head)
        _require_apart_shells(target.shape, shape, feature, head)
        generated_any = any(op.Generated(f).Size() for f in faces_of(target.shape))
        if not generated_any or volume(shape) >= volume(target.shape):
            raise KernelOpError(feature, f"shell thickness={thickness:g}mm did not hollow the solid", code="no-effect")
        opening_keys = set(openings)
        extra = _blend_tags(op, target, feature, "inner")
        for key, tags in target.table.faces.items():
            if key in opening_keys:
                images, new_tags = op.Modified(key.face), {Tag(feature, "rim")}
            else:
                images, new_tags = op.Generated(key.face), {Tag(feature, "inner", t) for t in tags}
            for image in shapes_of(images):
                if image.ShapeType() == TopAbs_FACE:
                    extra.setdefault(FaceKey(image), set()).update(new_tags)
        table = propagate(target.table, op, shape, feature, extra, consumed=opening_keys)
        return TaggedShape(shape, table, {**target.frames, **_inner_frames(table, target.frames, thickness, feature)})


# The tolerance the thick solid is built to (mm); its sound results stay
# within it.
SHELL_TOL = 1e-3


# The smooth fallback (OCCT-160): the kept faces must meet within this angle (deg) along every edge between them,
# and each inner face's samples must lie the thickness from the outer faces within this fraction of it.
SMOOTH_ANGLE = 1.0


SMOOTH_THICKNESS = 0.02


_ANALYTIC = (GeomAbs_Plane, GeomAbs_Cylinder, GeomAbs_Cone, GeomAbs_Sphere, GeomAbs_Torus)


def _freeform_kept(target: TaggedShape, openings: FaceSet) -> bool:
    """Whether a face the shell keeps is freeform (not a plane, cylinder, cone, sphere or torus)."""
    opened = set(openings)
    return any(FaceKey(f) not in opened and BRepAdaptor_Surface(f).GetType() not in _ANALYTIC
               for f in faces_of(target.shape))


def _require_unfolded(target: TaggedShape, openings: FaceSet, thickness: float, feature: Hashable,
                      head: str) -> None:
    """A freeform body whose kept faces bulge to a convex radius under the wall cannot be shelled: the inward offset
    folds over itself there. Refused before OCCT is asked (its join offset can run for minutes on such a body),
    `feature-failed` naming the face, its radius and where. Each freeform face is read by `surfaces.curvature`; an
    analytic face's radius is left to `explain_shell`, as before."""
    opened = set(openings)
    worst = None
    for f in faces_of(target.shape):
        if FaceKey(f) in opened or BRepAdaptor_Surface(f).GetType() in _ANALYTIC:
            continue
        convex = surfaces.curvature(f, 7).convex
        if convex is not None and convex[0] < thickness and (worst is None or convex[0] < worst[0]):
            worst = (convex[0], f, convex[1])
    if worst is not None:
        r, face, point = worst
        name = explain.face_name(target.table, face) or "a face"
        raise KernelOpError(feature, head).explained(
            head, f"{name} bulges to a convex radius of {r:.3g}mm near ({_xyz(point)}), under the {thickness:g}mm "
                  f"wall: its inner offset would fold over itself; a thinner wall, or a larger radius there")


def _smooth_shell(target: TaggedShape, openings: FaceSet, thickness: float, feature: Hashable,
                  head: str) -> tuple[TaggedShape | None, str | None]:
    """The shell by OCCT's simple offset of the open shell (the body's faces less the openings): `(result, None)`, or
    `(None, why)` when it does not apply or its result is refused. It applies when every edge between two kept faces
    is tangent (within `SMOOTH_ANGLE`): the simple offset never trims one offset face against another, so at a sharp
    edge it is wrong. Its result must be one valid solid, smaller than the body, and each inner face's samples (7 x 7)
    must lie `thickness` from the outer faces within `SMOOTH_THICKNESS`: a convex radius under the wall folds the
    offset, and the fold lies nearer the outer faces (OCCT's self-intersection check, `BRepAlgoAPI_Check`, read the
    same and took 7s on the mouse's shell). History: the outer faces are kept as they were, `Generated(face)` is a face's inner
    offset (`inner[<tag>]`), and every other face is a wall it stood on an opening's edge (`rim`; `Generated(edge)` is
    that wall's inner edge, not the wall)."""
    from OCP.BRepBuilderAPI import BRepBuilderAPI_MakeVertex
    from OCP.BRepExtrema import BRepExtrema_DistShapeShape
    from OCP.TopoDS import TopoDS_Shell

    opened = set(openings)
    kept = [f for f in faces_of(target.shape) if FaceKey(f) not in opened]
    sharp = surfaces.sharpest_edge(target.shape, lambda f: FaceKey(f) not in opened)
    if sharp is not None and sharp[0] > SMOOTH_ANGLE:
        angle, fa, fb, point = sharp
        names = " and ".join(explain.face_name(target.table, f) or "a face" for f in (fa, fb))
        return None, (f"the smooth offset aicad falls back to needs every edge between the faces it keeps tangent: "
                      f"{names} meet at {angle:.3g}deg near ({_xyz(point)}); round that edge first (Fillet) or open "
                      f"one of its faces")
    builder, open_shell = BRep_Builder(), TopoDS_Shell()
    builder.MakeShell(open_shell)
    for f in kept:
        builder.Add(open_shell, f)
    op = BRepOffsetAPI_MakeThickSolid()
    try:
        op.MakeThickSolidBySimple(open_shell, -thickness)
        op.Build()
        if not op.IsDone():
            return None, "the smooth offset failed too"
        shape = op.Shape()
    except Exception:
        return None, "the smooth offset failed too"
    if not sound_solid(shape):
        return None, "the smooth offset made no valid solid"
    if volume(shape) >= volume(target.shape):
        return None, "the smooth offset did not hollow the solid"
    outer = TopoDS_Compound()
    builder.MakeCompound(outer)
    for f in kept:
        builder.Add(outer, f)
    extra: dict[FaceKey, set[Tag]] = {}
    worst = None
    for f in kept:
        tags = target.table.faces.get(FaceKey(f), frozenset())
        for image in shapes_of(op.Generated(f)):
            if image.ShapeType() != TopAbs_FACE:
                continue
            inner = TopoDS.Face(image)
            extra.setdefault(FaceKey(inner), set()).update({Tag(feature, "inner", t) for t in tags})
            for u, v in surfaces.samples_uv(inner, 7):
                p, _ = surfaces.normal(inner, u, v)
                dist = BRepExtrema_DistShapeShape(BRepBuilderAPI_MakeVertex(gp_Pnt(*map(float, p))).Vertex(), outer)
                if not dist.IsDone():
                    continue
                off = abs(dist.Value() - thickness)
                if worst is None or off > worst[0]:
                    worst = (off, dist.Value(), p)
    if worst is None:
        return None, "the smooth offset's inner faces could not be measured"
    if worst[0] > SMOOTH_THICKNESS * thickness:
        return None, (f"the smooth offset left a wall {worst[1]:.3g}mm thick near ({_xyz(worst[2])}), not "
                      f"{thickness:g}mm (a convex radius under the thickness folds the offset)")
    history, remark = _KeptHistory(), None
    trimmed = _trim_to_openings(target, shape, openings)
    if trimmed is not None and isinstance(trimmed[0], float):  # OCCT's boolean could not trim it: kept as it is
        dip, point = trimmed
        remark = (f"its rim reaches {dip:.3g}mm past its opening's plane near ({_xyz(point)}), where the inner faces "
                  f"meet the opening at a slant; OCCT's boolean could not cut it back (OCCT-162)")
        trimmed = None
    if trimmed is not None:
        cut, shape = trimmed
        if not sound_solid(shape):
            return None, "the smooth offset could not be trimmed to its openings' planes"
        history = _TrimHistory(cut)
        extra = {FaceKey(image): set(tags) for key, tags in extra.items() for image in _cut_images(cut, key.face)}
    kept_keys = {FaceKey(image) for f in kept for image in _cut_images(trimmed and trimmed[0], f)}
    for face in faces_of(shape):  # the rest are the walls OCCT stood on the openings' edges (cut to their planes)
        key = FaceKey(face)
        if key not in kept_keys and key not in extra:
            extra[key] = {Tag(feature, "rim")}
    table = propagate(target.table, history, shape, feature, extra, consumed=opened)
    return (TaggedShape(shape, table, {**target.frames, **_inner_frames(table, target.frames, thickness, feature)}),
            remark)


def _trim_to_openings(target: TaggedShape, shape, openings: FaceSet):
    """`(cut, shape)`: the simple offset `shape` with whatever it put beyond a flat opening's plane cut away, or None
    when nothing lies beyond one, or `(reach, point)` (mm) when OCCT's cut left it beyond (OCCT-162: its boolean
    misreads some simple-offset solids, the dome with a leaning nose in `test_shell_smooth`). The simple offset stands its rim walls along the inner faces' normals, so where a
    face meets a flat opening at a slant the wall's inner edge lies beyond the opening's plane (the mouse's nose,
    0.31mm below its floor); the join offset ends every wall on the plane, and so does this."""
    import numpy as np
    from OCP.BRepLib import BRepLib_FindSurface
    from OCP.GeomAdaptor import GeomAdaptor_Surface

    tools, planes = [], []
    for key in openings:
        face = key.face
        found = BRepLib_FindSurface(face, 1e-6, True)
        if not found.Found():
            continue
        pln = GeomAdaptor_Surface(found.Surface()).Plane()
        u0, u1, v0, v1 = BRepTools.UVBounds_s(face)
        _, n = surfaces.normal(face, (u0 + u1) / 2, (v0 + v1) / 2)  # outward
        d = pln.Axis().Direction()
        out = np.array((d.X(), d.Y(), d.Z()))
        if n is None:
            continue
        if float(out @ np.asarray(n, float)) < 0:
            out = -out
        o = pln.Location()
        origin = np.array((o.X(), o.Y(), o.Z()))
        x0, y0, z0, x1, y1, z1 = bounds(shape)
        corners = [np.array((x, y, z)) for x in (x0, x1) for y in (y0, y1) for z in (z0, z1)]
        if max(float((c - origin) @ out) for c in corners) <= 1e-7:
            continue
        # a box standing on the plane, outward, larger than the body (a half-space solid left a sliver: tried)
        big = 2.0 * max(float(np.linalg.norm(c - origin)) for c in corners) + 1.0
        x = pln.XAxis().Direction()
        u = np.array((x.X(), x.Y(), x.Z()))
        v = np.cross(out, u)
        corner = origin - big * u - big * v
        frame = gp_Ax2(gp_Pnt(*map(float, corner)), gp_Dir(*map(float, out)), gp_Dir(*map(float, u)))
        tools.append(BRepPrimAPI_MakeBox(frame, 2 * big, 2 * big, big).Solid())
        planes.append((origin, out))
    if not tools:
        return None
    try:
        cut = nd_cut(shape, *tools)
    except BooleanFailed:
        cut = None
    if cut is None or max(_beyond(cut.Shape(), o, d)[0] for o, d in planes) > TRIM_TOL:
        return max((_beyond(shape, o, d) for o, d in planes), key=lambda b: b[0])
    return cut, cut.Shape()


TRIM_TOL = 1e-3  # mm: how far past an opening's plane a trimmed shell may still reach


def _beyond(shape, origin, out) -> tuple[float, tuple]:
    """How far `shape` reaches past the plane through `origin` facing `out` (mm, 0 when it does not), and the point
    that does: read at its vertices and at 9 x 9 samples of each face (an exact distance to a plane face took
    minutes on some hollows)."""
    import numpy as np

    best, where = 0.0, tuple(origin)
    points = [np.array(BRep_Tool.Pnt_s(v).Coord()) for v in vertices_of(shape)]
    for face in faces_of(shape):
        for u, v in surfaces.samples_uv(face, 9):
            p, _ = surfaces.normal(face, u, v)
            points.append(np.asarray(p, float))
    for p in points:
        d = float((p - origin) @ out)
        if d > best:
            best, where = d, tuple(p)
    return best, where


def _cut_images(cut, face) -> list:
    """`face`'s images in the trim `cut` (itself when there is no trim or the cut left it as it was)."""
    if not cut:
        return [face]
    if cut.IsDeleted(face):
        return []
    images = [TopoDS.Face(s) for s in shapes_of(cut.Modified(face))]
    return images or [face]


class _TrimHistory:
    """The simple offset's history through the trim to the openings' planes: a kept face is its own image, or the
    trim's images of it."""

    def __init__(self, cut):
        self.cut = cut

    def Modified(self, face):
        return self.cut.Modified(face)

    def IsDeleted(self, face) -> bool:
        return self.cut.IsDeleted(face)


class _KeptHistory:
    """The simple offset's history for `propagate`: every kept face stays as it was (its own image); OCCT's own
    `Modified` raises on an opening face, which `propagate` never asks about (`consumed`)."""

    @staticmethod
    def Modified(face):
        return List_TopoDS_Shape()

    @staticmethod
    def IsDeleted(face) -> bool:
        return False


def _xyz(p) -> str:
    return ", ".join(f"{round(float(c), 6) + 0.0:.3g}" for c in p)


# How loose an edge a shell may leave (mm). OCCT can also hand back a valid
# solid whose edge curve stops short of its vertices, the gap covered by an
# edge and vertex tolerance of tenths of a mm (0.2-0.41mm in the ops fuzz,
# seeds 1-9; the line edge between a cone's inner offset and the rolled face
# along its foot, `shell_leaves_a_loose_edge`). A later boolean snaps its own
# new vertices onto such a vertex, so a revolve's flat side got a vertex
# 0.25mm off its plane. None fell between the two.
LOOSE_EDGE = 1e-2


def _require_tight(before, after, feature: Hashable, head: str) -> None:
    """Make sure `after` has no edge looser than `LOOSE_EDGE` and than
    anything in `before` (the op made it). Such an edge is first tightened
    in place when it is only mis-ranged (`tighten`: M2 decision 2026-10-01,
    spec §5.2), and kept only if the result then measures tight (each such
    edge's real gap, not its flag, within `SHELL_TOL`), is still valid and
    has the same volume. Otherwise `feature-failed`, naming how loose and
    where (its curve's midpoint) and why it could not be tightened."""
    tolerance = ShapeAnalysis_ShapeTolerance()
    limit = max(LOOSE_EDGE, tolerance.Tolerance(before, 1))
    edges = tighten.loose_edges(after, limit)
    if not edges:
        return
    where = max(edges, key=BRep_Tool.Tolerance_s)
    worst = BRep_Tool.Tolerance_s(where)
    curve = BRepAdaptor_Curve(where)
    p = curve.Value((curve.FirstParameter() + curve.LastParameter()) / 2)
    was = volume(after)
    why = tighten.tighten_loose_edges(before, after, limit)
    if why is None:
        faces = tighten.faces_of_edges(after)
        gap = max(tighten.edge_gap(after, edge, faces) for edge in edges)
        if gap > SHELL_TOL:
            why = f"extended to its vertices it is still {gap:.3g}mm loose"
        elif tighten.loose_edges(after, limit) or tolerance.Tolerance(after, 1, TopAbs_VERTEX) > limit:
            why = "an edge or vertex stayed loose"
        elif not is_valid(after):
            why = "extended to its vertices the solid is not valid"
        elif abs(volume(after) - was) > 1e-6 * max(was, 1.0):
            why = f"extended to its vertices the volume changed by {volume(after) - was:.3g}mm3"
    if why is None:
        return
    at = ", ".join(f"{round(c, 6) + 0.0:.3g}" for c in (p.X(), p.Y(), p.Z()))
    cause = (f"OCCT left an edge near ({at}) {worst:.3g}mm loose (its curve does not meet its vertices and faces), "
             f"which later features would snap onto, and it cannot be tightened ({why}): try another thickness "
             f"or opening")
    raise KernelOpError(feature, head).explained(head, cause)


def _shells(solid) -> list:
    """The shells of `solid`, in its own order."""
    from OCP.TopAbs import TopAbs_SHELL
    from OCP.TopoDS import TopoDS_Iterator

    shells, it = [], TopoDS_Iterator(solid)
    while it.More():
        if it.Value().ShapeType() == TopAbs_SHELL:
            shells.append(it.Value())
        it.Next()
    return shells


def _require_apart_shells(before, shape, feature: Hashable, head: str) -> None:
    """A shell opens the hollow through its openings, so it adds no shell to
    the solid, and a solid's shells never meet. OCCT's thick solid can hand
    back a solid that reads valid but breaks either:

    - its inner shell crosses the outer one (fuzz profile, seed 4, M2b
      hardening: a box shelled open at the floor of a pocket in its bottom
      came back as a sealed box-shaped void, the pocket's walls running
      through it), which later booleans turn into internal faces: any two
      shells of a solid in `shape` within `SHELL_TOL` of each other (or
      whose distance OCCT cannot measure) are refused, naming where;
    - a sealed void no opening reaches (a dumbbell opened at one end, its
      lobes joined by a neck no wider than twice the wall: the far lobe's
      hollow is closed off): more shells than `before` had is refused,
      naming where the void is.

    Each is `feature-failed`. A result with only one shell costs nothing
    extra."""
    from OCP.BRepClass3d import BRepClass3d
    from OCP.BRepExtrema import BRepExtrema_DistShapeShape

    def text(p) -> str:
        return ", ".join(f"{round(c, 6) + 0.0:.3g}" for c in p)

    had = sum(len(_shells(solid)) for solid in solids_of(before))
    count = 0
    for solid in solids_of(shape):
        shells = _shells(solid)
        count += len(shells)
        for i, a in enumerate(shells):
            for b in shells[i + 1:]:
                distance = BRepExtrema_DistShapeShape(a, b)
                if not distance.IsDone() or distance.NbSolution() == 0:
                    cause = ("OCCT left the hollow with a wall whose distance from the body's own surface cannot be "
                             "measured, so it may cross it: try another thickness or opening")
                    raise KernelOpError(feature, head).explained(head, cause)
                if distance.Value() > SHELL_TOL:
                    continue
                p = distance.PointOnShape1(1)
                cause = (f"OCCT left the hollow's wall crossing the body's own surface near ({text((p.X(), p.Y(), p.Z()))}), "
                         f"so the openings do not open into the hollow: try another thickness or opening")
                raise KernelOpError(feature, head).explained(head, cause)
    if count <= had:
        return
    for solid in solids_of(shape):
        outer = BRepClass3d.OuterShell_s(solid)
        voids = [s for s in _shells(solid) if not s.IsSame(outer)]
        if voids:
            x0, y0, z0, x1, y1, z1 = bounds(voids[-1])
            at = text(((x0 + x1) / 2, (y0 + y1) / 2, (z0 + z1) / 2))
            break
    else:  # pragma: no cover - more shells than before means some solid has a void
        at = "?"
    cause = (f"OCCT left a sealed void near ({at}) that no opening reaches (the solid has {count} shells, it had "
             f"{had}): the wall closes that part of the hollow off, as a neck no wider than twice the wall does; "
             f"use a thinner wall, or open that part too")
    raise KernelOpError(feature, head).explained(head, cause)


def _require_whole_faces(table: TagTable, openings: FaceSet, feature: Hashable) -> None:
    """A shell opens whole faces only: OCCT's thick solid cannot open one
    piece of a split face while its coplanar sibling stays (the M2b spike:
    `did not hollow`, at every size). An opening that is a piece of a
    face `t` split by `s` (`Tag(s, side, source=t)`) next to another piece
    of `t` that is not an opening, on the same surface still (both planar
    in one plane, or both curved), is `feature-failed`, saying to open
    `t`. A sibling a later feature tilted away (a draft) is no longer one
    face with it, and is left to OCCT."""
    opened = set(openings)
    for key in openings:
        for tag in sorted(table.faces.get(key, ()), key=str):
            if tag.role not in _PIECE_ROLES or not isinstance(tag.source, Tag):
                continue
            split, source = tag.feature, tag.source
            siblings = {k for side in _PIECE_ROLES for k in table.faces_with(Tag(split, side, source))}
            if any(_one_surface(key.face, k.face) and shared_edges([key], [k]) for k in siblings - opened):
                raise KernelOpError(
                    feature,
                    f"shell cannot open {tag} alone: it is a piece of {source}, split by {split}, and a shell opens "
                    f"whole faces only: open {source} (every piece), or split after the shell",
                )


def _one_surface(a, b) -> bool:
    """Two neighbouring pieces of one split face still lie on one surface
    (compared as surfaces, since a draft can turn one piece
    away): both planar in one plane (1e-9 in normal, 1e-6mm in offset), or
    both curved with every sampled point of `b` on `a`'s untrimmed surface
    (1e-6mm)."""
    if is_planar(a) != is_planar(b):
        return False
    if not is_planar(a):
        return _on_surface(b, a)
    na, nb = plane_normal(a), plane_normal(b)
    offset = sum(n * (p - q) for n, p, q in zip(na, centroid(b), centroid(a)))
    return sum(x * y for x, y in zip(na, nb)) > 1 - 1e-9 and abs(offset) <= 1e-6


def _on_surface(face, other, tol: float = 1e-6, n: int = 5) -> bool:
    """Every point of an n x n grid over `face`'s UV bounds lies within
    `tol` of `other`'s underlying (untrimmed) surface."""
    from OCP.BRepTools import BRepTools
    from OCP.GeomAPI import GeomAPI_ProjectPointOnSurf

    surface = BRepAdaptor_Surface(face)
    target = BRep_Tool.Surface_s(other)
    u0, u1, v0, v1 = BRepTools.UVBounds_s(face)
    for i in range(n):
        for j in range(n):
            p = surface.Value(u0 + (u1 - u0) * i / (n - 1), v0 + (v1 - v0) * j / (n - 1))
            proj = GeomAPI_ProjectPointOnSurf(p, target)
            if proj.NbPoints() == 0 or proj.LowerDistance() > tol:
                return False
    return True


def _inner_frames(table: TagTable, frames, thickness: float, feature: Hashable) -> dict:
    """Nominal frames for a shell's inner faces (spec §5.2): the inner face
    of a source tag that has a nominal frame gets that frame moved
    `thickness` along its -n, and `flipped()`, since the inner face faces
    the other way (into the cavity). `flipped()` keeps v and reverses u and
    n, so the frame stays right-handed and has exactly the axes
    `face_frame` gives the inner face; only its origin is nominal. So
    placements on `shell.inner(base.bottom)` do not drift when something
    else is added to that floor. Inner faces from a curved face, or blending
    between two faces, have no source frame and fall back to the centroid."""
    out = {}
    for tag in table.all_tags():
        if tag.feature == feature and tag.role == "inner" and isinstance(tag.source, Tag):
            source = frames.get(tag.source)
            if source is not None:
                origin = source.point(dn=-thickness)
                out[tag] = Frame(origin, source.u, source.v, source.n).flipped()
    return out

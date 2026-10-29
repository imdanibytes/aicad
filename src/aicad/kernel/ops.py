"""Tagged primitives and operations. Every op returns a new TaggedShape.

`feature` is the identity recorded in tags and change attribution: a
feature-graph node in the DSL, or a plain string in kernel-level tests.
"""
import dataclasses
import math
from collections.abc import Hashable
from contextlib import contextmanager, nullcontext
from contextvars import ContextVar

from OCP.BOPAlgo import BOPAlgo_PaveFiller
from OCP.BRep import BRep_Builder, BRep_Tool
from OCP.BRepAdaptor import BRepAdaptor_Curve, BRepAdaptor_Surface
from OCP.GeomAbs import GeomAbs_Cone, GeomAbs_Cylinder, GeomAbs_Plane, GeomAbs_Sphere, GeomAbs_Torus
from OCP.Bnd import Bnd_Box
from OCP.BRepBndLib import BRepBndLib
from OCP.BRepTools import BRepTools
from OCP.BRepBuilderAPI import BRepBuilderAPI_Copy
from OCP.BRepAlgoAPI import BRepAlgoAPI_Common, BRepAlgoAPI_Cut, BRepAlgoAPI_Fuse
from OCP.BRepFilletAPI import BRepFilletAPI_MakeChamfer, BRepFilletAPI_MakeFillet
from OCP.BRepGProp import BRepGProp
from OCP.BRepOffsetAPI import BRepOffsetAPI_MakeThickSolid
from OCP.BRepPrimAPI import BRepPrimAPI_MakeBox, BRepPrimAPI_MakeCone, BRepPrimAPI_MakeCylinder, BRepPrimAPI_MakePrism
from OCP.collections import IndexedDataMap_TopoDS_Shape_List_TopoDS_Shape_TopTools_ShapeMapHasher as AncestorMap
from OCP.collections import IndexedMap_TopoDS_Shape_TopTools_ShapeMapHasher as ShapeMap
from OCP.collections import Array1_gp_Pnt2d, List_TopoDS_Shape
from OCP.gp import gp_Ax2, gp_Dir, gp_Pnt, gp_Pnt2d, gp_Trsf, gp_Vec
from OCP.GProp import GProp_GProps
from OCP.ShapeAnalysis import ShapeAnalysis_ShapeTolerance
from OCP.ShapeUpgrade import ShapeUpgrade_UnifySameDomain
from OCP.TopAbs import TopAbs_EDGE, TopAbs_FACE, TopAbs_VERTEX
from OCP.TopExp import TopExp
from OCP.TopLoc import TopLoc_Location
from OCP.TopoDS import TopoDS, TopoDS_Compound, TopoDS_Edge

from aicad.kernel import edge_retry, explain, tighten, walls
from aicad.kernel.faces import (
    FaceKey, bounds, centroid, edges_of, extent_along, faces_of, is_planar, is_valid, plane_normal, shared_edges, solids_of,
    vertices_of, volume, volume_props,
)
from aicad.kernel.frames import Frame, face_frame
from aicad.kernel.history import propagate, shapes_of
from aicad.kernel.sketch import SketchFace, closing_depth
from aicad.kernel.tagged import KernelOpError, TaggedShape, ToolBox
from aicad.refs.faceset import FaceSet
from aicad.refs.tags import Tag, TagTable, between
from aicad.timing import timed

Vec = tuple[float, float, float]

# The roles of *derived* faces, by the op that makes them: faces an op
# carves or grows out of other faces, which get no nominal frame from a
# primitive (spec §5.2). This is the only place that says a face is derived;
# `evaluate._is_derived` reads it. The primitives (`box`, `cylinder`) make
# the roles of `Box.ROLES` and `Cylinder.ROLES`; `cut`, `fuse`, `compound`
# and `moved` only carry tags; an add `extrude`'s `start`, `end` and `side`
# are primitive faces (spec §5.2). `tests/kernel/test_derived_roles.py` runs
# every op and checks each role it makes is one or the other.
#
# Keyed by op, not a flat set of role names: a role name alone does not say
# whether a face is derived (`Box.bottom` is a primitive face).
DERIVED_ROLES: dict[str, frozenset[str]] = {
    # hole walls; a blind hole's flat end; the ceiling under an overhang
    # (the tool's face on the drilled plane, M2 decision 2026-09-28); a seated
    # hole's counterbore or countersink (M6a); a nut trap's hex pocket and drop-in slot (D1); a belt clamp's walls
    # and ridges (G2b)
    "holes": frozenset({"wall", "bottom", "start", "seat", "pocket", "slot", "clamp", "teeth"}),
    "fillet": frozenset({"faces", "face"}),  # every rounded face; the one between two faces
    "chamfer": frozenset({"faces", "face"}),  # every bevel; the one between two faces
    "shell": frozenset({"inner", "rim"}),  # offset inner walls and blends; the ring left at an opening
    # pocket walls; a blind pocket's floor; the ceiling under an overhang
    # (a cut's `start`, M2 decision 2026-09-28)
    "extrude_cut": frozenset({"side", "end", "start"}),
    # the walls, floor and ceiling a revolved or lofted cut tool leaves (M2b, as `extrude_cut`'s)
    "revolve_cut": frozenset({"side", "start", "end"}),
    "loft_cut": frozenset({"side", "start", "end"}),
    "sweep_cut": frozenset({"side", "start", "end"}),  # a cut Sweep's groove or bore, as a loft cut's
    "skin_cut": frozenset({"side", "start", "end"}),  # a cut Skin's pocket (organic shapes), as a sweep cut's
    "split": frozenset({"below", "above"}),  # the pieces of a split face, by the side of the plane
    "draft": frozenset({"faces"}),  # every drafted face
    "louvres": frozenset({"hood", "slot"}),  # the PC case: each louvre's hood and the opening under it
    # sheet metal, round two: a corner's run-ons and relief; bosses; collars and their bores; a perforation's holes
    "corner": frozenset({"faces", "relief"}),
    "embosses": frozenset({"top", "wall"}),
    "extruded_holes": frozenset({"collar", "wall"}),
    "perforation": frozenset({"wall"}),
    "cut_body": frozenset({"cut_by"}),  # the faces another part's cut makes on a part (M2d Task 1)
    "helical": frozenset({"flank", "ends"}),  # a helical sweep's faces, added or cut (G2a): no nominal frame
    "flats": frozenset({"flat", "shoulder"}),  # wrench flats: every flat, and where they stop in material
    "thread": frozenset({"flank", "bevel"}),  # a Thread's tooth and lead-ins (G2a); its core's faces are an extrude's
    "wrap": frozenset({"top", "side"}),  # a Wrap's pattern on a curved face (freeform round two): no nominal frame
}


# The boxes of each feature's tools, by `(feature, index)`, while a part's
# own body is evaluated (`evaluate._own_body` sets it; M2c Task 1 fix rounds
# 1 and 2): a tuple of the tight axis-aligned bounds of each placed solid an
# add fuses or a cut removes, before the boolean, in the part's own frame
# (one box per tool: a `Holes` with several `at` points under one index has
# one per hole, not their union). `measure`'s `bbox()` of a feature clips a
# face the feature shares with another to them. None: not recording.
tool_boxes: ContextVar[dict | None] = ContextVar("tool_boxes", default=None)


def _note_tool(feature: Hashable, index: int | None, shape, curved: bool = False) -> None:
    """Add the box of `shape`, one tool of `feature` (instance `index`), to
    the boxes `tool_boxes` is recording (after any earlier tool of the same
    key: a `Holes` drills several, each kept as its own box), as a
    `ToolBox`. A tool whose volume falls short of its box's by more than
    the guard noise (a turned rect, a circle, a taper, a revolve) keeps
    `shape` itself too, so `bbox()` clips to the tool, not its box
    (harden 3); a box-shaped tool keeps only its box. `curved`: a tool that never fills its box (a `Skin`) keeps
    its shape with no volume read (OCCT's guard-accuracy volume of a fine skin takes 25s: the vase)."""
    boxes = tool_boxes.get()
    if boxes is None:
        return
    box = _box(shape, optimal=True)
    full = (box[3] - box[0]) * (box[4] - box[1]) * (box[5] - box[2])
    solid = shape if curved or _guard_volume(shape) < full - _noise(full) else None
    key = (feature, index)
    boxes[key] = (*boxes.get(key, ()), ToolBox(box, solid))


def _shape_or_raise(op, feature: Hashable, message: str, build: bool = True, check: bool = True, kind: str | None = None):
    """Optionally run `op.Build()`, then fetch `op.Shape()`, translating a raw
    OCCT failure (not-done flag, exception, or — with `check` — an invalid
    result shape, which OCCT can return while reporting success) into
    `KernelOpError`.

    Boolean builders compute their result in the constructor, so they pass
    `build=False`; building them again would redo the whole boolean. With
    `check`, the result must be exactly one valid solid (a compound holding
    one solid is fine) with positive volume: OCCT can hand back a bare shell
    (e.g. a thick-solid with no openings) or several disconnected solids.
    Several solids are an `invalid-solid` error worded for the op `kind`
    ("fuse", "cut", or None for any other op).
    Some builders (e.g. `ShapeUpgrade_UnifySameDomain`) have no `IsDone()`."""
    is_done = getattr(op, "IsDone", None)
    try:
        if build:
            op.Build()
        if is_done is not None and not is_done():
            err = KernelOpError(feature, message)
            err.builder_status = _builder_status(op)
            raise err
        shape = op.Shape()
    except KernelOpError:
        raise
    except Exception as err:
        failed = KernelOpError(feature, message)
        failed.builder_status = _builder_status(op)
        raise failed from err
    if check and (not is_valid(shape) or _signed_volume(shape) <= 0):
        # BRepCheck can pass an inside-out solid, whose volume is negative.
        raise KernelOpError(feature, f"{message}: result is not a valid solid")
    n = len(solids_of(shape)) if check else 1
    if n != 1:
        if kind == "fuse":
            reason = (f"does not touch the body (result would be {n} separate solids); features join the body in "
                      "the order build() assigns them: if a later feature connects this one (a loft foot below a "
                      "body still to come), assign that feature first")
        elif kind == "cut":
            reason = f"splits the body into {n} pieces"
        else:
            reason = f"result is not a single solid ({n} solids)"
        raise KernelOpError(feature, reason, code="invalid-solid")
    return shape


def _builder_status(op) -> str | None:
    """What the OCCT builder `op` reports about itself, for the debug detail:
    `BRepFilletAPI_MakeFillet: IsDone()=False` (or `BRepFilletAPI_MakeChamfer`), plus a fillet's faulty
    contours, a thick solid's `BRepOffset_Error` (`Error()=BRepOffset_NotConnectedShell`).
    None when it cannot say (querying never raises). Not asked:
    `StripeStatus` of a faulty contour, which can segfault inside OCCT
    (fuzz regression `stripe_status_of_failed_fillet_segfaults`)."""
    try:
        parts = [f"IsDone()={bool(op.IsDone())}"] if hasattr(op, "IsDone") else []
        if isinstance(op, BRepFilletAPI_MakeFillet):
            faulty = op.NbFaultyContours()
            parts.append(f"NbFaultyContours()={faulty}")
            if faulty:
                parts.append(f"faulty contours {[op.FaultyContour(i) for i in range(1, faulty + 1)]}")
        if isinstance(op, BRepOffsetAPI_MakeThickSolid) and not op.IsDone():
            parts.append(f"Error()={op.MakeOffset().Error().name}")
    except Exception:
        return None
    return f"{type(op).__name__}: {', '.join(parts)}" if parts else None


@contextmanager
def _kernel_errors(feature: Hashable, message: str):
    """Translate any raw OCCT exception raised inside the block (building,
    or later history queries such as Modified/Generated) into KernelOpError."""
    try:
        yield
    except KernelOpError:
        raise
    except Exception as err:
        raise KernelOpError(feature, message) from err


# The boolean guards (M2 decisions, 2026-09-30: M2b Task 2 fix rounds 3
# and 4) measure only tool-sized shapes, never the body: differencing two
# body volumes put the noise on the body's scale. OCCT's default-accuracy
# volume is off on freeform faces (8e-4 of the ops fuzz's filleted
# chamfer) and even on analytic faces trimmed by BSpline intersection edges
# (1.6e-5 of a pipe tee, which read a cut's change as 18mm3 with the sign
# flipped); even exact, a boolean that re-trims a freeform face moved a
# body's volume by 3e-8 of it, so on a 200mm part a 1mm boss drowned in the
# noise. So with body B, tool T and result R, each volume to a relative
# accuracy of `GUARD_EPS` of that small shape, and each one boolean whose
# result is the quantity itself (the integral of a freeform Common is off
# by 2e-4 of a 0.05mm cube, so no check differences two of them):
# - R must lie within the bounds of B (a cut) or of B and T (a fuse);
# - a fuse adds M = vol(T − B) and must lose none of T: vol(T − R) = 0;
# - a cut removes M = vol(B ∩ T) and must leave none of it: vol(R ∩ T) = 0;
# the defect judged within `_noise(M)`, the material the boolean acts on
# (a through tool is as long as the body's diagonal, so 1e-6 of T hid a
# membrane left across a big cut), or within the tool's noise when M is
# (no effect: nothing smaller is measurable against the tool). A result
# that fails these is `feature-failed`, checked before `no-effect`: M
# within `_noise(vol(T))`.
#
# `GUARD_EPS` keeps every reading a small part of the noise: the parts of
# a 2mm cube inside and outside a filleted body read up to 1.5e-5 of the
# cube off at OCCT's default accuracy (15 times the noise), 9e-7 at a
# requested 1e-2, and within 2e-8 at 1e-7 (tests/kernel/test_boolean_guards.py).
GUARD_EPS = 1e-7
TOOL_NOISE = 1e-6
ABS_NOISE = 1e-9  # mm3
BOUNDS_GAP = 1e-6  # mm, beyond the result's own tolerance


def _signed_volume(shape) -> float:
    """The volume the inside-out check reads: OCCT's default accuracy, and where that reads none or less on a freeform
    shape, again to `volume_props`' exact accuracy: the default integration read a revolved B-spline band (the tire's
    ply, 7.35e5mm3) as -5.7e4mm3 (OCCT-150)."""
    v = volume(shape)
    return v if v > 0 else volume_props(shape, exact=True).Mass()


def _guard_volume(shape) -> float:
    props = GProp_GProps()
    BRepGProp.VolumeProperties_s(shape, props, GUARD_EPS)
    return props.Mass()


def _noise(size: float) -> float:
    """What a guard reading may be off by, against a shape of volume `size`."""
    return max(TOOL_NOISE * size, ABS_NOISE)


def _no_effect(what: str, change: float, tool_volume: float, before) -> bool:
    """Whether a boolean `what` whose tool has `tool_volume` changed the body
    `before` by no more than noise (`change`: what it added or removed). A
    cut removes at most the body, so its reading is noise against the smaller
    of the tool and the body: a 10m box trimming 0.3% off a 3m rafter is a
    cut, though far below the box's own noise (shed finding 1). The body's
    volume is read only for a change within the tool's noise."""
    if change > _noise(tool_volume):
        return False
    return what != "cut" or change <= _noise(min(tool_volume, _guard_volume(before)))


def _done(op, feature: Hashable, what: str):
    """The result of the guard boolean `op`. One that fails means the
    result of the boolean `what` cannot be checked: refused."""
    if not op.IsDone():
        raise KernelOpError(feature, f"boolean {what} failed: its result could not be checked against the tool")
    return op.Shape()


def _measured(op, feature: Hashable, what: str) -> float:
    """The volume of the result of the guard boolean `op`: tool-sized, as
    one of its arguments is the tool."""
    return _guard_volume(_done(op, feature, what))


def _common_volume(a, b, feature: Hashable, what: str, pave=None) -> float:
    """vol(a ∩ b); from `pave` (`_intersected(a, b)`) when given."""
    return _measured(BRepAlgoAPI_Common(a, b) if pave is None else BRepAlgoAPI_Common(a, b, pave), feature, what)


def _cut_volume(a, b, feature: Hashable, what: str, pave=None) -> float:
    """vol(a − b); from `pave` (`_intersected(b, a)`: b first) when given."""
    return _measured(BRepAlgoAPI_Cut(a, b) if pave is None else BRepAlgoAPI_Cut(b, a, pave, False), feature, what)


def _intersected(a, b):
    """The intersection of `a` and `b` (`BOPAlgo_PaveFiller`, with the
    options the boolean API uses by default), for a boolean of the two and
    its guard's material boolean to share (`_require_sound(pave=)`): the
    material boolean redid the whole intersection (1.5s of a gear ring's
    cut) for the same result, bit for bit. None when it fails: each boolean
    then intersects on its own, as before."""
    arguments = List_TopoDS_Shape()
    arguments.Append(a)
    arguments.Append(b)
    pave = BOPAlgo_PaveFiller()
    pave.SetArguments(arguments)
    pave.Perform()
    return None if pave.HasErrors() else pave


def _box(shape, optimal: bool = False) -> tuple:
    """`shape`'s bounds from its geometry, never from a triangulation a
    mesh left on some faces. Fast, the default is loose: a BSpline's poles
    and each sub-shape's tolerance, so it holds the shape, but a boolean's
    new intersection edges can overshoot the body's (0.012mm on a pipe
    tee). `optimal` is the shape's own extent: tight, and slower (0.05s on a
    filleted body)."""
    box = Bnd_Box()
    if optimal:
        BRepBndLib.AddOptimal_s(shape, box, False, False)
    else:
        BRepBndLib.Add_s(shape, box, False)
    lo, hi = box.CornerMin(), box.CornerMax()
    return (lo.X(), lo.Y(), lo.Z(), hi.X(), hi.Y(), hi.Z())


@timed("guard.within")
def _require_within(before, tool, after, feature: Hashable, what: str) -> None:
    """`feature-failed` when the result `after` reaches past the bounds of
    the body `before` (a cut can only remove) or, for a fuse, of the body
    and the tool together, by more than `BOUNDS_GAP` beyond its own
    tolerance: a gain away from the tool, caught cheaply. The loose bounds
    of `before` and `tool` hold them; the result's loose bounds are read
    first, and its tight ones only when those reach outside."""
    boxes = [_box(before)] + ([_box(tool)] if what == "fuse" else [])
    lo = [min(b[k] for b in boxes) for k in range(3)]
    hi = [max(b[k + 3] for b in boxes) for k in range(3)]

    def past(r):
        return max(max(lo[k] - r[k], r[k + 3] - hi[k]) for k in range(3))

    if past(_box(after)) <= 0:
        return
    beyond = past(_box(after, optimal=True))
    if beyond > BOUNDS_GAP + ShapeAnalysis_ShapeTolerance().Tolerance(after, 1):
        where = "the body and the tool" if what == "fuse" else "the body"
        raise KernelOpError(feature, f"boolean {what} failed: the result reaches {beyond:.3g}mm outside {where}")


@timed("guard.sound")
def _require_sound(before, tool, after, feature: Hashable, what: str, pave=None) -> float:
    """`feature-failed` when the boolean `what` ("fuse" or "cut") of `tool`
    into `before` did not do it to `after` (a result reaching outside them,
    a fuse that lost part of the tool, a cut that left material inside
    it); then `no-effect` when it added or removed nothing (above). `tool`
    must not overlap itself (a compound of apart solids). `pave` is the
    boolean's own intersection of `before` and `tool` (`_intersected`), which
    the material boolean reuses; the defect boolean, which checks the
    boolean's result, always intersects afresh. Returns the material,
    vol(tool − before) for a fuse, vol(before ∩ tool) for a cut: the helical
    guard compares the body's change with it (G2a)."""
    _require_within(before, tool, after, feature, what)
    tool_volume = _guard_volume(tool)
    # the defect booleans are never glued: glue reads 0 where the defect's faces cross the tool's (OCCT-042)
    if what == "fuse":
        material = _cut_volume(tool, before, feature, what, pave)
        defect = _cut_volume(tool, after, feature, what)
    else:
        material = _common_volume(before, tool, feature, what, pave)
        defect = _common_volume(after, tool, feature, what)
    tool_noise = _noise(tool_volume)
    noise = _noise(material) if material > tool_noise else tool_noise
    if what == "fuse" and defect > noise:
        raise KernelOpError(feature, f"boolean fuse failed: the fuse lost part of the tool "
                                     f"({defect:.3g}mm3 of {tool_volume:.3g}mm3)")
    if what == "cut" and defect > noise:
        raise KernelOpError(feature, f"boolean cut failed: the cut left material inside the tool "
                                     f"({defect:.3g}mm3 of {tool_volume:.3g}mm3)")
    if _no_effect(what, material, tool_volume, before):
        raise KernelOpError(feature, f"{what} had no effect", code="no-effect")
    return material


@contextmanager
def _explained(head: str, codes: tuple[str, ...], explainer, *args):
    """On a `KernelOpError` with one of `codes` leaving the block, look for
    a plain-language cause with `explainer(*args)` (spec §5.5) and, if one
    is found, reword the error to `"<head>: <cause>"`. An error that already
    carries a cause keeps it. The explainer can never raise past this: the
    original error always survives."""
    try:
        yield
    except KernelOpError as err:
        if err.code in codes and err.cause is None:
            err.explained(head, explain.cause_of(explainer, *args))
        raise


@contextmanager
def _retried(head: str, op, target: TaggedShape, edges, size: float, feature, trial: bool):
    """On a `feature-failed` leaving a fillet or chamfer (L1 spec §5), name its failing edges and the largest size
    that works on all of them (`edge_retry.edge_report`), each retry a build of `op` itself (`trial=True`: no
    explainer, no retry), so a native crash in one is in the frames `KNOWN_SITES` allows. A trial, another code, or
    an error already reported passes through, and so does the error as it was if the retrying itself raises."""
    try:
        yield
    except KernelOpError as err:
        if trial or err.code != "feature-failed" or err.edges is not None or not edges:
            raise

        def works(subset, s: float) -> bool:
            try:
                op(target, subset, s, feature, trial=True)
            except KernelOpError:
                return False
            return True

        try:
            err.with_edges(head, edge_retry.edge_report(target, edges, size, works, feature))
        except Exception:
            pass  # as `_explained`: retrying never hides the failure itself
        raise


def _boxes_meet(a, b, eps: float = 1e-7) -> bool:
    return all(a[k] <= b[k + 3] + eps and b[k] <= a[k + 3] + eps for k in range(3))


def _earlier_meeting(tools: list[TaggedShape]) -> list[list[int]]:
    """For each of `tools`, the earlier ones whose bounds meet its own (within 1e-7mm), in order: by the box sweep
    (`kernel.boxes`), so a pattern of a thousand studs is not a thousand-squared box test (the Lego example)."""
    from aicad.kernel.boxes import overlapping_pairs

    earlier: list[list[int]] = [[] for _ in tools]
    if len(tools) > 1:
        for i, j in overlapping_pairs([bounds(t.shape) for t in tools], tol=1e-7):
            earlier[j].append(i)
    return [sorted(e) for e in earlier]


def _instance_effect(before, tools: list[TaggedShape], n: int, feature: Hashable, what: str,
                     earlier: list[list[int]] | None = None) -> float:
    """What instance `n` of `tools` adds (a fuse: vol(Tn − B)) or removes (a
    cut: vol(B ∩ Tn)) applied after the instances before it, as one at a
    time applies it (spec §5.2): less what earlier instances whose bounds
    meet its own already took. Tool-sized: each boolean has Tn in it.
    `earlier` is `_earlier_meeting(tools)`, made once by a caller that asks
    for every instance."""
    op = BRepAlgoAPI_Cut(tools[n].shape, before) if what == "fuse" else BRepAlgoAPI_Common(before, tools[n].shape)
    if earlier is None:
        box = bounds(tools[n].shape)
        meeting = [m for m in range(n) if _boxes_meet(box, bounds(tools[m].shape))]
    else:
        meeting = earlier[n]
    for m in meeting:
        op = BRepAlgoAPI_Cut(_done(op, feature, what), tools[m].shape)
    return _measured(op, feature, what)


def _tool_volumes(tools: list[TaggedShape]) -> list[float]:
    """Each tool's `_guard_volume`, read once per underlying shape: a pattern's instances are often one shape placed
    many times (a rigid placement keeps the volume)."""
    seen: dict = {}
    out = []
    for tool in tools:
        shape = tool.shape
        rigid = abs(shape.Location().Transformation().ScaleFactor() - 1.0) < 1e-12
        key = (shape.TShape(), shape.Orientation()) if rigid else None
        if key is None or key not in seen:
            volume = _guard_volume(shape)
            if key is None:
                out.append(volume)
                continue
            seen[key] = volume
        out.append(seen[key])
    return out


def _instance_effects(before, tools: list[TaggedShape], feature: Hashable, what: str,
                      volumes: list[float] | None = None) -> list[float]:
    """`_instance_effect` of every instance of `tools`. The instances whose bounds meet no earlier one's are read
    together, in one multi-argument boolean (each tool an argument, `before` the tool: a fuse's Tn − B, a cut's
    Tn ∩ B, every argument apart): its history gives each instance's own pieces, summed. The rest are read one by one,
    as before. A thousand studs on a baseplate (the Lego example) were a thousand booleans. `volumes` are
    `_tool_volumes(tools)`, where the caller has them: an instance the boolean left whole adds or removes all of
    itself."""
    earlier = _earlier_meeting(tools)
    volumes = _tool_volumes(tools) if volumes is None else volumes
    effects: list[float | None] = [None] * len(tools)
    apart = [n for n in range(len(tools)) if not earlier[n]]
    if len(apart) > 1:
        arguments, others = List_TopoDS_Shape(), List_TopoDS_Shape()
        for n in apart:
            arguments.Append(tools[n].shape)
        others.Append(before)
        op = BRepAlgoAPI_Cut() if what == "fuse" else BRepAlgoAPI_Common()
        op.SetArguments(arguments)
        op.SetTools(others)
        op.Build()
        if op.IsDone():
            for n in apart:
                shape = tools[n].shape
                if op.IsDeleted(shape):
                    effects[n] = 0.0
                    continue
                images = list(op.Modified(shape))
                effects[n] = sum(_guard_volume(i) for i in images) if images else volumes[n]
    return [e if e is not None else _instance_effect(before, tools, n, feature, what, earlier)
            for n, e in enumerate(effects)]


def _require_each_effect(result: TaggedShape, before, tools: list[TaggedShape], feature: Hashable, what: str) -> None:
    """After one boolean of several pattern instances (`tools`, each tagged
    with its own `index`), raise `no-effect` for the first instance with no
    effect, as that instance alone would have (`_require_sound`): one none
    of whose faces is left in `result`, or, as a face coincident with the
    body's survives, one whose own effect (`_instance_effect`) is within
    its tool's noise. Its path names it (`feature[i]`), and its cause says
    where its tool lies relative to the body `before` (a fuse's "lies
    inside the body", a cut's "does not reach the body")."""
    present = {t.index for tags in result.table.faces.values() for t in tags if t.feature == feature}
    volumes = _tool_volumes(tools)
    effects = _instance_effects(before, tools, feature, what, volumes)
    for n, tool in enumerate(tools):
        indices = {t.index for tags in tool.table.faces.values() for t in tags if t.index is not None}
        missing = sorted(indices - present)
        if not missing and not _no_effect(what, effects[n], volumes[n], before):
            continue
        i = missing[0] if missing else min(indices, default=None)
        err = KernelOpError(feature, f"{what} had no effect", code="no-effect")
        if i is not None:
            err.path = f"{feature}[{i}]"
        err.explained(f"{what} had no effect", explain.cause_of(explain.explain_no_effect, before, tool.shape, what))
        raise err


def _require_positive(feature: Hashable, **sizes: float) -> None:
    """OCCT raises on some bad sizes but silently builds degenerate shapes for
    others (e.g. a zero-radius cylinder), so primitives check sizes first."""
    bad = [f"{name}={value:g}mm" for name, value in sizes.items() if not value > 0]
    if bad:
        raise KernelOpError(feature, f"sizes must be positive, got {', '.join(bad)}")


def _new(shape, feature: Hashable, roles: dict) -> TaggedShape:
    """Tag each role face; record the nominal frame of every planar one."""
    faces = {FaceKey(f): frozenset() for f in faces_of(shape)}
    frames = {}
    for role, face in roles.items():
        faces[FaceKey(face)] = frozenset({Tag(feature, role)})
        if is_planar(face):
            frames[Tag(feature, role)] = face_frame(face)
    return TaggedShape(shape, TagTable(faces), frames)


def box(feature: Hashable, dx: float, dy: float, dz: float, at: Vec = (0, 0, 0), frame: gp_Ax2 | None = None) -> TaggedShape:
    """Box with its minimum corner at `at` (or at `frame`'s origin, extending
    along its X/Y/Z axes). Roles by outward normal in that frame:
    top +Z, bottom -Z, front -Y, back +Y, left -X, right +X."""
    _require_positive(feature, dx=dx, dy=dy, dz=dz)
    with _kernel_errors(feature, "box failed"):
        mb = BRepPrimAPI_MakeBox(frame if frame is not None else gp_Ax2(gp_Pnt(*at), gp_Dir(0, 0, 1), gp_Dir(1, 0, 0)), dx, dy, dz)
        shape = mb.Shape()
        # OCCT names faces differently (its "Front" is local +X, "Left" local -Y,
        # "Back" local -X, "Right" local +Y); map to ours explicitly.
        roles = {
            "top": mb.TopFace(), "bottom": mb.BottomFace(),
            "front": mb.LeftFace(), "back": mb.RightFace(),
            "left": mb.BackFace(), "right": mb.FrontFace(),
        }
    return _new(shape, feature, roles)


def cylinder(
    feature: Hashable, r: float, h: float, at: Vec = (0, 0, 0), axis: Vec = (0, 0, 1),
    side_role: str = "side", bottom_role: str | None = "bottom", top_role: str | None = "top",
) -> TaggedShape:
    """Cylinder with its base centred on `at`. Roles: `side_role` (default
    "side"), `bottom_role` (the end at `at`), `top_role`; a role of None
    leaves that face untagged (a hole tool's ends)."""
    _require_positive(feature, r=r, h=h)
    with _kernel_errors(feature, "cylinder failed"):
        shape = BRepPrimAPI_MakeCylinder(gp_Ax2(gp_Pnt(*at), gp_Dir(*axis)), r, h).Shape()
        roles = {}
        for face in faces_of(shape):
            if not is_planar(face):
                roles[side_role] = face
            else:
                offset = sum((c - a) * n for c, a, n in zip(centroid(face), at, axis))
                role = bottom_role if abs(offset) < 1e-9 else top_role
                if role is not None:
                    roles[role] = face
    return _new(shape, feature, roles)


def holes(
    target: TaggedShape, frame: "Frame | list[Frame]", r: float, at: list[tuple[float, float]], feature: Hashable,
    depth: float | None = None, *, index: int | None = None, through: str = "next", notes: list | None = None,
) -> TaggedShape:
    """Drill holes of radius `r` into `target` along `-frame.n`, at the
    offsets `at` (u, v) from `frame`'s origin. Each tool starts on the
    face's plane itself, not above it, so material standing on the face
    (a boss over part of a hole) is never cut. With `depth=None` it goes
    through the material it starts in and stops where it first comes out
    (`walls.wall_reach`, 2026-10-27), or, `through="all"`, runs past the
    whole body; with a `depth` it is `depth` long,
    so each hole ends `depth` below the face in a flat face tagged
    `bottom`. Faces: `wall`, `bottom`.

    A blind hole whose depth reaches the far side of the body needs no
    special case: its tool's end face then lies on or outside the body, so
    the cut drops it and the hole goes through. The `bottom` tag is then
    known but resolves to no faces, with `feature` as the cause.

    Every face carries `index` (a pattern instance). With a list of frames
    (`Holes.through()` of several faces, spec §3.5) the offsets are drilled
    on each, the holes of frame i tagged `index=i`, all in one cut: tools
    that overlap, of one frame or of several, are fused first, so they
    merge.

    Its notes go in `notes` as `(feature, code, message)`, one per code: a
    through hole that stopped short of more material on its axis
    (`hole-stops-at-wall`, info), a blind one whose depth runs out of its
    wall and into more material (`cut-second-wall`, warning)."""
    if isinstance(frame, (list, tuple)):
        drilled = [(f, i) for i, f in enumerate(frame)]
    else:
        drilled = [(frame, index)]
    if depth is None:
        x0, y0, z0, x1, y1, z1 = bounds(target.shape)
        everything, end_role = ((x1 - x0) ** 2 + (y1 - y0) ** 2 + (z1 - z0) ** 2) ** 0.5 + 2, None
    else:
        _require_positive(feature, depth=depth)
        everything, end_role = depth, "bottom"
    tools, said, rays = [], {}, None
    for f, i in drilled:
        minus_n = tuple(-c for c in f.n)
        for u, v in at:
            length = everything
            if depth is not None or through != "all":
                if rays is None:
                    rays = walls.AxialRays(target.shape)
                length = _hole_length(rays, target, f, f.point(u, v), r, depth, everything, said)
            tool = cylinder(feature, r, length, at=f.point(u, v), axis=minus_n, side_role="wall",
                            bottom_role="start", top_role=end_role)
            # A hole's faces are derived: no nominal frame (the tool's end-face frame
            # would face the wrong way: into the hole's bottom, not out of it).
            tools.append(TaggedShape(tool.shape, _indexed(tool.table, i)))
            _note_tool(feature, i, tool.shape)
    tool = compound([_fuse_tools(group, feature) for group in _overlapping_groups(tools)])
    result = cut(target, tool, feature)
    for f, i in drilled:
        result = _ceiling(result, Tag(feature, "start", index=i), f)
    if notes is not None:
        notes.extend((feature, code, message) for code, message in said.items())
    return result


HOLE_STOPS_CODE = "hole-stops-at-wall"  # info: a through hole stopped short of more material on its axis
HOLE_RINGS = (walls.RAY_RING, 0.9)  # a diameter hole's rays: the centre, and rings at these shares of its radius


def _hole_length(rays, target: TaggedShape, f: Frame, centre, r: float, depth: float | None, everything: float,
                 said: dict) -> float:
    """A diameter hole's tool length at `centre`: `depth` (blind: noting `cut-second-wall` in `said` when it runs
    out of its wall into more material), else through the material it starts in (`walls.wall_reach`; noting
    `hole-stops-at-wall` when more material lies further on its axis), or `everything` when its rays meet none."""
    axis = tuple(-c for c in f.n)
    starts = walls.ring_starts(f, centre, axis, r, HOLE_RINGS)
    if depth is not None:
        met = walls.second_wall(rays, starts, axis, 2 * r, depth)
        if met is not None:
            what = walls.faces_named(target.table, (face for _, face in met), explain.face_name)
            said.setdefault(walls.SECOND_WALL_CODE, (
                f"the hole (Ø{2 * r:g}mm, depth={depth:g}mm) runs out of the material it starts in and into more "
                f"material {round(met[0][0], 2):g}mm in{what}: drop depth= to stop at the wall it starts in, give "
                f'until="all" if it is meant to go through both, or drill each wall from its own face'))
        return depth
    wall = walls.wall_reach(rays, starts, axis, 2 * r)
    if wall is None:
        return everything
    if wall.beyond:
        what = walls.faces_named(target.table, (face for _, face in wall.beyond), explain.face_name)
        said.setdefault(HOLE_STOPS_CODE, (
            f"the hole (Ø{2 * r:g}mm) stops where it first comes out, {round(wall.depth, 2):g}mm in; the part has "
            f"more material {round(wall.beyond[0][0] - wall.depth, 2):g}mm further on its axis{what}: give "
            f'until="all" to go through it all, or drill each wall from its own face'))
    return wall.length


def _indexed(table: TagTable, index: int | None) -> TagTable:
    """`table` (a fresh tool's: no history) with every tag given `index`."""
    if index is None:
        return table
    return TagTable({k: frozenset(dataclasses.replace(t, index=index) for t in tags) for k, tags in table.faces.items()})


def _ceiling(result: TaggedShape, opening: Tag, frame: Frame) -> TaggedShape:
    """A cut's `opening` tag (its tool's face on the drilled plane) after
    the cut (spec §3.4, M2 decision 2026-09-28). With nothing standing over
    the opening it has no face: it was never a face of the body, so it is
    dropped from the history too (never produced). Where material stands
    over it, that part is the ceiling under the overhang, on `frame`'s
    plane facing −n; it gets `frame.flipped()` as its nominal frame."""
    if result.table.count(opening):
        return TaggedShape(result.shape, result.table, {**result.frames, opening: frame.flipped()})
    return _unmade(result, opening)


def _unmade(result: TaggedShape, tag: Tag) -> TaggedShape:
    """`result` with `tag`, a cut tool's face that left no face (it lay on
    or outside the body's surface: the opening), dropped from the history:
    it was never a face of the body, so it reads never produced. A tag
    with a face is kept."""
    table = result.table
    if table.count(tag):
        return result
    table = TagTable(
        table.faces,
        {t: f for t, f in table.last_change.items() if t != tag},
        {t: h for t, h in table.history.items() if t != tag},
    )
    return TaggedShape(result.shape, table, result.frames)


def _overlapping_groups(tools: list[TaggedShape]) -> list[list[TaggedShape]]:
    """`tools` split into groups whose bounding boxes overlap, transitively
    (connected components), each in input order; groups in order of their
    first tool. Only a group of several tools needs fusing."""
    parent = list(range(len(tools)))

    def root(i: int) -> int:
        while parent[i] != i:
            parent[i] = parent[parent[i]]
            i = parent[i]
        return i

    for j, earlier in enumerate(_earlier_meeting(tools)):  # the box sweep's pairs, not a double loop (the Lego)
        for i in earlier:
            parent[root(j)] = root(i)
    groups: dict[int, list[TaggedShape]] = {}
    for i, tool in enumerate(tools):
        groups.setdefault(root(i), []).append(tool)
    return list(groups.values())


def _fuse_tools(group: list[TaggedShape], feature: Hashable) -> TaggedShape:
    """One group of tools (hole or pocket tools, or an add pattern's
    instances) as one tool shape (spec §3.4, M2a):
    overlapping tools fuse into one solid, so overlapping holes merge
    instead of splitting the cut into an `invalid-solid`. One
    multi-argument fuse and one `propagate`, so every wall keeps its `wall`
    tag and the cost stays linear in the group. A lone tool is returned as
    it is. The tool's own count changes are not the body's: the fused tool
    table starts with no history, as a compound's would."""
    if len(group) == 1:
        return group[0]
    with _kernel_errors(feature, "fusing overlapping tools failed"):
        arguments, others = List_TopoDS_Shape(), List_TopoDS_Shape()
        arguments.Append(group[0].shape)
        for tool in group[1:]:
            others.Append(tool.shape)
        op = BRepAlgoAPI_Fuse()
        op.SetArguments(arguments)
        op.SetTools(others)
        op.Build()
        shape = _shape_or_raise(op, feature, "fusing overlapping tools failed", build=False, check=False)
        table = TagTable()
        for tool in group:
            table = table.union(tool.table)
        table = propagate(table, op, shape, feature)
    return TaggedShape(shape, TagTable(table.faces))


def _prism(feature: Hashable, sf: SketchFace, vector: Vec, index: int | None, head: str) -> tuple:
    """`BRepPrimAPI_MakePrism` of `sf.face` along `vector`, and its role
    tags by face, all read from the builder's history (spec §5.2): the
    swept face is `start` (`FirstShape`), the far face `end`
    (`LastShape`), and the face `Generated` from each keyed sketch edge
    `side[key]`. Every face must get exactly one role from the history:
    there is no geometric fallback, and a face left over, or named twice,
    is a `feature-failed` error rather than a silently untagged face."""
    op = BRepPrimAPI_MakePrism(sf.face, gp_Vec(*vector))
    shape = _shape_or_raise(op, feature, head)
    roles: dict[FaceKey, Tag] = {}

    def name(face, tag: Tag) -> None:
        key = FaceKey(TopoDS.Face(face))
        if key in roles:
            raise KernelOpError(feature, f"{head}: the prism history names one face both {roles[key]} and {tag}")
        roles[key] = tag

    name(op.FirstShape(), Tag(feature, "start", index=index))
    name(op.LastShape(), Tag(feature, "end", index=index))
    for key, edge in sf.edges.items():
        images = [image for image in shapes_of(op.Generated(edge)) if image.ShapeType() == TopAbs_FACE]
        if len(images) != 1:
            raise KernelOpError(feature, f"{head}: sketch edge {key!r} swept {len(images)} faces, expected 1")
        name(images[0], Tag(feature, "side", key=key, index=index))
    solid_faces = faces_of(shape)
    if len(solid_faces) != len(roles) or any(FaceKey(f) not in roles for f in solid_faces):
        raise KernelOpError(feature, f"{head}: the prism history names {len(roles)} of its {len(solid_faces)} faces")
    return shape, roles


def _primitive_prism(feature: Hashable, sf: SketchFace, depth: float, index: int | None) -> tuple:
    """A rect or circle sketch swept `depth` along +n, built as the OCCT box
    or cylinder primitive (`BRepPrimAPI_MakeBox`, as `box` builds it;
    `MakeCylinder` with its seam at the frame's u, where the sketch circle
    starts) rather than a prism: the same geometry,
    tags and frames (the Task 1 spike, kill criterion 3), and the same
    topology as a 1d `Box` or `Cylinder`, so their face order, the kernel's
    behaviour on them (fillets, exports) and cached bodies stay as they
    were (M2a Task 4). Faces are named by the sketch's roles: `start`
    (on the sketch plane), `end`, and a rect's `side[key]` by the outward
    normal of each side in the sketch frame (`+u` along u, ...), each read
    from the builder's own faces (`TopFace()`, `LateralFace()`, ...), so no
    face is matched by geometry."""
    kind, dims = sf.primitive
    frame = sf.frame
    if kind == "rect":
        du, dv = dims["du"], dims["dv"]
        mb = BRepPrimAPI_MakeBox(frame.ax2(-du / 2, -dv / 2), du, dv, depth)
        shape = mb.Shape()
        # OCCT's "Front" is local +X, "Left" local -Y, "Back" local -X, "Right" local +Y
        faces = {
            ("end", None): mb.TopFace(), ("start", None): mb.BottomFace(),
            ("side", "+u"): mb.FrontFace(), ("side", "-u"): mb.BackFace(),
            ("side", "+v"): mb.RightFace(), ("side", "-v"): mb.LeftFace(),
        }
    else:
        # the seam at the frame's u, where the sketch circle starts (as the prism's is)
        mc = BRepPrimAPI_MakeCylinder(frame.ax2(), dims["r"], depth)
        shape, primitive = mc.Shape(), mc.Cylinder()
        # the builder's own faces (the solid's, IsSame), no geometric matching
        faces = {("end", None): primitive.TopFace(), ("start", None): primitive.BottomFace(),
                 ("side", None): primitive.LateralFace()}
    roles = {FaceKey(face): Tag(feature, role, key=key, index=index) for (role, key), face in faces.items()}
    if len(roles) != len(faces) or any(FaceKey(f) not in roles for f in faces_of(shape)):
        raise KernelOpError(feature, f"the {kind} primitive's faces are not its solid's faces")
    return shape, roles


# `BRepPrimAPI_MakeCone` refuses two radii closer than OCCT's confusion
# tolerance ("cone with two identic radii")
CONE_MIN_DR = 1e-7


def _primitive_cone(feature: Hashable, sf: SketchFace, depth: float, taper: float, direction: int,
                    index: int | None) -> tuple:
    """A tapered circle as the OCCT cone primitive (`BRepPrimAPI_MakeCone`),
    the tapered analogue of `_primitive_prism`'s cylinder (M2 decision,
    2026-09-29): axis the sketch frame's n (a cut tool's: −n), its x the
    frame's u (so the seam is at u, where the sketch circle starts), radius
    r at the sketch plane and `r - depth * tan(taper)` at `depth`. Exact at
    any taper the section survives, where `DraftAngle`'s drafted cone fails
    once it narrows below about 1/21 of its radius. Faces from the
    builder's own accessors, never matched by geometry: `BottomFace()`
    `start`, `TopFace()` `end`, `LateralFace()` `side`."""
    frame = sf.frame
    r1 = sf.primitive[1]["r"]
    r2 = r1 - depth * math.tan(math.radians(taper))
    n = tuple(direction * c for c in frame.n)
    mc = BRepPrimAPI_MakeCone(gp_Ax2(gp_Pnt(*frame.origin), gp_Dir(*n), gp_Dir(*frame.u)), r1, r2, depth)
    shape, primitive = mc.Shape(), mc.Cone()
    faces = {("start", None): primitive.BottomFace(), ("end", None): primitive.TopFace(),
             ("side", None): primitive.LateralFace()}
    roles = {FaceKey(face): Tag(feature, role, key=key, index=index) for (role, key), face in faces.items()}
    if len(roles) != len(faces) or any(FaceKey(f) not in roles for f in faces_of(shape)):
        raise KernelOpError(feature, "the cone primitive's faces are not its solid's faces")
    return shape, roles


def _prism_table(shape, roles: dict[FaceKey, Tag]) -> TagTable:
    return TagTable({FaceKey(f): frozenset({roles[FaceKey(f)]}) for f in faces_of(shape)})


def _require_open(feature: Hashable, sf: SketchFace, depth: float, taper: float, *, through: bool = False,
                  index: int | None = None) -> None:
    """Refuse, before building anything, a `taper` that closes the section
    `sf` within `depth` (spec §3.4, §5.5): `feature-failed`, its message
    and `cause` the closing sentence (`explain.explain_taper`). A through
    cut's `depth` is how far it must reach, which depends on where the
    instance stands, so its error names the instance (`feature[i]`)."""
    closes = closing_depth(sf, taper)
    if closes is None or depth < closes:
        return
    cause = explain.explain_taper(sf, depth, taper, through=through) or (
        f"taper {taper:g}deg closes the section {closes:.4g}mm from its start")
    err = KernelOpError(feature, cause)
    err.cause = cause
    if through and index is not None:
        err.path = f"{feature}[{index}]"
    raise err


def _reach_below(shape, frame: Frame) -> float:
    """How far `shape` reaches below `frame`'s plane, along −n (mm; 0 when
    it lies wholly above): the far side of its bounds taken in the frame's
    own axes, from the exact geometry."""
    trsf = gp_Trsf()
    trsf.SetTransformation(frame.ax3())  # world coordinates -> the frame's (u, v, n)
    zmin = explain.bounds(shape.Moved(TopLoc_Location(trsf)))[2]
    return max(-zmin, 0.0)


def extrude(feature: Hashable, sf: SketchFace, depth: float, *, index: int | None = None,
            taper: float = 0.0, twist: float = 0.0, herringbone: bool = False) -> TaggedShape:
    """A prism of the sketch `sf` swept `depth` along its frame's +n (spec
    §3.4). Faces: `start` (the sketch's face), `end` (the far face) and
    `side[key]` for each sketch edge key (a circle's one side is plain
    `side`), each carrying `index` (a pattern instance) too. They are
    primitive faces: every planar one gets a nominal frame by the face-frame
    rule (`face_frame`), as `box`'s do.

    With a `taper` (degrees; > 0 narrows toward `end`) it is
    `sweeps.tapered_prism`, never the primitive route, and every side's
    frame is its tilted face's. A taper that closes the section within
    `depth` is refused first (`_require_open`).

    With a `twist` (degrees; > 0 turns the section right-handed about n) it
    is `sweeps.twisted_prism`: exact helicoid sides (G2a); with `herringbone`
    too, twisted over the first half and back over the second."""
    _require_positive(feature, depth=depth)
    if twist:
        from aicad.kernel import sweeps  # sweeps builds on this module

        with _instance_named(feature, index):
            return sweeps.twisted_prism(feature, sf, depth, twist, index=index, herringbone=herringbone)
    if taper:
        from aicad.kernel import sweeps  # sweeps builds on this module

        _require_open(feature, sf, depth, taper)
        with _instance_named(feature, index), _explained(
                f"extrude depth={depth:g}mm taper={taper:g}deg failed", ("feature-failed",), _explain_narrow, sf,
                depth, taper):
            return sweeps.tapered_prism(feature, sf, depth, taper, index=index)
    head = f"extrude depth={depth:g}mm failed"
    with _instance_named(feature, index), _kernel_errors(feature, head):
        if sf.primitive is not None:
            shape, roles = _primitive_prism(feature, sf, depth, index)
        else:
            shape, roles = _prism(feature, sf, tuple(depth * c for c in sf.frame.n), index, head)
        # frames from the solid's own faces: a Generated face can come back
        # reversed relative to its orientation in the solid
        frames = {roles[FaceKey(f)]: face_frame(f) for f in faces_of(shape) if is_planar(f)}
    return TaggedShape(shape, _prism_table(shape, roles), frames)


@contextmanager
def _instance_named(feature: Hashable, index: int | None):
    """A pattern instance's tool that fails to build names that instance
    (`feature[i]`), as its `no-effect` does, so a batched pattern and the
    one-at-a-time route report the same path (M2b Task 2, fix round 1)."""
    try:
        yield
    except KernelOpError as err:
        if index is not None and err.path == str(feature):
            err.path = f"{feature}[{index}]"
        raise


THROUGH_OVERSHOOT = 0.05  # of the margin left before a through tool's taper closes (`_cut_tool`)


def _footprint_common(body, prism) -> BRepAlgoAPI_Common:
    """The body under a sketch's straight footprint (a seam for tests)."""
    return BRepAlgoAPI_Common(body, prism)


def _through_reach(target: TaggedShape, face: SketchFace, taper: float, feature: Hashable) -> float:
    """How far a tapered through cut of `face` must reach below its sketch
    plane: to the far side of the material under its own footprint (the
    body in the straight prism of the sketch along −n) for a narrowing
    taper, whose tool only narrows inside that footprint; to the far side
    of the whole body for a widening one, whose tool spreads beyond it.
    0 when nothing is below. A `Common` that reports a failure falls back
    to the whole body (a longer tool is always right, only more likely to
    be refused as closing); one that fails silently and comes back short is
    caught after the cut, by the floor it leaves (`extrude_cut`)."""
    whole = _reach_below(target.shape, face.frame)
    if taper < 0 or whole <= 0:
        return whole
    length = whole + 1.0  # past the body's far side, however far the sketch plane lies from it
    with _kernel_errors(feature, "extrude cut through failed"):
        prism, _ = _prism(feature, face, tuple(-length * c for c in face.frame.n), None, "extrude cut through failed")
        op = _footprint_common(target.shape, prism)
        if not op.IsDone():  # OCP binds no HasErrors(); a boolean is done exactly when it has none
            return _reach_below(target.shape, face.frame)
        under = op.Shape()
        if not solids_of(under) or volume(under) <= 0:
            return 0.0
        return _reach_below(under, face.frame)


def _through_length(face: SketchFace, taper: float, reach: float, margin: float = 1.0) -> float:
    """A tapered through tool's length: `reach` and a little more, at most
    `margin` (`_cut_tool`)."""
    closes = closing_depth(face, taper)
    return reach + (margin if closes is None else min(margin, THROUGH_OVERSHOOT * (closes - reach)))


def _untapered_length(target: TaggedShape, face: SketchFace, depth: float | None) -> float:
    """An untapered tool's length: `depth`, or, through, from the sketch
    plane to the far side of `target` below it and 1mm past (`_reach_below`),
    however far the plane lies from the body (fix round 3 refused a datum
    more than the body's bounds diagonal + 2mm away, the tool's old
    length). Unused by a tapered tool (`_cut_tool`)."""
    if depth is not None:
        return depth
    return _reach_below(target.shape, face.frame) + 1.0


def _cut_tool(face: SketchFace, depth: float | None, length: float | None, taper: float, feature: Hashable,
              index: int | None, head: str, reach: float | None = None, twist: float = 0.0,
              margin: float = 1.0) -> TaggedShape:
    """One pocket's tool: `face` swept along −n from its own plane, tagged
    as `extrude` tags (no frames: its walls are derived faces). Untapered,
    `length` long (`extrude_cut`). Tapered (`sweeps.tapered_prism`,
    `direction=-1`, so a positive taper narrows toward the floor): a blind
    tool is `depth` long; a through tool reaches past `reach`, the far side
    of the material below it (`_through_reach`), by 1mm or a twentieth of
    the margin left before its taper closes (`THROUGH_OVERSHOOT`), whichever
    is less, so the tool's end is hardly narrower than a blind tool's to
    the far side (fix round 2: a quarter failed a nearly circular slot 3%
    short of closing, whose blind cut built). A tool that fails to build
    names its instance; a through tool's failure names no depth (the user
    wrote none). Twisted (`sweeps.twisted_prism`, `direction=-1`): `length` long, turning `twist` about n."""
    with _instance_named(feature, index):
        if twist:
            from aicad.kernel import sweeps  # sweeps builds on this module

            return sweeps.twisted_prism(feature, face, length, twist, index=index, direction=-1,
                                        head=f"{head} (twist={twist:g}deg)")
        if not taper:
            with _kernel_errors(feature, head):
                shape, roles = _prism(feature, face, tuple(-length * c for c in face.frame.n), index, head)
            return TaggedShape(shape, _prism_table(shape, roles))
        from aicad.kernel import sweeps  # sweeps builds on this module

        if depth is None:
            length = _through_length(face, taper, reach, margin)
            tool_head = f"extrude cut through taper={taper:g}deg failed"
        else:
            length = depth
            tool_head = f"extrude cut depth={depth:g}mm taper={taper:g}deg failed"
        with _explained(tool_head, ("feature-failed",), _explain_narrow, face, length, taper, depth is None):
            try:
                tool = sweeps.tapered_prism(feature, face, length, taper, direction=-1, index=index)
            except KernelOpError as err:
                if depth is None and err.cause is None:  # the builder's head names the tool's length
                    err.message = tool_head
                    err.args = (tool_head,)
                raise
        return TaggedShape(tool.shape, tool.table)


def extrude_cut(
    target: TaggedShape, sf: "SketchFace | list[tuple[SketchFace, int | None]]", depth: float | None, feature: Hashable, *,
    index: int | None = None, taper: float = 0.0, twist: float = 0.0, through: str = "next",
    notes: list | None = None,
) -> TaggedShape:
    """Pocket the sketch `sf` into `target` along its frame's −n, `depth`
    deep, or through with `depth=None` (spec §3.4): through the material it
    starts in, stopping where it first comes out (`walls`, 2026-10-27: a
    hole in a box's rear panel leaves the front panel whole), or, with
    `through="all"`, through everything.

    The tool is the sketch swept along −n from its own plane (`depth` long,
    or, through its wall, to `walls.EXIT_MARGIN` past where the wall ends
    (`walls.wall_reach`; a pocket whose rays meet no material, and every
    pocket of `through="all"`, to 1mm past the target's far side below that
    plane, `_untapered_length`), so the cut only ever removes material below the
    sketch plane; it is tagged as
    `extrude` tags: its `start` is the sketch face, its `end` the floor.
    After the cut, the tool's
    `side[key]` faces are the pocket's walls and its `end` the floor (blind
    only: a through tool's end lies outside the body and is dropped, so
    `end` is known but has no face). Its `start` has a face only where
    material stands over the opening: the pocket's ceiling under an
    overhang, on the sketch plane facing −n; elsewhere it is never produced,
    not even known (M2 decision, 2026-09-28). Walls have no nominal frame
    (they are derived faces, like hole walls). The floor has one (spec
    §5.2): the sketch frame moved `depth` along −n, n unchanged (it points
    out of the pocket), u and v kept. A ceiling has the sketch frame
    `flipped()`: facing −n, v kept, u reversed.

    With a `taper` (degrees) every tool is tapered (`_cut_tool`): a
    positive taper narrows toward the floor, a drafted pocket. Walls and
    floor are tagged and framed as above. A taper that closes the section
    is refused before any tool is built: a blind one within `depth`; a
    through one before the far side of `target` below each sketch, naming
    that instance.

    Every face carries `index` (a pattern instance). `sf` may instead be a
    list of `(sketch, index)` pairs (a cut pattern, spec §3.5): each is
    swept into its own tool tagged with its index, tools whose bounding
    boxes overlap are fused first (as `holes` does), and all are cut from
    `target` in one boolean with one history pass, so the cost stays linear
    in the number of pockets; each pocket's ceiling and floor are then
    resolved as above.

    With a `twist` (degrees; the tire example) every tool turns its section uniformly by `twist` about n, right-handed,
    over its length (`depth`, or a through tool's, `_untapered_length`): `sweeps.twisted_prism` along −n. Its walls
    and floor are tagged and framed as above; a twisted floor's frame is the sketch frame moved `depth` down and turned
    by `twist`.

    A through pocket's wall is read by rays from points inside its section
    (`walls.section_starts`); one whose wall runs deeper between them (a
    window through a tube's curved wall) leaves a floor, and is measured
    again by a boolean (`walls.piece_reach`) and cut once more. Its notes
    go in `notes` as `(feature, code, message)`, one per code: a through
    pocket that stopped short of more material on its axis
    (`cut-stops-at-wall`, info), a blind one whose depth runs out of its
    wall into more material (`cut-second-wall`, warning)."""
    batch = isinstance(sf, list)
    pockets = sf if batch else [(sf, index)]
    if depth is not None:
        _require_positive(feature, depth=depth)
    head = "extrude cut failed" if depth is None else f"extrude cut depth={depth:g}mm failed"
    said: dict = {}
    walled: dict = {}  # n -> the wall a through pocket starts in (`walls.Wall`), None: its rays met no material
    if depth is None and through != "all":
        rays = walls.AxialRays(target.shape)
        for n, (face, _) in enumerate(pockets):
            walled[n] = walls.wall_reach(rays, walls.section_starts(face, _down(face)), _down(face), _bridge(face))
    elif depth is not None:
        _second_wall(target, pockets, depth, said)
    through_head = f"extrude cut through taper={taper:g}deg failed" if taper else head
    for attempt in range(2):
        result = _cut_pockets(target, pockets, depth, feature, taper, twist, walled, head, through_head, batch)
        floors = _floors(result, pockets, feature) if depth is None else []
        deeper = _deeper(target, pockets, feature, walled, floors) if attempt == 0 else {}
        if not deeper:
            break
        walled.update(deeper)
    if depth is None:
        _require_through(result, pockets, feature, through_head)
        _note_stops(target, pockets, walled, said)
    if notes is not None:
        notes.extend((feature, code, message) for code, message in said.items())
    for face, i in pockets:
        result = _ceiling(result, Tag(feature, "start", index=i), face.frame)
    table, frames = result.table, dict(result.frames)
    for face, i in pockets:
        floor = Tag(feature, "end", index=i)
        if depth is not None and table.count(floor):
            f = face.frame.turned(twist) if twist else face.frame
            frames[floor] = Frame(f.point(dn=-depth), f.u, f.v, f.n)
    return TaggedShape(result.shape, table, frames)


def revolve_cut(
    target: TaggedShape, sf: "SketchFace | list[tuple[SketchFace, int | None]]", axis: str, angle: float,
    feature: Hashable, *, offset: float = 0.0, index: int | None = None,
) -> TaggedShape:
    """A revolved groove: the sketch `sf` turned `angle` degrees about its
    axis line (`sweeps.revolve`, built exactly as an add is) and cut from
    `target` (spec §3.4). The tool's `side[key]`, `start` and `end` become
    the groove's faces where they lie in material; they are derived faces
    (`DERIVED_ROLES["revolve_cut"]`: no nominal frame, anchored at their
    centroid). A cap (`start`, `end`) left with no face (it lay on the
    body's surface, the opening, or outside it) is dropped from the
    history, as `extrude_cut`'s opening is (`_unmade`): never produced. An
    edge on the axis keeps its known, faceless `side[key]`.

    `sf` may be a list of `(sketch, index)` pairs (a cut pattern, spec
    §3.5): each is turned about its own frame's axis line into its own tool
    tagged with its index, overlapping tools are fused first, and all are
    cut in one boolean; an instance with no effect is `no-effect` naming it
    (`feature[i]`), as one at a time names it."""
    from aicad.kernel import sweeps  # sweeps builds on this module

    batch = isinstance(sf, list)
    sections = sf if batch else [(sf, index)]
    tools = []
    for face, i in sections:
        with _instance_named(feature, i):
            tool = sweeps.revolve(feature, face, axis, angle, offset=offset, index=i)
        tools.append(TaggedShape(tool.shape, tool.table))  # no frames: a groove's faces are derived
        _note_tool(feature, i, tool.shape)
    if len(tools) == 1:
        tool = tools[0]
    else:
        tool = compound([_fuse_tools(group, feature) for group in _overlapping_groups(tools)])
    result = cut(target, tool, feature)
    if batch:
        _require_each_effect(result, target.shape, tools, feature, "cut")
    # an edge on the axis made no face in any tool: known, with none (a fused group's table forgets it)
    table = result.table
    known = {t: feature for tool in tools for t in tool.table.last_change if not table.is_known(t)}
    if known:
        table = TagTable(table.faces, {**table.last_change, **known},
                         {**table.history, **{t: (feature,) for t in known}})
        result = TaggedShape(result.shape, table, result.frames)
    for _, i in sections:
        for role in ("start", "end"):
            result = _unmade(result, Tag(feature, role, index=i))
    return result


def loft_cut(target: TaggedShape, sections: list[SketchFace], ruled: bool, feature: Hashable, *,
             keyed: bool) -> TaggedShape:
    """A lofted pocket: the loft through `sections` (`sweeps.loft`, built
    exactly as an add is) cut from `target` (spec §3.4). The tool's
    `side[key]` (plain `side` unkeyed), `start` and `end` become the
    pocket's faces where they lie in material; they are derived faces
    (`DERIVED_ROLES["loft_cut"]`: no nominal frame, anchored at their
    centroid). A cap left with no face (it lay on the body's surface, the
    opening, or outside it) is dropped from the history, as `extrude_cut`'s
    opening is (`_unmade`): never produced. A loft is never a pattern (a
    repeated loft is a part pattern), so there is one tool."""
    from aicad.kernel import sweeps  # sweeps builds on this module

    tool = sweeps.loft(feature, sections, ruled, keyed=keyed)
    _note_tool(feature, None, tool.shape)
    result = cut(target, TaggedShape(tool.shape, tool.table), feature)  # no frames: a pocket's faces are derived
    for role in ("start", "end"):
        result = _unmade(result, Tag(feature, role))
    return result


def _down(face: SketchFace) -> Vec:
    return tuple(-c for c in face.frame.n)


def _bridge(face: SketchFace) -> float:
    """How far a through pocket's ray may run through air and still be in the wall it starts in (a cross bore, a
    channel): the section's narrower side, across its box."""
    f = face.frame
    return min(_span(extent_along(face.face, f.origin, f.u)), _span(extent_along(face.face, f.origin, f.v)))


def _span(lo_hi) -> float:
    return lo_hi[1] - lo_hi[0]


def _cut_pockets(target: TaggedShape, pockets, depth, feature: Hashable, taper: float, twist: float, walled: dict,
                 head: str, through_head: str, batch: bool) -> TaggedShape:
    """`target` less every pocket's tool (`extrude_cut`), a through pocket's to the wall `walled` holds for it."""
    reaches: dict = {}
    margins: dict = {}
    if taper and depth is not None:
        for face, i in pockets:
            _require_open(feature, face, depth, taper)
    if taper and depth is None:  # each through tool's reach depends on where it stands: check all before building
        for n, (face, i) in enumerate(pockets):
            wall = walled.get(n)
            if wall is not None:
                reaches[n], margins[n] = wall.depth, wall.length - wall.depth
            else:
                with _instance_named(feature, i):
                    reaches[n] = _through_reach(target, face, taper, feature)
            _require_open(feature, face, reaches[n], taper, through=True, index=i)

    def length(n, face):
        if taper:
            return None
        wall = walled.get(n)
        return wall.length if depth is None and wall is not None else _untapered_length(target, face, depth)

    tools = [_cut_tool(face, depth, length(n, face), taper, feature, i, head, reaches.get(n), twist,
                       margins.get(n, 1.0))
             for n, (face, i) in enumerate(pockets)]
    for (_, i), t in zip(pockets, tools):
        _note_tool(feature, i, t.shape)
    if len(tools) == 1:
        tool = tools[0]
    else:
        tool = compound([_fuse_tools(group, feature) for group in _overlapping_groups(tools)])
    with _through_narrowed(pockets, depth, taper, reaches, through_head):
        result = cut(target, tool, feature)
    if batch:
        _require_each_effect(result, target.shape, tools, feature, "cut")
    return result


def _floors(result: TaggedShape, pockets, feature: Hashable) -> list[int]:
    """The through pockets (by their place in `pockets`) whose `end` still has a face: their tool stopped inside the
    body."""
    return [n for n, (_, i) in enumerate(pockets) if result.table.count(Tag(feature, "end", index=i))]


def _deeper(target: TaggedShape, pockets, feature: Hashable, walled: dict, floors: list[int]) -> dict:
    """For each through pocket in `floors` that its rays measured (`walled`), its wall measured again by a boolean
    (`walls.piece_reach`), where that reaches deeper: n -> `walls.Wall`."""
    out = {}
    for n in floors:
        wall = walled.get(n)
        if wall is None:
            continue
        face, i = pockets[n]
        down = _down(face)
        long = _reach_below(target.shape, face.frame) + 1.0
        with _instance_named(feature, i), _kernel_errors(feature, "extrude cut through failed"):
            prism, _ = _prism(feature, face, tuple(long * c for c in down), None, "extrude cut through failed")
        far = walls.piece_reach(target.shape, prism, face.frame.origin, down, wall.depth)
        if far is None or far <= wall.depth + 1e-6:
            continue
        beyond = [m for m in wall.beyond if m[0] > far + 1e-6]
        margin = walls.EXIT_MARGIN if not beyond else min(walls.EXIT_MARGIN, (beyond[0][0] - far) / 2)
        out[n] = walls.Wall(far, far + margin, beyond)
    return out


def _second_wall(target: TaggedShape, pockets, depth: float, said: dict) -> None:
    """`cut-second-wall` in `said` for the first blind pocket whose depth runs out of the material it starts in and
    into more material (`walls.second_wall`)."""
    rays = None
    for face, _ in pockets:
        if rays is None:
            rays = walls.AxialRays(target.shape)
        down = _down(face)
        met = walls.second_wall(rays, walls.section_starts(face, down), down, _bridge(face), depth)
        if met is not None:
            what = walls.faces_named(target.table, (f for _, f in met), explain.face_name)
            said[walls.SECOND_WALL_CODE] = (
                f"the cut (depth={depth:g}mm) runs out of the material it starts in and into more material "
                f"{round(met[0][0], 2):g}mm in{what}: drop depth= to stop at the wall it starts in, give "
                f'until="all" if it is meant to go through both, or cut each wall from its own face')
            return


def _note_stops(target: TaggedShape, pockets, walled: dict, said: dict) -> None:
    """`cut-stops-at-wall` in `said` for the first through pocket that stopped short of more material on its
    axis."""
    for n in range(len(pockets)):
        wall = walled.get(n)
        if wall is not None and wall.beyond:
            what = walls.faces_named(target.table, (f for _, f in wall.beyond), explain.face_name)
            said[walls.STOPS_CODE] = (
                f"the cut stops where it first comes out, {round(wall.depth, 2):g}mm in; the part has more material "
                f"{round(wall.beyond[0][0] - wall.depth, 2):g}mm further on its axis{what}: give until=\"all\" to "
                f"go through it all, or cut each wall from its own face")
            return


def sweep_cut(target: TaggedShape, tool: TaggedShape, feature: Hashable) -> TaggedShape:
    """A swept groove or bore: the sweep `tool` (`sweeps.sweep`, built as an add is) cut from `target`. Its faces
    become the pocket's where they lie in material, derived (`DERIVED_ROLES["sweep_cut"]`); a cap left with no face
    is dropped from the history (`_unmade`): never produced."""
    _note_tool(feature, None, tool.shape)
    result = cut(target, TaggedShape(tool.shape, tool.table), feature)
    for role in ("start", "end"):
        result = _unmade(result, Tag(feature, role))
    return result


@contextmanager
def _through_narrowed(pockets, depth, taper, reaches: dict, head: str):
    """A tapered through cut whose boolean fails with some instance's tool
    narrowed to a needle (within a tenth of its width of closing, at the
    length `_cut_tool` gave it) is put down to the narrowing, as a tool
    that fails to build is: `taper 10deg narrows a 5mm section too close
    to where it closes (14.18mm) to reach through the body`, not `result
    is not a valid solid` (fix round 2: a hexagon 1e-6mm short of
    closing)."""
    try:
        yield
    except KernelOpError as err:
        if depth is None and taper > 0 and err.code in ("feature-failed", "invalid-solid") and err.cause is None:
            for n, (face, _) in enumerate(pockets):
                cause = explain.cause_of(_explain_narrow, face, _through_length(face, taper, reaches[n]), taper, True)
                if cause:
                    err.explained(head, cause)
                    break
        raise


def _require_through(result: TaggedShape, pockets, feature: Hashable, head: str) -> None:
    """A through cut leaves no floor: a tool whose `end` still has a face
    stopped inside the body, and the pocket it left is not what was asked.
    `feature-failed`, naming the instance, never kept. Every through tool
    reaches past the body's far side below its sketch plane (a tapered
    one's reach came back short in fix round 2), so this guards against a
    reach OCCT measured wrong."""
    cause = ("the tool stops short of the far side of the material it cuts, leaving its end face inside the body: "
             "give a depth=, or until=\"all\" to cut through everything")
    for _, i in pockets:
        if result.table.count(Tag(feature, "end", index=i)):
            err = KernelOpError(feature, head).explained(head, cause)
            if i is not None:
                err.path = f"{feature}[{i}]"
            raise err


def cut(target: TaggedShape, tool: TaggedShape, feature: Hashable, *, sound=None) -> TaggedShape:
    """`target` less `tool`, guarded (`_require_sound`, or `sound(before, tool, after, feature, what, pave=None)`
    in its place: the helical guard's, G2a)."""
    with _kernel_errors(feature, "boolean cut failed"):
        pave = _intersected(target.shape, tool.shape)
        op = (BRepAlgoAPI_Cut(target.shape, tool.shape) if pave is None
              else BRepAlgoAPI_Cut(target.shape, tool.shape, pave))
        shape = _shape_or_raise(op, feature, "boolean cut failed", build=False, kind="cut")
        with _explained("cut had no effect", ("no-effect",), explain.explain_no_effect,
                        target.shape, tool.shape, "cut"):
            (sound or _require_sound)(target.shape, tool.shape, shape, feature, "cut", pave)
        table = propagate(target.table.union(tool.table), op, shape, feature)
        return TaggedShape(shape, table, {**target.frames, **tool.frames})


def fuse(a: TaggedShape, b: "TaggedShape | list[TaggedShape]", feature: Hashable, *, sound=None) -> TaggedShape:
    """Union, then merge coplanar faces so one logical surface is one face.
    If the merge produces an invalid shape, or one the guards refuse (it
    changed the solid), keep the valid un-merged union.
    `b` may be a list of shapes (an add pattern's instances, spec §3.5):
    all join `a` in one multi-argument boolean and one history pass, so
    the cost stays linear in their number. `sound(before, tool, after,
    feature, what, pave=None)`, when given, guards the result in place of
    `_require_sound` (the helical guard's, G2a)."""
    tools = b if isinstance(b, list) else [b]
    with _kernel_errors(feature, "boolean fuse failed"):
        pave = None
        if len(tools) == 1:
            pave = _intersected(a.shape, tools[0].shape)
            op = (BRepAlgoAPI_Fuse(a.shape, tools[0].shape) if pave is None
                  else BRepAlgoAPI_Fuse(a.shape, tools[0].shape, pave))
        else:
            arguments, others = List_TopoDS_Shape(), List_TopoDS_Shape()
            arguments.Append(a.shape)
            for tool in tools:
                others.Append(tool.shape)
            op = BRepAlgoAPI_Fuse()
            op.SetArguments(arguments)
            op.SetTools(others)
            op.Build()
        shape = _shape_or_raise(op, feature, "boolean fuse failed", build=False, kind="fuse")
        table, frames = a.table, dict(a.frames)
        for tool in tools:
            table = table.union(tool.table)
            frames.update(tool.frames)
        table = propagate(table, op, shape, feature)
        # the merge runs on a copy: it changes the shape it merges in place, so an invalid merge (a D's arc face
        # and the round shaft's side it continues, one cylinder) left the union it falls back to invalid (OCCT-046)
        copier = BRepBuilderAPI_Copy(shape, False, False)
        merging = copier.Shape()
        merging_table = propagate(table, copier, merging, feature)
        unify = ShapeUpgrade_UnifySameDomain(merging, True, True, True)
        # a split face's pieces never merge back (M2b Task 5); nor a flange's end with the sheet's edge it lies in
        for edge in [*_kept_edges(merging_table, merging), *_flange_end_edges(merging_table, merging)]:
            unify.KeepShape(edge)
        try:
            unified = _shape_or_raise(unify, feature, "coplanar-face merge failed", check=False)
        except KernelOpError as err:
            merge_failed, merged = err, False  # raised after the guards, which come first
        else:
            merge_failed, merged = None, is_valid(unified)
        tool_shape = compound(tools).shape if len(tools) > 1 else tools[0].shape
        apart = tool_shape if len(tools) == 1 else compound(
            [_fuse_tools(group, feature) for group in _overlapping_groups(tools)]).shape

        def require_sound(result):
            with _explained("fuse had no effect", ("no-effect",), explain.explain_no_effect, a.shape, tool_shape,
                            "fuse"):
                (sound or _require_sound)(a.shape, apart, result, feature, "fuse", pave)

        # The shape returned is the one guarded: a merge that changed the solid is refused
        # like an invalid one, keeping the un-merged union (M2 decision, 2026-09-30).
        if merged:
            try:
                require_sound(unified)
            except KernelOpError as err:
                if err.code != "feature-failed":
                    raise
                merged = False
        if not merged:
            require_sound(shape)
        if merge_failed is not None:
            raise merge_failed
        if isinstance(b, list):
            _require_each_effect(TaggedShape(shape, table), a.shape, tools, feature, "fuse")
        if not merged:
            return TaggedShape(shape, table, frames)
        return TaggedShape(unified, propagate(merging_table, unify.History(), unified, feature), frames)


# The roles of a split's pieces (`DERIVED_ROLES["split"]`): the faces on
# either side of a split edge.
_PIECE_ROLES = ("below", "above")


def _pieces(table: TagTable) -> dict[FaceKey, set[tuple[Hashable, str]]]:
    """`{face: {(split, side)}}` for every face carrying a split piece's
    plain tag (`Tag(split, "below" | "above")`)."""
    out: dict = {}
    for key, tags in table.faces.items():
        for tag in tags:
            if tag.role in _PIECE_ROLES and tag.source is None and tag.key is None:
                out.setdefault(key, set()).add((tag.feature, tag.role))
    return out


def _kept_edges(table: TagTable, shape) -> list[TopoDS_Edge]:
    """The edges of `shape` a coplanar merge must keep (M2b Task 5): each
    edge shared by a face carrying `Tag(s, "below")` and one carrying
    `Tag(s, "above")` of the same split `s`, the edge a split made between
    two pieces of one face. `ShapeUpgrade_UnifySameDomain` would otherwise
    join the pieces again (the M2b spike, §7), silently undoing the split."""
    pieces = _pieces(table)
    if not pieces:
        return []
    ancestors = AncestorMap()
    TopExp.MapShapesAndAncestors_s(shape, TopAbs_EDGE, TopAbs_FACE, ancestors)
    kept, seen = [], ShapeMap()  # a hashed map, not a list scanned with IsSame (M2b Task 6)
    for key, sides in pieces.items():
        if not any(side == "below" for _, side in sides):
            continue
        splits = {s for s, side in sides if side == "below"}
        for edge in edges_of(key.face):
            if not ancestors.Contains(edge) or seen.Contains(edge):
                continue
            for face in shapes_of(ancestors.FindFromKey(edge)):
                other = pieces.get(FaceKey(TopoDS.Face(face)), set())
                if any((s, "above") in other for s in splits):
                    kept.append(edge)
                    seen.Add(edge)
                    break
    return kept


def _flange_end_edges(table: TagTable, shape) -> list[TopoDS_Edge]:
    """The edges of `shape` a coplanar merge must keep for sheet metal (the PC case): each edge between a face
    carrying a `Flange`'s `side` or `bend` tag (its ends: the leg's strip, the bend's sector) and a face that does
    not carry it. A flange's end lies in the plane of the sheet's edge beside it (a base's side), and merged, that
    edge face would reach up the flange: the next flange bent off it would read the wrong strip."""
    from aicad.core.sheet import Flange

    ends = {key: {t for t in tags if t.role in ("side", "bend") and isinstance(t.feature, Flange)}
            for key, tags in table.faces.items()}
    ends = {key: tags for key, tags in ends.items() if tags}
    if not ends:
        return []
    ancestors = AncestorMap()
    TopExp.MapShapesAndAncestors_s(shape, TopAbs_EDGE, TopAbs_FACE, ancestors)
    kept, seen = [], ShapeMap()
    for key, tags in ends.items():
        for edge in edges_of(key.face):
            if not ancestors.Contains(edge) or seen.Contains(edge):
                continue
            for face in shapes_of(ancestors.FindFromKey(edge)):
                other = FaceKey(TopoDS.Face(face))
                if other != key and not (tags & set(table.faces.get(other, ()))):
                    kept.append(edge)
                    seen.Add(edge)
                    break
    return kept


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


def _explain_narrow(sf: SketchFace, depth: float, taper: float, through: bool = False) -> str | None:
    """A tapered build that failed: why, when it widens its section past
    what the draft follows (a refusal with its own cause keeps it)."""
    return explain.explain_narrow(sf, depth, taper, through)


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
    from scipy.interpolate import PchipInterpolator  # noqa: PLC0415

    return float(PchipInterpolator(ts, rs)(min(1.0, max(0.0, t))))


def _add_radius_law(op, edges: list[TopoDS_Edge], radii: tuple) -> None:
    """Add `edges` to a fillet builder `op` with the radius law `radii` along each contour (chain of tangent edges)
    it makes: each edge of a contour gets its stretch of the law, the stretches shared out by the edges' arc lengths
    in the contour's order (OCCT's law on a whole contour, `SetRadius(..., IinC=0)`, builds a wrong solid), sampled
    at its ends, the law's points inside it and 4 between; within an edge OCCT lays its stretch along the edge's own
    parameter (arc length on a line or an arc, near it on a spline). A closed contour (a rim all round) has no start
    or end: OCCT pulls its radius back to the start's at the seam, so a law whose ends differ is refused there
    (`_require_open_law`)."""
    from OCP.GCPnts import GCPnts_AbscissaPoint  # noqa: PLC0415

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
           notes: list | None = None) -> TaggedShape | None:
    """Round `edges`. Every new face (including vertex-blend corners) is
    tagged `<feature>.faces`; a face rounding the edge between faces A and B is
    also tagged `<feature>.face[A, B]` (source = `between(A, B)`). A failure
    names its failing edges and the radius that works on all of them (L1,
    `_retried`); `trial` is one such retry's build: it checks the
    result and returns None, skipping the tagging, the slow part. `g2`:
    each rolling-ball face is then replaced by a curvature-continuous blend
    between its spring lines (`blends.g2_blend`), with its tags. `radii`:
    a variable radius, ((t, r), ...) along each chain (`Fillet`), whose
    smallest is `r`; a retry at a smaller `r` scales the whole law."""
    if not edges:
        raise KernelOpError(feature, "fillet needs at least one edge, got none", code="feature-failed")
    size = f"{r:g}mm" if radii is None else "..".join(f"{x:g}" for _, x in radii) + "mm"
    head = f"fillet r={size} failed"

    if radii is not None:
        _require_open_law(target, edges, radii, feature, head)

    def again(target, edges, s, feature, trial=False):  # a retry at the smallest radius s, the law scaled
        law = None if radii is None else tuple((t, x * s / r) for t, x in radii)
        return fillet(target, edges, s, feature, trial=trial, g2=g2, radii=law, notes=notes)

    with (_retried(head, again, target, edges, r, feature, trial),
          nullcontext() if trial else _explained(head, ("feature-failed",), _explain_fillet, target, edges, r),
          _kernel_errors(feature, head)):
        op = BRepFilletAPI_MakeFillet(target.shape)
        if radii is None:
            for edge in edges:
                op.Add(r, edge)
        else:
            _add_radius_law(op, edges, radii)
        shape = _shape_or_raise(op, feature, head)
        if trial:
            return None
        extra = _edge_faces(op, target, feature)
        rolled = TaggedShape(shape, propagate(target.table, op, shape, feature, extra), target.frames)
        pairs = _rolled_pairs(op, target) if g2 else None
    if not g2:
        return rolled
    from aicad.kernel.blends import fillet_faces_of, g2_blend  # blends builds on this module's neighbours

    with _kernel_errors(feature, f"fillet r={size} G2 failed"):
        return g2_blend(rolled, fillet_faces_of(rolled, feature), feature, r, pairs, notes)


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
          _kernel_errors(feature, head)):
        op = BRepFilletAPI_MakeChamfer(target.shape)
        for edge in edges:
            op.Add(d, edge)
        shape = _shape_or_raise(op, feature, head)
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
    if not openings:
        # With no faces removed OCCT does not raise: it returns a closed
        # offset (a skin or a sealed void) that is not the requested shell.
        raise KernelOpError(feature, f"shell needs at least one opening, {openings.ref} has no faces", code="feature-failed")
    _require_whole_faces(target.table, openings, feature)
    head = f"shell thickness={thickness:g}mm failed"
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
          _kernel_errors(feature, head)):
        removed = List_TopoDS_Shape()
        for key in openings:
            removed.Append(key.face)
        op = BRepOffsetAPI_MakeThickSolid()
        op.MakeThickSolidByJoin(target.shape, removed, -thickness, SHELL_TOL)
        shape = _shape_or_raise(op, feature, head)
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
    from aicad.kernel import surfaces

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
    from OCP.BRepExtrema import BRepExtrema_DistShapeShape
    from OCP.BRepBuilderAPI import BRepBuilderAPI_MakeVertex
    from OCP.TopoDS import TopoDS_Shell

    from aicad.kernel import surfaces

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
    solids = solids_of(shape)
    if len(solids) != 1 or not is_valid(shape) or volume(shape) <= 0:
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
        if len(solids_of(shape)) != 1 or not is_valid(shape):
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

    from aicad.kernel import surfaces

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
    args, tool_list = List_TopoDS_Shape(), List_TopoDS_Shape()
    args.Append(shape)
    for t in tools:
        tool_list.Append(t)
    cut = BRepAlgoAPI_Cut()
    cut.SetArguments(args)
    cut.SetTools(tool_list)
    cut.Build()
    beyond = max((_beyond(cut.Shape() if cut.IsDone() else shape, o, d) for o, d in planes), key=lambda b: b[0])
    if not cut.IsDone() or beyond[0] > TRIM_TOL:
        return max((_beyond(shape, o, d) for o, d in planes), key=lambda b: b[0])
    return cut, cut.Shape()


TRIM_TOL = 1e-3  # mm: how far past an opening's plane a trimmed shell may still reach


def _beyond(shape, origin, out) -> tuple[float, tuple]:
    """How far `shape` reaches past the plane through `origin` facing `out` (mm, 0 when it does not), and the point
    that does: read at its vertices and at 9 x 9 samples of each face (an exact distance to a plane face took
    minutes on some hollows)."""
    import numpy as np

    from aicad.kernel import surfaces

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
    (M2b Task 6: compared as surfaces, since a draft can turn one piece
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


def compound(parts: list[TaggedShape]) -> TaggedShape:
    """Several disjoint tagged solids as one shape (e.g. a set of hole tools)."""
    builder, result = BRep_Builder(), TopoDS_Compound()
    builder.MakeCompound(result)
    table, frames = TagTable(), {}
    for part in parts:
        builder.Add(result, part.shape)
        table = table.union(part.table)
        frames.update(part.frames)
    return TaggedShape(result, table, frames)


def moved(part: TaggedShape, trsf) -> TaggedShape:
    """Rigidly move a tagged shape; tags follow their (relocated) faces and
    nominal frames move with them."""
    loc = TopLoc_Location(trsf)
    faces = {FaceKey(TopoDS.Face(k.face.Moved(loc))): tags for k, tags in part.table.faces.items()}
    frames = {tag: frame.transformed(trsf) for tag, frame in part.frames.items()}
    return TaggedShape(part.shape.Moved(loc), TagTable(faces, part.table.last_change, part.table.history), frames)


# --- booleans between parts (spec M2d §1) -------------------------------------------------------------


def _tagged_tool(shape, tag: Tag) -> TaggedShape:
    """`shape` with every face tagged `tag`: its images in the cut body are
    the faces the tool made."""
    return TaggedShape(shape, TagTable({FaceKey(f): frozenset({tag}) for f in faces_of(shape)}))


def _cut(body: TaggedShape, shapes: list, tags: list[Tag]) -> tuple[TaggedShape, ToolBox]:
    """`(cut body, removed region)`: `body` cut by every shape in `shapes`
    (tagged `tags`), and the region it lost (`body ∩ tools`) as a `ToolBox`
    (its tight box, holding the region's solid)."""
    feature = tags[0].feature
    tools = [_tagged_tool(s, t) for s, t in zip(shapes, tags)]
    before = body.shape
    with _kernel_errors(feature, "boolean cut failed"):
        volumes = _tool_volumes(tools)
        effects = _instance_effects(before, tools, feature, "cut", volumes)
        for n, tool in enumerate(tools):  # each tool removes something, as applied in list order
            if _no_effect("cut", effects[n], volumes[n], before):
                err = KernelOpError(feature, "cut had no effect", code="no-effect")
                err.tool_index = n
                err.overlap = _common_volume(before, tool.shape, feature, "cut") > _noise(_guard_volume(tool.shape))
                raise err
        groups = [_fuse_tools(group, feature) for group in _overlapping_groups(tools)]
        tool = groups[0] if len(groups) == 1 else compound(groups)
        op = BRepAlgoAPI_Cut(before, tool.shape)
        shape = _shape_or_raise(op, feature, "boolean cut failed", build=False, check=False)
        pieces = solids_of(shape)
        if not pieces:  # the tools hold the whole body
            err = KernelOpError(feature, "the cut removes the whole body", code="feature-failed")
            err.swallowed = True
            raise err
        if len(pieces) > 1:
            err = KernelOpError(feature, f"the cut leaves {len(pieces)} pieces", code="invalid-solid")
            err.pieces = [volume_props(p).Mass() for p in pieces]
            raise err
        if not is_valid(shape) or volume(shape) <= 0:
            raise KernelOpError(feature, "boolean cut failed: result is not a valid solid")
        _require_within(before, tool.shape, shape, feature, "cut")
        removed = _done(BRepAlgoAPI_Common(before, tool.shape), feature, "cut")
        material = _guard_volume(removed)
        defect = _common_volume(shape, tool.shape, feature, "cut")
        if defect > _noise(material):
            raise KernelOpError(feature, f"boolean cut failed: the cut left material inside the tools "
                                         f"({defect:.3g}mm3 of {material:.3g}mm3)")
        table = propagate(body.table.union(tool.table), op, shape, feature)
        region = ToolBox(_box(removed, optimal=True), removed)
    return TaggedShape(shape, table, dict(body.frames)), region


def cut_body(body: TaggedShape, tool, tag: "Tag | list[Tag]") -> TaggedShape:
    """`body` cut by `tool` (a shape, or a list of shapes cut in one
    boolean), every face the tool makes tagged `tag` (one per shape, for a
    list). The body's own faces keep their tags, split ones on each piece.
    `no-effect` when a tool removes nothing (in list order: what the tools
    before it took does not count), `invalid-solid` when the body is left
    in pieces (the error's `pieces` holds their volumes), `feature-failed`
    when the tools hold the whole body (the error's `swallowed` is True) or
    the result fails the boolean guards."""
    shapes = tool if isinstance(tool, list) else [tool]
    tags = tag if isinstance(tag, list) else [tag] * len(shapes)
    shapes = [s.shape if isinstance(s, TaggedShape) else s for s in shapes]
    return _cut(body, shapes, tags)[0]

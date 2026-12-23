"""The guards every boolean and primitive op runs under: a result is checked sound, within its tools' boxes and
changed by each tool, else it raises a KernelOpError that explains why. Split out of `ops`, which re-exports these
names."""
from collections.abc import Hashable
from contextlib import contextmanager
from functools import partial

import numpy as np
from OCP.Bnd import Bnd_Box
from OCP.BRepBndLib import BRepBndLib
from OCP.BRepFilletAPI import BRepFilletAPI_MakeFillet
from OCP.BRepGProp import BRepGProp
from OCP.BRepOffsetAPI import BRepOffsetAPI_MakeThickSolid
from OCP.BRepPrimAPI import BRepPrimAPI_MakeBox
from OCP.gp import gp_Ax2, gp_Dir, gp_Pnt
from OCP.GProp import GProp_GProps
from OCP.ShapeAnalysis import ShapeAnalysis_ShapeTolerance

from aicad.kernel import edge_retry, explain
from aicad.kernel.faces import FaceKey, bounds, faces_of, is_analytic, is_planar, is_valid, signed_volume, solids_of
from aicad.kernel.frames import face_frame
from aicad.kernel.history import propagate, shapes_of
from aicad.kernel.nondestructive import BooleanFailed, intersected, nd_common, nd_cut, nd_each
from aicad.kernel.tagged import KernelOpError, TaggedShape, ToolBox
from aicad.refs.tags import Tag, TagTable
from aicad.timing import timed
from aicad.run_context import tool_boxes


Vec = tuple[float, float, float]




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


@contextmanager
def trial_tools():
    """A try at a feature that may be thrown away for another: its tools' boxes (`_note_tool`) are kept only when it
    comes through, so the try after it does not note them twice (#169)."""
    boxes = tool_boxes.get()
    if boxes is None:
        yield
        return
    noted: dict = {}
    token = tool_boxes.set(noted)
    try:
        yield
    finally:
        tool_boxes.reset(token)
    for key, mine in noted.items():
        boxes[key] = (*boxes.get(key, ()), *mine)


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
    if check and (not is_valid(shape) or signed_volume(shape) <= 0):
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


@contextmanager
def kernel_faults_of(feature: Hashable):
    """What OpenCascade could not do while `feature` was applied is `feature`'s failure, at its line: a boolean it did
    not finish, or an exception of its own no op reworded (#161; its bindings' classes share no base). Any other
    exception is a bug, and goes through."""
    try:
        yield
    except BooleanFailed as err:
        raise KernelOpError(feature, err.message) from err
    except Exception as err:
        if not type(err).__module__.startswith("OCP"):
            raise
        raise KernelOpError(feature, f"OpenCascade failed: {err or type(err).__name__}") from err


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


def _guard_volume(shape) -> float:
    props = GProp_GProps()
    BRepGProp.VolumeProperties_s(shape, props, GUARD_EPS)
    return props.Mass()


# A body with freeform faces measures its volume no better than this, whatever accuracy OCCT is asked for: a pump casing
# of 1.5e7mm3 given a round of 694mm3 measured 15mm3 to 2000mm3 more, as the accuracy asked went from 1e-7 to 1e-4 (OCCT-781).
FREEFORM_NOISE = 1e-4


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


def _common_volume(a, b, pave=None) -> float:
    """vol(a ∩ b), tool-sized as one of them is the tool; from `pave` (`intersected`, of the two) when given."""
    return _guard_volume(nd_common(a, b, pave=pave).Shape())


def _cut_volume(a, b, pave=None) -> float:
    """vol(a − b), tool-sized as `a` is the tool; from `pave` (`intersected`, of the two) when given."""
    return _guard_volume(nd_cut(a, b, pave=pave).Shape())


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


def _around(boxes: list) -> tuple[list, list]:
    """The least and the greatest corner of `boxes` together."""
    return [min(b[k] for b in boxes) for k in range(3)], [max(b[k + 3] for b in boxes) for k in range(3)]


def _seen_past(shape, lo: list, hi: list, said: float) -> float:
    """How far points of `shape`'s faces, their mesh's corners, lie past the box `lo` to `hi`: all of them on it, so
    never more than it truly reaches. What its box `said` where it does not mesh."""
    from aicad.kernel.triangulate import face_triangles

    error = max(h - k for h, k in zip(hi, lo)) / 1000
    meshes = face_triangles(faces_of(shape), None, error)
    if meshes is None:
        return said
    points = np.concatenate(meshes).reshape(-1, 3)
    return float(max((np.array(lo) - points).max(), (points - np.array(hi)).max()))


@timed("guard.within")
def _require_within(before, tool, after, feature: Hashable, what: str) -> None:
    """`feature-failed` when the result `after` reaches past the bounds of
    the body `before` (a cut can only remove) or, for a fuse, of the body
    and the tool together, by more than `BOUNDS_GAP` beyond its own
    tolerance: a gain away from the tool, caught cheaply. Loose bounds
    are read first, and tight ones only when the result's reach outside. The tight ones
    overshoot a freeform face trimmed off square (0.02mm on a pump's throat
    cut at its flange), so the face's own points have the last word."""
    held = [before, tool] if what == "fuse" else [before]
    boxes = [_box(s) for s in held]

    def past(r):
        lo, hi = _around(boxes)
        return max(max(lo[k] - r[k], r[k + 3] - hi[k]) for k in range(3))

    if past(_box(after)) <= 0:
        return
    boxes += [_box(s, optimal=True) for s in held]  # a freeform face's loose bounds can lie inside its tight ones
    allowed = BOUNDS_GAP + ShapeAnalysis_ShapeTolerance().Tolerance(after, 1)
    beyond = past(_box(after, optimal=True))
    if beyond > allowed:
        beyond = _seen_past(after, *_around(boxes), beyond)
    if beyond > allowed:
        where = "the body and the tool" if what == "fuse" else "the body"
        raise KernelOpError(feature, f"boolean {what} failed: the result reaches {beyond:.3g}mm outside {where}")


@timed("guard.sound")
def _require_sound(before, tool, after, feature: Hashable, what: str, pave=None, taken=None) -> float:
    """`feature-failed` when the boolean `what` ("fuse" or "cut") of `tool`
    into `before` did not do it to `after` (a result reaching outside them,
    a fuse that lost part of the tool, a cut that left material inside
    it, a body whose volume is not what it was with the tool's share added
    or taken: OCCT-1030); then `no-effect` when it added or removed nothing (above). `tool`
    must not overlap itself (a compound of apart solids). `pave` is the
    boolean's own intersection of `before` and `tool` (`intersected`), which
    the material boolean reuses; the defect boolean, which checks the
    boolean's result, always intersects afresh, `taken` (the tool as the
    boolean took it, `Boolean.taken`) with the result. Returns the material,
    vol(tool − before) for a fuse, vol(before ∩ tool) for a cut: the helical
    guard compares the body's change with it (G2a)."""
    _require_within(before, tool, after, feature, what)
    tool_volume = _guard_volume(tool)
    taken = tool if taken is None else taken
    # the defect booleans are never glued: glue reads 0 where the defect's faces cross the tool's (OCCT-042)
    if what == "fuse":
        material = _cut_volume(tool, before, pave)
        defect = _cut_volume(taken, after)
    else:
        material = _common_volume(before, tool, pave)
        defect = _common_volume(after, taken)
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
    whole = _guard_volume(before)
    off = _guard_volume(after) - (whole + material if what == "fuse" else whole - material)
    slack = _noise(whole) if is_analytic(before, tool) else FREEFORM_NOISE * whole
    if abs(off) > slack + noise:
        raise KernelOpError(feature, f"boolean {what} failed: it left {abs(off):.3g}mm3 {'more' if off > 0 else 'less'} "
                                     f"of the body than it should ({whole:.3g}mm3 before)")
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


def _instance_effect(before, tools: list[TaggedShape], n: int, what: str,
                     earlier: list[list[int]] | None = None) -> float:
    """What instance `n` of `tools` adds (a fuse: vol(Tn − B)) or removes (a
    cut: vol(B ∩ Tn)) applied after the instances before it, as one at a
    time applies it (spec §5.2): less what earlier instances whose bounds
    meet its own already took. Tool-sized: each boolean has Tn in it.
    `earlier` is `_earlier_meeting(tools)`, made once by a caller that asks
    for every instance."""
    left = (nd_cut(tools[n].shape, before) if what == "fuse" else nd_common(before, tools[n].shape)).Shape()
    if earlier is None:
        box = bounds(tools[n].shape)
        meeting = [m for m in range(n) if _boxes_meet(box, bounds(tools[m].shape))]
    else:
        meeting = earlier[n]
    for m in meeting:
        left = nd_cut(left, tools[m].shape).Shape()
    return _guard_volume(left)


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


def _instance_effects(before, tools: list[TaggedShape], what: str, volumes: list[float] | None = None,
                      alone: bool = False) -> list[float]:
    """`_instance_effect` of every instance of `tools`. The instances whose bounds meet no earlier one's are read
    together, in one multi-argument boolean (each tool an argument, `before` the tool: a fuse's Tn − B, a cut's
    Tn ∩ B, every argument apart): its history gives each instance's own pieces, summed. The rest are read one by one,
    as before. A thousand studs on a baseplate (the Lego example) were a thousand booleans. `volumes` are
    `_tool_volumes(tools)`, where the caller has them: an instance the boolean left whole adds or removes all of
    itself. `alone`: each one's as if it were the only one, whatever those before it took."""
    earlier = _earlier_meeting(tools)
    volumes = _tool_volumes(tools) if volumes is None else volumes
    effects: list[float | None] = [None] * len(tools)
    apart = [n for n in range(len(tools)) if not earlier[n]]
    if len(apart) > 1:
        try:
            op = nd_each("cut" if what == "fuse" else "common", [tools[n].shape for n in apart], before)
        except BooleanFailed:  # together they are too much for it: each is read on its own below
            pass
        else:
            for n in apart:
                shape = tools[n].shape
                effects[n] = volumes[n] if op.left_whole(shape) else sum(
                    _guard_volume(i) for i in shapes_of(op.Modified(shape)))
    if alone:
        earlier = [[]] * len(tools)
    return [e if e is not None else _instance_effect(before, tools, n, what, earlier)
            for n, e in enumerate(effects)]


def _require_each_effect(result: TaggedShape, before, tools: list[TaggedShape], feature: Hashable, what: str,
                         names: list[str] | None = None) -> None:
    """After one boolean of several pattern instances (`tools`, each tagged
    with its own `index`), raise `no-effect` for the first with no effect, as that one alone would
    have (`_require_sound`): one none of whose faces is left in `result`,
    or, as a face coincident with the body's survives, one whose own effect
    (`_instance_effect`) is within its tool's noise. Its path names an
    instance (`feature[i]`), and its cause says where its tool lies
    relative to the body `before` (a fuse's "lies inside the body", a cut's
    "does not reach the body"), or that the tools before it did it all.
    With `names`, the tools are the holes of a `Holes`, which may merge
    (one drilled from both faces): each only has to reach the body, and one
    that does not is called by its name."""
    present = {t.index for tags in result.table.faces.values() for t in tags if t.feature == feature}
    volumes = _tool_volumes(tools)
    effects = _instance_effects(before, tools, what, volumes, alone=names is not None)
    for n, tool in enumerate(tools):
        indices = {t.index for tags in tool.table.faces.values() for t in tags if t.index is not None}
        missing = sorted(indices - present) if names is None else []
        if not missing and not _no_effect(what, effects[n], volumes[n], before):
            continue
        i = missing[0] if missing else min(indices, default=None)
        head = f"{what if names is None else names[n]} had no effect"
        err = KernelOpError(feature, head, code="no-effect")
        if i is not None:
            err.path = f"{feature}[{i}]"
        if _no_effect(what, _instance_effect(before, tools, n, what, [[]] * len(tools)), volumes[n], before):
            cause = explain.cause_of(explain.explain_no_effect, before, tool.shape, what)
        else:
            cause = f"those before it already {'fill' if what == 'fuse' else 'took'} all it would"
        raise err.explained(head, cause)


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


def cut(target: TaggedShape, tool: TaggedShape, feature: Hashable, *, sound=None) -> TaggedShape:
    """`target` less `tool`, guarded (`_require_sound`, or `sound(before, tool, after, feature, what)`
    in its place: the helical guard's, G2a)."""
    with _kernel_errors(feature, "boolean cut failed"):
        pave = intersected(target.shape, tool.shape)
        op = nd_cut(target.shape, tool.shape, pave=pave)
        shape = _shape_or_raise(op, feature, "boolean cut failed", build=False, kind="cut")
        with _explained("cut had no effect", ("no-effect",), explain.explain_no_effect,
                        target.shape, tool.shape, "cut"):
            guard = sound or partial(_require_sound, pave=pave, taken=op.taken(tool.shape))
            guard(target.shape, tool.shape, shape, feature, "cut")
        table = propagate(target.table.union(tool.table), op, shape, feature)
        return TaggedShape(shape, table, {**target.frames, **tool.frames})

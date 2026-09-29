"""Tagged primitives and operations. Every op returns a new TaggedShape.

`feature` is the identity recorded in tags and change attribution: a
feature-graph node in the DSL, or a plain string in kernel-level tests.
"""
import dataclasses
import math
from collections.abc import Hashable
from contextlib import contextmanager

from OCP.BRep import BRep_Builder
from OCP.BRepAdaptor import BRepAdaptor_Surface
from OCP.BRepAlgoAPI import BRepAlgoAPI_Common, BRepAlgoAPI_Cut, BRepAlgoAPI_Fuse
from OCP.BRepFilletAPI import BRepFilletAPI_MakeChamfer, BRepFilletAPI_MakeFillet
from OCP.BRepGProp import BRepGProp
from OCP.BRepOffsetAPI import BRepOffsetAPI_MakeThickSolid
from OCP.BRepPrimAPI import BRepPrimAPI_MakeBox, BRepPrimAPI_MakeCone, BRepPrimAPI_MakeCylinder, BRepPrimAPI_MakePrism
from OCP.collections import IndexedDataMap_TopoDS_Shape_List_TopoDS_Shape_TopTools_ShapeMapHasher as AncestorMap
from OCP.collections import List_TopoDS_Shape
from OCP.GeomAbs import GeomAbs_Cone, GeomAbs_Cylinder, GeomAbs_Plane, GeomAbs_Sphere, GeomAbs_Torus
from OCP.gp import gp_Ax2, gp_Dir, gp_Pnt, gp_Trsf, gp_Vec
from OCP.GProp import GProp_GProps
from OCP.ShapeUpgrade import ShapeUpgrade_UnifySameDomain
from OCP.TopAbs import TopAbs_EDGE, TopAbs_FACE
from OCP.TopExp import TopExp
from OCP.TopLoc import TopLoc_Location
from OCP.TopoDS import TopoDS, TopoDS_Compound, TopoDS_Edge

from aicad.kernel import explain
from aicad.kernel.faces import (
    FaceKey, bounds, centroid, edges_of, faces_of, is_planar, is_valid, solids_of, vertices_of, volume,
)
from aicad.kernel.frames import Frame, face_frame
from aicad.kernel.history import propagate, shapes_of
from aicad.kernel.sketch import SketchFace, closing_depth
from aicad.kernel.tagged import KernelOpError, TaggedShape
from aicad.refs.faceset import FaceSet
from aicad.refs.tags import Tag, TagTable, between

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
    # (the tool's face on the drilled plane, M2 decision 2026-09-28)
    "holes": frozenset({"wall", "bottom", "start"}),
    "fillet": frozenset({"faces", "face"}),  # every rounded face; the one between two faces
    "chamfer": frozenset({"faces", "face"}),  # every bevel; the one between two faces
    "shell": frozenset({"inner", "rim"}),  # offset inner walls and blends; the ring left at an opening
    # pocket walls; a blind pocket's floor; the ceiling under an overhang
    # (a cut's `start`, M2 decision 2026-09-28)
    "extrude_cut": frozenset({"side", "end", "start"}),
    # the walls, floor and ceiling a revolved or lofted cut tool leaves (M2b, as `extrude_cut`'s)
    "revolve_cut": frozenset({"side", "start", "end"}),
    "loft_cut": frozenset({"side", "start", "end"}),
    "split": frozenset({"below", "above"}),  # the pieces of a split face, by the side of the plane
    "draft": frozenset({"faces"}),  # every drafted face
}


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
    if check and (not is_valid(shape) or volume(shape) <= 0):
        # BRepCheck can pass an inside-out solid, whose volume is negative.
        raise KernelOpError(feature, f"{message}: result is not a valid solid")
    n = len(solids_of(shape)) if check else 1
    if n != 1:
        if kind == "fuse":
            reason = f"does not touch the body (result would be {n} separate solids)"
        elif kind == "cut":
            reason = f"splits the body into {n} pieces"
        else:
            reason = f"result is not a single solid ({n} solids)"
        raise KernelOpError(feature, reason, code="invalid-solid")
    return shape


def _builder_status(op) -> str | None:
    """What the OCCT builder `op` reports about itself, for the debug detail:
    `BRepFilletAPI_MakeFillet: IsDone()=False` (or `BRepFilletAPI_MakeChamfer`), plus a fillet's faulty
    contours. None when it cannot say (querying never raises). Not asked:
    `StripeStatus` of a faulty contour, which can segfault inside OCCT
    (fuzz regression `stripe_status_of_failed_fillet_segfaults`)."""
    try:
        parts = [f"IsDone()={bool(op.IsDone())}"] if hasattr(op, "IsDone") else []
        if isinstance(op, BRepFilletAPI_MakeFillet):
            faulty = op.NbFaultyContours()
            parts.append(f"NbFaultyContours()={faulty}")
            if faulty:
                parts.append(f"faulty contours {[op.FaultyContour(i) for i in range(1, faulty + 1)]}")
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


# Volumes for the boolean guards (M2b Task 2, fix round 2), from the
# reviewer's probes and ours. OCCT's default-accuracy `volume()` is exact
# on planes, cylinders, cones, spheres and tori: across a boolean the change
# it reads on such a body was within 4e-14 of the body (to 4.8e11mm3),
# float rounding. On a body with a freeform (BSpline) face it is not: on the
# ops fuzz's filleted chamfer it was off by 8e-4 of the body (1.6mm3 of
# 2026mm3), and read a fuse that added 1.209mm3 as a 0.137mm3 loss (the
# fix round 1 regression, which was a false alarm). So a guard measures a
# freeform body at a requested relative accuracy of 1e-10 (`_exact_volume`,
# converged there to 1e-11mm3). Even exact, a boolean that re-trims a
# freeform face moved the volume the wrong way by up to 3e-8 of the body
# (a 0.01mm cube fused on that fillet: -5.6e-5mm3). So the noise on a
# change is 1e-12 of an analytic body (25 times what was seen), 1e-6 of a
# freeform one (30 times), and 1e-9mm3 at least.
ANALYTIC = (GeomAbs_Plane, GeomAbs_Cylinder, GeomAbs_Cone, GeomAbs_Sphere, GeomAbs_Torus)
ANALYTIC_NOISE = 1e-12
FREEFORM_NOISE = 1e-6
ABS_NOISE = 1e-9  # mm3
EXACT_EPS = 1e-10


def _exact_volume(shape) -> float:
    props = GProp_GProps()
    BRepGProp.VolumeProperties_s(shape, props, EXACT_EPS)
    return props.Mass()


def _analytic(*shapes) -> bool:
    return all(BRepAdaptor_Surface(f).GetType() in ANALYTIC for s in shapes for f in faces_of(s))


def _volume_change(before, after) -> tuple[float, float]:
    """The volume change from `before` to `after` and its noise (above):
    default volumes on analytic shapes, exact ones otherwise."""
    analytic = _analytic(before, after)
    measure = volume if analytic else _exact_volume
    v0 = measure(before)
    return measure(after) - v0, max((ANALYTIC_NOISE if analytic else FREEFORM_NOISE) * abs(v0), ABS_NOISE)


def _require_effect(before, after, feature: Hashable, what: str, tool) -> None:
    """Raise `no-effect` when an op left the volume unchanged: its change is
    within a billionth of the `tool`'s own volume (what it could at most
    add or remove) or within the noise on the body (`_volume_change`).
    Judged against the body alone (before fix round 2), a 0.5mm boss on a
    1m cube was `no-effect`."""
    change, noise = _volume_change(before, after)
    if abs(change) <= max(1e-9 * volume(tool), noise):
        raise KernelOpError(feature, f"{what} had no effect", code="no-effect")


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


def _require_direction(before, after, feature: Hashable, what: str, sign: int) -> None:
    """A fuse never removes material and a cut never adds any; a result
    that does is `feature-failed`, never kept (M2b Task 2, fix round 1).
    The one case the ops fuzz found, a prism fused onto a chamfer after a
    fillet, was a false alarm of the default-accuracy volume (fix round 2);
    no real one is known, and the guard stays.
    The tolerance is the noise on the change (`_volume_change`): 1e-12 of
    an analytic body, so a loss under 1e-9 of a big one is caught too, 1e-6
    of a freeform one, 1e-9mm3 at least. A change that trips it is measured
    again on exact volumes before refusing."""
    change, noise = _volume_change(before, after)
    if sign * change >= -noise:
        return
    change = _exact_volume(after) - _exact_volume(before)
    if sign * change < -noise:
        lost = "less material than the body" if sign > 0 else "more material than the body"
        raise KernelOpError(feature, f"boolean {what} failed: the result has {lost} ({change:+.3g}mm3)")


def _require_each_effect(result: TaggedShape, before, tools: list[TaggedShape], feature: Hashable, what: str) -> None:
    """After one boolean of several pattern instances (`tools`, each tagged
    with its own `index`), raise `no-effect` for the first instance none of
    whose faces is left in `result`, as that instance alone would have
    (`_require_effect`): its path names it (`feature[i]`), and its cause
    says where its tool lies relative to the body `before` (a fuse's "lies
    inside the body", a cut's "does not reach the body")."""
    present = {t.index for tags in result.table.faces.values() for t in tags if t.feature == feature}
    for tool in tools:
        indices = {t.index for tags in tool.table.faces.values() for t in tags if t.index is not None}
        for i in sorted(indices - present):
            err = KernelOpError(feature, f"{what} had no effect", code="no-effect")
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
    depth: float | None = None, *, index: int | None = None,
) -> TaggedShape:
    """Drill holes of radius `r` into `target` along `-frame.n`, at the
    offsets `at` (u, v) from `frame`'s origin. Each tool starts on the
    face's plane itself, not above it, so material standing on the face
    (a boss over part of a hole) is never cut. With `depth=None` it runs
    past the whole body (through holes); with a `depth` it is `depth` long,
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
    merge."""
    if isinstance(frame, (list, tuple)):
        drilled = [(f, i) for i, f in enumerate(frame)]
    else:
        drilled = [(frame, index)]
    if depth is None:
        x0, y0, z0, x1, y1, z1 = bounds(target.shape)
        length, end_role = ((x1 - x0) ** 2 + (y1 - y0) ** 2 + (z1 - z0) ** 2) ** 0.5 + 2, None
    else:
        _require_positive(feature, depth=depth)
        length, end_role = depth, "bottom"
    tools = []
    for f, i in drilled:
        minus_n = tuple(-c for c in f.n)
        for u, v in at:
            tool = cylinder(feature, r, length, at=f.point(u, v), axis=minus_n, side_role="wall",
                            bottom_role="start", top_role=end_role)
            # A hole's faces are derived: no nominal frame (the tool's end-face frame
            # would face the wrong way: into the hole's bottom, not out of it).
            tools.append(TaggedShape(tool.shape, _indexed(tool.table, i)))
    tool = compound([_fuse_tools(group, feature) for group in _overlapping_groups(tools)])
    result = cut(target, tool, feature)
    for f, i in drilled:
        result = _ceiling(result, Tag(feature, "start", index=i), f)
    return result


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
    table = result.table
    if table.count(opening):
        return TaggedShape(result.shape, table, {**result.frames, opening: frame.flipped()})
    table = TagTable(
        table.faces,
        {t: f for t, f in table.last_change.items() if t != opening},
        {t: h for t, h in table.history.items() if t != opening},
    )
    return TaggedShape(result.shape, table, result.frames)


def _overlapping_groups(tools: list[TaggedShape]) -> list[list[TaggedShape]]:
    """`tools` split into groups whose bounding boxes overlap, transitively
    (connected components), each in input order; groups in order of their
    first tool. Only a group of several tools needs fusing."""
    boxes = [bounds(t.shape) for t in tools]
    parent = list(range(len(tools)))

    def root(i: int) -> int:
        while parent[i] != i:
            parent[i] = parent[parent[i]]
            i = parent[i]
        return i

    eps = 1e-7
    for i in range(len(tools)):
        for j in range(i + 1, len(tools)):
            a, b = boxes[i], boxes[j]
            if all(a[k] <= b[k + 3] + eps and b[k] <= a[k + 3] + eps for k in range(3)):
                parent[root(j)] = root(i)
    groups: dict[int, list[TaggedShape]] = {}
    for i, tool in enumerate(tools):
        groups.setdefault(root(i), []).append(tool)
    return list(groups.values())


def _fuse_tools(group: list[TaggedShape], feature: Hashable) -> TaggedShape:
    """One group of hole tools as one tool shape (spec §3.4, M2a):
    overlapping tools fuse into one solid, so overlapping holes merge
    instead of splitting the cut into an `invalid-solid`. One
    multi-argument fuse and one `propagate`, so every wall keeps its `wall`
    tag and the cost stays linear in the group. A lone tool is returned as
    it is. The tool's own count changes are not the body's: the fused tool
    table starts with no history, as a compound's would."""
    if len(group) == 1:
        return group[0]
    with _kernel_errors(feature, "fusing hole tools failed"):
        arguments, others = List_TopoDS_Shape(), List_TopoDS_Shape()
        arguments.Append(group[0].shape)
        for tool in group[1:]:
            others.Append(tool.shape)
        op = BRepAlgoAPI_Fuse()
        op.SetArguments(arguments)
        op.SetTools(others)
        op.Build()
        shape = _shape_or_raise(op, feature, "fusing hole tools failed", build=False, check=False)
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
            taper: float = 0.0) -> TaggedShape:
    """A prism of the sketch `sf` swept `depth` along its frame's +n (spec
    §3.4). Faces: `start` (the sketch's face), `end` (the far face) and
    `side[key]` for each sketch edge key (a circle's one side is plain
    `side`), each carrying `index` (a pattern instance) too. They are
    primitive faces: every planar one gets a nominal frame by the face-frame
    rule (`face_frame`), as `box`'s do.

    With a `taper` (degrees; > 0 narrows toward `end`) it is
    `sweeps.tapered_prism`, never the primitive route, and every side's
    frame is its tilted face's. A taper that closes the section within
    `depth` is refused first (`_require_open`)."""
    _require_positive(feature, depth=depth)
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
    if taper < 0:
        return _reach_below(target.shape, face.frame)
    x0, y0, z0, x1, y1, z1 = bounds(target.shape)
    length = ((x1 - x0) ** 2 + (y1 - y0) ** 2 + (z1 - z0) ** 2) ** 0.5 + 2
    with _kernel_errors(feature, "extrude cut through failed"):
        prism, _ = _prism(feature, face, tuple(-length * c for c in face.frame.n), None, "extrude cut through failed")
        op = BRepAlgoAPI_Common(target.shape, prism)
        if not op.IsDone():  # OCP binds no HasErrors(); a boolean is done exactly when it has none
            return _reach_below(target.shape, face.frame)
        under = op.Shape()
        if not solids_of(under) or volume(under) <= 0:
            return 0.0
        return _reach_below(under, face.frame)


def _through_length(face: SketchFace, taper: float, reach: float) -> float:
    """A tapered through tool's length: `reach` and a little more
    (`_cut_tool`)."""
    closes = closing_depth(face, taper)
    return reach + (1.0 if closes is None else min(1.0, THROUGH_OVERSHOOT * (closes - reach)))


def _cut_tool(face: SketchFace, depth: float | None, length: float, taper: float, feature: Hashable,
              index: int | None, head: str, reach: float | None = None) -> TaggedShape:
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
    wrote none)."""
    with _instance_named(feature, index):
        if not taper:
            with _kernel_errors(feature, head):
                shape, roles = _prism(feature, face, tuple(-length * c for c in face.frame.n), index, head)
            return TaggedShape(shape, _prism_table(shape, roles))
        from aicad.kernel import sweeps  # sweeps builds on this module

        if depth is None:
            length = _through_length(face, taper, reach)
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
    index: int | None = None, taper: float = 0.0,
) -> TaggedShape:
    """Pocket the sketch `sf` into `target` along its frame's −n, `depth`
    deep, or through everything with `depth=None` (spec §3.4).

    The tool is the sketch swept along −n from its own plane (`depth` long,
    or, through, the target's bounds diagonal + 2, as `holes` does), so the
    cut only ever removes material below the sketch plane; it is tagged as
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
    resolved as above."""
    batch = isinstance(sf, list)
    pockets = sf if batch else [(sf, index)]
    if depth is None:
        x0, y0, z0, x1, y1, z1 = bounds(target.shape)
        length = ((x1 - x0) ** 2 + (y1 - y0) ** 2 + (z1 - z0) ** 2) ** 0.5 + 2
    else:
        _require_positive(feature, depth=depth)
        length = depth
    head = "extrude cut failed" if depth is None else f"extrude cut depth={depth:g}mm failed"
    reaches: dict = {}
    if taper and depth is not None:
        for face, i in pockets:
            _require_open(feature, face, depth, taper)
    if taper and depth is None:  # each through tool's reach depends on where it stands: check all before building
        for n, (face, i) in enumerate(pockets):
            with _instance_named(feature, i):
                reaches[n] = _through_reach(target, face, taper, feature)
            _require_open(feature, face, reaches[n], taper, through=True, index=i)
    tools = [_cut_tool(face, depth, length, taper, feature, i, head, reaches.get(n))
             for n, (face, i) in enumerate(pockets)]
    if len(tools) == 1:
        tool = tools[0]
    else:
        tool = compound([_fuse_tools(group, feature) for group in _overlapping_groups(tools)])
    through_head = f"extrude cut through taper={taper:g}deg failed" if taper else head
    with _through_narrowed(pockets, depth, taper, reaches, through_head):
        result = cut(target, tool, feature)
    if batch:
        _require_each_effect(result, target.shape, tools, feature, "cut")
    if depth is None:
        _require_through(result, pockets, feature, through_head)
    for face, i in pockets:
        result = _ceiling(result, Tag(feature, "start", index=i), face.frame)
    table, frames = result.table, dict(result.frames)
    for face, i in pockets:
        floor = Tag(feature, "end", index=i)
        if depth is not None and table.count(floor):
            f = face.frame
            frames[floor] = Frame(f.point(dn=-depth), f.u, f.v, f.n)
    return TaggedShape(result.shape, table, frames)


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
    stopped inside the body (a reach that came back short, fix round 2),
    and the pocket it left is not what was asked. `feature-failed`, naming
    the instance, never kept."""
    for _, i in pockets:
        if result.table.count(Tag(feature, "end", index=i)):
            err = KernelOpError(feature, head).explained(
                head, "the tool stops short of the body's far side, leaving its end face inside the body")
            if i is not None:
                err.path = f"{feature}[{i}]"
            raise err


def cut(target: TaggedShape, tool: TaggedShape, feature: Hashable) -> TaggedShape:
    with _kernel_errors(feature, "boolean cut failed"):
        op = BRepAlgoAPI_Cut(target.shape, tool.shape)
        shape = _shape_or_raise(op, feature, "boolean cut failed", build=False, kind="cut")
        _require_direction(target.shape, shape, feature, "cut", -1)
        with _explained("cut had no effect", ("no-effect",), explain.explain_no_effect,
                        target.shape, tool.shape, "cut"):
            _require_effect(target.shape, shape, feature, "cut", tool.shape)
        table = propagate(target.table.union(tool.table), op, shape, feature)
        return TaggedShape(shape, table, {**target.frames, **tool.frames})


def fuse(a: TaggedShape, b: "TaggedShape | list[TaggedShape]", feature: Hashable) -> TaggedShape:
    """Union, then merge coplanar faces so one logical surface is one face.
    If the merge produces an invalid shape, keep the valid un-merged union.
    `b` may be a list of shapes (an add pattern's instances, spec §3.5):
    all join `a` in one multi-argument boolean and one history pass, so
    the cost stays linear in their number."""
    tools = b if isinstance(b, list) else [b]
    with _kernel_errors(feature, "boolean fuse failed"):
        if len(tools) == 1:
            op = BRepAlgoAPI_Fuse(a.shape, tools[0].shape)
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
        _require_direction(a.shape, shape, feature, "fuse", 1)
        tool_shape = compound(tools).shape if len(tools) > 1 else tools[0].shape
        with _explained("fuse had no effect", ("no-effect",), explain.explain_no_effect, a.shape, tool_shape, "fuse"):
            _require_effect(a.shape, shape, feature, "fuse", tool_shape)
        table, frames = a.table, dict(a.frames)
        for tool in tools:
            table = table.union(tool.table)
            frames.update(tool.frames)
        table = propagate(table, op, shape, feature)
        if isinstance(b, list):
            _require_each_effect(TaggedShape(shape, table), a.shape, tools, feature, "fuse")
        unify = ShapeUpgrade_UnifySameDomain(shape, True, True, True)
        unified = _shape_or_raise(unify, feature, "coplanar-face merge failed", check=False)
        if not is_valid(unified):
            return TaggedShape(shape, table, frames)
        return TaggedShape(unified, propagate(table, unify.History(), unified, feature), frames)


def _blend_tags(op, target: TaggedShape, feature: Hashable, role: str) -> dict[FaceKey, set[Tag]]:
    """Tags for faces OCCT generated from an *edge or vertex* of `target`
    (fillet faces, vertex-blend corners, a shell's rounded inner edges). OCCT
    may generate such faces from sub-shapes the caller never passed in (e.g.
    where a new fillet runs into an old one), so every edge and vertex is
    asked. A face from the edge between faces A and B gets
    `Tag(feature, role, between(A, B))` for each tag pair; a face from a vertex
    (or from an edge with an untagged side) gets a plain `Tag(feature, role)`."""
    ancestors = AncestorMap()
    TopExp.MapShapesAndAncestors_s(target.shape, TopAbs_EDGE, TopAbs_FACE, ancestors)
    extra: dict[FaceKey, set[Tag]] = {}
    for edge in edges_of(target.shape):
        faces = [TopoDS.Face(f) for f in ancestors.FindFromKey(edge)]
        tag_sets = [target.table.faces.get(FaceKey(f), frozenset()) for f in faces]
        sources = {between(a, b) for a in tag_sets[0] for b in tag_sets[1]} if len(tag_sets) == 2 else set()
        for image in op.Generated(edge):
            if image.ShapeType() == TopAbs_FACE:
                tags = {Tag(feature, role, src) for src in sources} or {Tag(feature, role)}
                extra.setdefault(FaceKey(image), set()).update(tags)
    for vertex in vertices_of(target.shape):
        for image in op.Generated(vertex):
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


def _explain_shell(target: TaggedShape, thickness: float) -> str | None:
    return explain.explain_shell(target, thickness)


def _edge_faces(op, target: TaggedShape, feature: Hashable) -> dict[FaceKey, set[Tag]]:
    """The result of a fillet or chamfer builder `op` on `target`: every new
    face tagged `<feature>.faces`, one replacing the edge between faces A and
    B also `<feature>.face[A, B]`."""
    extra = _blend_tags(op, target, feature, "face")
    for tags in extra.values():
        tags.discard(Tag(feature, "face"))  # a sourceless blend is only one of the `faces`
        tags.add(Tag(feature, "faces"))
    return extra


def fillet(target: TaggedShape, edges: list[TopoDS_Edge], r: float, feature: Hashable) -> TaggedShape:
    """Round `edges`. Every new face (including vertex-blend corners) is
    tagged `<feature>.faces`; a face rounding the edge between faces A and B is
    also tagged `<feature>.face[A, B]` (source = `between(A, B)`)."""
    if not edges:
        raise KernelOpError(feature, "fillet needs at least one edge, got none", code="feature-failed")
    head = f"fillet r={r:g}mm failed"
    with _explained(head, ("feature-failed",), _explain_fillet, target, edges, r), _kernel_errors(feature, head):
        op = BRepFilletAPI_MakeFillet(target.shape)
        for edge in edges:
            op.Add(r, edge)
        shape = _shape_or_raise(op, feature, head)
        extra = _edge_faces(op, target, feature)
        return TaggedShape(shape, propagate(target.table, op, shape, feature, extra), target.frames)


def chamfer(target: TaggedShape, edges: list[TopoDS_Edge], d: float, feature: Hashable) -> TaggedShape:
    """Bevel `edges` by `d` on both faces (an equal-distance chamfer). Tags
    as `fillet`: every new face `<feature>.faces`, the bevel replacing the
    edge between faces A and B also `<feature>.face[A, B]`."""
    if not edges:
        raise KernelOpError(feature, "chamfer needs at least one edge, got none", code="feature-failed")
    head = f"chamfer d={d:g}mm failed"
    with (_explained(head, ("feature-failed",), _explain_chamfer, target, edges, d),
          _kernel_errors(feature, head)):
        op = BRepFilletAPI_MakeChamfer(target.shape)
        for edge in edges:
            op.Add(d, edge)
        shape = _shape_or_raise(op, feature, head)
        extra = _edge_faces(op, target, feature)
        return TaggedShape(shape, propagate(target.table, op, shape, feature, extra), target.frames)


def shell(target: TaggedShape, openings: FaceSet, thickness: float, feature: Hashable) -> TaggedShape:
    """Hollow inward by `thickness`, removing `openings`.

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
    if not openings:
        # With no faces removed OCCT does not raise: it returns a closed
        # offset (a skin or a sealed void) that is not the requested shell.
        raise KernelOpError(feature, f"shell needs at least one opening, {openings.ref} has no faces", code="feature-failed")
    head = f"shell thickness={thickness:g}mm failed"
    with (_explained(head, ("feature-failed", "no-effect"), _explain_shell, target, thickness),
          _kernel_errors(feature, head)):
        removed = List_TopoDS_Shape()
        for key in openings:
            removed.Append(key.face)
        op = BRepOffsetAPI_MakeThickSolid()
        op.MakeThickSolidByJoin(target.shape, removed, -thickness, 1e-3)
        shape = _shape_or_raise(op, feature, head)
        generated_any = any(True for f in faces_of(target.shape) for _ in op.Generated(f))
        if not generated_any or volume(shape) >= volume(target.shape):
            raise KernelOpError(feature, f"shell thickness={thickness:g}mm did not hollow the solid", code="no-effect")
        opening_keys = set(openings)
        extra = _blend_tags(op, target, feature, "inner")
        for key, tags in target.table.faces.items():
            if key in opening_keys:
                images, new_tags = op.Modified(key.face), {Tag(feature, "rim")}
            else:
                images, new_tags = op.Generated(key.face), {Tag(feature, "inner", t) for t in tags}
            for image in images:
                if image.ShapeType() == TopAbs_FACE:
                    extra.setdefault(FaceKey(image), set()).update(new_tags)
        table = propagate(target.table, op, shape, feature, extra, consumed=opening_keys)
        return TaggedShape(shape, table, {**target.frames, **_inner_frames(table, target.frames, thickness, feature)})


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

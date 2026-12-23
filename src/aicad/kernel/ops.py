"""Tagged primitives and operations. Every op returns a new TaggedShape.

`feature` is the identity recorded in tags and change attribution: a
feature-graph node in the DSL, or a plain string in kernel-level tests.
"""
import dataclasses
import math
from collections.abc import Hashable
from contextlib import contextmanager
from functools import lru_cache, partial

from OCP.BRep import BRep_Builder
from OCP.BRepBuilderAPI import BRepBuilderAPI_Copy
from OCP.BRepPrimAPI import BRepPrimAPI_MakeBox, BRepPrimAPI_MakeCone, BRepPrimAPI_MakeCylinder, BRepPrimAPI_MakePrism
from OCP.collections import IndexedDataMap_TopoDS_Shape_List_TopoDS_Shape_TopTools_ShapeMapHasher as AncestorMap
from OCP.collections import IndexedMap_TopoDS_Shape_TopTools_ShapeMapHasher as ShapeMap
from OCP.gp import gp_Ax2, gp_Dir, gp_Pnt, gp_Trsf, gp_Vec
from OCP.ShapeUpgrade import ShapeUpgrade_UnifySameDomain
from OCP.TopAbs import TopAbs_EDGE, TopAbs_FACE
from OCP.TopExp import TopExp
from OCP.TopLoc import TopLoc_Location
from OCP.TopoDS import TopoDS, TopoDS_Compound, TopoDS_Edge

from aicad.kernel import explain, walls
from aicad.kernel.faces import (
    FaceKey, bounds, centroid, edges_of, extent_along, faces_of, is_planar, solids_of,
    volume, exact_volume, sound_solid,

)
from aicad.kernel.frames import Frame, face_frame
from aicad.kernel.history import propagate, shapes_of
from aicad.kernel.nondestructive import BooleanFailed, intersected, nd_common, nd_cut, nd_fuse
from aicad.kernel.sketch import SketchFace, closing_depth
from aicad.kernel.tagged import KernelOpError, TaggedShape, ToolBox
from aicad.kernel.tighten import seat_on_cones
from aicad.refs.tags import Tag, TagTable
from .op_guards import (
    Vec, _box, _common_volume, _earlier_meeting, _explained, _instance_effects,
    _kernel_errors, _new, _no_effect, _noise, _note_tool, _require_each_effect, _require_positive, _require_sound,
    _require_within, _shape_or_raise, _tool_volumes, cut, kernel_faults_of,
)
from .blend_ops import _PIECE_ROLES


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
    "cut_body": frozenset({"cut_by"}),  # the faces another part's cut makes on a part
    "helical": frozenset({"flank", "ends"}),  # a helical sweep's faces, added or cut (G2a): no nominal frame
    "flats": frozenset({"flat", "shoulder"}),  # wrench flats: every flat, and where they stop in material
    "thread": frozenset({"flank", "bevel"}),  # a Thread's tooth and lead-ins (G2a); its core's faces are an extrude's
    "wrap": frozenset({"top", "side"}),  # a Wrap's pattern on a curved face (freeform round two): no nominal frame
}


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
    (`hole-stops-at-wall`, info); and, one per pattern instance, a blind
    one whose depth runs out of its wall and into more material
    (`cut-second-wall`, warning, `walls.second_wall_notes`: with its
    flags, the instance). With a `depth` and `through="all"` it goes to
    that depth through every wall on the way, as meant: no
    `cut-second-wall`."""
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
    tools, said, met, rays = [], {}, {}, None
    for f, i in drilled:
        minus_n = tuple(-c for c in f.n)
        for u, v in at:
            length = everything if depth is None else depth
            if through != "all":  # with a depth, "all" goes to it through every wall on the way, as meant
                if rays is None:
                    rays = walls.AxialRays(target.shape)
                if depth is None:
                    length = _hole_length(rays, target, f, f.point(u, v), r, everything, said)
                else:
                    second = _second_wall_at(rays, target, f, f.point(u, v), r, depth)
                    if second is not None:
                        met.setdefault(i, []).append(((u, v), *second))
            tool = cylinder(feature, r, length, at=f.point(u, v), axis=minus_n, side_role="wall",
                            bottom_role="start", top_role=end_role)
            # A hole's faces are derived: no nominal frame (the tool's end-face frame
            # would face the wrong way: into the hole's bottom, not out of it).
            tools.append(TaggedShape(tool.shape, _indexed(tool.table, i)))
            _note_tool(feature, i, tool.shape)
    result = cut_holes(target, tools, [(n, uv) for _ in drilled for n, uv in enumerate(at)], drilled, feature)
    if notes is not None:
        notes.extend((feature, code, message) for code, message in said.items())
        what = f"the hole (Ø{2 * r:g}mm, depth={depth:g}mm)" if depth is not None else ""
        notes.extend(walls.second_wall_notes(feature, met, len(at), what, walls.HOLE_SECOND_WALL_FIX))
    return result


def cut_holes(target: TaggedShape, tools: list[TaggedShape], places: list, drilled: list, feature: Hashable) -> TaggedShape:
    """`target` with the holes `tools` cut in one boolean, those that overlap fused first. `places` is each one's
    `(number, (u, v))` on its frame, which a hole that takes nothing is named by (`no-effect`: the others' cut says
    nothing of it, #67); `drilled` the `(frame, index)`s they are drilled on, whose openings are dropped or become
    ceilings (`_ceiling`)."""
    result = cut(target, compound([_fuse_tools(group, feature) for group in _overlapping_groups(tools)]), feature)
    if len(tools) > 1:
        _require_each_effect(result, target.shape, tools, feature, "cut",
                             [f"hole {n} at ({u:g}, {v:g})mm" for n, (u, v) in places])
    for f, i in drilled:
        result = _ceiling(result, Tag(feature, "start", index=i), f)
    return result


HOLE_STOPS_CODE = "hole-stops-at-wall"  # info: a through hole stopped short of more material on its axis
HOLE_RINGS = (walls.RAY_RING, 0.9)  # a diameter hole's rays: the centre, and rings at these shares of its radius


def _second_wall_at(rays, target: TaggedShape, f: Frame, centre, r: float, depth: float) -> tuple | None:
    """Where a blind diameter hole at `centre`, `depth` deep, runs out of its wall into more material: `(depth in,
    the faces it meets named)`; None when it does not (the caller notes `cut-second-wall`)."""
    axis = tuple(-c for c in f.n)
    met = walls.second_wall(rays, walls.ring_starts(f, centre, axis, r, HOLE_RINGS), axis, 2 * r, depth)
    if met is None:
        return None
    return met[0][0], walls.faces_named(target.table, (face for _, face in met), explain.face_name)


def _hole_length(rays, target: TaggedShape, f: Frame, centre, r: float, everything: float, said: dict) -> float:
    """A through diameter hole's tool length at `centre`: through the material it starts in (`walls.wall_reach`;
    noting `hole-stops-at-wall` in `said` when more material lies further on its axis), or `everything` when its
    rays meet none."""
    axis = tuple(-c for c in f.n)
    starts = walls.ring_starts(f, centre, axis, r, HOLE_RINGS)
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
        op = nd_fuse(*(tool.shape for tool in group))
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
    were. Faces are named by the sketch's roles: `start`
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
    one-at-a-time route report the same path (fix round 1)."""
    try:
        yield
    except KernelOpError as err:
        if index is not None and err.path == str(feature):
            err.path = f"{feature}[{index}]"
        raise


THROUGH_OVERSHOOT = 0.05  # of the margin left before a through tool's taper closes (`_cut_tool`)


def _footprint_common(body, prism):
    """The body under a sketch's straight footprint (a seam for tests)."""
    return nd_common(body, prism).Shape()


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
        try:
            under = _footprint_common(target.shape, prism)
        except BooleanFailed:
            return whole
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
    (`cut-stops-at-wall`, info); and, one per pattern instance, a blind one
    whose depth runs out of its wall into more material (`cut-second-wall`,
    warning, `walls.second_wall_notes`: with its flags, the instance)."""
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
    met = _second_wall(target, pockets, depth) if depth is not None else {}
    through_head = f"extrude cut through taper={taper:g}deg failed" if taper else head
    for attempt in range(2):
        result, tools = _cut_pockets(target, pockets, depth, feature, taper, twist, walled, head, through_head, batch)
        floors = _floors(result, pockets, feature) if depth is None else []
        deeper = _deeper(target, pockets, feature, walled, floors) if attempt == 0 else {}
        if not deeper:
            break
        walled.update(deeper)
    for (_, i), tool in zip(pockets, tools):  # the tools of the try that was kept (#169)
        _note_tool(feature, i, tool.shape)
    if depth is None:
        _require_through(result, pockets, feature, through_head)
        _note_stops(target, pockets, walled, said)
    if notes is not None:
        notes.extend((feature, code, message) for code, message in said.items())
        if met:
            notes.extend(walls.second_wall_notes(feature, met, 1, f"the cut (depth={depth:g}mm)",
                                                 walls.CUT_SECOND_WALL_FIX))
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
                 head: str, through_head: str, batch: bool) -> tuple[TaggedShape, list[TaggedShape]]:
    """`(target less every pocket's tool, the tools)` (`extrude_cut`), a through pocket's to the wall `walled` holds
    for it."""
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
    if len(tools) == 1:
        tool = tools[0]
    else:
        tool = compound([_fuse_tools(group, feature) for group in _overlapping_groups(tools)])
    with _through_narrowed(pockets, depth, taper, reaches, through_head):
        result = cut(target, tool, feature)
    if batch:
        _require_each_effect(result, target.shape, tools, feature, "cut")
    return result, tools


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


def _second_wall(target: TaggedShape, pockets, depth: float) -> dict:
    """Each blind pocket whose depth runs out of the material it starts in and into more material
    (`walls.second_wall`), by its instance index (None: no pattern): `{index: [(None, depth in, faces named)]}`, as
    `walls.second_wall_notes` takes it."""
    rays, out = None, {}
    for face, i in pockets:
        if rays is None:
            rays = walls.AxialRays(target.shape)
        down = _down(face)
        met = walls.second_wall(rays, walls.section_starts(face, down), down, _bridge(face), depth)
        if met is not None:
            what = walls.faces_named(target.table, (f for _, f in met), explain.face_name)
            out.setdefault(i, []).append((None, met[0][0], what))
    return out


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


def merge_faces(body: TaggedShape, feature: Hashable) -> TaggedShape | None:
    """`body` with its neighbouring faces of one surface made one face; None where that does not leave a sound solid.
    It works on a copy: the merge changes the shape it is given in place, so an invalid one (a D's arc face and the
    round shaft's side it continues, one cylinder) would spoil the body it falls back to (OCCT-046)."""
    copier = BRepBuilderAPI_Copy(body.shape, False, False)
    merging = copier.Shape()
    table = propagate(body.table, copier, merging, feature)
    unify = ShapeUpgrade_UnifySameDomain(merging, True, True, True)
    # a split face's pieces never merge back; nor a flange's end with the sheet's edge it lies in
    for edge in [*_kept_edges(table, merging), *_end_edges(table, merging)]:
        unify.KeepShape(edge)
    shape = _shape_or_raise(unify, feature, "coplanar-face merge failed", check=False)
    seat_on_cones(shape)
    if not sound_solid(shape):
        return None
    return TaggedShape(shape, propagate(table, unify.History(), shape, feature), body.frames)


def fuse(a: TaggedShape, b: "TaggedShape | list[TaggedShape]", feature: Hashable, *, sound=None) -> TaggedShape:
    """Union, then merge coplanar faces so one logical surface is one face.
    If the merge produces an invalid shape, or one the guards refuse (it
    changed the solid), keep the valid un-merged union.
    `b` may be a list of shapes (an add pattern's instances, spec §3.5):
    all join `a` in one multi-argument boolean and one history pass, so
    the cost stays linear in their number. `sound(before, tool, after,
    feature, what)`, when given, guards the result in place of
    `_require_sound` (the helical guard's, G2a)."""
    tools = b if isinstance(b, list) else [b]
    with _kernel_errors(feature, "boolean fuse failed"):
        pave = intersected(a.shape, tools[0].shape) if len(tools) == 1 else None
        op = nd_fuse(a.shape, *(tool.shape for tool in tools), pave=pave)
        shape = _shape_or_raise(op, feature, "boolean fuse failed", build=False, kind="fuse")
        table, frames = a.table, dict(a.frames)
        for tool in tools:
            table = table.union(tool.table)
            frames.update(tool.frames)
        table = propagate(table, op, shape, feature)
        try:
            unified = merge_faces(TaggedShape(shape, table, frames), feature)
        except KernelOpError as err:
            merge_failed, unified = err, None  # raised after the guards, which come first
        else:
            merge_failed = None
        tool_shape = compound(tools).shape if len(tools) > 1 else tools[0].shape
        apart = tool_shape if len(tools) == 1 else compound(
            [_fuse_tools(group, feature) for group in _overlapping_groups(tools)]).shape
        guard = sound or partial(_require_sound, pave=pave, taken=op.taken(apart))

        def require_sound(result):
            # a result its guard can't read is refused like one it reads as wrong
            with kernel_faults_of(feature), _explained("fuse had no effect", ("no-effect",), explain.explain_no_effect,
                                                       a.shape, tool_shape, "fuse"):
                guard(a.shape, apart, result, feature, "fuse")

        # The shape returned is the one guarded: a merge that changed the solid is refused
        # like an invalid one, keeping the un-merged union (M2 decision, 2026-09-30).
        if unified is not None:
            try:
                require_sound(unified.shape)
            except KernelOpError as err:
                if err.code != "feature-failed":
                    raise
                unified = None
        if unified is None:
            require_sound(shape)
        if merge_failed is not None:
            raise merge_failed
        if isinstance(b, list):
            _require_each_effect(TaggedShape(shape, table), a.shape, tools, feature, "fuse")
        return TaggedShape(shape, table, frames) if unified is None else unified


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
    """The edges of `shape` a coplanar merge must keep: each
    edge shared by a face carrying `Tag(s, "below")` and one carrying
    `Tag(s, "above")` of the same split `s`, the edge a split made between
    two pieces of one face. `ShapeUpgrade_UnifySameDomain` would otherwise
    join the pieces again (the M2b spike, §7), silently undoing the split."""
    pieces = _pieces(table)
    if not pieces:
        return []
    ancestors = AncestorMap()
    TopExp.MapShapesAndAncestors_s(shape, TopAbs_EDGE, TopAbs_FACE, ancestors)
    kept, seen = [], ShapeMap()  # a hashed map, not a list scanned with IsSame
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


@lru_cache(maxsize=None)
def _class_roles(kind: type, name: str) -> frozenset:
    """The roles a feature class names under `name` (`DERIVED_ROLES`, `KEEP_ENDS`: `aicad.process.Process.features`),
    read up its bases (a `Hem` is a `Flange`); none for a class that names none."""
    for cls in kind.__mro__:
        if name in vars(cls):
            return vars(cls)[name]
    return frozenset()


def _end_edges(table: TagTable, shape) -> list[TopoDS_Edge]:
    """The edges of `shape` a coplanar merge must keep for a kit's feature that names `KEEP_ENDS` (the sheet kit's
    `Flange`: its `side` and `bend`, the leg's strip and the bend's sector): each edge between a face carrying one of
    those tags and a face that does not carry it. A flange's end lies in the plane of the sheet's edge beside it (a
    base's side), and merged, that edge face would reach up the flange: the next flange bent off it would read the
    wrong strip."""
    ends = {key: {t for t in tags if t.role in _class_roles(type(t.feature), "KEEP_ENDS")}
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


def _explain_narrow(sf: SketchFace, depth: float, taper: float, through: bool = False) -> str | None:
    """A tapered build that failed: why, when it widens its section past
    what the draft follows (a refusal with its own cause keeps it)."""
    return explain.explain_narrow(sf, depth, taper, through)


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
        effects = _instance_effects(before, tools, "cut", volumes)
        for n, tool in enumerate(tools):  # each tool removes something, as applied in list order
            if _no_effect("cut", effects[n], volumes[n], before):
                err = KernelOpError(feature, "cut had no effect", code="no-effect")
                err.tool_index = n
                err.overlap = _common_volume(before, tool.shape) > _noise(exact_volume(tool.shape))
                raise err
        groups = [_fuse_tools(group, feature) for group in _overlapping_groups(tools)]
        tool = groups[0] if len(groups) == 1 else compound(groups)
        op = nd_cut(before, tool.shape)
        shape = _shape_or_raise(op, feature, "boolean cut failed", build=False, check=False)
        pieces = solids_of(shape)
        if not pieces:  # the tools hold the whole body
            err = KernelOpError(feature, "the cut removes the whole body", code="feature-failed")
            err.swallowed = True
            raise err
        if len(pieces) > 1:
            err = KernelOpError(feature, f"the cut leaves {len(pieces)} pieces", code="invalid-solid")
            err.pieces = [exact_volume(p) for p in pieces]
            raise err
        if not sound_solid(shape):
            raise KernelOpError(feature, "boolean cut failed: result is not a valid solid")
        _require_within(before, tool.shape, shape, feature, "cut")
        removed = nd_common(before, tool.shape).Shape()
        material = exact_volume(removed)
        defect = _common_volume(shape, op.taken(tool.shape))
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

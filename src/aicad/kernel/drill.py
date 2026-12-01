"""A `drill()` step evaluated (matched holes spec §3): its target drilled where the mate's holes are. After the
placements of target and mate (`evaluate._placement_order`), each of the mate's hole axes is read as the assembly
stands (`hole_checks.hole_axes`, a hole-pattern port's centres, a frame port's axis), taken into the target's own
axes and run along the target's body as modelled: the planar face it meets first from the mate's side (`near`) or the
far face of the material it enters there (`far`), square to it within `SQUARE`. The holes' face frame and their (u, v)
on it are set on the matched `Holes`, which is then cut as a part's own `Holes` is cut (`kernel.holes.spec_holes`), on
a copy of the target's body (it may share its shapes with every instance of its key: OCCT-082). The target's node
takes the drilled body, its drilled frame and tool boxes, and an effective key covering the drill, as after a `Cut`
(`kernel.boolean.apply_cut`)."""
import hashlib
import json

from OCP.BRepBuilderAPI import BRepBuilderAPI_Copy
from OCP.IntCurvesFace import IntCurvesFace_ShapeIntersector
from OCP.gp import gp_Dir, gp_Lin, gp_Pnt

from aicad.core.boolean import Cut
from aicad.core.graph import Feature, FeatureInstance, ModelError, Ref
from aicad.core.part import Port, port_origin
from aicad.kernel.faces import is_planar, plane_normal
from aicad.kernel.frames import Frame, face_frame
from aicad.kernel.history import propagate
from aicad.kernel.serialize import graph_paths
from aicad.kernel.tagged import LocalBody, TaggedShape
from aicad.core.vec import dot as _dot
from aicad.core.vec import sub as _sub

SQUARE = 1e-6  # a face is square to a hole axis when 1 - |cos| of their angle is within this (spec §2)
LEVEL = 1e-6  # mm: the faces one drill's holes start on share one plane within this
HIT = 1e-7  # mm: crossings of an axis this close along it are one crossing
FORMAT = 1  # the drill cache entry's layout: bump on a change to what it holds


def _shown(p) -> str:
    return "(" + ", ".join(f"{round(c, 3) + 0.0:g}" for c in p) + ")"


def _bad(drill, message: str) -> ModelError:
    return ModelError(f"{drill.holes.path}: {message}", path=drill.holes.path, code="bad-drill", source=drill._source)


def _node(built, part):
    """The node of `part` in `built`'s tree as it stands now (`kernel.facing._find`)."""
    from aicad.kernel.facing import _find

    return _find(built, part)


def _direction(trsf, v) -> tuple:
    if trsf is None:
        return tuple(v)
    d = gp_Dir(*v).Transformed(trsf)
    return d.X(), d.Y(), d.Z()


def mate_axes(built, drill) -> list[tuple]:
    """Each of `drill`'s mate holes as `(point, direction, mate node, label)` in the assembly's axes (`built`, its
    children placed), mates in `under` order, each one's holes in its own order: a `Holes` (or one instance of a
    pattern of them) where its part's cut drilled it, a hole-pattern port's hole centres on its frame, a frame or
    datum port's origin on its n. `direction` is the axis into the mate's material (a frame port's -n)."""
    from aicad.kernel.evaluate import port_frame
    from aicad.hole.kernel.hole_checks import hole_axes

    out = []
    for item in drill.under:
        holes = item.feature if isinstance(item, FeatureInstance) else item
        if not isinstance(item, Port):
            owner = built.owner_of(Ref(holes, "wall"))
            for axis in hole_axes(owner, holes):
                if isinstance(item, FeatureInstance) and axis.index != item.index:
                    continue
                label = f"{item.path}" + ("" if len(holes.at) == 1 else f" hole {axis.number}")
                out.append((owner.to_world(axis.point), _direction(owner.placement, axis.direction), owner, label))
            continue
        frame = port_frame(built, item)
        owner = _node(built, port_origin(item).owner)
        into = tuple(-c for c in frame.n)
        if item.kind == "pattern":
            for number, (u, v) in enumerate(frame.points):
                out.append((frame.point(u, v), into, owner, f"{item} hole {number}"))
        else:
            out.append((tuple(frame.origin), into, owner, str(item)))
    return out


def _crossings(shape, point, direction) -> list[tuple[float, list]]:
    """Where the line through `point` along `direction` crosses `shape`'s faces: `(param, [faces])`, in order, the
    faces met at one param (an edge's two) together."""
    hits = IntCurvesFace_ShapeIntersector()
    hits.Load(shape, 1e-6)
    hits.Perform(gp_Lin(gp_Pnt(*point), gp_Dir(*direction)), -1e7, 1e7)
    found = sorted(((hits.WParameter(k), hits.Face(k)) for k in range(1, hits.NbPnt() + 1)), key=lambda h: h[0])
    out: list[tuple[float, list]] = []
    for t, face in found:
        if out and t - out[-1][0] <= HIT:
            out[-1][1].append(face)
        else:
            out.append((t, [face]))
    return out


def _square(faces, n):
    """The planar face of `faces` whose outward normal is `n` within `SQUARE`, else None."""
    return next((f for f in faces if is_planar(f) and 1 - _dot(plane_normal(f), n) <= SQUARE), None)


def _met(faces) -> str:
    out = []
    for f in faces:
        out.append(f"a flat face facing {_shown(plane_normal(f))}" if is_planar(f) else "a curved face")
    return " and ".join(out)


def _start(drill, body, point, direction, mate, label: str) -> tuple:
    """`(face, centre, n)`: the face of `body` (the target's, in its own axes) `drill` starts its hole on for the mate
    hole at `point` along `direction` (local), where the axis meets it, and its outward normal. The target lies on one
    side of the mate's hole along its axis; where it reaches both sides, the side away from the mate's body."""
    target = drill.target.path
    hits = _crossings(body.shape, point, direction)
    if not hits:
        raise _bad(drill, f"the axis of {label} (through {_shown(point)} along {_shown(direction)} in {target}'s axes) "
                          f"meets no face of {target}: is the mate over it?")
    ts = [t for t, _ in hits]
    if all(t >= -LEVEL for t in ts):
        s = 1.0
    elif all(t <= LEVEL for t in ts):
        s = -1.0
    else:  # the target on both sides of the hole's point: it goes away from the mate's body
        centre = _centre(mate, drill)
        s = -1.0 if _dot(_sub(centre, point), direction) > 0 else 1.0
    run = [h for h in hits if s * h[0] >= -LEVEL]
    run = run if s > 0 else run[::-1]
    t, faces = run[0]
    toward = tuple(-s * c for c in direction)  # the near face faces the mate
    face = _square(faces, toward)
    where = _shown(tuple(p + t * d for p, d in zip(point, direction)))
    if face is None:
        raise _bad(drill, f"the axis of {label} meets {target} at {where} on {_met(faces)}, not square to the axis "
                          f"{_shown(direction)}: a hole is drilled square into a flat face (is the mate tilted?)")
    if drill.side == "far":
        if len(run) < 2:
            raise _bad(drill, f"the axis of {label} enters {target} at {where} and never comes out: no far face")
        t, faces = run[1]
        away = tuple(-c for c in toward)
        face = _square(faces, away)
        where = _shown(tuple(p + t * d for p, d in zip(point, direction)))
        if face is None:
            raise _bad(drill, f"the axis of {label} comes out of {target} at {where} through {_met(faces)}, not square "
                              f"to the axis {_shown(direction)}: side=\"far\" drills from a flat face square to it")
        toward = away
    centre = tuple(p + t * d for p, d in zip(point, direction))
    return face, centre, toward


def _centre(node, drill) -> tuple:
    from aicad.kernel.faces import bounds

    if node is None or node.body is None:
        raise _bad(drill, "the mate has no body to tell which side of its holes it stands on")
    b = bounds(node.body.shape)
    return tuple((b[i] + b[i + 3]) / 2 for i in range(3))


def _frame(body, face) -> Frame:
    """The frame the holes are laid out on: the face's nominal frame when it has one, else its centroid frame (the
    face-frame rule, `kernel.facing`)."""
    from aicad.kernel.facing import _nominal

    return _nominal(body, face) or face_frame(face)


def _face_ref(body, face):
    """A ref to `face` when one role tag names it alone (what `holes.target` reads), else None."""
    for key, tags in body.table.faces.items():
        if key.face.IsSame(face):
            plain = [t for t in tags if t.source is None]
            if len(plain) == 1:
                t = plain[0]
                return Ref(t.feature, t.role, key=t.key, index=t.index) if isinstance(t.feature, Feature) else None
            return None
    return None


def drill_step(built, drill, cache=None, stats: dict | None = None) -> None:
    """Evaluate `drill` in `built` (the assembly that recorded it, its children placed, matched holes spec §3): find
    the face and the (u, v) of each mate hole on the target's body as modelled, set them on the matched `Holes`, and
    cut it on a copy of the body. The target's node takes the drilled body, the face's frame in `drilled`, the holes'
    tool boxes and roles, and the drill's key (with a `cache`: over the assembly's key, the target's effective key,
    the name, spec, depth and side, and each mate's key and placement relative to the target), looked up and stored
    in `cache` as a cut's result is; `stats` lists the holes' path among `"hits"` or `"misses"`."""
    from aicad.kernel.evaluate import _shared_tool_solids, on_feature
    from aicad.kernel.feature_apply import record_roles
    from aicad.hole.kernel.holes import spec_holes
    from aicad.kernel.ops import moved
    from aicad.kernel.op_guards import tool_boxes
    from aicad.kernel.serialize import prune_frames
    from aicad.profile import active_profile

    hook = on_feature.get()
    if hook is not None:
        hook(drill.holes)
    holes = drill.holes
    node = _node(built, drill.target)
    body = node.local_body
    if body is None:
        raise _bad(drill, f"{drill.target.path} has no body to drill")
    inverse = None if node.placement is None else node.placement.Inverted()
    starts = []
    for point, direction, mate, label in mate_axes(built, drill):
        local = node.to_local(point)
        starts.append((*_start(drill, body, local, _direction(inverse, direction), mate, label), label))
    first_face, first_centre, n, first_label = starts[0]
    for face, centre, m, label in starts[1:]:
        if _dot(m, n) < 1 - SQUARE or abs(_dot(_sub(centre, first_centre), n)) > LEVEL:
            raise _bad(drill, f"{first_label} starts on {drill.target.path}'s face at {_shown(first_centre)} facing "
                              f"{_shown(n)}, {label} at {_shown(centre)} facing {_shown(m)}: one drill's holes start "
                              f"on one plane; drill each level with a drill() of its own")
    frame = _frame(body, first_face)
    if 1 - _dot(frame.n, n) > SQUARE:  # a nominal frame always faces as its face does; this is the guard
        frame = face_frame(first_face)
    at = [(_dot(_sub(c, frame.origin), frame.u), _dot(_sub(c, frame.origin), frame.v)) for _, c, _, _ in starts]
    ref = _face_ref(body, first_face)
    for name, value in (("at", at), ("at_given", True), ("target", ref), ("faces", () if ref is None else (ref,))):
        object.__setattr__(holes, name, value)
    key = None
    if cache is not None and built.key is not None and node.key is not None and all(
            _node(built, _mate_part(item)).key is not None for item in drill.under):
        key = drill_key(built, node, drill)
    hit, local = False, None
    if key is not None and hasattr(cache, "get"):
        data = cache.get(key)
        if data is not None:
            from aicad.kernel.serialize import load_local

            try:
                hit, local = True, load_local(data, drill_paths(drill)[1])
            except Exception:
                hit, local = False, None
    if stats is not None:
        stats["hits" if hit else "misses"].append(holes.path)
    if not hit:
        copier = BRepBuilderAPI_Copy(body.shape, True, False)  # never cut a shape other instances share (OCCT-082)
        shape = copier.Shape()
        owned = TaggedShape(shape, propagate(body.table, copier, shape, holes), dict(body.frames))
        tools: dict = {}
        notes: list = []
        token = tool_boxes.set(tools)
        try:
            result = spec_holes(owned, frame, holes, active_profile(), notes)
        finally:
            tool_boxes.reset(token)
        roles: dict = {}
        record_roles(roles, result, holes)
        local = LocalBody(prune_frames(result), {}, roles, tuple(notes), _shared_tool_solids(result, tools),
                          {(holes, None): frame}, {})
        if key is not None and hasattr(cache, "put"):
            from aicad.kernel.serialize import dump_tagged

            try:
                cache.put(key, dump_tagged(local.body, drill_paths(drill)[0], None, local.roles, local.notes,
                                           local.tools, local.drilled))
            except Exception:
                pass  # one that cannot be serialized is not cached, as a part's
    node.local_body = local.body
    node.body = local.body if node.placement is None else moved(local.body, node.placement)
    node.tools = {**node.tools, **local.tools}
    node.roles = {**node.roles, **local.roles}
    node.notes = (*node.notes, *local.notes)
    node.drilled = {**node.drilled, (holes, None): local.drilled.get((holes, None), frame)}
    node.key = key


def drill_paths(drill) -> tuple:
    """`(path_of, node_of)` of a drill's cache entry: the target's own graph (`graph_paths`), plus each cut the
    target's body may already carry when it is drilled, as `@<name>` (`cache.cut_paths`' spelling) for the cuts of
    `drill.assembly` and `@<sub>.<name>` for those of each assembly between it and the target (one exporting it up):
    a body cut by an assembly's `Cut` holds tags of that cut, which the target's graph alone cannot name, so without
    them a drilled body that was cut first is never stored."""
    path_of, node_of = graph_paths(drill.target)
    cuts: dict = {}

    def walk(assembly, prefix: str) -> None:
        for c in assembly.__dict__.get("_features", ()):
            if isinstance(c, Cut):
                cuts[f"@{prefix}{c.name}"] = c
        for name, child in assembly.children.items():
            if child is not drill.target and _holds(child, drill.target):
                walk(child, f"{prefix}{name}.")

    walk(drill.assembly, "")
    paths = {id(c): path for path, c in cuts.items()}

    def drill_path_of(node) -> str:
        return paths[id(node)] if id(node) in paths else path_of(node)

    def drill_node_of(path: str):
        return cuts[path] if isinstance(path, str) and path in cuts else node_of(path)

    return drill_path_of, drill_node_of


def _holds(part, target) -> bool:
    """Whether `target` is below `part` in its tree."""
    return any(child is target or _holds(child, target) for child in part.children.values())


def _mate_part(item):
    if isinstance(item, Port):
        return port_origin(item).owner
    holes = item.feature if isinstance(item, FeatureInstance) else item
    return holes.owner


def _matrix(trsf) -> list:
    if trsf is None:
        return [[1.0, 0.0, 0.0, 0.0], [0.0, 1.0, 0.0, 0.0], [0.0, 0.0, 1.0, 0.0]]
    return [[round(trsf.Value(r, c), 9) + 0.0 for c in range(1, 5)] for r in range(1, 4)]


def drill_key(built, node, drill) -> str:
    """The cache key of `drill`'s result: a sha256 over the assembly's key (its source, and the profile fields the
    spec reads), the target's effective key (its part key, or the last cut's or drill's), the holes' name, spec,
    depth and side, and each mate's key and placement relative to the target's (4 x 3, to 1e-9)."""
    inverse = None if node.placement is None else node.placement.Inverted()
    mates = []
    for item in drill.under:
        mate = _node(built, _mate_part(item))
        relative = mate.placement if inverse is None else (
            inverse if mate.placement is None else inverse.Multiplied(mate.placement))
        mates.append([str(getattr(item, "path", item)), mate.key, _matrix(relative)])
    holes = drill.holes
    material = ["drill", FORMAT, built.key, node.key, holes.name, str(holes.spec), holes.depth, holes.until,
                drill.side, mates]
    return hashlib.sha256(json.dumps(material, separators=(",", ":")).encode()).hexdigest()

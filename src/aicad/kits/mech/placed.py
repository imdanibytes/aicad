"""Where a part below an assembly stands in that assembly's axes, read from the `.at()` placements on the way down to
it (relations spec §5.5), and the check that a linkage's or a cam drive's nested part stands where its motion puts
it (`linkage-pose`).

A link, follower or shaft inside a sub-assembly is placed by that sub-assembly's own build(), never by the motion's
`place()`, and the motion's sweeps move it from where it is built: its placed pose is checked against the solve's
before any check, pose or animation uses the motion (`Linkage.moves`, `CamDrive.moves`). Only then is every
assembly on the way down recorded and placed: the motion is made in its assembly's build(), and the sub-assembly
holding the part may be placed after it. Each `.at()` (or `.on()` the owner's origin, or a pattern's pose) is a
frame in its owner's axes, so the pose is their composition, in pure Python; a part placed on a port, a datum or by
a joint stands where only the kernel knows, and is refused with the `.at()` to place it with.

Pure Python: never imports OCP or `aicad.kernel`."""
import math

from aicad.core.datums import Origin
from aicad.core.graph import ModelError
from aicad.core.part import moved_child
from aicad.core.placement import AXIS_NAMES, axis_frame
from aicad.core.relations import below, holder_child
from aicad.core.vec import dot
from aicad.run_context import part_recording

TOL_MM = 1e-6  # mm: a nested part stands where its motion puts it within this
TOL_DEG = 1e-6  # deg: and turned within this
IDENTITY = ((0.0, 0.0, 0.0), ((1.0, 0.0, 0.0), (0.0, 1.0, 0.0), (0.0, 0.0, 1.0)))


def making(kind: str, words: str, parts, bad) -> object:
    """The frame of a `kind` ("Linkage", "CamDrive") made now: the assembly whose build() is running, every one of
    `parts` (its `words`: "links", "shaft and followers") below it at any depth; else `bad(message)` (its kit's
    error), raised. None outside a build, for one of unassigned parts (a solve alone)."""
    frame = part_recording.get()
    if frame is None:
        owned = next((p for p in parts if vars(p).get("_owner") is not None), None)
        if owned is not None:
            raise bad(f"{kind}: make it in the build() of the assembly holding its {words} "
                      f"(self.x = mech.{kind}(...)), whose axes it moves in; {owned.path} is a part of one, and no build() is running")
        return None
    stray = next((p for p in parts if not below(frame, p)), None)
    if stray is not None:
        where = "is not assigned yet: assign it (self.<name> = ...) first" if vars(stray).get("_owner") is None \
            else f"is not below {frame.path}"
        raise bad(f"{kind}: {stray.path}, one of its {words}, {where}; a {kind}'s {words} are parts "
                  f"at any depth below the assembly whose build() makes it ({frame.path})")
    return frame


def still_making(frame) -> bool:
    """Whether `frame`'s build() is still running (it, or a part below it, is recording): a nested part's placement
    may come later in it, so its pose is not read yet."""
    now = part_recording.get()
    return frame is not None and now is not None and (now is frame or below(frame, now))


def nested(frame, parts) -> tuple:
    """Those of `parts` that are not direct children of `frame` (a pattern's instances by their pattern)."""
    return tuple(p for p in parts if frame is not None and vars(p).get("_owner") is not frame)


def frame_at(origin, u, v, n, turn_rad: float) -> tuple:
    """`(origin, (X, Y, Z))`: a part's own frame at `origin` with its own z along `n`, turned `turn_rad` about it from
    (u, v) (what `.at(origin, turn=, axis=n)` places, `u` and `v` being `axis_frame(n)`'s x and y)."""
    c, s = math.cos(turn_rad), math.sin(turn_rad)
    return (tuple(origin), (tuple(c * a + s * b for a, b in zip(u, v)), tuple(c * b - s * a for a, b in zip(u, v)),
                            tuple(n)))


def _local(part):
    """`part`'s own frame in its owner's axes, from its placement; a string saying why it cannot be read."""
    placement = vars(part).get("_placement")
    owner = vars(part).get("_owner")
    if placement is None:
        jointed = None if owner is None else next(
            (j for j in vars(owner).get("_joints", ()) if moved_child(owner, j.moving) is part), None)
        if jointed is not None:
            return f"placed by {jointed._how} (at {jointed._source})"
        return IDENTITY
    ref = placement.ref
    plain = ref is None or (isinstance(ref, Origin) and vars(ref).get("_owner") is owner)
    if not plain or placement.point is not None or placement.poses is not None or placement.targets is not None:
        return f"placed on {ref} (at {placement.source})" if ref is not None else \
            f"placed at a point ({placement.source})"
    ax, ay, az = placement.axes or IDENTITY[1]
    return frame_at((placement.offset[0], placement.offset[1], placement.lift), ax, ay, az,
                    math.radians(placement.turn))


def _compose(outer, inner) -> tuple:
    """`inner` (a frame in `outer`'s axes) in the axes `outer` is in."""
    o, axes = outer
    io, iaxes = inner
    point = tuple(o[j] + sum(io[i] * axes[i][j] for i in range(3)) for j in range(3))
    return point, tuple(tuple(sum(d[i] * axes[i][j] for i in range(3)) for j in range(3)) for d in iaxes)


def _inverse(frame) -> tuple:
    o, axes = frame
    return (tuple(-dot(o, a) for a in axes), tuple(tuple(axes[i][j] for i in range(3)) for j in range(3)))


def stands(assembly, part) -> tuple:
    """`(frame, None)`: where `part` (below `assembly`) stands in `assembly`'s axes, `(origin, (X, Y, Z))`, composed
    from each placement on the way down; or `(None, (node, why))` for the first part on the way whose placement
    cannot be read."""
    out = IDENTITY
    node = part
    while node is not None and node is not assembly:
        local = _local(node)
        if isinstance(local, str):
            return None, (node, local)
        out = _compose(local, out)
        node = vars(node).get("_owner")
    return out, None


def _angle(a, b) -> float:
    """The angle between two unit directions (deg)."""
    return math.degrees(2 * math.asin(min(math.dist(a, b) / 2, 1.0)))


def _num(x: float) -> str:
    return f"{round(x, 6) + 0.0:g}"


def at_text(frame) -> str:
    """The `.at(...)` placing a part at `frame` (origin, axes) in its owner's axes."""
    o, (x, _, z) = frame
    named = next((k for k, d in AXIS_NAMES.items() if math.dist(d, z) < 1e-9), None)
    a0, b0, _ = axis_frame(named if named is not None else z)
    turn = math.degrees(math.atan2(dot(x, b0), dot(x, a0)))
    axis = "" if named == "+z" else f", axis=\"{named}\"" if named else f", axis=({', '.join(_num(c) for c in z)})"
    return f".at({_num(o[0])} * mm, {_num(o[1])} * mm, {_num(o[2])} * mm, turn={_num(turn)} * deg{axis})"


def check(motion, part, want, what: str, source) -> None:
    """Refuse (`linkage-pose`) `part`, a part of `motion` below its frame but not a direct child of it, unless it
    stands at `want` (origin, axes: where `motion` puts it at its build pose, in the frame's axes) within `TOL_MM` and
    `TOL_DEG`: naming it, how far off it stands, and the `.at()` that places it there in its own owner's build()."""
    frame = motion.frame
    owner = vars(part).get("_owner")
    holder = holder_child(frame, part).path
    up, _ = stands(frame, owner)
    fix = "" if up is None else (f": place it in {type(owner).__name__}.build() with self.{vars(part).get('_name')}"
                                 f"{at_text(_compose(_inverse(up), want))}")
    kind = type(motion).__name__
    got, unread = stands(frame, part)
    if got is None:
        at, why = unread
        raise ModelError(f"{what} {part.path} is inside {holder}, and {at.path} is {why}: the {kind} {motion.name} "
                         f"reads where a nested part stands from the .at() placements down to it{fix}",
                         path=part.path, code="linkage-pose", source=source)
    off = math.dist(got[0], want[0])
    turned = max(_angle(a, b) for a, b in zip(got[1], want[1]))
    if off > TOL_MM or turned > TOL_DEG:
        raise ModelError(f"{what} {part.path} is inside {holder}, whose build() places it {off:.6g}mm and "
                         f"{turned:.6g}deg from where the {kind} {motion.name} stands it at {motion.at:g}deg{fix}",
                         path=part.path, code="linkage-pose", source=source)

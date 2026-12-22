"""Placement (spec §3.3): where a sketch, a placed feature or (from Task 7)
a child part is built. Pure Python: this records intent;
`aicad.kernel.feature_apply.placement_frame` computes the frame.

- `.on(ref, offset=(u, v), lift=h, turn=a)`: built in `ref`'s frame (one
  planar face by its nominal frame, a datum, a datum pattern's instance or
  an origin), `offset` along its u and v from its origin, raised `lift`
  along its n, then turned `turn` about its n (right-handed:
  counterclockwise as you face the frame from the n side).
- `.at(x, y, z=0*mm, turn=0*deg)`: `.on(<owner>.origin, offset=(x, y),
  lift=z, turn=turn)`; `.at(pose)` takes one `Pose(u, v, n, turn)`. The owner is not known before assignment, so the
  placement records `ref=None`, "the owner's origin", resolved when the
  feature is evaluated.

The placed thing's own (+x, +y, +z) land on the target frame's (u, v, n).
Nothing placed at all sits on the owner's origin, as `.at(0*mm, 0*mm)`.

Patterns (spec §3.5) place one instance per pose or per target:
- `.at_each(poses)`, after `.on()`/`.at()` or alone: each pose is in the
  placement's ref frame (the owner's origin alone) from the `.on()` point,
  so pose (u, v, n, turn) adds to the offset, lift and turn;
- `.on(pattern)`, where `pattern` is a datum pattern (or a slice of one), a
  feature pattern's set role (`standoffs.top`, expanded to
  `standoffs[i].top` from its count when recorded) or a list of refs: one
  instance on each, numbered in that order from 0."""
import dataclasses
import math
from dataclasses import dataclass
from typing import Self

from aicad.core.graph import FeatureInstance, ModelError, Ref, SelectorRef
from aicad.core.pattern import Pose, poses as _poses
from aicad.core.units import Quantity, deg, mm, require, to_mm, value_text
from aicad.core.xyz import PATTERN, PartPoint, PointError
from aicad.errors import AicadError, caller_source


@dataclass(frozen=True)
class Placement:
    """A recorded placement: `ref` as given (a face `Ref`, a `Datum`, a
    `DatumRef`, an `Origin`; None for the owner's origin), `offset` (u, v)
    and `lift` in mm, `turn` in degrees, and the user's line (`source`).
    A pattern has `poses` (from `.at_each()`) or `targets` (from
    `.on(pattern)`: one frame ref per instance), never both; a pose may be
    an `xyz`, which places its instance as `point` does. `point` is an
    `xyz` given as the offset (L1): a point in the owner's own axes,
    resolved to (u, v) on `ref`'s frame at evaluation and added to `offset`
    (which is then (0, 0), plus any pose's). `axes` (G2b, `.at(..., axis=)`)
    turns the placed thing so its own (x, y, z) lie on `axes` before `turn`
    turns it about its own z; `axis` is the axis as given."""

    ref: object
    offset: tuple[float, float] = (0.0, 0.0)
    lift: float = 0.0
    turn: float = 0.0
    source: str | None = None
    poses: tuple[Pose, ...] | None = None
    targets: tuple | None = None
    point: object = None  # L1: an xyz (aicad.core.xyz.PartPoint), resolved on ref's frame at evaluation
    axis: object = None  # G2b: the axis as given (a name or a direction)
    axes: tuple | None = None  # G2b: axis_frame(axis): the part's own x, y, z in the ref's frame

    @property
    def count(self) -> int | None:
        """The number of instances it places, or None when it is not a
        pattern."""
        if self.poses is not None:
            return len(self.poses)
        if self.targets is not None:
            return len(self.targets)
        return None

    def instances(self) -> list[tuple[int | None, "Placement"]]:
        """`(index, placement)` of each instance, in index order, each a
        placement on one frame: a target's, or a pose added to this
        placement's offset, lift and turn. `[(None, self)]` when this is
        not a pattern."""
        if self.targets is not None:
            return [(i, dataclasses.replace(self, ref=t, targets=None)) for i, t in enumerate(self.targets)]
        if self.poses is not None:
            out = []
            for i, pose in enumerate(self.poses):
                if isinstance(pose, PartPoint):  # L1: resolved on the ref's frame, as `.on(offset=xyz(...))` is
                    out.append((i, dataclasses.replace(self, point=pose, poses=None)))
                    continue
                u, v, n, turn = pose.mm()
                out.append((i, dataclasses.replace(
                    self, offset=(self.offset[0] + u, self.offset[1] + v), lift=self.lift + n, turn=self.turn + turn,
                    poses=None,
                )))
            return out
        return [(None, self)]


AXIS_NAMES = {"+x": (1.0, 0.0, 0.0), "-x": (-1.0, 0.0, 0.0), "+y": (0.0, 1.0, 0.0), "-y": (0.0, -1.0, 0.0),
              "+z": (0.0, 0.0, 1.0), "-z": (0.0, 0.0, -1.0)}


def axis_frame(axis, source: str | None = None) -> tuple[tuple, tuple, tuple]:
    """The part's own x, y and z laid along `axis` (G2b spec §5), in the owner's axes: z the axis (a name `"+x"` ...
    `"-z"`, or a direction (x, y, z)); x the first of +x, +y, +z not parallel to it, made square to it; y = z × x.
    So "+z" is no change, "+y" puts the part's +y down (−z), "+x" its +x along +y. The x so chosen jumps near ±x:
    a direction just off +x takes +x made square to it, which can lie anywhere around the axis (where "+x" itself
    takes +y), so name an axis rather than computing one that may land near it. A NaN, infinite or (nearly) zero
    direction is `bad-feature-args`."""
    if isinstance(axis, str) and axis in AXIS_NAMES:
        n = AXIS_NAMES[axis]
    elif (isinstance(axis, (tuple, list)) and len(axis) == 3
          and all(isinstance(c, (int, float)) and not isinstance(c, bool) for c in axis)):
        big = max(abs(c) for c in axis)  # scaled first, so a large direction does not overflow when squared
        if not all(math.isfinite(c) for c in axis) or big < 1e-12:
            raise ModelError(f"axis direction {value_text(axis)} has no direction: give finite x, y and z, not all "
                             'near zero, e.g. axis=(0, 1, 1), or name one, axis="+y"', code="bad-feature-args",
                             source=source)
        scaled = tuple(c / big for c in axis)
        length = sum(c * c for c in scaled) ** 0.5
        n = tuple(c / length for c in scaled)
    else:
        raise ModelError(f"axis is '+x', '-x', '+y', '-y', '+z', '-z' or a direction (x, y, z), got "
                         f"{value_text(axis)}", code="bad-feature-args", source=source)
    for ref in ((1.0, 0.0, 0.0), (0.0, 1.0, 0.0), (0.0, 0.0, 1.0)):
        d = sum(r * c for r, c in zip(ref, n))
        if abs(d) < 1 - 1e-9:
            u = tuple(r - d * c for r, c in zip(ref, n))
            length = sum(c * c for c in u) ** 0.5
            u = tuple(c / length for c in u)
            break
    v = (n[1] * u[2] - n[2] * u[1], n[2] * u[0] - n[0] * u[2], n[0] * u[1] - n[1] * u[0])
    return u, v, n


def instances(placement: Placement | None) -> list[tuple[int | None, Placement | None]]:
    """`placement.instances()`, or `[(None, None)]` for no placement."""
    return [(None, None)] if placement is None else placement.instances()


def _instances_hint(instances: list[FeatureInstance], what: str, source: str | None) -> ModelError:
    """`bad-feature-args` for pattern instances given where frames are
    needed: an instance is not a face, so name a role (`standoffs[2].top`,
    `[i.top for i in standoffs[1:]]`)."""
    feature = instances[0].feature
    roles = type(feature).ROLES
    role = "top" if "top" in roles else "end" if "end" in feature.role_names() else (roles or ("<role>",))[0]
    if len(instances) == 1:
        example = f"{instances[0]}.{role}"
    else:
        idx = [i.index for i in instances]
        if idx == list(range(idx[0], idx[-1] + 1)) and all(i.feature is feature for i in instances):
            end = "" if idx[-1] + 1 == feature.count else str(idx[-1] + 1)
            example = f"[i.{role} for i in {feature.path}[{idx[0] or ''}:{end}]]"
        else:
            example = f"[i.{role} for i in <the instances>]"
    return ModelError(
        f"{what}() got pattern instances of {feature.path}, which are not faces: name a role, as in {example}",
        code="bad-feature-args", source=source,
    )


def pattern_targets(ref: object, source: str | None = None, what: str = "on") -> tuple | None:
    """The frame refs a pattern `ref` places one instance on, in order: a
    datum pattern's instances, a feature pattern's set role as one ref per
    instance (`standoffs.top` -> `standoffs[i].top`), a list's items (each
    expanded the same way). None for anything else: one frame, or a value
    that `.on()` itself checks."""
    from aicad.core.datums import DatumPattern  # datums imports features, which imports this module

    if isinstance(ref, FeatureInstance):
        raise _instances_hint([ref], what, source)
    if isinstance(ref, DatumPattern):
        return tuple(ref[:])
    if isinstance(ref, list):
        if not ref:
            raise ModelError(f"{what}() of an empty list has nothing to use; give at least one face or frame",
                             code="bad-feature-args", source=source)
        instances = [item for item in ref if isinstance(item, FeatureInstance)]
        if instances:
            raise _instances_hint(instances, what, source)
        return tuple(t for item in ref for t in (pattern_targets(item, source, what) or (item,)))
    if isinstance(ref, Ref) and ref.index is None and ref.source is None:
        n = getattr(ref.node, "pattern_count", None)
        if n is not None:
            if isinstance(ref, SelectorRef):  # each instance keeps the one role the whole pattern selects
                return tuple(dataclasses.replace(ref, index=i, whole=ref) for i in range(n))
            return tuple(dataclasses.replace(ref, index=i) for i in range(n))
    return None


def point_poses_alone(base: Placement | None, poses: tuple, source: str | None) -> None:
    """An `xyz` pose is a point in the owner's own axes, so the placement it follows gives a frame (and any lift
    and turn), never an offset or a point of its own: that is `bad-feature-args`."""
    i, point = next(((i, p) for i, p in enumerate(poses) if isinstance(p, PartPoint)), (None, None))
    if point is None or base is None or (base.point is None and base.offset == (0.0, 0.0)):
        return
    given = base.point if base.point is not None else f"({base.offset[0]:g}, {base.offset[1]:g})mm"
    raise ModelError(
        f"at_each() pose {i} {point}: an xyz pose is a point in the part's own axes, so the placement before it "
        f"takes no offset (it has {given}); give the face alone, as .on(face).at_each([xyz(...), ...])",
        code="bad-feature-args", source=source,
    )


def _offset(offset: object, source: str | None) -> tuple[float, float]:
    if not isinstance(offset, (tuple, list)) or len(offset) != 2:
        raise ModelError(
            f"offset must be (u, v), two lengths like (5*mm, 0*mm), got {value_text(offset)}", code="bad-feature-args",
            source=source,
        )
    return (to_mm(offset[0], "offset u", source), to_mm(offset[1], "offset v", source))


class SelfPlaced:
    """A feature its own inputs place (an Extrude's sketch, a Sweep's spine): `.on()`, `.at()` and `.at_each()` are
    refused, `_place_instead` saying how it is placed."""

    _place_instead: str = ""

    def _misplaced(self, method: str):
        kind = type(self).__name__
        raise ModelError(f"a{'n' if kind[0] in 'AEIOU' else ''} {kind} has no .{method}(): {self._place_instead}",
                         path=self.path, code="bad-feature-args", source=caller_source())

    def on(self, *args, **kwargs):
        """Refused: its own inputs place it."""
        self._misplaced("on")

    def at(self, *args, **kwargs):
        """Refused: its own inputs place it."""
        self._misplaced("at")

    def at_each(self, *args, **kwargs):
        """Refused: its own inputs place it, or a pattern of a part holding it."""
        self._misplaced("at_each")


class Placeable:
    """`.on()`, `.at()` and `.at_each()` for anything placed in a frame. A
    subclass implements `_set_placement(p, again=False)`: a feature records
    it and returns itself; a `Sketch`, a value, returns a placed copy.
    `again=True` is `.at_each()` adding poses to the placement it has.
    `placement` is the placement it has (None: none yet)."""

    placement: Placement | None = None

    def _not_after_poses(self, method: str, source: str | None) -> None:
        current = self.placement
        if current is not None and current.poses is not None:
            raise ModelError(
                f".{method}() after .at_each(): place it first, then add the poses, as in "
                ".on(face).at_each(poses)",
                code="bad-feature-args", source=source,
            )

    def on(
        self, ref: object, offset: tuple[Quantity, Quantity] = (0 * mm, 0 * mm), lift: Quantity = 0 * mm,
        turn: Quantity = 0 * deg,
    ) -> Self:
        source = caller_source()
        self._not_after_poses("on", source)
        targets = pattern_targets(ref, source)
        point = offset if isinstance(offset, PartPoint) else None
        if point is not None and targets is not None:
            raise PointError(PATTERN.format(point=point, ref=ref), source=source)
        placement = Placement(
            ref, (0.0, 0.0) if point is not None else _offset(offset, source), to_mm(lift, "lift", source),
            require(turn, "angle", "turn", source).value, source, targets=targets, point=point,
        )
        return self._set_placement(placement)

    def at(self, x, y=None, z=None, turn=None, *, axis=None) -> Self:
        """`.on(<owner>.origin, offset=(x, y), lift=z, turn=turn)`; or
        `.at(pose)` with one `Pose` (its u, v, n and turn), as `Part.at`
        takes (main spec §3.3, G1). A Pose with anything more, or x without
        y, is `bad-feature-args`. `axis=` (G2b: `"+x"` ... `"-z"` or a
        direction (x, y, z)) lays its own +z along that axis (`axis_frame`),
        `turn` then turning it about the axis."""
        source = caller_source()
        axes = None if axis is None else axis_frame(axis, source)
        if isinstance(x, Pose):
            if (y, z, turn) != (None, None, None):
                raise ModelError(".at(pose) takes one Pose (its u, v, n and turn), nothing more",
                                 code="bad-feature-args", source=source)
            x, y, z, turn = x.u, x.v, x.n, x.turn
        elif y is None:
            raise ModelError(".at() needs x and y (lengths), or one Pose like Pose(10*mm, 0*mm, turn=90*deg)",
                             code="bad-feature-args", source=source)
        z = 0 * mm if z is None else z
        turn = 0 * deg if turn is None else turn
        self._not_after_poses("at", source)
        placement = Placement(
            None, (to_mm(x, "at x", source), to_mm(y, "at y", source)), to_mm(z, "at z", source),
            require(turn, "angle", "turn", source).value, source, axis=axis, axes=axes,
        )
        return self._set_placement(placement)

    def at_each(self, poses: list) -> Self:
        """One instance per pose (spec §3.5): `(u, v)`, `(u, v, n)` or
        `Pose(u, v, n, turn)`, or an `xyz` point in the owner's own axes
        (L1: resolved as `.on(face, offset=xyz(...))` is), relative to the placement so far (after
        `.on(ref)`, in `ref`'s frame from the `.on()` point; alone, in the
        owner's origin frame). It makes this a pattern, indexed in list
        order from 0."""
        source = caller_source()
        got = tuple(_poses(poses, "at_each", source))
        current = self.placement
        if current is not None and current.poses is not None:
            raise ModelError(f"at_each() is already given (at {current.source}); give all the poses in one call",
                             code="bad-feature-args", source=source)
        if current is not None and current.targets is not None:
            raise ModelError(
                ".on() of a pattern already places one instance on each of its elements; at_each() cannot follow "
                "it (use .on(one frame).at_each(poses))",
                code="bad-feature-args", source=source,
            )
        point_poses_alone(current, got, source)
        base = current if current is not None else Placement(None, source=source)
        return self._set_placement(dataclasses.replace(base, poses=got), again=True)

    def _set_placement(self, p: Placement, again: bool = False) -> Self:
        raise AicadError(f"{type(self).__name__} does not define _set_placement()")  # an aicad bug

"""A part's placement (`Part`'s, split out of `aicad.core.part`): `at`, `on`, `at_each` and the checks of where a part
is put.

Pure Python: never imports OCP or `aicad.kernel`."""
import dataclasses
from typing import TYPE_CHECKING

from aicad.core.graph import EncapsulationError, ModelError, Ref
from aicad.core.pattern import Pose
from aicad.core.pattern import poses as _poses
from aicad.core.placement import (
    Placement,
    _offset,
    axis_frame,
    pattern_targets,
    point_poses_alone,
)
from aicad.core.units import Quantity, deg, mm, require, to_mm
from aicad.core.xyz import PATTERN, PartPoint, PointError
from aicad.errors import caller_source

if TYPE_CHECKING:
    from aicad.core.part import Part, PartPattern


class PartPlacement:
    @property
    def origin(self):
        """This part's origin datum (`aicad.core.datums.Origin`): the
        identity frame in its own coordinates, path `<part>.origin`. Made
        once, lazily; never in `features`, and `origin` is a reserved name."""
        origin = self.__dict__.get("_origin")
        if origin is None:
            from aicad.core.datums import Origin  # datums imports this module

            origin = Origin.of(self)
            object.__setattr__(self, "_origin", origin)
        return origin

    def at(self, x, y=None, z=None, turn=None, *, axis=None) -> "Part":
        """Place this child with its origin at (x, y, z) in its owner's
        origin frame, turned `turn` about +z: `.on(<owner>.origin,
        offset=(x, y), lift=z, turn=turn)`; or `.at(pose)` with one `Pose`
        (its u, v, n and turn: `.at(mesh.pose_b())`, G1). `axis=` (G2b:
        `"+x"` ... `"-z"` or a direction (x, y, z)) lays its own +z along
        that axis (`axis_frame`), `turn` then turning it about the axis.
        Returns the part, so `self.right = Bracket().at(600*mm, 0*mm, 0*mm)`
        reads as one line."""
        source = caller_source()
        axes = None if axis is None else axis_frame(axis, source)
        if isinstance(x, Pose):
            if (y, z, turn) != (None, None, None):
                raise ModelError(f"{self.path}.at(pose) takes one Pose (its u, v, n and turn), nothing more",
                                 code="bad-feature-args", source=source)
            x, y, z, turn = x.u, x.v, x.n, x.turn
        elif y is None:
            raise ModelError(f"{self.path}.at() needs x and y (lengths), or one Pose like "
                             f"Pose(10*mm, 0*mm, turn=90*deg)", code="bad-feature-args", source=source)
        z = 0 * mm if z is None else z
        turn = 0 * deg if turn is None else turn
        placement = Placement(
            None, (to_mm(x, "at x", source), to_mm(y, "at y", source)), to_mm(z, "at z", source),
            require(turn, "angle", "turn", source).value, source, axis=axis, axes=axes,
        )
        return self._place(placement, ".at()")

    def on(
        self, ref: object, offset: tuple[Quantity, Quantity] = (0 * mm, 0 * mm), lift: Quantity = 0 * mm,
        turn: Quantity = 0 * deg,
    ) -> "Part":
        """Place this child with its origin frame on `ref`'s frame,
        co-directed (its +x, +y, +z on the frame's u, v, n), moved `offset`
        along u and v and `lift` along n, then turned `turn` about n. `ref`
        is the owner's origin or one of its datums, or a direct child's port
        (spec §3.3). Returns the part."""

        source = caller_source()
        if ref is None:
            raise ModelError(
                f"{self.path}.on() needs a frame (a datum, the owner's origin or a child's port), or a pattern of "
                "them, got None", code="bad-feature-args", source=source,
            )
        targets = pattern_targets(list(ref) if isinstance(ref, tuple) else ref, source)
        point = offset if isinstance(offset, PartPoint) else None
        if point is not None and targets is not None:
            raise PointError(PATTERN.format(point=point, ref=ref), source=source)
        placement = Placement(
            ref, (0.0, 0.0) if point is not None else _offset(offset, source), to_mm(lift, "lift", source),
            require(turn, "angle", "turn", source).value, source, targets=targets, point=point,
        )
        if targets is not None:
            return self._pattern_of(placement, ".on()")
        return self._place(placement, ".on()")

    def at_each(self, poses: list) -> "PartPattern":
        """A pattern of this part (spec §3.5): one instance per pose, `(u,
        v)`, `(u, v, n)`, `Pose(u, v, n, turn)` or an `xyz` in the owner's axes, in the owner's origin
        frame, or after `.on(ref)` in `ref`'s frame from the `.on()` point.
        Assigning it (`self.posts = Post().at_each(poses)`) adds instances
        `posts[0]` ... `posts[n-1]`, copies of this part (its prototype)."""
        source = caller_source()
        got = tuple(_poses(poses, "at_each", source))
        point_poses_alone(self.__dict__.get("_placement"), got, source)
        base = self.__dict__.get("_placement") or Placement(None, source=source)
        return self._pattern_of(dataclasses.replace(base, poses=got, source=source), ".at_each()")

    def _pattern_of(self, placement: Placement, how: str) -> "PartPattern":
        if _part._recording.get() is self:
            raise ModelError(
                f"{self.path} cannot place itself: its parent places it (.at()/.on() in the parent's build())",
                path=self.path, code="bad-joint", source=placement.source,
            )
        if self._owner is not None:
            raise ModelError(
                f"{self.path} is already assigned, so it cannot become a pattern; make the pattern from a new part, "
                f"as in self.<name> = {type(self).__name__}(...){how.removesuffix('()')}(...)",
                path=self.path, code="bad-feature-args", source=placement.source,
            )
        placed = self.__dict__.get("_placed_by")
        if how == ".on()" and placed is not None:
            raise ModelError(f"{self.path} is already placed (by {placed[0]} at {placed[1]})", path=self.path,
                             code="bad-joint", source=placement.source)
        return _part.PartPattern(self, placement, how)

    def _place(self, placement, how: str) -> "Part":
        if _part._recording.get() is self:
            raise ModelError(
                f"{self.path} cannot place itself: its parent places it (.at()/.on() in the parent's build())",
                path=self.path, code="bad-joint", source=placement.source,
            )
        placed = self.__dict__.get("_placed_by")
        if placed is not None:
            if self._owner is None:
                # Not assigned yet (`Brk().at(...).at(...)`): reported at assignment, under its path.
                object.__setattr__(self, "_placed_twice", (placed, placement.source))
                return self
            raise ModelError(f"{self.path} is already placed (by {placed[0]} at {placed[1]})", path=self.path,
                             code="bad-joint", source=placement.source)
        owner = self._owner
        if owner is not None:
            if owner._recorded and _part._recording.get() is not owner:
                raise ModelError(
                    f"cannot place {self.path} after {owner.path} was recorded; place it in {owner.path}'s build()",
                    path=self.path, code="frozen-part", source=placement.source,
                )
            jointed = next((j for j in owner._joints if _part.moved_child(owner, j.moving) is self), None)
            if jointed is not None:
                raise ModelError(f"{self.path} is already placed (by {jointed._how} at {jointed._source})",
                                 path=self.path, code="bad-joint", source=placement.source)
        object.__setattr__(self, "_placement", placement)
        object.__setattr__(self, "_placed_by", (how, placement.source))
        if owner is not None:
            owner._check_placement(self)
        return self

    def _check_placement(self, child: "Part") -> None:
        """`child`'s `.on()` target must be a frame this part may use: its
        own origin, datum or face, its own port, or a direct child's port
        (not `child`'s own). A child's face, datum or origin, or anything
        deeper, is `encapsulation` (spec §3.2)."""
        from aicad.core.datums import Datum, DatumRef, Origin, _shown
        from aicad.core.part_joints import _param_note

        placement = child._placement
        ref, source = placement.ref, placement.source
        what = f"{child.path} is placed on {ref}"
        if ref is None:
            return
        if isinstance(ref, _part.Port):
            if ref.owner is not self and ref.owner._owner is None:
                raise ModelError(
                    f"{what}: {ref.owner.path} is not assigned yet; assign it to self.<name> before placing on its "
                    "ports", path=child.path, code="unassigned-feature", source=source,
                )
            if ref.owner is not self and ref.owner._owner is not self:
                raise EncapsulationError(
                    f"{what}, which is internal to {ref.owner.path}; only a port of a direct child of {self.path} "
                    "can place a child", path=child.path, source=source,
                )
            if _part.moved_child(self, ref) is child:
                raise ModelError(f"cannot place {child.path} on its own port {ref}", path=child.path,
                                 code="bad-joint", source=source)
            return
        if isinstance(ref, (Datum, DatumRef)):
            datum = ref.datum if isinstance(ref, DatumRef) else ref
            owner = datum._owner
            if owner is None and datum is ref and _part._recording.get() is self:
                # a frame made inline to place the child (`P().on(Datum.frame(at=...))`) is this part's, named for
                # the child: `<child>_frame`
                name, n = f"{child._name}_frame", 2
                while name in self.__dict__ or name in self._param_specs:
                    name, n = f"{child._name}_frame{n}", n + 1
                setattr(self, name, datum)
                owner = datum._owner
            if owner is None:
                raise ModelError(f"{what}: assign that datum to self.<name> first", path=child.path,
                                 code="unassigned-feature", source=source)
            if owner is not self:
                if isinstance(datum, Origin) and owner._owner is self \
                        and (port := part_class._origin_port(owner)) is not None:
                    # `self.b.on(self.a.origin)`: the port `a` declared on its origin
                    object.__setattr__(child, "_placement", dataclasses.replace(placement, ref=port))
                    return self._check_placement(child)
                if isinstance(datum, Origin):
                    why = (f"a parent places a child by that child's own origin, and uses another part's frames "
                           f"only through its ports: use a port of {owner.path}, or declare "
                           f"self.port(\"origin\", self.origin) in {type(owner).__name__}")
                else:
                    ports = ", ".join(owner.ports) or "none"
                    why = f"use one of its ports ({ports})"
                raise EncapsulationError(f"{what}, which is internal to {owner.path}; {why}", path=child.path,
                                         source=source)
            return
        from aicad.core.boolean import MeetingFrame  # boolean imports this module

        if isinstance(ref, MeetingFrame):  # a meeting's edge frame (round 2 revisions: wood.butt_hinge)
            if ref.meeting._assembly is not self:
                raise EncapsulationError(f"{what}, a meeting of {ref.meeting._assembly.path}; only a meeting of "
                                         f"{self.path} can place its child", path=child.path, source=source)
            return
        if getattr(ref, "_aicad_clip_frame", False):  # W2: a clip's place on its host's face (aicad.cables.clips)
            host = ref.clip.host
            if host._owner is not self:
                raise EncapsulationError(f"{what}: its host {host.path} is not a direct child of {self.path}: declare "
                                         f"the clip in {type(host._owner).__name__}'s build()", path=child.path,
                                         source=source)
            return
        if isinstance(ref, Ref):
            owner = ref.node._owner
            if owner is self:
                return
            if owner is None:
                raise ModelError(f"{what}: assign that feature to self.<name> first", path=child.path,
                                 code="unassigned-feature", source=source)
            ports = ", ".join(owner.ports) or "none"
            raise EncapsulationError(f"{what}, which is internal to {owner.path}; use one of its ports ({ports})",
                                     path=child.path, source=source)
        raise ModelError(
            f"{child.path}.on() needs a datum, the owner's origin or a child's port like self.left.shelf, "
            f"got {_shown(ref)}{_param_note(self, ref)}", path=child.path, code="bad-feature-args", source=source,
        )


import aicad.core.part as _part  # noqa: E402  (last: the Part module imports this one while it loads)
from aicad.core import part_class  # noqa: E402  (beside it)

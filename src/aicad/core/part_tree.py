"""A part's tree (`Part`'s, split out of `aicad.core.part`): how assigning a child, a list of them or a kit's joint adds
it under the part, and `add` and `facing`.

Pure Python: never imports OCP or `aicad.kernel`."""
from typing import TYPE_CHECKING

from aicad.core.graph import (
    MEASURE_NAMES,
    PART_ATTRIBUTES,
    EncapsulationError,
    Feature,
    ModelError,
    Node,
    Ref,
    reserved_name_error,
)
from aicad.core.units import value_text
from aicad.core.xyz import PartPoint
from aicad.errors import ADDRESSING, caller_source

if TYPE_CHECKING:
    from aicad.core.part import PartPattern, Port


class PartTree:
    def _check_name(self, name: str, new: str, source: str | None, ref: object = None) -> None:
        """Whether `name` is free for `new` ("port", "feature", "part", "list", "kit call"): the one rule of an
        assignment, `add()`, `port()` and `drill()`. A part's params, features, datums, children and ports share one
        namespace, so `self.<name>` and a dotted path name one thing, and aicad's own names are not in it. A port of
        `ref` under the name `ref` has already (a child's, the origin's) still names one thing."""
        own = ref is not None and self.__dict__.get(f"_{name}") is ref  # self.port("origin", self.origin)
        if not own and (name in self._reserved or name in MEASURE_NAMES or name in PART_ATTRIBUTES):
            raise reserved_name_error(self.path, name, source)
        held = self.__dict__.get(name)
        kinds = f"{new}s"
        if name in self._param_specs:
            text = (f"'{name}' is already a parameter; ports and parameters share one namespace (self.{name}, the path "
                    f"{self.path}.{name} and -o {name}= all name the parameter), pick another port name, like "
                    f"'{name}_port' (a motion's port is often named for the motion: 'folding' beside a 'fold' angle)"
                    if new == "port" else
                    f"'{name}' is already a parameter ({self._param_text(name)}); parameters, features, datums and "
                    f"child parts share one namespace: name the parameter for what it holds ({name}_diameter, "
                    f"{name}_count) or the feature for what it is")
        elif name in self._ports:
            text = (f"port '{name}' is already defined" if new == "port" else
                    f"'{name}' is already a port; {kinds} and ports share one namespace, pick another {new} name")
        elif new == "port" and isinstance(held, (Feature, _part.Part, _part.PartPattern)) and held is not ref:
            what, kind = ("a feature", "features") if isinstance(held, Feature) else ("a child part", "parts")
            text = f"'{name}' is already {what}; ports and {kind} share one namespace, pick another port name"
        elif new != "port" and name in self.__dict__:
            text = f"'{name}' is already defined in {self.path}"
        else:
            return
        raise _part.DuplicateNameError(text, path=self.path, source=source)

    def _check_not_method(self, name: str, new: str, source: str | None) -> None:
        """Refuse a port or drilled holes named for a method the part's class defines, which `self.<name>` would
        read in its place (the orrery probe: `self.arm.relay`)."""
        method = part_class._method_of(type(self), name)
        if method is not None:
            raise _part.DuplicateNameError(
                f"'{name}' is already a method of {method.__name__}; {new}s and methods share one namespace "
                f"(self.{name} reads the method): rename the method (make_{name}) or pick another {new} name",
                path=self.path, source=source)

    def _frozen_error(self, name: str, value) -> ModelError:
        used_at = self.__dict__.get("_recorded_at")
        used = f" (it was used at {used_at})" if used_at else ""
        if name in self._param_specs:
            hint = f"set it when constructing, e.g. {type(self).__name__}({name}={part_class._example(value)})"
        else:
            hint = f"set it before anything uses {self.path}"
        return ModelError(
            f"cannot change {name} after {self.path} was recorded{used}; {hint}",
            path=self.path, code="frozen-part", source=caller_source(),
        )

    def _check_timeline(self) -> None:
        """Re-check every feature's inputs once `build()` is done: `.on()` or
        `.through()` may have been called after assignment, bypassing the
        check in `__setattr__`. Required inputs must be set, and inputs must
        come earlier in the timeline."""
        position = {id(f): i for i, f in enumerate(self._features)}
        for i, feature in enumerate(self._features):
            feature.check_complete()
            for ref in feature.inputs():
                self._check_local(ref, f"{feature.path} uses", feature._source)
                if isinstance(ref, _part.Port):
                    continue  # a child's port (an assembly datum): placed before the datum is evaluated
                if ref.node is self.__dict__.get("_origin"):
                    continue  # the part's own origin precedes every feature
                if position.get(id(ref.node), i) >= i:
                    raise ModelError(
                        f"{feature.path} uses {ref}, which is not earlier in the timeline", code="timeline-order",
                        source=feature._source,
                    )

    def _assign_list(self, name: str, items) -> None:
        """`self.studs = [Stud(...).at(...) for x in xs]` (step-by-step spec §2 C): each new part registered as
        `studs[0]`, `studs[1]` ..., each with its own class and params (a pattern's instances share one), and each
        kit call as `jb[0]` ..., its nodes `jb[0]_<role>`; `self.studs` is then the list of them. Only an Assembly
        holds parts and kit calls, as one at a time."""
        source = caller_source()
        self._check_name(name, "list", source)
        for i, item in enumerate(items):
            if part_class._is_kit_joint(item):
                self._assign_kit(f"{name}[{i}]", item)  # its nodes `<name>[i]_<role>`, as `<name>_<role>` alone
            else:
                object.__setattr__(item, "_listed", True)
                setattr(self, f"{name}[{i}]", item)
        object.__setattr__(self, name, part_class.NodeList(items))

    def _assign_kit(self, name: str, joint) -> None:
        """`self.fl = wood.finger_joint(...)` (spec M2d §2): register each
        node the kit call made as `self.<name>_<role>` (`fl_meeting`,
        `fl_front`, `fl_left`), as if written out, mark each with the call,
        and record the call once (`_kit_calls`). Only an Assembly joins
        parts."""
        source = caller_source()
        if not isinstance(self, _part.Assembly):
            raise ModelError(
                f"{joint.call} joins parts, so it belongs in an Assembly's build(); {self.path} is a Part",
                path=f"{self.path}.{name}", code="bad-feature-args", source=source,
            )
        self._check_name(name, "kit call", source)
        if joint.kit is not None:
            raise _part.DuplicateNameError(f"already assigned as '{joint.kit.path}'", path=f"{self.path}.{name}",
                                     source=source)
        from aicad.core.boolean import KitCall  # boolean imports this module

        call = KitCall(joint.call, joint.reason, joint.source, dict(joint.args), name=name,
                       path=f"{self.path}.{name}")
        for role, node in joint.nodes.items():
            if not isinstance(node, Node) and callable(node):  # deferred: made now, after the nodes before it
                node = node()
            object.__setattr__(node, "_kit", call)
            setattr(self, f"{name}_{role}", node)
            call.made.append(f"{name}_{role}")
        object.__setattr__(joint, "kit", call)
        self._kit_calls.append(call)
        object.__setattr__(self, name, joint)
        for rider, host in getattr(joint, "rides", ()):  # a kit's parts that ride on each other (a tie's two legs)
            self._rides.append((self.__dict__[f"{name}_{rider}"], self.__dict__[f"{name}_{host}"], joint.source))
        for x, y, kind in joint.relations:  # W1: a kit's parts related by design (a peg in its tenon)
            self._relate_kit(name, joint, x, y, kind)

    def _relate_kit(self, name: str, joint, x: object, y: object, kind: str) -> None:
        """`relate()` two parts a kit call made or joined (`KitJoint.relations`: an end a role of its nodes, or a
        part), as written at the call's line."""
        from aicad.core.part_joints import relate  # part_joints imports this module

        relate(*(self.__dict__[f"{name}_{e}"] if isinstance(e, str) else e for e in (x, y)), kind)
        got = self._relations[-1]
        object.__setattr__(got, "_source", joint.source)
        object.__setattr__(got, "_how", joint.call)

    def _add_instances(self, pattern: "PartPattern") -> None:
        """Register one child per instance of `pattern` (just assigned):
        `<name>[i]`, a fresh copy of the prototype placed by placement i,
        overrides applied as to any child (a whole-pattern key applies to
        every instance)."""
        twice = pattern.prototype.__dict__.get("_placed_twice")
        if twice is not None:
            (how, first), second = twice
            raise ModelError(f"{pattern.path} is already placed (by {how} at {first})", path=pattern.path,
                             code="bad-joint", source=second)
        overrides = _part._overrides.get()
        for i, placement in pattern.placement.instances():
            instance = _part._copy_of(pattern.prototype)
            object.__setattr__(instance, "_name", f"{pattern._name}[{i}]")
            object.__setattr__(instance, "_owner", self)
            object.__setattr__(instance, "_pattern", (pattern, i))
            object.__setattr__(instance, "_placement", placement)
            object.__setattr__(instance, "_placed_by", (pattern._how, placement.source))
            if placement.ref is not None:
                self._check_placement(instance)
            self._children[instance._name] = instance
            pattern.instances.append(instance)
            if overrides is not None:
                overrides.apply(instance)

    def _check_local(self, ref: Ref, what: str, source: str | None) -> None:
        if isinstance(ref, _part.Port):  # only an Assembly's datum takes one (`datums.frame_refs`)
            if ref.owner is not self and ref.owner._owner is not self:
                raise EncapsulationError(
                    f"{what} {ref}, which is internal to {ref.owner.path}; use a port of a direct child", source=source
                )
            return
        owner = ref.node._owner
        if owner is None:
            from aicad.core.datums import Datum

            if isinstance(ref.node, Datum):
                raise ModelError(
                    f"{what} a datum made inline, never assigned: assign it first, as in self.level = "
                    "Datum.offset(self.origin, 5*mm), then .on(self.level); for several (a loop), "
                    "self.levels = Datum.offsets(self.origin, [5*mm, 10*mm]), then .on(self.levels[i])",
                    code="unassigned-feature", source=source)
            raise ModelError(
                f"{what} {ref}: assign that feature to self.<name> first", code="unassigned-feature", source=source
            )
        if owner is not self:
            port = (next((p for p in owner._ports.values() if isinstance(p.ref, Ref) and p.ref.tag == ref.tag),
                         None) if isinstance(ref, Ref) else None)
            if port is not None and owner._owner is self:
                # `self.child.port.ref`: the face of a child's port; features
                # never use a child's faces, and `.ref` is no way around that.
                raise EncapsulationError(
                    f"{what} {ref}, the face of port {port} of the child part {owner.path}; a feature can only use "
                    f"{self.path}'s own faces: place {owner.path} with joint() instead" + ADDRESSING,
                    source=source,
                )
            ports = ", ".join(owner.ports)
            raise EncapsulationError(
                f"{what} {ref}, which is internal to {owner.path}; use one of its ports ({ports or 'none'})"
                + ADDRESSING,
                source=source,
            )

    def add(self, name: str, node):
        """Assign `node` (a feature, datum, part, part pattern or kit call) to
        `self.<name>` and return it: the loop idiom for features that differ
        in size, one per key (friction 35):

            for i, size in enumerate(self.SIZES):
                self.add(f"pocket_{i}", Extrude(Sketch.polygon(6, across_flats=size).at(x, 0*mm), depth, cut=True))

        A list of new parts and kit calls is named as `self.<name> = [...]`
        would name it (`<name>[0]` ...: step-by-step spec §2 C) and returned
        as the list left at `self.<name>`; an empty one records nothing.
        The name is checked as an assignment is: a Python identifier, not
        private (`_`), not reserved, not already taken."""
        source = caller_source()
        if not isinstance(name, str) or not name.isidentifier() or name.startswith("_"):
            raise ModelError(f"{self.path}.add: the name must be a public Python identifier (as in self.<name>), "
                             f"got {value_text(name)}", path=self.path, code="bad-feature-args", source=source)
        if isinstance(node, (list, tuple)) and not node:  # a list that came out empty: nothing to register
            self._assign_list(name, node)
            return self.__dict__[name]
        if not isinstance(node, (Feature, _part.Part, _part.PartPattern)) and not part_class._is_kit_joint(node) \
                and not (isinstance(node, (list, tuple)) and _part._listed_nodes(node)):
            raise ModelError(f"{self.path}.add({value_text(name)}, ...) takes a feature, datum, part, part pattern, kit "
                             f"call or a list of new parts and kit calls, got {type(node).__name__}", path=self.path,
                             code="bad-feature-args", source=source)
        setattr(self, name, node)
        return self.__dict__[name]

    def facing(self, direction: "str | tuple", *, at: object = None) -> "Port":
        """This part's outer face by its outward normal, as a port its assembly attaches to with no port declared
        (step-by-step spec §2 A): of its planar faces facing `direction` (`"+z"`, in its own axes), the outermost
        along it; with `at=xyz(...)`, the outermost under that point. Its frame is the face's nominal frame (a
        Box's top: its centre), else its centroid frame. Only its assembly uses it: `attach(self.rail.facing("-z"),
        to=self.base.facing("+z"), at=xyz(x=-120*mm))`; in its own build() a part names its faces by feature."""
        from aicad.core.directions import direction as unit

        source = caller_source()
        if _part._recording.get() is self:
            raise ModelError(f"{self.path}.facing() is how an assembly names a child's outer face; in its own build() "
                             f"name the face by its feature (self.plate.top, self.plate.face(\"+z\"))",
                             path=self.path, code="bad-feature-args", source=source)
        if at is not None and not isinstance(at, PartPoint):
            raise ModelError(f"{self.path}.facing() at= is a point in its own axes, xyz(x=..., y=...), got "
                             f"{value_text(at)}", path=self.path, code="bad-feature-args", source=source)
        n = unit(direction, f"{self.path}.facing() direction", source)
        facing = part_class.Facing(self, n, at, source)
        return _part.Port(self, str(facing), facing, kind="face")


import aicad.core.part as _part  # noqa: E402  (last: the Part module imports this one while it loads)
from aicad.core import part_class  # noqa: E402  (beside it)

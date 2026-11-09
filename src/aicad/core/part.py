"""`Part`: the one modelling concept (like torch's nn.Module). Parameters are
annotated class attributes; features and child parts are registered by
assigning them to `self.<name>` inside `build()`, in timeline order."""
import dataclasses
import difflib
import inspect
import re
import sys
import types
from collections.abc import Callable
from contextvars import ContextVar
from dataclasses import dataclass
from typing import TYPE_CHECKING

from aicad.core.graph import (
    MEASURE_NAMES, PART_ATTRIBUTES, PART_METHODS, PLACEMENT_NAMES, EncapsulationError, Feature, FeatureInstance,
    ModelError, Node, Ref, _made, note_made, reserved_name_error,
)
from aicad.core.pins import PinError, check_pins
from aicad.core.power import Power, PowerError
from aicad.core.pattern import PatternMixin, Pose, poses as _poses
from aicad.core.placement import Placement, _offset, axis_frame, pattern_targets, point_poses_alone
from aicad.core.units import PARAM_NAMES, QUANTITY_PARAMS, Angle, Length, Quantity, deg, mm, require, to_mm, value_text
from aicad.core.xyz import PATTERN, PartPoint, PointError
from aicad.diagnostics import ADVISORY, ALLOWABLE, SCOPABLE, STOPPING, WARNING, Diagnostic
from aicad.errors import _PACKAGE, ADDRESSING, UnknownRoleError, caller_source, kit_recording
from aicad.profile import active_profile, recording_reads

if TYPE_CHECKING:
    from aicad.cards import Role, Spec


class ParamError(ModelError):
    code = "unknown-param"


class DuplicateNameError(ModelError):
    code = "duplicate-name"


_recording: ContextVar["Part | None"] = ContextVar("recording", default=None)

# The overrides of the running `aicad.build()` (see `aicad.project`): an
# object with `apply(child)`, called when a child part is registered on its
# parent, before the child records. None outside a build with overrides.
_overrides: ContextVar[object | None] = ContextVar("overrides", default=None)


# A progress hook (or None): `on_stage(stage, part)` is called as `part`
# starts to record (`"record"`, once per part: not again when a nested
# record returns to its parent), as the tree is linted (`"lint"`, the root), before each
# part's `checks()` (`"checks"`) and before its `follows()` records' card rules
# (`"cards"`, M2e). With `aicad.kernel.evaluate`'s `on_part` and `on_feature`
# (the `"evaluate"` stage), the build worker reports them so
# a crash or timeout can say what was running (spec §5.6).
on_stage: ContextVar[Callable[[str, "Part"], None] | None] = ContextVar("on_stage", default=None)


def _stage(stage: str, part: "Part") -> None:
    hook = on_stage.get()
    if hook is not None:
        hook(stage, part)


@dataclass(frozen=True, eq=False)
class Port:
    """A named interface a part exposes to its parent (spec §3.2): a frame.
    `ref` is a face ref (`kind` `"face"`: the face's nominal frame), a datum
    or origin (`"datum"`), a `Datum.frame` (`"frame"`), or a `Holes`
    feature (`"pattern"`, a hole-pattern port, spec §3.6: its frame at the
    centroid of the hole centres, with the centres as points; `face`, when
    set, is the parallel face the port sits on instead of the drilled
    plane). A forwarded port (`via` set) re-exposes a direct child's own
    port under a new name; `ref`, `kind` and `face` are copied from that
    child port, so resolution never has to know forwarding happened.
    `hardware` optionally names a catalog item (e.g. a `Bolt`) this port
    joins with. `load` (M2d) is the direction of the force the mating part
    puts on this part, a unit vector in the axes of the part whose face or
    frame the port is on (for a forwarded port, the child's), or None. `power` (W3) is the port's electrical role,
    an `aicad.Power` (what it supplies, takes or signals), or None. `pins` (W5 §1) its terminals, a tuple of
    `aicad.Pin` in the part's order, `()` where it declares none (`aicad.core.pins.pins_of` derives them from
    `power`); `isolated` a port whose `-` is not its part's common (an isolated output, an opto input); `common`
    False a port whose `-` is not its part's 0V at all (a low-side switched output: its M- is the MOSFET's drain)."""

    owner: "Part"
    name: str
    ref: object
    via: "Port | None" = None
    hardware: object | None = None
    kind: str = "face"
    face: Ref | None = None
    load: tuple[float, float, float] | None = None
    own_load: bool = False  # a forwarding port that gave `load=` itself, in its assembly's axes
    power: Power | None = None  # W3: the port's electrical role (`aicad.Power`), forwarded like `hardware`
    pins: tuple = ()  # W5: its terminals (`aicad.Pin`), a forwarded port's always its child's
    isolated: bool = False  # W5: its `-` pins are not its part's internal common
    common: bool = True  # W5 fix 3: False, its `-` is switched (a low-side output's M-), not its part's 0V

    def __post_init__(self):
        object.__setattr__(self, "_source", caller_source())

    def __str__(self) -> str:
        return f"{self.owner.path}.{self.name}"

    def __getattr__(self, name: str):
        # A1: an export stands for what it exports: a part port's part (`self.x.pen.bore`), a motion port's motion
        # (`self.x.travel.to(105*mm)`). Only reached for a missing attribute.
        if name.startswith("_") or self.__dict__.get("kind") not in ("part", "motion"):
            raise AttributeError(name)  # builtin-ok: the attribute protocol (copy, pickle, hasattr) expects it
        return getattr(export_target(self), name)

    def __getitem__(self, i):
        # A1: a pattern's export indexed (`self.bank.posts[1]`) is that instance, forwarded through this port
        target = export_target(self)
        if not isinstance(target, PartPattern):
            raise ModelError(f"port {self} is a {self.kind} port, not a part pattern's export: only a pattern's export "
                             f"takes an index", path=str(self), code="bad-port", source=caller_source())
        instance = target[i]
        return Export(self.owner, f"{self.name}[{instance._pattern[1]}]", instance, via=self, kind="part")

    __iter__ = None  # indexing is a pattern export's; a port is never iterated


# A Port's own fields: an export's target may have a port, feature, child or param of one of these names (a NEMA's
# `face`), which the field would otherwise shadow (batch 10, fuzz B4).
_PORT_FIELDS = frozenset(f.name for f in dataclasses.fields(Port))


class Export(Port):
    """A part or motion port (A1 spec §2), as `self.port("plate", self.sheet)` makes it. It stands for what it
    exports: the user's code reads the exported part's own members through it, a `face` port, a `load` param or a
    child named `name` included (batch 10, fuzz B4: `self.bed.plate.face` is the sheet's port `face`, as
    `self.bed.plate.top` is its `top`). aicad's own code, which handles the export as a port, reads the port's
    fields: the caller decides, as `caller_source` tells the user's line from aicad's."""

    def __getattribute__(self, name: str):
        if name in _PORT_FIELDS and not sys._getframe(1).f_code.co_filename.startswith((_PACKAGE, "<")):
            target = object.__getattribute__(self, "ref")
            if isinstance(target, Part):
                target.record()
                if name in target._ports or name in vars(target):
                    return getattr(target, name)
        return object.__getattribute__(self, name)


# How a joint message names a kind of joint end (spec §3.6).
_KIND_NOUN = {"pattern": "a hole pattern", "face": "a face", "datum": "a datum", "frame": "a frame",
              "part": "a part port", "motion": "a motion port"}


def port_origin(port: Port) -> Port:
    """The port a forwarded port re-exposes, followed down to the one declared on its own part (A1)."""
    while port.via is not None:
        port = port.via
    return port


def export_target(value: object) -> object:
    """What an export stands for (A1 spec §2): a part port's part, part pattern or pattern instance, a motion port's
    motion (its direction stays in its own assembly's axes: `mech`'s `Exported.frame`); anything else as it is. A
    forwarded export keeps what it exports as its own `ref`."""
    if not isinstance(value, Port) or value.kind not in ("part", "motion"):
        return value
    return value.ref


def _exported_by(port: Port, target: object) -> bool:
    """Whether part or motion port `port` exports `target`: itself, or one instance of the pattern it exports."""
    return port.ref is target or (isinstance(port.ref, PartPattern) and target in port.ref.instances)


def _exporting(container: "Part", target: object) -> "Port | None":
    """The part or motion port of `container` exporting `target` (`_exported_by`), the one naming it first."""
    found = [p for p in container._ports.values() if p.kind in ("part", "motion") and _exported_by(p, target)]
    return next((p for p in found if p.ref is target), found[0] if found else None)


def _exports(container: "Part", target: object) -> bool:
    """Whether a part or motion port of `container` exports `target` (a part, a part pattern, one of an exported
    pattern's instances, or a motion)."""
    return _exporting(container, target) is not None


def _holder(target: object) -> "Part | None":
    """The part holding `target`: a part's or a pattern's owner, a `mech` motion's (its part's owner)."""
    if isinstance(target, PartPattern):
        return target.owner
    if isinstance(target, Part):
        return target._owner
    part = getattr(target, "part", None)
    return part._owner if isinstance(part, Part) else None


def _own_name(holder: "Part", target: object) -> str:
    """How `holder`'s build() names `target`: a part's or a pattern's name (an instance: its pattern's), a motion's
    attribute (`self.lift`), else "motion"."""
    if isinstance(target, Part):
        return target._pattern[0].name if target._pattern is not None else target._name
    if isinstance(target, PartPattern):
        return target.name
    return next((k for k, v in vars(holder).items() if v is target and not k.startswith("_")), "motion")


def _free(holder: "Part", name: str, target: object) -> bool:
    """Whether `holder` can export `target` as `name`: no param, feature, child, other port, class attribute (a
    `train()` method: `self.x.train` would find it) or attribute holding something else has the name."""
    return (name not in holder._param_specs and not hasattr(type(holder), name) and name not in holder._children
            and vars(holder).get(name, target) is target and not any(f._name == name for f in holder._features)
            and (name not in holder._ports or _exported_by(holder._ports[name], target)))


def export_name(holder: "Part", target: object) -> str:
    """The name `holder` exports `target` under, the one every refusal names (A1): a part's or a pattern's own name;
    a motion's kind's (`port_name`: a Slide's "travel", as `aicad help addressing` teaches) while `holder` has
    nothing else by that name (`_free`: a `travel` param), else the attribute holding it (`self.lift`)."""
    own = _own_name(holder, target)
    name = None if isinstance(target, (Part, PartPattern)) else getattr(type(target), "port_name", None)
    return name if name is not None and _free(holder, name, target) else own


def _fresh(level: "Part", below: str, target: object) -> str:
    """The name `level` forwards its child's export `below` (`inner.travel`) under: the export's own name while
    `level` has nothing else by it (`_free`), else the child's name before it (`inner_travel`), numbered if that is
    taken too (batch 10, fuzz B13: the advice named a port the level already had, another motion)."""
    child, name = below.split(".")[0].split("[")[0], below.split(".")[-1]
    candidates = [name, f"{child}_{name}"] + [f"{child}_{name}{n}" for n in range(2, 100)]
    return next((c for c in candidates if _free(level, c, target)), candidates[-1])


def _export_steps(top: "Part", target: object) -> list | None:
    """The levels from the part holding `target` up to `top`'s direct child (A1 spec §2): `[(level, the name it
    exports target under, the port() call it lacks or None, whole), ...]`, `whole` when that name is a pattern's
    (an instance is then named `name[i]` a level up); None when `target` is not below `top`."""
    chain, owner = [], _holder(target)
    while owner is not None and owner is not top:
        chain.append(owner)
        owner = owner._owner
    if owner is None:
        return None
    steps, below, whole = [], _own_name(chain[0], target) if chain else "", False
    instance = isinstance(target, Part) and target._pattern is not None
    for k, level in enumerate(chain):  # from the holder up to top's direct child, each forwarding its child's export
        port = _exporting(level, target)
        if port is None:
            name = export_name(level, target) if k == 0 else _fresh(level, below, target)
            whole = instance
            steps.append((level, name, f'self.port("{name}", self.{below})', whole))
        else:
            name, whole = port.name, isinstance(port.ref, PartPattern) and port.ref is not target
            steps.append((level, name, None, whole))
        below = f"{level._name}.{name}"
    return steps


def export_gap(top: "Part", target: object) -> list[tuple["Part", str]]:
    """The exports missing for `top` to name `target`, a part (a part pattern, a pattern's instance) or a motion
    below one of `top`'s direct children (A1 spec §2): `[(the part that should export it, the port() call to add
    there), ...]` from the part holding it up to that child, empty when it is exported all the way (or is `top`'s
    own child). Each level exports one step: the part holding it names it (`self.port("pen", self.pen)`, a Slide
    `self.port("travel", self.slide)`: `export_name`), each level above forwards its child's export
    (`self.port("pen", self.head.pen)`); an instance's pattern is exported whole."""
    return [(level, call) for level, _, call, _ in _export_steps(top, target) or () if call is not None]


def build_name(part: "Part") -> str:
    """`Head.build()`: where `part`'s exports are added, the build() of the first class in its MRO that defines one
    (A1 final fixes: a subclass that only sets what its base builds, examples/plotter's PenAxis, has none of its own:
    BeltAxis.build())."""
    owner = next((c for c in type(part).__mro__ if "build" in vars(c)), type(part))
    return f"{owner.__name__}.build()"


def export_hint(missing: list) -> str:
    """`export_gap`'s calls in words: `add self.port("pen", self.pen) in Head.build(), and self.port("pen",
    self.head.pen) in Gantry.build()` (`build_name`); empty when nothing is missing."""
    if not missing:
        return ""
    return "add " + ", and ".join(f"{call} in {build_name(level)}" for level, call in missing)


def one_level(top: "Part", target: object) -> str | None:
    """How `top`'s build() names `target` through its direct child's export, one level at a time, once exported all
    the way (`self.gantry.pen`, an instance `self.bank.posts[1]`); None when it is not below `top`."""
    steps = _export_steps(top, target)
    if not steps:
        return None
    level, name, _, whole = steps[-1]
    index = f"[{target._pattern[1]}]" if whole else ""
    return f"self.{level._name}.{name}{index}"

# The `bad-joint` message of a pattern joint with an in-plane offset (spec §3.6).
PATTERN_OFFSET = ("a hole-pattern joint takes only an n offset (a spacer's gap); a u or v offset would pull the "
                  "holes out of line")


def relative_name(part: "Part", value: object) -> str:
    """A port or datum as a message of `part`'s joints names it (spec
    §3.6): its path relative to `part` (`case.board`)."""
    text = str(value)
    prefix = f"{part.path}."
    return text[len(prefix):] if text.startswith(prefix) else text


@dataclass(frozen=True)
class Joint:
    """`joint(anchor, moving, offset, turn, flip)` (spec §3.6): place
    `moving`'s part so its port frame lands on `anchor`'s frame at `offset`
    = (u, v, n) mm in the anchor frame, facing it (or coinciding with it,
    `flip`), turned `turn` degrees about the anchor's n. `anchor` is a
    `Port`, or a `Datum`/`DatumRef` of the part that records the joint.
    `_how` is the spelling that made it (`"joint()"`, or the deprecated
    `"mate()"`) and `_source` its line."""

    anchor: object
    moving: Port
    offset: tuple[float, float, float] = (0.0, 0.0, 0.0)
    turn: float = 0.0
    flip: bool = False

    def __post_init__(self):
        object.__setattr__(self, "_source", caller_source())
        object.__setattr__(self, "_how", "joint()")


@dataclass(frozen=True)
class Facing:
    """`part.facing("+z", at=None)` (step-by-step spec §2 A): `part`'s outer planar face whose outward normal is
    `direction` in its own axes, the outermost along it (under the point `at`, an `xyz`, when given); resolved on
    the evaluated body (`kernel.facing`)."""

    part: "Part"
    direction: tuple[float, float, float]
    at: object = None
    source: str | None = dataclasses.field(default=None, compare=False)

    def __str__(self) -> str:
        from aicad.core.directions import direction_name

        at = "" if self.at is None else f", at={self.at}"
        return f'facing("{direction_name(self.direction)}"{at})'


# The 1d name of a joint (a `mate()` is a joint with no offset, turn or flip).
Mate = Joint


def _snake(name: str) -> str:
    return re.sub(r"(?<!^)(?=[A-Z])", "_", name).lower()


_MARKERS = {m.__name__: m for m in QUANTITY_PARAMS}


def _by_name(annotation: object) -> object:
    """An annotation that did not evaluate (a string, or on 3.14 a
    `ForwardRef`), matched to a marker by its last dotted name."""
    name = getattr(annotation, "__forward_arg__", annotation)
    return _MARKERS.get(name.rsplit(".", 1)[-1], annotation) if isinstance(name, str) else annotation


def _annotations(cls) -> dict[str, object]:
    """`cls`'s own annotations, evaluated: under `from __future__ import
    annotations` they are strings. An annotation that fails to evaluate
    (e.g. a name only imported under TYPE_CHECKING) is matched to a marker
    by name instead.

    On Python 3.14+, annotations are evaluated lazily, and reading them in
    the default VALUE format raises for such a name, so they are read with
    `annotationlib`'s FORWARDREF format (unresolvable names become
    `ForwardRef`s) and each string is evaluated on its own."""
    if sys.version_info >= (3, 14):
        import annotationlib

        raw = annotationlib.get_annotations(cls, format=annotationlib.Format.FORWARDREF)
        module = vars(sys.modules[cls.__module__]) if cls.__module__ in sys.modules else {}
        evaluated = {}
        for name, annotation in raw.items():
            if isinstance(annotation, str):
                try:
                    annotation = eval(annotation, dict(module), dict(vars(cls)))  # noqa: S307 - the user's own annotation
                except Exception:
                    pass
            evaluated[name] = _by_name(annotation)
        return evaluated
    try:
        return inspect.get_annotations(cls, eval_str=True)
    except Exception:
        return {n: _by_name(a) for n, a in inspect.get_annotations(cls).items()}


def kit_class(cls) -> bool:
    """Whether the part class `cls` is a kit's ready-made part: whether the class that defines its `build()` (the
    nearest in its MRO, aicad's own `Part` base aside) is defined in the aicad package, not a user's (whose modules
    load as `aicad_project_*`, `aicad.project`). `mech.SpurGear`, `wood.ButtHinge`, `electronics.Plug`, and the cells
    card's envelopes (`CellEnvelope`, `ContactEnvelope`: context parts) are; so is a user's subclass that only sets
    their params (`class SunGear(mech.SpurGear): spec = ...`), whose build runs wholly in aicad; one that overrides
    `build()` (a hub over the gear) is the user's. A kit part's features, ports and errors name the line that
    constructed it (`Part.record`, `source_of`), and its ports are the kit's interface, which `unused-port` skips
    (G1 Task 7, fix rounds 1 and 2)."""
    builder = next((c for c in cls.__mro__ if "build" in c.__dict__ and c is not Part), None)
    if builder is None:
        return False
    return builder.__module__ == "aicad" or builder.__module__.startswith("aicad.")


def source_of(part: "Part") -> str | None:
    """Where diagnostics and the tree place `part` itself: a kit part's constructing line (`kit_class`: its class
    line is aicad's own), else its class line."""
    if kit_class(type(part)):
        return part.__dict__.get("_call_source") or part._source
    return part._source


def _class_source(cls) -> str | None:
    """`file.py:LINE` of `cls`'s `class` statement."""
    try:
        line = cls.__dict__.get("__firstlineno__") or inspect.getsourcelines(cls)[1]
        return f"{inspect.getsourcefile(cls)}:{line}"
    except (OSError, TypeError):
        return None


# `self.x = [Fillet(...), ...]`: a container of features, parts or datums
# records nothing (only a direct assignment registers a node), so one that
# holds an unassigned node, which would be silently dropped, is refused. A
# container of nodes already assigned (`(self.base, self.round)`, or a
# sibling handed to a child as external state) is a plain reference.
_CONTAINERS = (list, tuple, set, frozenset, dict)
CONTAINER_HINT = ("assign each feature to its own attribute (self.fillet1 = …), or use a pattern (.at_each) for "
                  "repeats")


def _held_node(value: object) -> "Feature | Part | PartPattern | None":
    """The first feature, datum or part not yet assigned to a part inside
    the container `value` (searched through nested containers and dict
    values), else None. The part recording and its ancestors are
    references, not lost nodes: a root's `_owner` is None too
    (`self.c.others = (self,)`)."""
    chain, part = set(), _recording.get()
    while part is not None:
        chain.add(id(part))
        part = part._owner
    stack, seen = [value], set()
    while stack:
        item = stack.pop()
        if isinstance(item, (Feature, Part, PartPattern)):
            if item._owner is None and id(item) not in chain:
                return item
            continue
        if isinstance(item, _CONTAINERS) and id(item) not in seen:
            seen.add(id(item))
            stack.extend(reversed(list(item.values() if isinstance(item, dict) else item)))
    return None


def _unassigned_what(node: object) -> str:
    """How the never-assigned message names `node`: `a Fillet`, `a
    datum`, `a Plate part`, `a pattern of Post`."""
    from aicad.core.datums import Datum

    if isinstance(node, PartPattern):
        return f"a pattern of {type(node.prototype).__name__}"
    if isinstance(node, Datum):
        return "a datum"
    if isinstance(node, Part):
        return f"a {type(node).__name__} part"
    return f"a {type(node).__name__}"


def _held_in(part: "Part", node: object) -> str | None:
    """`the list self.<name>` when one of `part`'s public attributes is a
    container holding `node` (appended after assignment), else None."""
    for name, value in vars(part).items():
        if name.startswith("_") or not isinstance(value, _CONTAINERS):
            continue
        stack, seen = [value], set()
        while stack:
            item = stack.pop()
            if item is node:
                return f"the {type(value).__name__} self.{name}"
            if isinstance(item, _CONTAINERS) and id(item) not in seen:
                seen.add(id(item))
                stack.extend(list(item.items()) if isinstance(item, dict) else item)
    return None


def _held_privately(part: "Part", node: object, before: frozenset) -> str | None:
    """`self._x` or `the list self._x` when a private attribute `build()` set
    on `part` (a `_` name aicad's own machinery had not set: not in `before`,
    the names `part` had when `build()` began) holds `node` directly or in a
    container, else None."""
    for name, value in vars(part).items():
        if not name.startswith("_") or name in before:
            continue
        if value is node:
            return f"self.{name}"
        stack, seen = [value], set()
        while stack:
            item = stack.pop()
            if item is node:
                return f"the {type(value).__name__} self.{name}"
            if isinstance(item, _CONTAINERS) and id(item) not in seen:
                seen.add(id(item))
                stack.extend(list(item.items()) if isinstance(item, dict) else item)
    return None


def _made_at(node: object) -> str | None:
    """The user's line that made `node`: a part's construction call (its
    `_source` is its class line), else the node's own source."""
    return node.__dict__.get("_call_source") or node._source


def _line_of(source: str | None, relative_to: str | None) -> str:
    """`line 12` for a source in the same file as `relative_to`, else
    `file.py:12` (the file's name only: messages never show absolute
    paths)."""
    if source is None:
        return "an unknown line"
    file, _, line = source.rpartition(":")
    if relative_to is not None and relative_to.rpartition(":")[0] == file:
        return f"line {line}"
    return f"{file.replace(chr(92), '/').rsplit('/', 1)[-1]}:{line}"


def _kind(node: object) -> str:
    """How a container error names what it held: features, datums or parts."""
    from aicad.core.datums import Datum

    if isinstance(node, Datum):
        return "datums"
    return "features" if isinstance(node, Feature) else "parts"


def _plain_attribute(cls: type, name: str) -> bool:
    """Whether `name` is a plain data attribute of `cls` (its own or inherited), as `mount_xs = (...)`: not a
    method, property or nested class."""
    for klass in cls.__mro__:
        if name in vars(klass):
            value = vars(klass)[name]
            return not (callable(value) or isinstance(value, (property, classmethod, staticmethod)))
    return False


_FAB_ATTRIBUTES = ("designation", "sku", "own_row", "shop_frame", "bought_source", "not_checked", "colour")


@dataclass(frozen=True, eq=False)
class Action:
    """A side action or lifter of a moulded part's mould (`Part.slide`, `Part.lifter`): `kind` "slide" or "lifter",
    the `target` it forms, its `name`, its `toward` (a unit vector in the part's axes), a slide's `way` out (its
    `toward`; a lifter's is read off its mould: `aicad.processes.mould.mould.lifter_way`) and a lifter's `angle` (deg)."""

    kind: str
    target: object
    name: str
    source: str | None
    way: tuple | None
    toward: tuple
    angle: float


class Part(Node):
    # How the part is made and what of (`aicad.process`, spec §3.1): plain
    # class attributes, not params. None defers to the nearest ancestor that
    # sets one, then to the project default (`[project]` in project.toml).
    process: str | None = None  # one of `aicad.process.PROCESSES`
    material: str | None = None  # a built-in material or a `[materials.<name>]`
    # L1: the build direction in the part's own axes, as [fdm] print_direction; None defers to the nearest
    # ancestor, then the profile
    print_direction: tuple | None = None
    # E1: the part's temperature in use, °C (a number), as `aicad.process.service_temp_of` reads it; None defers to the
    # nearest ancestor, then 25°C
    service_temp: float | None = None
    # F1: the class of the part this one comes with (a BallNut on its BallScrew: "BallScrew"), so the BOM lists it as
    # a "comes with" row under that part, never as an item to buy apart; None: bought (or made) on its own
    supplied_with: str | None = None
    # F1: the fab pack's BOM name of a made part (default its path), a maker's SKU, whether alike parts keep one row
    # each, and the shop frame's override (the part's own face that looks up, then its own long side): each a class
    # attribute, also a constructor keyword (an instance attribute only when it differs from the class's)
    designation: str | None = None
    sku: str | None = None
    own_row: bool = False
    shop_frame: tuple | None = None
    # W3 fix batch 14: a bought part of your own (no catalogue spec): its `Source` (a datasheet or catalogue page, or
    # its text), which the BOM's source column shows in place of a gap; and what the model does not check of it (a
    # tuple of plain sentences: a mount nothing models, a rating nobody read), one GAPS.md line each. Class attributes,
    # also constructor keywords, as above
    bought_source: object = None
    not_checked: tuple = ()
    # the small gaps (2026-10-27): what the part looks like in the renders, the STEP files and the BOM (`aicad.colour`:
    # "#RRGGBB", a name, or a name and its value); None defers to the nearest owner's, then none. A class attribute,
    # also a constructor keyword, as above
    colour: str | None = None
    # what the part is to the engineering checks (`aicad.traits`: "carriage", "foot", ...), a class attribute;
    # inherited, so a catalogue subclass keeps its class's
    traits: frozenset = frozenset()

    # Each spec is ("quantity", dim, default) for a Length/Angle/Force/Pressure/Torque param, or
    # ("hardware", type, default) for a param like `bolt: Bolt = M3`.
    _param_specs: dict[str, tuple[str, object, object]] = {}

    def __init_subclass__(cls, **kwargs):
        super().__init_subclass__(**kwargs)
        cls._reserved = cls._reserved | PLACEMENT_NAMES | PART_METHODS
        cls._source = _class_source(cls)
        # The module object the class was defined in, while it runs: the
        # build cache keys on the bytes that module executed, and refuses a
        # class whose module a later load has replaced.
        cls._defining_module = sys.modules.get(cls.__module__)
        specs = dict(cls._param_specs)
        for name, annotation in _annotations(cls).items():
            if annotation in QUANTITY_PARAMS:
                specs[name] = ("quantity", annotation.dim, cls.__dict__.get(name))
            elif isinstance(annotation, type) and "kind" in vars(annotation):
                # A catalog item type (Bolt, Insert, Bearing, ...): these
                # carry a class-level `kind` marker. An ordinary annotation
                # (str, int, a user class with no `kind`) is left alone: not
                # a param, just a class attribute.
                specs[name] = ("hardware", annotation, cls.__dict__.get(name))
        for name in sorted(set(specs) & (cls._reserved | PART_ATTRIBUTES)):
            raise reserved_name_error(cls.__name__, name, cls._source)
        cls._param_specs = specs

    def __init__(self, **overrides):
        # Parameter errors point at the construction call (`Plate(width=60)`),
        # not the class; errors inside build() keep the class source.
        call_source = caller_source()
        object.__setattr__(self, "_call_source", call_source)
        fab = {name: overrides.pop(name) for name in _FAB_ATTRIBUTES if name in overrides}
        unknown = set(overrides) - set(self._param_specs)
        if unknown:
            valid = ", ".join(sorted(self._param_specs)) or "none"
            annotations = _annotations(type(self))
            plain = sorted(name for name in unknown if name in annotations)
            # R1 batch 9 (probe a: `mount_xs = (...)`): an unannotated class attribute names itself and its type
            attrs = sorted(name for name in unknown if name not in annotations and _plain_attribute(type(self), name))
            # M2d Task 8 (friction 55): say which types a parameter takes, and why a declared one is not
            if plain:
                kind = getattr(annotations[plain[0]], "__name__", str(annotations[plain[0]]))
                what = f"{plain[0]}: {kind} is a plain class attribute, not a parameter"
            elif attrs:
                plain = attrs
                value = getattr(type(self), attrs[0])
                kind = f": {type(value).__name__}" if value is not None else ""
                what = f"{attrs[0]}{kind} is a plain class attribute of {type(self).__name__}, not a parameter"
            else:
                what = "a bool, int, str or tuple option is a plain class attribute, not a parameter"
            hint = (f"; {what}: a parameter is annotated Length, Angle, Force, Pressure, Torque or a catalog type "
                    f"(Bolt, Insert, Bearing, Connector, Contact, WoodScrew); vary a plain attribute with a subclass (class "
                    f"Other({type(self).__name__}): "
                    f"{(plain or sorted(unknown))[0]} = ...)")
            raise ParamError(
                f"{type(self).__name__}: unknown parameter(s) {sorted(unknown)} (parameters: {valid}){hint}",
                source=call_source,
            )
        object.__setattr__(self, "_features", [])
        object.__setattr__(self, "_children", {})
        object.__setattr__(self, "_ports", {})
        object.__setattr__(self, "_joints", [])
        object.__setattr__(self, "_allows", {})
        object.__setattr__(self, "_allow_sources", {})
        object.__setattr__(self, "_scoped_allows", [])
        object.__setattr__(self, "_machined", [])
        object.__setattr__(self, "_cored", [])
        object.__setattr__(self, "_fits", [])
        object.__setattr__(self, "_actions", [])
        object.__setattr__(self, "_follows", [])
        object.__setattr__(self, "_rides", [])  # `Assembly.ride`: (rider, host, source), in order
        object.__setattr__(self, "_drills", [])  # `drill()` steps this assembly recorded, in order (matched holes §2)
        object.__setattr__(self, "_recorded", False)
        # The kit calls (`aicad.kits`) an Assembly's build() assigned, as
        # `aicad.core.boolean.KitCall`s, in order (M2d Task 2).
        object.__setattr__(self, "_kit_calls", [])
        # How the parent places this part (`.at()` / `.on()`, spec §3.3): a
        # `Placement`, or None (it sits on its owner's origin, or a mate
        # moves it). `_placed_by` is `(".at()" | ".on()", source)` once set.
        object.__setattr__(self, "_placement", None)
        object.__setattr__(self, "_placed_by", None)
        # `((how, source), second source)` of a second placement made before
        # the part was assigned: `bad-joint` once assigned, naming its path.
        object.__setattr__(self, "_placed_twice", None)
        # `(pattern, index)` for an instance of a part pattern (spec §3.5),
        # else None.
        object.__setattr__(self, "_pattern", None)
        # `deprecated` warnings (spec §3.7) this part's last successful
        # record() found: `aicad.build()` reports them, even on a failed build.
        object.__setattr__(self, "_deprecations", [])
        # What a failed `record()` had registered before its `build()`
        # raised: `(features, children, ports)`, kept for `aicad.tree` (the
        # partial tree of a failed build). None when the last record did not
        # fail; the reset itself still clears everything.
        object.__setattr__(self, "_partial", None)
        # Public non-param attributes set from outside this part's own
        # build() (`part.extra = 4`, or a parent's `self.child.extra = 4`):
        # external state, which the build cache keys on and a fresh copy keeps.
        object.__setattr__(self, "_external", {})
        # `(path, sha256)` of each project data file `read_project_file()`
        # read while this part recorded.
        object.__setattr__(self, "_data_deps", [])
        # `param -> override key` of the params an override set (see
        # `aicad.project.Overrides.apply`): they keep the override value.
        object.__setattr__(self, "_overridden", {})
        for name, (kind, meta, default) in self._param_specs.items():
            value = overrides.get(name, default)
            what = f"{type(self).__name__}.{name}"
            if kind == "quantity":
                object.__setattr__(self, name, require(value, meta, what, call_source))
            else:
                if not isinstance(value, meta):
                    raise ParamError(
                        f"{what}: expected a {meta.__name__} like {default}, got {value}",
                        source=call_source,
                    )
                object.__setattr__(self, name, value)
        for name, value in fab.items():
            if value != getattr(type(self), name):  # external state, as `Carriage(preload=)`: the build cache keys it
                setattr(self, name, value)

    @property
    def owner(self) -> "Part | None":
        """The parent part this one is assigned to, or None. A part may not
        read it from inside its own `build()`: values flow from parent to
        child through params (spec §3.2), which the build cache keys on;
        what a child read from its owner would be invisible to its key, so
        a later change could hit a stale entry. That read is an
        `owner-read` error. (aicad itself uses `_owner`; reaching it
        through `_owner`, `vars()` or `__dict__` bypasses this check, and
        is not supported.)"""
        if _recording.get() is self:
            raise ModelError(
                f"{self.path}: build() read self.owner; a part may not read its parent while it records "
                "(the build cache cannot see that value): pass it in as a param instead, e.g. "
                f"{type(self).__name__}(name=value) in the parent's build()",
                path=self.path, code="owner-read", source=caller_source(),
            )
        return self._owner

    @property
    def path(self) -> str:
        if self._owner is None:
            return self._name or _snake(type(self).__name__)
        return f"{self._owner.path}.{self._name}"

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

    @property
    def mass(self):
        """The evaluated mass inside `checks()` (G2b: `aicad.checks.mass(self)`); reserved, as every property is."""
        from aicad.core.declaration import mass

        return mass(self)

    @property
    def kind(self) -> str:
        """`"part"` or `"assembly"` (spec §3.1, §4.3); a deprecated `Part`
        with child parts reads `"part"`. Reserved, as every property is."""
        return "part"

    # --- placement by the parent (spec §3.3) ----------------------------------------------------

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
        from aicad.core.datums import DatumPattern  # datums imports this module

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
        if _recording.get() is self:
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
        return PartPattern(self, placement, how)

    def _place(self, placement, how: str) -> "Part":
        if _recording.get() is self:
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
            if owner._recorded and _recording.get() is not owner:
                raise ModelError(
                    f"cannot place {self.path} after {owner.path} was recorded; place it in {owner.path}'s build()",
                    path=self.path, code="frozen-part", source=placement.source,
                )
            jointed = next((j for j in owner._joints if moved_child(owner, j.moving) is self), None)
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

        placement = child._placement
        ref, source = placement.ref, placement.source
        what = f"{child.path} is placed on {ref}"
        if ref is None:
            return
        if isinstance(ref, Port):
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
            if moved_child(self, ref) is child:
                raise ModelError(f"cannot place {child.path} on its own port {ref}", path=child.path,
                                 code="bad-joint", source=source)
            return
        if isinstance(ref, (Datum, DatumRef)):
            datum = ref.datum if isinstance(ref, DatumRef) else ref
            owner = datum._owner
            if owner is None:
                raise ModelError(f"{what}: assign that datum to self.<name> first", path=child.path,
                                 code="unassigned-feature", source=source)
            if owner is not self:
                if isinstance(datum, Origin) and owner._owner is self and (port := _origin_port(owner)) is not None:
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

    def build(self) -> None:
        raise ModelError(f"{type(self).__name__} must define build()", code="missing-build", source=self._source)

    def checks(self):
        """Part tests (spec §4.2): override to yield declarations from
        `aicad.checks` (`min_wall()`, `no_interference(self.lid, self.body)`,
        `check("reach", ok)`, ...). Runs after evaluation; the default has none.

        A build whose parts all hit the build cache replays its checks'
        results without running them, and any other build replays each check
        whose part's evaluated subtree, declaration and profile are unchanged
        (`aicad.check_cache`), so checks must depend only on what the cache
        keys (params, sources, the profile, project files read with
        `read_project_file()`), never on the environment, the clock or a file
        opened directly."""
        return ()

    def probes(self):
        """Simulation mode's readings (`aicad.sim`): override to yield `sim.probe(name, value)`s, each a named value
        of the part as built (an outlet pressure, a leaf's peak strain, a jaw gap), which `aicad sim` reads at every
        step of a sweep and plots. Runs after evaluation, as `checks()` does, and only when `aicad sim` asks; never
        a pass or a fail. The default has none."""
        return ()

    def drawing(self):
        """The part's drawing declarations (M9 spec §7): override to yield `Dim.distance(a, b)`,
        `Dim.diameter(ref, fit="H7")`, `Dim.angle(a, b)`, `Section(...)`, `Detail(...)`, `Note(text)` and
        `Auto(False)` (all from `aicad`). It runs only when a drawing of the part is made (`aicad drawing`, the fab
        pack), after the build, as `checks()` does; a plain build never calls it. The default has none."""
        return ()

    def record(self) -> "Part":
        """Run `build()` once, recording the feature graph (no geometry). If
        it fails, nothing is kept, so the next access runs it (and fails) again;
        only `_partial` remembers what was registered, for `aicad.tree`."""
        if not self._recorded:
            # The user's line that first needed this part recorded (e.g. a
            # parent's `mate(...)`), for the `frozen-part` message.
            used_at = caller_source() if _recording.get() is not None else None
            object.__setattr__(self, "_recorded_at", used_at)
            object.__setattr__(self, "_recorded", True)
            object.__setattr__(self, "_data_deps", [])
            object.__setattr__(self, "_partial", None)
            object.__setattr__(self, "_deprecations", [])
            # Catalog helpers read the active profile while recording, so the
            # recorded graph depends on it: see `recorded_under()`.
            object.__setattr__(self, "_profile", active_profile())
            _stage("record", self)
            token = _recording.set(self)
            made = _made.set([])
            try:
                # The profile fields this part's own build() reads (a
                # child's recording collects its own): its cache key holds
                # only these.
                # A kit's ready-made part names the line that constructed it for what it makes (its features,
                # ports and errors); a user's part recording inside one names its own lines again.
                kit = kit_class(type(self))
                with recording_reads() as reads, kit_recording(sys._getframe() if kit else None,
                                                               source_of(self) if kit else None):
                    before = frozenset(vars(self))
                    self.build()
                object.__setattr__(self, "_profile_reads", frozenset(reads))
                self._check_all_assigned(_made.get(), before)
                self._check_timeline()
                for feature in self._features:
                    object.__setattr__(feature, "_frozen", True)
                # What the recorded graph was made from, to spot an in-place
                # change (a list param appended to) that setattr cannot see.
                object.__setattr__(self, "_input_snapshot", self._inputs())
                object.__setattr__(self, "_deprecations", self._find_deprecations())
            except BaseException:
                object.__setattr__(
                    self, "_partial", (list(self._features), dict(self._children), dict(self._ports))
                )
                self._reset()
                raise
            finally:
                _made.reset(made)
                _recording.reset(token)
        return self

    def _check_all_assigned(self, made: list, before: frozenset = frozenset()) -> None:
        """Every feature, datum, part and part pattern `build()` made must
        be assigned to some part (`self.<name> = ...`): only an assignment
        records a node, so one never assigned (a bare `Fillet(...)`, one
        appended to a list, yielded by a generator, kept in a dict or a
        custom object, or left in a local) would be silently missing from
        the part. `bad-feature-args` at the line that made it, naming the
        others. A part pattern's prototype is consumed by the pattern (its
        instances are copies), so only the pattern needs assigning."""
        prototypes = {id(n.prototype) for n in made if isinstance(n, PartPattern)}
        # E1: a part a kit consumed (fdm.split's template: its pieces are assigned instead)
        lost = [n for n in made if n._owner is None and id(n) not in prototypes
                and n.__dict__.get("_consumed_by") is None]
        if not lost:
            return
        first = lost[0]
        kit = getattr(first, "_kit_pending", None)
        if kit is not None:  # a kit call's nodes (M2d Task 2): the call was never assigned
            raise ModelError(
                f"{kit}(...) made here is never assigned to self.<name>, so the assembly does not record its "
                f"joint: assign it, as in self.fl = {kit}(...)",
                path=self.path, code="bad-feature-args", source=_made_at(first),
            )
        what = _unassigned_what(first)
        private = _held_privately(self, first, before)
        others = ""
        if len(lost) > 1:
            lines = ", ".join(_line_of(_made_at(n), _made_at(first)) for n in lost[1:])
            others = f" ({len(lost) - 1} more never assigned, made at {lines})"
        if private:
            attr = private.rsplit("self.", 1)[1]
            message = (f"{what} made here is held in {private}, a private attribute, which records nothing: "
                       f"features, datums and parts are named by public attributes; name it self.{attr.lstrip('_')}"
                       f"{others}")
        else:
            held = _held_in(self, first)
            where = f" (holding it in {held} records nothing)" if held else ""
            message = (f"{what} made here is never assigned to self.<name>, so the part does not record it{where}: "
                       "assign it (self.<name> = ...), or use a pattern (.at_each) for repeats; "
                       f"a node made only to be thrown away should not be made in build(){others}")
        raise ModelError(message, path=self.path, code="bad-feature-args", source=_made_at(first))

    def _find_deprecations(self) -> list[Diagnostic]:
        """One `deprecated` warning at the class line for a `Part` (not an
        `Assembly`) that recorded child parts (spec §3.1, §3.7), and one at
        each line that called `mate()`."""
        out = []
        if not isinstance(self, Assembly) and self._children:
            name, cls = self.path, type(self).__name__
            if any(isinstance(f, _body_features()) for f in self._features):
                message = (f"{name} has a body and child parts: move the body into its own Part and make {name} "
                           "an Assembly")
            else:
                message = f"{name} is a Part with child parts and no body: declare it class {cls}(Assembly)"
            out.append(Diagnostic(WARNING, "deprecated", name, f"{message} {_PART_CHILDREN_REMOVED}",
                                  source=type(self)._source))
        sources = dict.fromkeys(j._source for j in self._joints if j._how == "mate()")
        out += [Diagnostic(WARNING, "deprecated", self.path, MATE_DEPRECATED, source=src) for src in sources]
        return out

    def _inputs(self) -> tuple:
        """`repr()`s of what recording read besides the source: params,
        external state and the class's own data attributes."""
        external = self.__dict__.get("_external", {})
        return (
            tuple(sorted((name, repr(value)) for name, value in self.params().items())),
            tuple(sorted((name, repr(value)) for name, value in external.items() if not isinstance(value, Node))),
            tuple(tuple(entry) for entry in class_state(type(self))),
        )

    def inputs_changed(self) -> bool:
        """Whether a param, external attribute or class data attribute now
        reads differently than when this part was recorded (changed in
        place, e.g. a list appended to): the recorded graph no longer
        matches the part, so it must not be cached."""
        snapshot = self.__dict__.get("_input_snapshot")
        return self._recorded and snapshot is not None and snapshot != self._inputs()

    def _param_text(self, name: str) -> str:
        """The parameter `name` as its declaration reads, with its current
        value: `hub: Length = 24mm`."""
        kind, meta, _ = self._param_specs[name]
        annotation = PARAM_NAMES[meta] if kind == "quantity" else meta.__name__
        return f"{name}: {annotation} = {self.__dict__.get(name)}"

    def _frozen_error(self, name: str, value) -> ModelError:
        used_at = self.__dict__.get("_recorded_at")
        used = f" (it was used at {used_at})" if used_at else ""
        if name in self._param_specs:
            hint = f"set it when constructing, e.g. {type(self).__name__}({name}={_example(value)})"
        else:
            hint = f"set it before anything uses {self.path}"
        return ModelError(
            f"cannot change {name} after {self.path} was recorded{used}; {hint}",
            path=self.path, code="frozen-part", source=caller_source(),
        )

    def recorded_under(self, profile) -> bool:
        """Whether this part and every recorded descendant were recorded with
        `profile` active. False for a part not recorded yet."""
        if not self._recorded or self.__dict__.get("_profile") != profile:
            return False
        return all(child.recorded_under(profile) for child in self._children.values())

    def _reset(self) -> None:
        for feature in self._features:
            object.__setattr__(feature, "_frozen", False)
        kits = [call.name for call in self.__dict__.get("_kit_calls", ())]
        for name in [f._name for f in self._features] + [c.partition("[")[0] for c in self._children] + kits:
            self.__dict__.pop(name, None)
        object.__setattr__(self, "_kit_calls", [])
        object.__setattr__(self, "_features", [])
        object.__setattr__(self, "_children", {})
        object.__setattr__(self, "_ports", {})
        object.__setattr__(self, "_joints", [])
        object.__setattr__(self, "_allows", {})
        object.__setattr__(self, "_allow_sources", {})
        object.__setattr__(self, "_scoped_allows", [])
        object.__setattr__(self, "_machined", [])
        object.__setattr__(self, "_cored", [])
        object.__setattr__(self, "_fits", [])
        object.__setattr__(self, "_actions", [])
        object.__setattr__(self, "_follows", [])
        object.__setattr__(self, "_rides", [])  # `Assembly.ride`: (rider, host, source), in order
        object.__setattr__(self, "_drills", [])  # `drill()` steps this assembly recorded, in order (matched holes §2)
        object.__setattr__(self, "_recorded", False)
        object.__setattr__(self, "_data_deps", [])
        object.__setattr__(self, "_deprecations", [])
        self.__dict__.pop("_profile_reads", None)
        self.__dict__.pop("_keyseats", None)  # `mech.keyseat`'s records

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
                if isinstance(ref, Port):
                    continue  # a child's port (an assembly datum): placed before the datum is evaluated
                if ref.node is self.__dict__.get("_origin"):
                    continue  # the part's own origin precedes every feature
                if position.get(id(ref.node), i) >= i:
                    raise ModelError(
                        f"{feature.path} uses {ref}, which is not earlier in the timeline", code="timeline-order",
                        source=feature._source,
                    )

    def __setattr__(self, name: str, value) -> None:
        if name in self._reserved:
            raise reserved_name_error(self.path, name, caller_source())
        # Once recorded, a part only changes inside its own build(): its
        # graph (and cache key) came from the values it had then.
        if not name.startswith("_") and self.__dict__.get("_recorded") and _recording.get() is not self:
            raise self._frozen_error(name, value)
        # An overridden param set from outside this part's build() (a
        # parent's `self.child.thickness = ...`): the override wins, as it
        # does over a constructor keyword, and the build says so. Set by the
        # part's own build() (clamping, `self.t = max(self.t, 1 * mm)`), the
        # new value applies, and the build says that too.
        if name in self.__dict__.get("_overridden", ()):
            overrides = _overrides.get()
            if _recording.get() is not self:
                if overrides is not None:
                    overrides.keep(self, name, value, caller_source())
                return
            if overrides is not None:
                overrides.overwritten(self, name, value, caller_source())
        if not name.startswith("_") and isinstance(value, (list, tuple)) and _listed_nodes(value):
            self._assign_list(name, value)
            return
        if not name.startswith("_") and isinstance(value, _CONTAINERS):
            held = _held_node(value)
            if held is not None:
                raise ModelError(
                    f"a {type(value).__name__} of {_kind(held)} records nothing, so the part would silently lack "
                    f"them; {CONTAINER_HINT}",
                    path=f"{self.path}.{name}", code="bad-feature-args", source=caller_source(),
                )
        if not name.startswith("_") and _is_kit_joint(value):
            self._assign_kit(name, value)
            return
        if isinstance(value, (Feature, Part, PartPattern)) and not name.startswith("_"):
            if name in MEASURE_NAMES or name in PART_ATTRIBUTES:
                raise reserved_name_error(self.path, name, caller_source())
            if name in self._param_specs:
                raise DuplicateNameError(
                    f"'{name}' is already a parameter ({self._param_text(name)}); parameters, features, datums and "
                    f"child parts share one namespace: name the parameter for what it holds ({name}_diameter, "
                    f"{name}_count) or the feature for what it is",
                    path=self.path, source=caller_source(),
                )
            if name in self.__dict__:
                raise DuplicateNameError(f"'{name}' is already defined", path=self.path, source=caller_source())
            if name in self._ports:
                kind = "features" if isinstance(value, Feature) else "parts"
                raise DuplicateNameError(
                    f"'{name}' is already a port; {kind} and ports share one namespace, "
                    f"pick another {kind[:-1]} name",
                    path=self.path, source=caller_source(),
                )
            if value._owner is not None:
                raise DuplicateNameError(
                    f"already assigned as '{value.path}'", path=f"{self.path}.{name}", source=caller_source()
                )
            if not isinstance(self, Assembly) and _is_tool(value):
                raise ModelError(
                    f"{self.path} is a Part: a Tool only cuts, so it belongs in an Assembly's build() beside the part "
                    f"it cuts (Cut(target, by=self.{name}))",
                    path=f"{self.path}.{name}", code="bad-feature-args", source=caller_source(),
                )
            if _is_tool(value):
                from aicad.core.boolean import _check_tool_class  # boolean imports this module

                tool = value.prototype if isinstance(value, PartPattern) else value
                _check_tool_class(type(tool), f"{self.path}.{name}")
            if isinstance(self, Assembly) and isinstance(value, _body_features()):
                raise ModelError(
                    f"an Assembly has no body, so it cannot record the {type(value).__name__} '{name}'; put it in a "
                    "Part and add that part here",
                    path=f"{self.path}.{name}", code="assembly-feature", source=caller_source(),
                )
            object.__setattr__(value, "_name", name)
            object.__setattr__(value, "_owner", self)
            if isinstance(value, Feature):
                for ref in value.inputs():
                    self._check_local(ref, f"{value.path} uses", value._source)
                self._features.append(value)
            elif isinstance(value, PartPattern):
                self._add_instances(value)
            else:
                twice = value.__dict__.get("_placed_twice")
                if twice is not None:
                    (how, first), second = twice
                    raise ModelError(f"{value.path} is already placed (by {how} at {first})", path=value.path,
                                     code="bad-joint", source=second)
                if value._placement is not None:
                    self._check_placement(value)
                self._children[name] = value
                overrides = _overrides.get()
                if overrides is not None:
                    overrides.apply(value)
                after = getattr(type(value), "_after_assign", None)
                if after is not None:  # W2: a part that registers its own nodes (a Clip, its mount's cut)
                    object.__setattr__(self, name, value)
                    after(value, self, name)
                    return
        elif (not name.startswith("_") and name not in self._param_specs and not isinstance(value, Node)
              and _recording.get() is not self):
            self._external[name] = value
        object.__setattr__(self, name, value)

    def _assign_list(self, name: str, items) -> None:
        """`self.studs = [Stud(...).at(...) for x in xs]` (step-by-step spec §2 C): each new part registered as
        `studs[0]`, `studs[1]` ..., each with its own class and params (a pattern's instances share one), and each
        kit call as `jb[0]` ..., its nodes `jb[0]_<role>`; `self.studs` is then the list of them. Only an Assembly
        holds parts and kit calls, as one at a time."""
        source = caller_source()
        if name in MEASURE_NAMES or name in PART_ATTRIBUTES:
            raise reserved_name_error(self.path, name, source)
        if name in self.__dict__ or name in self._param_specs or name in self._ports:
            raise DuplicateNameError(f"'{name}' is already defined", path=self.path, source=source)
        for i, item in enumerate(items):
            if _is_kit_joint(item):
                self._assign_kit(f"{name}[{i}]", item)  # its nodes `<name>[i]_<role>`, as `<name>_<role>` alone
            else:
                object.__setattr__(item, "_listed", True)
                setattr(self, f"{name}[{i}]", item)
        object.__setattr__(self, name, NodeList(items))

    def _assign_kit(self, name: str, joint) -> None:
        """`self.fl = wood.finger_joint(...)` (spec M2d §2): register each
        node the kit call made as `self.<name>_<role>` (`fl_meeting`,
        `fl_front`, `fl_left`), as if written out, mark each with the call,
        and record the call once (`_kit_calls`). Only an Assembly joins
        parts."""
        source = caller_source()
        if not isinstance(self, Assembly):
            raise ModelError(
                f"{joint.call} joins parts, so it belongs in an Assembly's build(); {self.path} is a Part",
                path=f"{self.path}.{name}", code="bad-feature-args", source=source,
            )
        if name in MEASURE_NAMES or name in PART_ATTRIBUTES:
            raise reserved_name_error(self.path, name, source)
        if name in self.__dict__ or name in self._param_specs or name in self._ports:
            raise DuplicateNameError(f"'{name}' is already defined", path=self.path, source=source)
        if joint.kit is not None:
            raise DuplicateNameError(f"already assigned as '{joint.kit.path}'", path=f"{self.path}.{name}",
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
        overrides = _overrides.get()
        for i, placement in pattern.placement.instances():
            instance = _copy_of(pattern.prototype)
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

    def __getattr__(self, name: str):
        # Only reached for missing attributes: features/ports not yet recorded.
        if name.startswith("_"):
            raise UnknownRoleError(f"{type(self).__name__} has no attribute '{name}'")
        self.record()
        if name in self.__dict__:
            return self.__dict__[name]
        if name in self._ports:
            return self._ports[name]
        kinds = {"features": [f._name for f in self._features], "parts": self._children, "ports": self._ports}
        listed = "; ".join(f"{kind}: {', '.join(names) or 'none'}" for kind, names in kinds.items())
        raise UnknownRoleError(f"{self.path} has no feature, part, or port '{name}' ({listed})", source=caller_source())

    def _check_local(self, ref: Ref, what: str, source: str | None) -> None:
        if isinstance(ref, Port):  # only an Assembly's datum takes one (`datums.frame_refs`)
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
        in size, one per key (M2d Task 8: friction 35):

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
        if isinstance(node, (list, tuple)) and not node and name not in self.__dict__ and name not in self._ports:
            object.__setattr__(self, name, NodeList())  # a list that came out empty: nothing to register
            return self.__dict__[name]
        if not isinstance(node, (Feature, Part, PartPattern)) and not _is_kit_joint(node) \
                and not (isinstance(node, (list, tuple)) and _listed_nodes(node)):
            raise ModelError(f"{self.path}.add({value_text(name)}, ...) takes a feature, datum, part, part pattern, kit "
                             f"call or a list of new parts and kit calls, got {type(node).__name__}", path=self.path,
                             code="bad-feature-args", source=source)
        if name in self.__dict__ or name in self._ports:
            raise DuplicateNameError(f"'{name}' is already defined in {self.path}", path=self.path, source=source)
        setattr(self, name, node)
        return self.__dict__[name]

    def facing(self, direction: "str | tuple", *, at: object = None) -> Port:
        """This part's outer face by its outward normal, as a port its assembly attaches to with no port declared
        (step-by-step spec §2 A): of its planar faces facing `direction` (`"+z"`, in its own axes), the outermost
        along it; with `at=xyz(...)`, the outermost under that point. Its frame is the face's nominal frame (a
        Box's top: its centre), else its centroid frame. Only its assembly uses it: `attach(self.rail.facing("-z"),
        to=self.base.facing("+z"), at=xyz(x=-120*mm))`; in its own build() a part names its faces by feature."""
        from aicad.core.directions import direction as unit

        source = caller_source()
        if _recording.get() is self:
            raise ModelError(f"{self.path}.facing() is how an assembly names a child's outer face; in its own build() "
                             f"name the face by its feature (self.plate.top, self.plate.face(\"+z\"))",
                             path=self.path, code="bad-feature-args", source=source)
        if at is not None and not isinstance(at, PartPoint):
            raise ModelError(f"{self.path}.facing() at= is a point in its own axes, xyz(x=..., y=...), got "
                             f"{value_text(at)}", path=self.path, code="bad-feature-args", source=source)
        n = unit(direction, f"{self.path}.facing() direction", source)
        facing = Facing(self, n, at, source)
        return Port(self, str(facing), facing, kind="face")

    def port(self, name: str, ref: object, *, face: object | None = None, hardware: object | None = None,
             load: object = None, power: object = None, pins: object = None, isolated: object = None,
             common: object = None) -> Port:
        """Declare port `name` (spec §3.2): a frame the parent may use. A child part or part pattern is a part
        port, and a `mech` motion of this assembly's own children a motion port (A1: exports for the parent's
        checks, re-exported a level up as `self.port("pen", self.head.pen)`). `ref`
        is a face ref (a role or a scoped selector: kind `"face"`), a datum,
        a datum pattern's instance or an origin (`"datum"`), a `Datum.frame`
        (`"frame"`), or a direct child's port (forwarded, keeping its kind).
        A `Holes` feature is a hole-pattern port (`"pattern"`, spec §3.6):
        its frame at the centroid of the hole centres on the drilled plane,
        or, with `face=`, on that parallel face the holes pass through (a
        through hole's far side: `face=self.board.bottom`). Anything else is
        `bad-port`, as is `face=` on anything but a hole pattern.

        `load` (M2d) is the direction of the force the mating part puts on
        this part, in this part's own axes: `"+x"` ... `"-z"`, `"down"`
        (`"-z"`), `"up"` (`"+z"`) or a non-zero `(x, y, z)` (normalised).
        It points into the face: the force the mating part puts on it. The
        load lints read it (`load-on-brace`, `load-across-layers`,
        `load-unsupported`). Only
        a face, datum or frame port takes one; a forwarded port keeps its
        child's load unless given (in the child's axes, where its face is).
        Anything else is `bad-port`.

        `power` (W3) is the port's electrical role, an `aicad.Power` (`Power.out(48*V, 7.3*A)`, `Power.into(...)`,
        `Power.signal(...)`): what the electrical checks read. A forwarded port keeps its child's unless given. A part
        or motion port (an export) takes none: give it on the child's own port.

        `pins` (W5 spec §1) are its terminals in the part's order, `aicad.Pin`s (`pins=(Pin("+V", "+"), Pin("GND",
        "-"))`), held against its `power` and its hardware's `poles` (`bad-pin`); left out, `pins_of` derives them
        from its `power`, labelled assumed. `isolated=True`: its `-` pins are not its part's common (a supply's
        isolated output, an opto input). `common=False`: its `-` is not its part's 0V at all (a low-side switched
        output, whose M- is the switching MOSFET's drain: a speed controller's spindle terminals; say so in the `-`
        pin's `source`, "low-side switched: M- is not GND"), so `commons` never joins it to the part's ground, and a
        load reversed on it reads as reversed, never as a ground short. A forwarded port keeps its child's pins,
        isolation and `common` and may give none of them (one terminal, one pin set: declare them on the child's own
        port); an export takes none.

        A list of children (`self.port("joists", self.joists)`, step-by-step spec §2 C) exports each as
        `joists[i]` and returns their ports, in order."""
        source = caller_source()
        if isinstance(ref, NodeList) and all(isinstance(item, Part) for item in ref):
            return [self._export(f"{name}[{i}]", item, face, hardware, load, source, power, pins, isolated, common)
                    for i, item in enumerate(ref)]
        if power is not None and not isinstance(power, Power):
            raise PowerError(f"power= is an aicad Power like Power.out(48*V, 7.3*A), got {value_text(power)}",
                             path=f"{self.path}.{name}", code="bad-power", source=source)
        if isolated is not None and not isinstance(isolated, bool):
            raise PinError(f"isolated= is True for a port whose - is not its part's common (an isolated output, an "
                           f"opto input), or left out, got {value_text(isolated)}", path=f"{self.path}.{name}",
                           code="bad-pin", source=source)
        if common is not None and not isinstance(common, bool):
            raise PinError(f"common= is False for a port whose - is not its part's 0V (a low-side switched output: "
                           f"its M- is the MOSFET's drain), or left out, got {value_text(common)}",
                           path=f"{self.path}.{name}", code="bad-pin", source=source)
        if name in MEASURE_NAMES or name in PART_ATTRIBUTES or name in PLACEMENT_NAMES or name == "kind":
            raise reserved_name_error(self.path, name, source)
        if name in self._ports:
            raise DuplicateNameError(f"port '{name}' is already defined", path=self.path, source=source)
        # One namespace per part: `self.<name>` and a dotted path must name
        # one thing, so a port cannot share a feature's, child's or param's name.
        clash = (next((f for f in self._features if f._name == name), None) or self._children.get(name)
                 or (self.__dict__.get(name) if isinstance(self.__dict__.get(name), PartPattern) else None))
        if clash is not None and clash is ref:  # A1: a part exported under its own name names one thing
            clash = None
        if clash is None and name in self._param_specs:  # the chair's `fold` drive and its `folding` linkage
            raise DuplicateNameError(
                f"'{name}' is already a parameter; ports and parameters share one namespace (self.{name}, the path "
                f"{self.path}.{name} and -o {name}= all name the parameter), pick another port name, like "
                f"'{name}_port' (a motion's port is often named for the motion: 'folding' beside a 'fold' angle)",
                path=self.path, source=source,
            )
        if clash is not None:
            what, kind = ("a feature", "features") if isinstance(clash, Feature) else ("a child part", "parts")
            raise DuplicateNameError(
                f"'{name}' is already {what}; ports and {kind} share one namespace, pick another port name",
                path=self.path, source=source,
            )
        method = _method_of(type(self), name)
        if method is not None:  # the orrery probe: `self.arm.relay` read the method, never the port
            raise DuplicateNameError(
                f"'{name}' is already a method of {method.__name__}; ports and methods share one namespace "
                f"(self.{name} reads the method): rename the method (make_{name}) or pick another port name",
                path=self.path, source=source,
            )
        if isinstance(ref, (Part, PartPattern)) or hasattr(type(ref), "motion_kind"):  # A1: an export
            return self._export(name, ref, face, hardware, load, source, power, pins, isolated, common)
        if isinstance(ref, Port):
            if ref.kind in ("part", "motion") and (hardware is not None or load is not None or face is not None
                                                   or power is not None or pins is not None or isolated is not None
                                                   or common is not None):
                # refused: an export takes none
                return self._export(name, ref, face, hardware, load, source, power, pins, isolated, common)
            if ref.owner._owner is not self:
                raise EncapsulationError(
                    f"port {self.path}.{name} uses {ref}, which is internal to {ref.owner.path}; "
                    "only a port of a direct child can be forwarded",
                    source=source,
                )
            # A forwarded port carries the hardware of the port it forwards,
            # unless the caller overrides it here.
            forwarded = hardware if hardware is not None else ref.hardware
            loaded = ref.load if load is None else _load(load, ref.kind, f"{self.path}.{name}", source)
            made = Export if ref.kind in ("part", "motion") else Port  # B4: a re-exported part stands for it
            for what, given in (("pins", pins), ("isolated", isolated), ("common", common)):  # one terminal: the child's
                if given is not None:
                    raise PinError(f"{what}= on a forwarded port would give the child's terminal a second {what}: "
                                   f"declare them on the child's own port {ref.owner.path}.{ref.name}",
                                   path=f"{self.path}.{name}", code="bad-pin", source=source)
            powered = ref.power if power is None else power
            pinned = ref.pins
            if pinned and (power is not None or hardware is not None):  # the child's pins held against the new
                pinned = check_pins(pinned, powered, forwarded, path=f"{self.path}.{name}")
            self._ports[name] = made(self, name, ref.ref, via=ref, hardware=forwarded, kind=ref.kind, face=ref.face,
                                     load=loaded, own_load=load is not None, power=powered, pins=pinned,
                                     isolated=ref.isolated, common=ref.common)
            return self._ports[name]
        kind, local = self._port_kind(name, ref, source)
        loaded = None if load is None else _load(load, kind, f"{self.path}.{name}", source)
        if face is not None and kind != "pattern":
            raise ModelError(f"face= is for a hole-pattern port (a Holes feature), got {_what(ref)}",
                             path=f"{self.path}.{name}", code="bad-port", source=source)
        self._check_local(local, f"port {self.path}.{name} uses", source)
        if face is not None:
            if not isinstance(face, Ref):
                raise ModelError(
                    f"face= must be one planar face of {self.path} parallel to the drilled plane, like "
                    f"self.board.bottom, got {_what(face)}",
                    path=f"{self.path}.{name}", code="bad-port", source=source,
                )
            self._check_local(face, f"port {self.path}.{name} face= uses", source)
        pinned = () if pins is None else check_pins(pins, power, hardware, path=f"{self.path}.{name}")
        self._ports[name] = Port(self, name, ref, hardware=hardware, kind=kind, face=face, load=loaded, power=power,
                                 pins=pinned, isolated=bool(isolated), common=common is not False)
        return self._ports[name]

    def _export(self, name: str, ref: object, face, hardware, load, source: str | None, power=None, pins=None,
                isolated=None, common=None) -> Port:
        """`self.port(name, part)` or `self.port(name, motion)` (A1 spec §2): a part port exports a child part or
        part pattern (or re-exports a direct child's export: `self.head.pen`) for the parent's checks; a motion
        port a `mech.Slide`, `Swing`, `Follower` or `Train` whose parts are this assembly's own children (or
        re-exports a direct child's motion port). Exports are for checks only: no face=, hardware=, load=, power=,
        pins=, isolated= or common=."""
        path = f"{self.path}.{name}"
        for what, given in (("face", face), ("hardware", hardware), ("load", load)):
            if given is not None:
                raise ModelError(f"{what}= is for a face, datum, frame or hole-pattern port; a part or motion port "
                                 f"exports it for the parent's checks only", path=path, code="bad-port", source=source)
        if power is not None:
            raise ModelError("power= is for a face, datum, frame or hole-pattern port; a part or motion port exports "
                             "it for the parent's checks only: give power= on the child's own port", path=path,
                             code="bad-port", source=source)
        for what, given in (("pins", pins), ("isolated", isolated), ("common", common)):
            if given is not None:
                raise ModelError(f"{what}= is for a face, datum, frame or hole-pattern port; a part or motion port "
                                 f"exports it for the parent's checks only: give {what}= on the child's own port",
                                 path=path, code="bad-port", source=source)
        motion = not isinstance(ref, (Part, PartPattern))
        kind = "motion" if motion else "part"
        holder = _holder(ref)
        if motion:
            parts = tuple(ref.ported_parts())
            if all(p._owner is self for p in parts):
                self._ports[name] = Export(self, name, ref, kind="motion")
                return self._ports[name]
            stray = next((p for p in parts if p._owner is not holder), None)
            if holder is None or stray is not None or not any(v is ref for v in vars(holder).values()):
                stray = stray or next(p for p in parts if p._owner is not self)
                raise ModelError(
                    f"port {path} exports a {type(ref).__name__}, which moves {stray.path}, not a child of {self.path}: a motion "
                    f"port exports a motion of this assembly's own children (declare it in the build() of the "
                    f"assembly holding {stray._name}, and export it there), or re-exports a direct child's motion "
                    f"port (self.port(\"{name}\", self.<child>.<its port>))", path=path, code="bad-port", source=source)
        elif holder is self:
            self._ports[name] = Export(self, name, ref, kind="part")
            return self._ports[name]
        child = holder
        while child is not None and child._owner is not self:
            child = child._owner
        if child is None:
            raise ModelError(f"port {path} exports {ref.path}, which is not below {self.path}: export a child part "
                             f"(self.port(\"{name}\", self.<child>))", path=path, code="bad-port", source=source)
        via = _exporting(child, ref)
        shown = ref.path if not motion else f"{holder.path}.{_own_name(holder, ref)}"
        missing = export_gap(self, ref)
        if holder is not child:  # named through the child's insides (self.gantry.head.pen): one level at a time
            line = f'self.port("{name}", {one_level(self, ref)}) in {build_name(self)}'
            hint = f"{export_hint(missing)}, then {line}" if missing else f"forward its export instead: {line}"
            raise EncapsulationError(f"port {path} names {shown} through the insides of {child.path}; a port "
                                     f"forwards a direct child's export, a level at a time: {hint}" + ADDRESSING,
                                     path=path, source=source)
        if via is None:
            raise EncapsulationError(f"port {path} uses {shown}, which {child.path} does not export: "
                                     f"{export_hint(missing)}" + ADDRESSING, path=path, source=source)
        self._ports[name] = Export(self, name, ref, via=via, kind=kind)
        return self._ports[name]

    def _port_kind(self, name: str, ref: object, source: str | None) -> tuple[str, object]:
        """The kind of a port on `ref`, and the reference whose owner the
        encapsulation check reads (a datum's `DatumRef`)."""
        from aicad.core.datums import Datum, DatumPattern, DatumRef  # datums imports this module

        path = f"{self.path}.{name}"
        if isinstance(ref, DatumPattern):
            raise ModelError(
                f"port() takes one frame; {ref.path} is a pattern of {ref.count} datums: use {ref.name}[i]",
                path=path, code="bad-port", source=source,
            )
        if isinstance(ref, (Datum, DatumRef)):
            datum = ref.datum if isinstance(ref, DatumRef) else ref
            return ("frame" if datum.kind == "frame" else "datum"), (ref if isinstance(ref, DatumRef)
                                                                     else DatumRef(datum, None))
        if isinstance(ref, Ref):
            return "face", ref
        from aicad.core.features import Holes  # features imports this module

        if isinstance(ref, Holes):
            return "pattern", ref.wall  # the encapsulation check reads the feature's owner
        raise ModelError(f"port() takes a face, a datum, a frame, a Holes feature, a child part or a mech motion, "
                         f"got {_what(ref)}", path=path, code="bad-port", source=source)

    def allow(self, code: str, reason: str | None = None, *, on: object = None) -> None:
        """Inside `build()`: accept diagnostic `code` on this part and its
        descendants, e.g. `self.allow("potential-overhang", reason="printed
        on its side")`. Matching diagnostics keep their level but carry the
        reason and do not fail the build. A reason is required. Only the
        lints (`ALLOWABLE`) can be allowed: errors that stop the build cannot,
        but a CNC lint's error can (R2: `ALLOWABLE_ERRORS`; it fails the build
        until allowed).
        An allow that suppresses nothing in a build is reported there as an
        info `unused-allow` at this line.

        `on` (M2d) narrows it to one thing of this part: a feature, a
        feature-pattern instance (`self.fins[1]`), a face ref
        (`self.lip.side`), a port (what `self.port(...)` returned), a
        direct child part (a `Tool`, for `opening-too-small`; or any child,
        for whatever its features and ports are flagged with and the faces
        cut into it), or a `Cut` of this assembly (`self.usb`,
        `self.usb.cut_by("plug")`: the faces that cut made in its target,
        L1). It then suppresses a `code` diagnostic only when everything the
        diagnostic flagged (`Diagnostic.flags`: the features behind a body
        lint's faces, a port lint's port) is `on` or inside it (a pattern's
        instances, a face ref's faces, a port's forwarders). A wall between
        a face of the part's own and a face a cut made is flagged by both:
        an allow on the feature or on the cut covers it. Several scoped
        allows of one code coexist, each reported on its own when unused.
        Anything not of this part is `bad-allow`."""
        source = caller_source()
        if _recording.get() is not self:
            raise ModelError(
                "allow() can only be called inside build(), on the part being built (self.allow(...)); "
                "an allow covers that part and its descendants",
                path=self.path, code="bad-allow", source=source,
            )
        if not isinstance(code, str) or code not in ALLOWABLE:
            if isinstance(code, str) and code in STOPPING:
                why = f"'{code}': it is an error that stops the build; fix the model instead"
            elif code == "unused-allow":
                why = f"'{code}': it reports on allow() itself; remove the allow it names instead"
            elif isinstance(code, str) and code in ADVISORY:
                why = f"'{code}': it is advice that never fails the build; act on it instead"
            else:
                why = f"{code!r}: not a diagnostic code that can be allowed"
            raise ModelError(
                f"cannot allow {why} (allowable: {', '.join(ALLOWABLE)})",
                path=self.path, code="cannot-allow", source=source,
            )
        if not isinstance(reason, str) or not reason.strip():
            raise ModelError(
                f"allow('{code}') needs a reason, e.g. self.allow('{code}', reason=\"printed on its side\")",
                path=self.path, code="allow-needs-reason", source=source,
            )
        if on is not None:
            if code not in SCOPABLE:
                raise ModelError(
                    f"allow('{code}', on=...): a {code} diagnostic flags nothing narrower than its part, so it is "
                    f"allowed on the whole part: self.allow('{code}', reason=...) without on= (on= takes "
                    f"{', '.join(SCOPABLE)})",
                    path=self.path, code="bad-allow", source=source,
                )
            self._check_allow_target(code, on, source)
            # an identical allow (the same code on the same thing, even through a fresh ref) replaces the earlier
            self._scoped_allows[:] = [a for a in self._scoped_allows if not (a.code == code and same_target(a.on, on))]
            self._scoped_allows.append(ScopedAllow(code, reason.strip(), on, source))
            return
        self._allows[code] = reason.strip()
        self._allow_sources[code] = source

    def machined(self, *on: object) -> None:
        """Inside `build()` of a cast or moulded part: the faces machined after casting or moulding, each a feature, a
        feature-pattern instance or a face ref of this part (`self.machined(self.ways.top, self.jaw.right)`), as
        `allow(on=)` names them. The casting and moulding lints leave them out (a machined face needs no draft, and
        its corners are the cutter's), and a casting's fab pack lists them with the `[cast] allowance` the pattern
        adds there. A cast part's `Holes` are always drilled: they need no marking; a moulded part's are cored by
        pins (`mould-core-pin`) unless marked here (a hole drilled in the moulding). Anything not of this part is
        `bad-allow`."""
        source = caller_source()
        if _recording.get() is not self:
            raise ModelError("machined() can only be called inside build(), on the part being built "
                             "(self.machined(self.base.bottom))", path=self.path, code="bad-allow", source=source)
        if not on:
            raise ModelError("machined() names at least one feature, instance or face of this part: "
                             "self.machined(self.base.bottom)", path=self.path, code="bad-allow", source=source)
        for target in on:
            if isinstance(target, Part):
                raise ModelError("machined() names this part's own features, instances or faces, not a part",
                                 path=self.path, code="bad-allow", source=source)
            self._check_allow_target("machined", target, source)
            self._machined.append((target, source))

    def fit(self, on: object, cls: str, *, needs=None) -> None:
        """Inside `build()`: the ISO 286 class of a round diameter of this part (`self.fit(self.seat_a, "k6")` on a
        turned step, `self.fit(self.bore, "H7")` on a bore), on the feature, instance or face ref that makes it.
        Metadata only: the model stays at its nominal size. `mech.fits_ok(self)` in an assembly's checks() reads each
        declared fit against what sits on it there (a bearing's ring by ISO 492, a bore's class) and names the fit's
        kind; the drawing's diameter reads `⌀15 k6 (+0.012/+0.001)`. A lower-case class is a shaft's, an upper-case
        one a hole's. `needs` (`"clearance"`, `"transition"`, `"interference"` or a tuple of them) is the kind this
        diameter's mates ask for when no rule of `fits_ok` knows it (a bearing's inner ring: transition or
        interference; a hub on a keyed seat: transition; anything else: clearance), a pressed-on hub's
        `needs="interference"`. Anything not of this part is `bad-allow`."""
        from aicad.core.iso286 import ToleranceError, parse_fit

        source = caller_source()
        if _recording.get() is not self:
            raise ModelError("fit() can only be called inside build(), on the part being built "
                             "(self.fit(self.seat_a, \"k6\"))", path=self.path, code="bad-fit", source=source)
        if isinstance(on, Part):
            raise ModelError("fit() names this part's own feature, instance or face that makes the diameter, not a "
                             "part: self.fit(self.seat_a, \"k6\")", path=self.path, code="bad-fit", source=source)
        try:
            parse_fit(cls)
        except ToleranceError as err:
            raise ModelError(f"fit(): {err.message}", path=self.path, code="bad-fit", source=source) from None
        kinds = ("clearance", "transition", "interference")
        wanted = (needs,) if isinstance(needs, str) else tuple(needs) if isinstance(needs, (tuple, list)) else needs
        if wanted is not None and (not wanted or any(k not in kinds for k in wanted)):
            raise ModelError(f"fit() needs= is {', '.join(map(repr, kinds))} or a tuple of them, got "
                             f"{value_text(needs)}", path=self.path, code="bad-fit", source=source)
        self._check_allow_target("fit", on, source)
        # a later declaration of the same case replaces: one tube carries a shaft class (its outside) and a hole's
        shaft = cls.strip()[:1].islower()
        self._fits[:] = [f for f in self._fits if not (same_target(f[0], on) and f[1][:1].islower() == shaft)]
        self._fits.append((on, cls.strip(), wanted, source))

    @property
    def declared_fits(self) -> list:
        """`[(target, class, needs, source)]`: every `fit()` of this part's `build()`, in order."""
        return list(self.record()._fits)

    @property
    def machined_faces(self) -> list:
        """`[(target, source)]`: every `machined()` target of this part's `build()`, in order."""
        return list(self.record()._machined)

    def cored(self, *on: object, core: str = "core") -> None:
        """Inside `build()` of a cast or moulded part: the faces a core forms, not the mould's outer pieces (a tire's
        inside, formed by its curing bladder; a casting's cored passage), each a feature, a feature-pattern instance or
        a face ref of this part, as `allow(on=)` names them. `core` names it (`"bladder"`). The casting and moulding
        lints read no draft or way out for these faces: the core is collapsed, pulled or broken out. Anything not of
        this part is `bad-allow`."""
        source = caller_source()
        if _recording.get() is not self:
            raise ModelError("cored() can only be called inside build(), on the part being built "
                             "(self.cored(self.body.side[\"inner\"], core=\"bladder\"))", path=self.path,
                             code="bad-allow", source=source)
        if not on:
            raise ModelError("cored() names at least one feature, instance or face of this part: "
                             "self.cored(self.body.side[\"inner\"], core=\"bladder\")", path=self.path,
                             code="bad-allow", source=source)
        if not isinstance(core, str) or not core.strip():
            raise ModelError(f"cored() core= names the core, like \"bladder\", got {value_text(core)}", path=self.path,
                             code="bad-allow", source=source)
        for target in on:
            if isinstance(target, Part):
                raise ModelError("cored() names this part's own features, instances or faces, not a part",
                                 path=self.path, code="bad-allow", source=source)
            self._check_allow_target("cored", target, source)
            self._cored.append((target, core.strip(), source))

    @property
    def cored_faces(self) -> list:
        """`[(target, core, source)]`: every `cored()` target of this part's `build()`, in order."""
        return list(self.record()._cored)

    def mould_slide(self, *on: object, toward: object, name: str = "slide") -> None:
        """Inside `build()` of a moulded part: the faces a side action forms (a slide: a hole or window across the
        pull), each a feature, a feature-pattern instance or a face ref of this part, as `allow(on=)` names them. The
        slide is drawn out along `toward` (`"+x"` ... or (x, y, z), in the part's own axes); the moulding lints read
        those faces' draft and way out against it, and the fab pack cuts it as a piece of the mould. `name` names
        it."""
        from aicad.core.directions import direction

        source = caller_source()
        way = direction(toward, "mould_slide() toward", source)
        self._action("slide", on, name, source, way=way, toward=way, angle=0.0)

    def mould_lifter(self, *on: object, toward: object, angle: object = 8 * deg, name: str = "lifter") -> None:
        """Inside `build()` of a moulded part in a two-plate mould: the faces a lifter forms (an undercut inside the
        part, a snap's catch), each as `mould_slide()` names them. The lifter rides the ejection out of the half drawn
        against the pull, its rod `angle` (2deg to 20deg) off the pull, so against the part it moves only sideways:
        its faces are read for draft against `toward` made square to the pull (`aicad.processes.mould.mould.lifter_way`), and the fab
        pack gives the ejector stroke that frees them (`aicad.processes.mould.mould.lifter_stroke`)."""
        from aicad.core.directions import direction

        source = caller_source()
        side = direction(toward, "mould_lifter() toward", source)
        a = float(require(angle, "angle", "mould_lifter() angle", source).value)
        if not 2 <= a <= 20:
            raise ModelError(f"mould_lifter() angle is the lifter's angle off the pull, from 2deg to 20deg, got {a:g}deg",
                             path=self.path, code="bad-allow", source=source)
        self._action("lifter", on, name, source, way=None, toward=side, angle=a)

    def _action(self, kind: str, on: tuple, name: object, source, **kw) -> None:
        if _recording.get() is not self:
            raise ModelError(f"mould_{kind}() can only be called inside build(), on the part being built "
                             f"(self.mould_{kind}(self.entry, toward=\"+x\"))", path=self.path, code="bad-allow",
                             source=source)
        if not on:
            raise ModelError(f"mould_{kind}() names at least one feature, instance or face of this part: "
                             f"self.mould_{kind}(self.entry, toward=\"+x\")", path=self.path, code="bad-allow", source=source)
        if not isinstance(name, str) or not name.strip():
            raise ModelError(f"mould_{kind}() name= names it, like \"{kind}\", got {value_text(name)}", path=self.path,
                             code="bad-allow", source=source)
        for target in on:
            if isinstance(target, Part):
                raise ModelError(f"mould_{kind}() names this part's own features, instances or faces, not a part",
                                 path=self.path, code="bad-allow", source=source)
            self._check_allow_target(kind, target, source)
            self._actions.append(Action(kind, target, name.strip(), source, **kw))

    @property
    def actions(self) -> list:
        """`[Action]`: every `mould_slide()` and `mould_lifter()` target of this part's `build()`, in order."""
        return list(self.record()._actions)

    def _check_allow_target(self, code: str, on: object, source: str | None) -> None:
        """`allow(on=on)` names a feature, an instance, a face ref, a port or
        a direct child of this part: `bad-allow` otherwise."""
        owner = _allow_owner(on)
        if owner is self or (isinstance(on, Part) and on._owner is self):
            return
        if owner is None and not isinstance(on, Part):
            raise ModelError(
                f"allow('{code}', on=...) takes a feature, a pattern instance, a face ref, a port or a direct child "
                f"of {self.path}, got {_what(on)}",
                path=self.path, code="bad-allow", source=source,
            )
        child = owner
        while child is not None and child._owner is not self:
            child = child._owner
        whole = (f", or allow it on that whole child from here: self.allow('{code}', on=self.{child._name}, "
                 "reason=...)") if child is not None and child._name else ""
        raise ModelError(
            f"allow('{code}', on={_allow_text(on)}): {_allow_text(on)} is not of {self.path}; an allow on= narrows "
            f"to this part's own features, faces and ports: put it in the build() of the part that owns it "
            f"({owner.path}){whole}",
            path=self.path, code="bad-allow", source=source,
        )

    def follows(self, spec: "Spec", **roles: object) -> "Follows":
        """Inside `build()`: state that this part follows the spec card `spec` (M2e), binding the card's roles to
        this part's things: `self.follows(vesa.MIS_D(100), pad=self.back, holes=self.holes)`. A role takes what
        its kind says: `face` a face ref or a face port, `pattern` a `Holes` feature (or one hole of it) or a
        hole-pattern port, `feature` a feature or one pattern instance, `part` a part (this one, or an
        assembly's child). A part binds only its own features, faces and ports; an assembly binds its own ports,
        a direct child's ports, a direct child's face for a face role and its `Holes` (or one hole of it) for a
        pattern role, as it would the child's port of them (M2e card gaps A4), or the child itself; never a
        grandchild's. Every required role must be bound; `follows()` may be called again for another spec. The
        build then checks the card's rules against what is bound (M2e). Anything wrong is `bad-follows`, at this
        line."""
        from aicad.core.sources import SpecBase

        source = caller_source()

        def bad(message: str) -> ModelError:
            return ModelError(message, path=self.path, code="bad-follows", source=source)

        if _recording.get() is not self:
            raise bad("follows() can only be called inside build(), on the part being built (self.follows(spec, "
                      "role=...)); a part states what it follows as it is recorded")
        if not isinstance(spec, SpecBase):
            raise bad(f"follows() takes a Spec, a card's spec such as vesa.MIS_D(100), as its first argument, got "
                      f"{_what(spec)}; the cards are listed by `aicad card`")
        by_name = {role.name: role for role in spec.roles}
        for name, value in roles.items():
            role = by_name.get(name)
            if role is None:
                close = difflib.get_close_matches(name, list(by_name), n=3, cutoff=0.5)
                hint = f"; did you mean {', '.join(repr(c) for c in close)}?" if close else ""
                raise bad(f"{spec} has no role '{name}'{hint} (roles: {', '.join(by_name) or 'none'})")
            self._check_follows_binding(spec, role, value, bad)
        missing = [role for role in spec.roles if not role.optional and role.name not in roles]
        if missing:
            listed = "; ".join(f"'{r.name}' ({r.doc})" for r in missing)
            raise bad(f"{spec}: required role(s) not bound: {listed}; bind them, as in self.follows(spec, "
                      f"{missing[0].name}=...)")
        ordered = {role.name: roles[role.name] for role in spec.roles if role.name in roles}
        record = Follows(spec, ordered, source)
        self._follows.append(record)
        return record

    def _check_follows_binding(self, spec: "Spec", role: "Role", value: object, bad: Callable) -> None:
        """`value` for `role` of `spec`: the right kind of thing, and this part's to bind: `bad-follows` otherwise."""
        from aicad.core.features import Holes  # features imports this module

        name, kind = role.name, role.kind
        takes = {
            "face": (isinstance(value, Ref) or (isinstance(value, Port) and value.kind == "face"),
                     "a face (self.base.top) or a face port"),
            "pattern": ((isinstance(value, Holes) or (isinstance(value, FeatureInstance)
                                                       and isinstance(value.feature, Holes))
                         or (isinstance(value, Port) and value.kind == "pattern")),
                        "a Holes feature (or one hole of the pattern, self.holes[1]) or a hole-pattern port"),
            "feature": (isinstance(value, (Feature, FeatureInstance)),
                        "a feature (self.rib) or one instance of a feature pattern"),
            "part": (isinstance(value, Part), "a part: this one, or a child of this assembly"),
        }
        # a role may take several kinds (M2e Task 8: "face or part"): any of them
        ok = any(takes[k][0] for k in role.kinds)
        wants = "; or ".join(takes[k][1] for k in role.kinds)
        if not ok:
            raise bad(f"{spec}: role '{name}' ({role.doc}) is a {kind} role and takes {wants}, got {_what(value)}")
        if isinstance(value, Part):
            if value is self or value._owner is self:
                return
            raise bad(f"{spec}: role '{name}' got {_what(value)} ({value.path}), which is neither {self.path} nor "
                      f"one of its children; a part role takes this part or a direct child")
        owner = _allow_owner(value)
        if owner is None:
            raise bad(f"{spec}: role '{name}' got {_what(value)}, which no part owns yet; assign it to self.<name> "
                      f"first")
        if owner is self:
            return
        child = isinstance(self, Assembly) and owner._owner is self
        # an assembly binds a direct child's ports, its faces for a face role and its Holes for a pattern role, as
        # it would the child's port of them (M2e card gaps A4)
        if child and (isinstance(value, Port) or any(takes[k][0] for k in ("face", "pattern") if k in role.kinds)):
            return
        if child:
            ports = ", ".join(owner.ports) or "none"
            what = (f"; bind one of its ports ({ports}), its face for a face role, its Holes feature for a pattern "
                    f"role, or the child itself for a part role")
        else:
            what = (f"; a part binds only its own features, faces and ports: call follows() in the build() of the "
                    f"part that owns it ({owner.path})")
        raise bad(f"{spec}: role '{name}' got {_what(value)}, which belongs to {owner.path}, not {self.path}{what}")

    @property
    def follows_records(self) -> list["Follows"]:
        """Every `follows()` made in this part's `build()`, in order."""
        return list(self.record()._follows)

    @property
    def scoped_allows(self) -> list["ScopedAllow"]:
        """Every `allow(..., on=...)` made in this part's `build()`, in order."""
        return list(self.record()._scoped_allows)

    @property
    def allows(self) -> dict[str, str]:
        """`code -> reason` for every `allow()` made in this part's `build()`."""
        return dict(self.record()._allows)

    def params(self) -> dict[str, object]:
        return {name: getattr(self, name) for name in self._param_specs}

    @property
    def features(self) -> list[Feature]:
        return list(self.record()._features)

    @property
    def children(self) -> dict[str, "Part"]:
        return dict(self.record()._children)

    @property
    def ports(self) -> dict[str, Port]:
        return dict(self.record()._ports)

    @property
    def joints(self) -> list[Joint]:
        """The joints (and deprecated mates) this part's `build()` recorded, in order."""
        return list(self.record()._joints)

    @property
    def mates(self) -> list[Joint]:
        """`joints`, by its 1d name."""
        return self.joints


def _copy_of(part: Part) -> Part:
    """An unassigned, unrecorded copy of `part`: same class, params and
    external state (as `aicad._build._fresh_copy`), unplaced."""
    copy = type(part)(**part.params())
    object.__setattr__(copy, "_call_source", part._call_source)
    for name, value in part._external.items():
        setattr(copy, name, value)
    return copy


class PartPattern(PatternMixin):
    """A pattern of one part class (spec §3.5), from `Part.at_each(poses)`
    or `Part.on(pattern)`: `prototype` is the part it was made from, and
    once assigned to `self.<name>`, `instances` are its copies `<name>[0]`
    ... in index order (`pattern[i]`). Every instance has the prototype's
    params: one class, one set of params, one cache key, so the body is
    built once. `placement` is the pattern's placement (poses or targets)."""

    _NOUN = "instances"

    def __init__(self, prototype: Part, placement: Placement, how: str):
        self.prototype = prototype
        self.placement = placement
        self._how = how
        self._source = placement.source
        self._name: str | None = None
        self._owner: Part | None = None
        self.instances: list[Part] = []
        note_made(self)

    @property
    def mass(self):
        """The evaluated mass of its instances inside `checks()` (G2b: `aicad.checks.mass(self)`)."""
        from aicad.core.declaration import mass

        return mass(self)

    @property
    def count(self) -> int:
        return self.placement.count

    @property
    def name(self) -> str | None:
        return self._name

    @property
    def owner(self) -> Part | None:
        """The part the pattern is assigned to, or None."""
        return self._owner

    @property
    def path(self) -> str:
        if self._owner is None:
            return f"{self._name or _snake(type(self.prototype).__name__)}"
        return f"{self._owner.path}.{self._name}"

    def _instance(self, i: int) -> Part:
        if self._owner is None:
            raise ModelError(
                f"{self.path}: assign the pattern to self.<name> before using its instances",
                code="unassigned-feature", source=caller_source(),
            )
        return self.instances[i]

    def _again(self, method: str):
        raise ModelError(
            f"{self.path} is already a pattern (by {self._how} at {self._source}); .{method}() cannot follow it: "
            "place the part first, then add the poses, as in Post().on(frame).at_each(poses)",
            code="bad-feature-args", source=caller_source(),
        )

    def at_each(self, *args, **kwargs):
        self._again("at_each")

    def on(self, *args, **kwargs):
        self._again("on")

    def at(self, *args, **kwargs):
        self._again("at")

    def __str__(self) -> str:
        return self.path

    def __repr__(self) -> str:
        return f"<PartPattern {self.path}: {self.count} x {type(self.prototype).__name__}>"


def _example(value) -> str:
    """A param value as it reads in code: `4*mm`, `M4`."""
    if isinstance(value, Quantity):
        return f"{value.value:g}*{'mm' if value.dim == 'length' else 'deg'}"
    return str(value)


def class_state(cls: type, render=repr) -> list[list]:
    """`[Class.name, render(value)]` (default `repr`) of the public data
    attributes of `cls` and its bases outside aicad (a `W = 5 * mm` another
    module may reassign)."""
    out = []
    for klass in cls.__mro__:
        module = getattr(klass, "__module__", "")
        if klass is object or module == "aicad" or module.startswith("aicad."):
            continue
        for name, value in sorted(vars(klass).items()):
            if name.startswith("_") or callable(value) or hasattr(type(value), "__get__"):
                continue
            out.append([f"{klass.__qualname__}.{name}", render(value)])
    return out


def moved_child(part: "Part", port: Port) -> "Part | None":
    """Which of `part`'s direct children `port` ultimately moves, following
    any forwarding declared at `part`'s own level (a port forwarded by
    `self.port(name, self.child.some_port)` has `owner is part`, so it takes
    one more hop through `via` to reach the child). `None` means `port` is
    `part`'s own, native port: its own body, which never moves."""
    while port.owner is part:
        if port.via is None:
            return None
        port = port.via
    return port.owner


@dataclass(frozen=True, eq=False)
class Follows:
    """One `follows(spec, **roles)` (M2e Task 2): the spec and what each of its roles is bound to (in the card's
    order), and the line of the call."""

    spec: "Spec"
    roles: dict[str, object]
    source: str | None = None


@dataclass(frozen=True, eq=False)
class ScopedAllow:
    """One `allow(code, reason, on=on)` (M2d Task 3) and its line."""

    code: str
    reason: str
    on: object
    source: str | None = None

    @property
    def text(self) -> str:
        return _allow_text(self.on)


def _allow_owner(on: object) -> "Part | None":
    """The part `on` (an `allow(on=)` target) belongs to, or None when it
    is not a feature, instance, face ref or port."""
    if isinstance(on, Port):
        return on.owner
    if isinstance(on, FeatureInstance):
        return on.feature.owner
    if isinstance(on, Ref):
        return on.node.owner
    if isinstance(on, Feature):
        return on.owner
    return None


def same_target(a: object, b: object) -> bool:
    """Whether two `allow(on=)` targets name the same thing: the same
    object, equal instances, or face refs with equal tags."""
    if a is b or (isinstance(a, FeatureInstance) and a == b):
        return True
    return isinstance(a, Ref) and isinstance(b, Ref) and a.tag == b.tag


@dataclass(frozen=True)
class FlagSets:
    """One flag of a body lint whose faces are flagged two ways (L1): by
    the part's own features (`own`, the tag latest in its timeline on
    each face, as before cuts were read) and by its parent's cuts into it
    (`cuts`). An allow covers it when it covers every flag of either set,
    so an allow on the part's feature reads a wall a cut ends as it always
    did, and one on the cut covers it too."""

    own: frozenset
    cuts: frozenset


def allow_covers(on: object, flag: object) -> bool:
    """Whether `flag` (one of a diagnostic's `flags`) is `on` (an
    `allow(on=)` target) or inside it: an instance or a face tag of the
    feature `on`, a face tag of the instance `on`, a face tag the face ref
    `on` names, or the port a forwarding port `on` re-exposes; or, for a
    child part `on`, anything of it or its descendants (M2d Task 8) and
    the faces a cut made in them (L1); for `FlagSets`, every flag of
    either of its sets."""
    if isinstance(flag, FlagSets):
        return any(group and all(allow_covers(on, f) for f in group) for group in (flag.own, flag.cuts))
    if flag is on or (isinstance(flag, FeatureInstance) and flag == on):
        return True
    if isinstance(on, Part):  # a direct child, from its assembly: everything of it and its descendants
        from aicad.refs.tags import Tag

        cut_into = getattr(getattr(flag, "feature", None), "target", None) if isinstance(flag, Tag) else None
        owner = (cut_into if isinstance(cut_into, Part)  # L1: a cut's face is its target's
                 else flag.owner if isinstance(flag, Port) else flag.feature.owner
                 if isinstance(flag, (FeatureInstance, Tag)) else flag if isinstance(flag, Part)
                 else flag.owner if isinstance(flag, Feature) else None)  # R2: a screw_fits' into= holes
        while owner is not None and owner is not on:
            owner = owner._owner
        return owner is on
    if isinstance(on, Port):
        via = on.via
        while via is not None:
            if via is flag:
                return True
            via = via.via
        return False
    from aicad.refs.tags import Tag  # refs is pure

    if isinstance(on, FeatureInstance):
        return isinstance(flag, Tag) and flag.feature is on.feature and flag.index == on.index
    if isinstance(on, Ref):
        return isinstance(flag, Tag) and on.tag.matches(flag)
    if isinstance(on, Feature):
        return (isinstance(flag, FeatureInstance) and flag.feature is on) or (
            isinstance(flag, Tag) and flag.feature is on)
    return False


def _allow_text(on: object) -> str:
    """How a message names an `allow(on=)` target: its path."""
    return str(on)


# `port(load=)`'s spellings beyond the six axis directions (M2d Task 3).
LOAD_WORDS = {"down": "-z", "up": "+z"}


def _load(value: object, kind: str, path: str, source: str | None) -> tuple[float, float, float]:
    """`port(load=value)` as a unit vector: an axis direction, `"down"`
    (`"-z"`), `"up"` (`"+z"`) or a non-zero `(x, y, z)`, normalised; a
    hole-pattern port takes none. `bad-port` otherwise."""
    from aicad.core.directions import DIRECTIONS, direction  # directions imports graph, as this module does

    if kind == "pattern":
        raise ModelError(
            "load= is for a face, datum or frame port; a hole-pattern port carries no load (put the load on the "
            "face the mating part bears on)", path=path, code="bad-port", source=source,
        )
    if isinstance(value, str) and value in LOAD_WORDS:
        value = LOAD_WORDS[value]
    try:
        return direction(value, "load", source)
    except ModelError:
        names = ", ".join(f'"{n}"' for n in (*DIRECTIONS, *LOAD_WORDS))
        raise ModelError(f"load must be one of {names} or a non-zero (x, y, z), got {value_text(value)}",
                         path=path, code="bad-port", source=source) from None


def _bolt(hardware: object) -> object:
    """The bolt a port's hardware takes: an insert's (`M3_HEATSET.bolt` is
    `M3`), anything else itself. Two ports mate when these agree."""
    return hardware.bolt if getattr(hardware, "kind", None) == "insert" else hardware


def _same_hardware(a: object, b: object) -> bool:
    """Whether two ports' hardware take the same bolt (`_bolt` of each): two bolts match by thread, their `d` and
    `pitch` (a pitch of None matches any), so a flat head mates the insert its socket-head twin takes (M6a);
    anything else by equality."""
    a, b = _bolt(a), _bolt(b)
    if getattr(a, "kind", None) == "bolt" and getattr(b, "kind", None) == "bolt":
        return a.d == b.d and (a.pitch is None or b.pitch is None or a.pitch == b.pitch)
    return a == b


def _hardware_text(hardware: object) -> str:
    bolt = _bolt(hardware)
    return str(hardware) if bolt is hardware else f"{hardware}, for {bolt}"


def _method_of(cls: type, name: str) -> type | None:
    """The class below aicad's own bases (`Part`, `Assembly` and `aicad.core`) that defines `name` as a method or
    property, or None: a port of that name could never be read, the class attribute shadowing it."""
    for klass in cls.__mro__:
        if klass.__module__.startswith("aicad.core") or klass is object:
            return None
        if isinstance(vars(klass).get(name), (types.FunctionType, property, classmethod, staticmethod)):
            return klass
    return None


def _joins_text(part: "Part", anchor: Port, moving: Port) -> str:
    """What each of two mismatched ports joins, for a `port-mismatch` (probe FINDINGS quick fix 4): a spec's own
    `joins` (`(what, call)`: a T-nut's slot and a bracket's face each join an extrusion's slot, `call` the joint with
    `{port}` for the port's name from `part`), else a port of the same hardware (a bolt's: a port for that bolt), or
    one with none."""
    said = []
    for port in (anchor, moving):
        name = relative_name(part, port)
        joins = getattr(type(port.hardware), "joins", None)
        if isinstance(joins, tuple):
            said.append((joins[0], joins[1].format(port=name)))
            continue
        bolt = _bolt(port.hardware)
        said.append((f"a port for {bolt}" if getattr(bolt, "kind", None) == "bolt" else
                     f"a port with {port.hardware} hardware", None))
    (what_a, call_a), (what_b, call_b) = said
    a, b = relative_name(part, anchor), relative_name(part, moving)
    if call_a and call_b:
        if what_a == what_b:
            return f"each joins {what_a}, not the other: {call_a}, {call_b}"
        return f"{a} joins {what_a}: {call_a}; {b} {what_b}: {call_b}"
    with_a, with_b = (f" ({call})" if call else "" for call in (call_a, call_b))
    return f"{a} joins {what_a}{with_a} and {b} {what_b}{with_b}, or either a port with no hardware"


def _what(value: object) -> str:
    """A value as a joint or port message shows it: a named node as `the
    Box 'base'`, an unnamed one by its type, a ref or port by its path,
    anything else by repr."""
    from aicad.core.datums import DatumRef  # datums imports this module
    from aicad.core.graph import Node

    if isinstance(value, Node):
        name = getattr(value, "_name", None)
        return f"the {type(value).__name__} '{name}'" if name else f"a {type(value).__name__}"
    if isinstance(value, (Ref, Port, DatumRef)):
        return str(value)
    if isinstance(value, Quantity):
        return value_text(value)  # 3mm, never Quantity(value=3.0, ...)
    return repr(value)


def _param_note(part: "Part", value: object) -> str:
    """Why a Quantity is not a frame, for a joint's or `.on()`'s message:
    `self.tray.floor` returns tray's parameter `floor` (a port cannot share
    its name), so name it. The value is traced by identity to a parameter of
    one of `part`'s direct children or of `part` itself; when it cannot be
    traced, the note only names its dimension (a length, an angle). A shared default makes several
    parameters match: they are all listed. Empty for anything
    that is not a Quantity."""
    if not isinstance(value, Quantity):
        return ""
    owners = [(f"{key}.", child) for key, child in part.__dict__.get("_children", {}).items()]
    found = []  # (path, owner's name): default values are shared objects, so collect every match
    for prefix, owner in [*owners, ("", part)]:
        for name in getattr(owner, "_param_specs", {}):
            if owner.__dict__.get(name) is value:
                found.append((f"{prefix}{name}", prefix.removesuffix(".") or type(part).__name__))
    tail = "not a face or port; ports and parameters share one namespace"
    if len(found) == 1:
        path, whose = found[0]
        return f": {path} is a parameter of {whose}, {tail}"
    if found:
        return f": {' or '.join(p for p, _ in found)} are parameters, {tail}"
    return f" (a{'n' if value.dim[0] in 'aeiou' else ''} {value.dim}, not a face or port)"


def _origin_port(child: "Part") -> "Port | None":
    """The port `child` declared on its own origin (`self.port("origin",
    self.origin)`, spec §3.2), or None: a parent reaches a child's origin
    only through it."""
    origin = child.__dict__.get("_origin")
    if origin is None:
        return None
    return next((p for p in child.ports.values() if p.via is None and p.ref is origin), None)


def _joint_end(part: "Part", value: object, end: str, how: str, source: str | None) -> object:
    """`value` as a joint's `anchor` or `moving`: a port as itself; a datum
    of `part` (anchor only) as itself; a direct child's origin as the port
    that child declared on it. Anything else is `bad-joint`, and a child's
    face, datum or origin that is not a port is `encapsulation`."""
    from aicad.core.datums import Datum, DatumPattern, DatumRef, Origin

    if isinstance(value, Port):
        if value.kind in ("part", "motion"):
            raise ModelError(f"{how} takes a face, datum, frame or hole-pattern port; {value} is "
                             f"{_KIND_NOUN[value.kind]}, an export for checks with no frame of its own: joint by a "
                             f"port on the part", path=part.path, code="bad-joint", source=source)
        return value
    if isinstance(value, (Datum, DatumRef)):
        datum = value.datum if isinstance(value, DatumRef) else value
        owner = datum._owner
        if isinstance(value, DatumPattern):
            raise ModelError(
                f"{how} needs one frame; {value.path} is a pattern of {value.count} datums: use {value.name}[i]",
                path=part.path, code="bad-joint", source=source,
            )
        if owner is None:
            raise ModelError(f"{how} uses {value}: assign that datum to self.<name> first", path=part.path,
                             code="unassigned-feature", source=source)
        if owner is part:
            if end == "moving":
                raise EncapsulationError(
                    f"{how} needs moving to be a port of one of {part.path}'s children, got {value}",
                    path=part.path, source=source,
                )
            return value
        if isinstance(datum, Origin) and owner._owner is part:
            port = _origin_port(owner)
            if port is not None:
                return port
            raise EncapsulationError(
                f"{how} uses {value}, the origin of the child part {owner.path}; a parent uses a child's origin "
                f"only through a port: declare self.port(\"origin\", self.origin) in {type(owner).__name__}",
                path=part.path, source=source,
            )
        ports = ", ".join(owner.ports) or "none"
        raise EncapsulationError(
            f"{how} uses {value}, which is internal to {owner.path}; use one of its ports ({ports})",
            path=part.path, source=source,
        )
    if isinstance(value, Ref):
        owner = value.node._owner
        if owner is not None and owner is not part:
            ports = ", ".join(owner.ports) or "none"
            raise EncapsulationError(
                f"{how} takes ports or datums, got {value}, which is internal to {owner.path}; use one of its "
                f"ports ({ports})",
                path=part.path, source=source,
            )
        raise ModelError(
            f"{how} takes ports or datums, got the face {value}; declare a port on it (self.port(name, {value}))",
            path=part.path, code="bad-joint", source=source,
        )
    owner = getattr(value, "_owner", None) if isinstance(value, Feature) else None
    if owner is not None and owner._owner is part:
        port = owner._ports.get(value._name)
        if port is not None and port.ref is value:  # a feature exported under its own name: its port
            return port
    raise ModelError(f"{how} takes ports or datums, got {_what(value)}{_param_note(part, value)}", path=part.path,
                     code="bad-joint", source=source)


def _joint(anchor: object, moving: object, offset, turn, flip, how: str, source: str | None, point=None) -> None:
    """Record a joint made by `how` (`"joint()"`, `"attach()"` or `"mate()"`) at `source`; `point` (attach's `at=`)
    the anchor's point in its part's own axes."""
    verb = how.removesuffix("()")
    part = _recording.get()
    if part is None:
        raise ModelError(f"{how} can only be called inside build()", code="bad-joint", source=source)
    anchor = _joint_end(part, anchor, "anchor", how, source)
    moving = _joint_end(part, moving, "moving", how, source)

    def target(port: Port) -> "Part | None":
        owner = moved_child(part, port)
        if owner is not None and owner._owner is not part:
            raise EncapsulationError(
                f"{how} needs ports of {part.path} or its children, got {port}", path=part.path, source=source
            )
        return owner

    anchor_child = target(anchor) if isinstance(anchor, Port) else None
    moving_child = target(moving)
    if moving_child is None:
        raise EncapsulationError(
            f"{how} needs moving to be a port of one of {part.path}'s children, got {moving}",
            path=part.path,
            source=source,
        )
    if anchor_child is moving_child:
        raise ModelError(
            f"cannot {verb} {moving_child.path} to itself", path=part.path, code="bad-joint", source=source
        )
    placed = moving_child.__dict__.get("_placed_by")
    if placed is not None:
        raise ModelError(
            f"{moving_child.path} is already placed (by {placed[0]} at {placed[1]})", path=moving_child.path,
            code="bad-joint", source=source,
        )
    earlier = next((j for j in part._joints if moved_child(part, j.moving) is moving_child), None)
    if earlier is not None:
        raise ModelError(
            f"{moving_child.path} is already placed by another {earlier._how.removesuffix('()')} "
            f"({earlier._how} at {earlier._source}); a part is placed once: for one part on two supports (a "
            f"shelf on two brackets) joint it to one, place the other support on it (joint(<the shelf's port>, "
            f"<the second bracket's port>, offset=...)), and check the second contact with gap(..., at_most=...)",
            path=part.path, code="bad-joint", source=source,
        )
    anchor_hw = anchor.hardware if isinstance(anchor, Port) else None
    if anchor_hw is not None and moving.hardware is not None and not _same_hardware(anchor_hw, moving.hardware):
        raise ModelError(
            f"{anchor} ({_hardware_text(anchor_hw)}) {'mated' if verb == 'mate' else 'joined'} to {moving} "
            f"({_hardware_text(moving.hardware)}): {_joins_text(part, anchor, moving)}",
            path=part.path,
            code="port-mismatch",
            source=source,
        )
    if isinstance(anchor, Port):
        # R1 batch 8 (M1): a part may refuse what joins one of its ports (a spindle's nut takes only a cutter in a
        # collet its nut holds): `_joint_rule(port name, other port, source)` on the declaring part's class.
        ends = (port_origin(anchor), port_origin(moving))
        for mine, other in (ends, ends[::-1]):
            rule = getattr(type(mine.owner), "_joint_rule", None)
            if rule is not None:
                rule(mine.owner, mine.name, other, source)
    if not isinstance(offset, (tuple, list)) or len(offset) != 3:
        raise ModelError(
            f"{how} offset must be (u, v, n), three lengths like (0*mm, 0*mm, 2*mm), got {value_text(offset)}",
            path=part.path, code="bad-joint", source=source,
        )
    if not isinstance(flip, bool):
        raise ModelError(f"{how} flip must be True or False, got {value_text(flip)}", path=part.path, code="bad-joint",
                         source=source)
    offset = tuple(to_mm(c, f"{verb} offset {axis}", source) for c, axis in zip(offset, "uvn"))
    anchor_kind = anchor.kind if isinstance(anchor, Port) else "datum"
    if (anchor_kind == "pattern") != (moving.kind == "pattern"):
        # A pattern port joins only a pattern port (spec §3.6).
        raise ModelError(
            f"{relative_name(part, anchor)} is {_KIND_NOUN[anchor_kind]}; {relative_name(part, moving)} is "
            f"{_KIND_NOUN[moving.kind]}",
            path=part.path, code="port-mismatch", source=source,
        )
    if moving.kind == "pattern" and (offset[0] != 0 or offset[1] != 0):
        raise ModelError(PATTERN_OFFSET, path=part.path, code="bad-joint", source=source)
    if point is not None and moving.kind == "pattern":
        raise ModelError(f"{how} of two hole patterns puts the holes on the holes, so it takes no at=; drop it",
                         path=part.path, code="bad-joint", source=source)
    got = Joint(anchor, moving, offset, 0.0 if turn is None else require(turn, "angle", f"{verb} turn", source).value,
                flip)
    object.__setattr__(got, "_source", source)
    object.__setattr__(got, "_how", how)
    # A pattern joint without `turn=` takes its one candidate turn, or is
    # `ambiguous-joint` (spec §3.6): evaluation needs to know it was not given.
    object.__setattr__(got, "_turn_given", turn is not None)
    object.__setattr__(got, "_point", point)
    part._joints.append(got)


def joint(anchor: object, moving: object, offset: tuple = (0 * mm, 0 * mm, 0 * mm), turn: Quantity | None = None,
          flip: bool = False) -> None:
    """Inside an assembly's `build()` (or a deprecated `Part` with
    children): place the child that owns port `moving` so its frame lands
    on `anchor`'s frame (spec §3.6). By default the frames face each other:
    `moving`'s origin lands on `anchor`'s point `offset` = (u, v, n), in
    the anchor frame, with n -> -n, v kept and u -> -u; `turn` then turns
    it about the anchor's n (counterclockwise seen from n); `flip=True`
    makes the frames coincide instead. `anchor` is a port or datum of the
    part itself, or a port of a direct child; `moving` is a direct child's
    port, possibly forwarded (a child's origin works once the child
    declares `self.port("origin", self.origin)`). Each child is placed at
    most once (`bad-joint`). If both ports declare hardware, it must take
    the same bolt, or it is a `port-mismatch`.

    Two hole-pattern ports (and only two: a pattern jointed to anything
    else is `port-mismatch`) join where the moving holes land on the
    anchor's, within 1e-3 mm, at `offset` = (0, 0, gap) only (an in-plane
    offset is `bad-joint`). Without `turn=`, a pattern that fits at one
    turn takes it, and one that fits at several is `ambiguous-joint`
    (`turn` omitted means 0deg for any other joint)."""
    _joint(anchor, moving, offset, turn, flip, "joint()", caller_source())


def attach(moving: object, *, to: object, at: object = None, gap: Quantity = 0 * mm, turn: Quantity | None = None,
           flush: bool = False) -> None:
    """One step of an assembly's `build()` (step-by-step spec §2 B): put the child that owns `moving` against `to`,
    face to face as `joint()`'s frames (`flush=True`: the two faces coincide instead, the part on the inside, a
    peg flush with the board it is in), its port's origin at `at`, a point in the axes of the part `to` belongs to
    (`xyz(x=-120*mm)`, the coordinate along the face's normal left out; a datum of this assembly: in its own axes),
    else at `to`'s own origin; `gap` off it along its normal; turned `turn` about its normal (counterclockwise as
    you look at `to`'s face: seen from below, for an underside).

        attach(self.rail.foot, to=self.base.top, at=xyz(x=-120*mm, y=0*mm))   # the rail on the base's top
        attach(self.rail.holes, to=self.base.left_holes)                     # through the left holes
        attach(self.rail.facing("-z"), to=self.base.facing("+z"), at=xyz(x=-120*mm, y=0*mm))  # no ports declared

    `to=` a child's `facing()` with no `at=` of its own takes the face under this `at`. It is a joint, recorded and
    checked as one; two hole-pattern ports take no `at=` (the holes line up)."""
    source = caller_source()
    if at is not None and not isinstance(at, PartPoint):
        raise ModelError(f"attach() at= is a point in the axes of the part it attaches to, xyz(x=..., y=...), got "
                         f"{value_text(at)}", code="bad-joint", source=source)
    if not isinstance(flush, bool):
        raise ModelError(f"attach() flush= is True or False, got {value_text(flush)}", code="bad-joint", source=source)
    if at is not None and isinstance(to, Port) and isinstance(to.ref, Facing) and to.ref.at is None:
        facing = dataclasses.replace(to.ref, at=at)  # `to=self.base.facing("+z")`: its outermost face under `at`
        to = Port(to.owner, str(facing), facing, kind="face")
    _joint(to, moving, (0 * mm, 0 * mm, gap), turn, flush, "attach()", source, point=at)


@dataclass(eq=False)
class Drill:
    """One `drill()` step (matched holes spec §2, §3): `holes`, the matched `Holes` recorded on `target` as
    `target.<name>`, cut where `under`'s hole axes meet it (each a `Holes`, a `Holes` instance or a hole-pattern,
    frame or datum port, in order), from the face the mate stands on (`side="near"`) or the far one. `order` is
    how many features `assembly` had recorded before it: cuts and drills on one target apply in recording order.
    Evaluated by `kernel.drill.drill_step`, after the placements of target and mates (`_placement_order`)."""

    assembly: "Part"
    target: "Part"
    holes: Feature
    under: tuple
    side: str
    order: int
    _source: str | None = None

    @property
    def path(self) -> str:
        return self.holes.path

    def mates_text(self) -> str:
        """The mates as a message names them, relative to the assembly: `tray.screws, drv_x.mount`."""
        return ", ".join(relative_name(self.assembly, getattr(m, "path", m)) for m in self.under)

    def __str__(self) -> str:
        return f"{self.holes.path} drilled under {self.mates_text()}"


DRILL_SIDES = ("near", "far")


def drill(target: object, name: str, spec: object, depth: Quantity | None = None, *, under: object,
          side: str = "near") -> Feature:
    """One step of an assembly's `build()` (matched holes spec §2): drill `target` under `under`'s holes, the holes
    recorded on it as `target.<name>`, a `Holes` of `spec` at each of the mate's hole axes, written after the mate is
    placed:

        self.tray = ControllerTray().at(*TRAY_AT, 0 * mm, turn=90 * deg)
        drill(self.base, "tray_taps", hole.tapped(M4), under=self.tray.screws)
        drill(self.base, "foot_taps", *tap(M6, 10 * mm), under=[f.screw for f in self.feet], side="far")

    `target` a child part (or one exported up to one); `spec` a `HoleSpec` (a diameter is refused: the point is the
    metadata), `depth` as `Holes`' (None: the spec's); `under` a child's `Holes` (`self.tray.screws`, read as
    `facing()` reads its faces), a hole-pattern port (`self.drv_x.mount`), a frame port (one hole on its axis) or a
    list of them (holes in list order). `side="near"` drills from the target's face the mate stands on, `"far"` from
    the opposite face along the same axis (a counterbore from under). The face and the holes' (u, v) are found at
    evaluation, after the placements of target and mates (`kernel.drill`); the target's own build and cache entry
    are unchanged. Refused (`bad-drill`): outside an assembly's build(), a pattern or its instance, a Tool, an
    assembly, a mate that is no hole of a placed part, a plain diameter; a name the target uses is `duplicate-name`.
    Returns the `Holes`."""
    from aicad.core.features import Holes  # features imports this module
    from aicad.core.hole_base import HoleSpecBase

    source = caller_source()
    assembly = _recording.get()

    def bad(message: str) -> ModelError:
        return ModelError(f"drill(): {message}", path=None if assembly is None else assembly.path, code="bad-drill",
                          source=source)

    if not isinstance(assembly, Assembly):
        raise bad("drill() is a step of an Assembly's build(), after the mate is placed: drill(self.base, "
                  "\"tray_taps\", hole.tapped(M4), under=self.tray.screws); in a part's own build(), use Holes")
    part = export_target(target)
    if isinstance(part, PartPattern) or (isinstance(part, Part) and part.__dict__.get("_pattern") is not None):
        what = "a part pattern" if isinstance(part, PartPattern) else "an instance of a part pattern"
        raise bad(f"{part.path} is {what}: its instances share one body, so a hole drilled in one would be in every "
                  f"one; make the parts a list (self.posts = [Post().at(...) for ...]) and drill each, or drill the "
                  f"holes in the part's own build()")
    if not isinstance(part, Part) or not _below_of(assembly, part):
        raise bad(f"the target is a part of {assembly.path} (a direct child, or one exported up to one: "
                  f"self.ystage.bed), got {value_text(target)}")
    if part.kind == "tool":
        raise bad(f"{part.path} is a Tool: it only cuts, it has no holes to drill")
    if part.kind == "assembly":
        raise bad(f"{part.path} is an Assembly, which has no body to drill; drill one of its parts "
                  f"(exported: self.port(\"plate\", self.plate), then self.{part.name}.plate)")
    if isinstance(spec, tuple) and len(spec) == 2 and depth is None:  # `tap(M5, 10*mm)`'s pair, unpacked or not
        spec, depth = spec
    if not isinstance(spec, HoleSpecBase):
        raise bad(f"the holes are a hole spec, hole.tapped(M4) or hole.clearance(M5, seat=\"counterbore\"), got "
                  f"{value_text(spec)}: a plain diameter says nothing of what the hole is for, which every reader of "
                  f"a matched hole needs (its screw, its engagement, its callout)")
    if side not in DRILL_SIDES:
        raise bad(f"side= is \"near\" (from the face the mate stands on) or \"far\" (from the opposite face), got "
                  f"{value_text(side)}")
    part.record()
    if not isinstance(name, str) or not name.isidentifier() or name.startswith("_"):
        raise bad(f"the name is the holes' name on {part.path}, a public Python identifier, got {value_text(name)}")
    if name in MEASURE_NAMES or name in PART_ATTRIBUTES or name in PLACEMENT_NAMES or name == "kind":
        raise reserved_name_error(part.path, name, source)
    if name in part.__dict__ or name in part._ports or name in part._children or name in part._param_specs:
        raise DuplicateNameError(f"'{name}' is already defined in {part.path}: name the drilled holes another way",
                                 path=part.path, source=source)
    mates = _drill_mates(assembly, part, under, bad)
    holes = Holes(spec, depth)
    object.__setattr__(holes, "_source", source)
    object.__setattr__(holes, "_name", name)
    object.__setattr__(holes, "_owner", part)
    step = Drill(assembly, part, holes, tuple(mates), side, len(assembly._features), source)
    object.__setattr__(holes, "_matched", step)
    object.__setattr__(holes, "_frozen", True)
    part._features.append(holes)
    object.__setattr__(part, name, holes)
    assembly._drills.append(step)
    return holes


def _drill_mates(assembly: "Part", target: "Part", under: object, bad) -> list:
    """`under` as a list of hole sources, each refused unless it is a hole of a part below `assembly` other than
    `target`: a `Holes` (or one instance of a pattern of them), or a hole-pattern, frame or datum port."""
    from aicad.core.features import Holes  # features imports this module

    items = list(under) if isinstance(under, (list, tuple)) else [under]
    if not items:
        raise bad("under= is empty; give the mate's holes: self.tray.screws, a hole-pattern port, a frame port")
    out = []
    for item in items:
        holes = item.feature if isinstance(item, FeatureInstance) else item
        if isinstance(holes, Holes):
            owner = holes._owner
        elif isinstance(item, Port) and item.kind in ("pattern", "frame", "datum"):
            owner = port_origin(item).owner
        else:
            kind = f"a {item.kind} port" if isinstance(item, Port) else value_text(item)
            raise bad(f"under= takes the mate's holes (a child's Holes: self.tray.screws), a hole-pattern port "
                      f"(self.drv_x.mount), a frame port (one hole on its axis) or a list of them, got {kind}")
        if owner is None or not _below_of(assembly, owner):
            raise bad(f"under= {getattr(item, 'path', item)} is not on a part of {assembly.path}")
        if owner is target or _below_of(target, owner):
            raise bad(f"under= {getattr(item, 'path', item)} is {target.path}'s own: a drill matches another "
                      f"part's holes")
        if any(m is item for m in out):
            raise bad(f"under= names {getattr(item, 'path', item)} twice")
        out.append(item)
    return out


def mate(anchor: Port, moving: Port) -> None:
    """Deprecated (spec §3.7): `joint(anchor, moving)`, which means the same.
    Each call site reports one `deprecated` warning; removed in M3."""
    _joint(anchor, moving, (0 * mm, 0 * mm, 0 * mm), 0 * deg, False, "mate()", caller_source())


# The `deprecated` message of `mate()` (spec §3.7).
MATE_DEPRECATED = "mate() is deprecated: use joint(), which means the same (mate() is removed in M3)"


# The tail of every `deprecated` message for a `Part` with child parts.
_PART_CHILDREN_REMOVED = "(a Part with child parts is an error from M3)"


class Assembly(Part):
    """A node with no body of its own (spec §3.1): its `build()` records
    child parts and sub-assemblies, places them (`.at()`, `.on()`, `mate()`
    until `joint()`), and may declare params, datums (from its own origin,
    its own datums or a child's port), ports, checks and allows. From M2d
    it may also record cuts between its direct children (`Cut`, recorded
    in its graph, never in the target's own) and hold `Tool` children.
    Recording a body feature (`BODY_FEATURES`) is `assembly-feature`. A
    subclass of `Part`, so everything that takes a part takes an assembly."""

    @property
    def kind(self) -> str:
        return "assembly"

    def ride(self, rider: "Part", *, on: "Part") -> None:
        """Inside `build()`: `rider` rides on `on`, a part of this assembly that carries it wherever it moves: an O-ring
        in a piston's groove, a bolt in its link, a shim on its bearing, a pad on its seat. `self.ride(self.head_ring,
        on=self.piston)`. Each is a direct child or a part exported up to one (`self.wall.sole`).

        Wherever `on` is moved, `rider` moves with it: `fluid.passages` and `fluid.walls`' `moved=`, a `mech` motion's
        parts (a `Slide`, a `Swing`, a `Linkage`'s link: their strokes, poses and `reach(at=)` positions), and a build
        step (`build_order`: it goes on with `on`, in that step, never one of its own; a seal pressed by its squeeze
        against what `on` slides in is no obstacle there). A rider's own riders ride too. Moving a rider alone (it
        listed in `moved=` with its own shift) moves it by that, not its host's.

        Refused (`bad-feature-args`): outside this assembly's build(), either not a part of it, a part on itself, or
        a ride round in a circle."""
        source = caller_source()
        if _recording.get() is not self:
            raise ModelError("ride() is called inside build(), on the assembly being built: self.ride(self.ring, "
                             "on=self.piston)", path=self.path, code="bad-feature-args", source=source)
        got = []
        for what, value in (("rider", rider), ("on", on)):
            part = export_target(value)
            if isinstance(part, PartPattern) or not isinstance(part, Part) or not _below_of(self, part):
                raise ModelError(f"ride() {what} is a part of {self.path} (a direct child, or one exported up to one: "
                                 f"self.wall.sole), got {value_text(value)}", path=self.path,
                                 code="bad-feature-args", source=source)
            got.append(part)
        rider, on = got
        if rider is on:
            raise ModelError(f"ride(): {rider.name} can't ride on itself", path=self.path, code="bad-feature-args",
                             source=source)
        if any(r is on for r in riders_on((rider,))):
            raise ModelError(f"ride(): {on.name} already rides on {rider.name}, so {rider.name} can't ride on it: "
                             f"rides go one way", path=self.path, code="bad-feature-args", source=source)
        self._rides.append((rider, on, source))

    @property
    def cuts(self) -> list:
        """The cuts this assembly's `build()` recorded, in recording order
        (spec M2d §1)."""
        from aicad.core.boolean import Cut  # boolean imports this module

        return [f for f in self.record()._features if isinstance(f, Cut)]

    @property
    def meetings(self) -> list:
        """The meetings this assembly's `build()` recorded, in recording
        order (spec M2d §2)."""
        from aicad.core.boolean import Meeting  # boolean imports this module

        return [f for f in self.record()._features if isinstance(f, Meeting)]


class NodeList(list):
    """The list `self.studs = [...]` left at `self.studs` (step-by-step spec §2 C): the parts and kit calls it
    registered, as `studs[0]` ..., in order."""


def _listed_nodes(items) -> bool:
    """Whether `items` (a list or tuple) is all new parts and kit calls, the list form of naming them: no pattern
    (its instances are already `name[i]`), no feature (a part's features stay one attribute each, or `add()`), none
    assigned already. Anything else is a container as before."""
    chain, part = set(), _recording.get()
    while part is not None:  # the part recording and its ancestors are references (`self.c.others = (self,)`)
        chain.add(id(part))
        part = part._owner
    return bool(items) and all(
        (isinstance(item, Part) and item._owner is None and id(item) not in chain)
        or (_is_kit_joint(item) and item.kit is None) for item in items)


def _is_kit_joint(value: object) -> bool:
    """A kit call's result (`aicad.kits.KitJoint`, which sets the marker:
    `aicad.kits` imports this module)."""
    return getattr(type(value), "_aicad_kit_joint", False) is True


def _is_tool(value: object) -> bool:
    """A `Tool` part, or a pattern of one."""
    part = value.prototype if isinstance(value, PartPattern) else value
    return isinstance(part, Part) and part.kind == "tool"


def _body_features() -> tuple[type, ...]:
    """The feature types that make or change a body (spec §3.1): an
    `Assembly` records none of them. M2b adds `Revolve`, `Loft`, `Split`
    and `Draft`; G2a `HelicalSweep`; path sweeps `Sweep`; organic shapes `Skin`."""
    from aicad.core.features import (  # features imports this module
        Chamfer, Draft, Extrude, Fillet, HelicalSweep, Holes, Loft, Revolve, Shell, Split, Sweep,
    )
    from aicad.core.freeform import Skin

    return (Extrude, Revolve, Loft, HelicalSweep, Sweep, Skin, Holes, Fillet, Chamfer, Shell, Split, Draft)  # Box and Cylinder are Extrudes


def __getattr__(name: str):
    # `BODY_FEATURES`, resolved on first use: `aicad.core.features` imports this module.
    if name == "BODY_FEATURES":
        return _body_features()
    raise UnknownRoleError(f"module {__name__!r} has no attribute {name!r}")  # also an AttributeError


def _below_of(assembly: "Part", part: "Part") -> bool:
    """Whether `part` lies below `assembly` (a child, or a child's descendant)."""
    p = part.__dict__.get("_owner")
    while p is not None:
        if p is assembly:
            return True
        p = p.__dict__.get("_owner")
    return False


def riders_on(parts) -> tuple:
    """The riders (`Assembly.ride`) of `parts` and of their riders, once each, in the order found, none of `parts`: a
    ride declared by any assembly above its host, the host one of `parts` or a part below one of them (a sub-assembly
    moved carries what rides on its parts)."""
    seen = {id(p) for p in parts}
    hosts = list(parts)
    out = []
    i = 0
    while i < len(hosts):
        host = hosts[i]
        i += 1
        owner = host.__dict__.get("_owner")
        while owner is not None:
            for rider, on, _ in owner.__dict__.get("_rides", ()):
                if (on is host or _below_of(host, on)) and id(rider) not in seen:
                    seen.add(id(rider))
                    out.append(rider)
                    hosts.append(rider)
            owner = owner.__dict__.get("_owner")
    return tuple(out)


def rides_of(assembly: "Part") -> list:
    """`(rider, host)` of each ride `assembly`'s build() declared (`Assembly.ride`), in order."""
    return [(r, h) for r, h, _ in assembly.__dict__.get("_rides", ())]


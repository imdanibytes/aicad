"""`Part`: the one modelling concept (like torch's nn.Module). Parameters are
annotated class attributes; features and child parts are registered by
assigning them to `self.<name>` inside `build()`, in timeline order."""
import dataclasses
import functools
import re
import sys
from contextlib import contextmanager
from contextvars import ContextVar
from dataclasses import dataclass
from typing import TYPE_CHECKING

from aicad.core.graph import (
    PART_ATTRIBUTES, PART_METHODS, PLACEMENT_NAMES, EncapsulationError, Feature, ModelError, Node, Ref, _made, note_made, reserved_name_error,
)
from aicad.core.part_fields import OPTIONAL, optional
from aicad.core.pins import PinError, check_pins
from aicad.core.power import Power, PowerError
from aicad.core.pattern import PatternMixin
from aicad.core.placement import Placement
from aicad.core.relations import Relation, below
from aicad.core.thing import Held, hold
from aicad.core.options import OptionKind
from aicad.core.units import PARAM_NAMES, QUANTITY_PARAMS, Bound, Quantity, SignedLength, require, value_text
from aicad.diagnostics import WARNING, Diagnostic
from aicad.errors import ADDRESSING, AicadError, UnknownRoleError, caller_source, kit_recording, raised_where
from aicad.profile import active_profile, recording_reads

from aicad.core.part_marks import PartMarks
from aicad.core.part_placement import PartPlacement
from aicad.core.part_tree import PartTree
from aicad.run_context import part_recording as _recording, build_overrides as _overrides, on_stage
from .part_class import (
    CONTAINER_HINT, MATE_DEPRECATED, NodeList, _CONTAINERS, _FAB_ATTRIBUTES, _PART_CHILDREN_REMOVED, _annotations,
    _class_source, makes_body, _held_in, _held_privately, _is_kit_joint, _kind, _line_of, _load, _made_at,
    _plain_attribute, _snake, build_name, class_state, export_hint,
)

if TYPE_CHECKING:
    pass


_LISTED_NAME = re.compile(r"^([^\[\]]+)\[\d+\](?:_([^\[\]]+))?$")


def _valid_attr_name(name: str) -> bool:
    """True for a Python identifier or a listed-node name (`items[0]`, `items[0]_role`)."""
    if name.isidentifier():
        return True
    m = _LISTED_NAME.fullmatch(name)
    return m is not None and m.group(1).isidentifier() and (m.group(2) is None or ("_" + m.group(2)).isidentifier())


class ParamError(ModelError):
    code = "unknown-param"


def param_value(cls: type, name: str, value: object, source: str | None, path: str | None = None) -> object:
    """`value` for the param `name` of the part class `cls`, checked: the one entrance of a constructor's keywords, an
    override (its key `path`) and an assignment. A quantity of the param's dimension, finite; a length more than 0,
    unless the param is a `SignedLength` or its default is 0 or less (#10); a hardware param an item of its type."""
    kind, meta, default = cls._param_specs[name]
    what = f"{cls.__name__}.{name}"
    if kind == "option":
        if not meta.accepts(value):
            raise ParamError(f"{what}: takes {meta.what}, got {value_text(value)}", path=path, source=source)
        return value
    if kind == "hardware":
        if not isinstance(value, meta):
            raise ParamError(f"{what}: expected a {meta.__name__} like {default}, got {value}", path=path, source=source)
        return value
    require(value, meta, what, source)
    if (meta == "length" and value.value <= 0 and name not in cls._signed
            and not (isinstance(default, Quantity) and default.value <= 0)):
        raise ParamError(f"{what}: must be > 0, got {value}; a length that may be 0 or negative (a position, an "
                         f"offset) is annotated {name}: SignedLength", path=path, code="invalid-size", source=source,
                         measured=value, expected=Bound(">", 0 * value))
    return value


class DuplicateNameError(ModelError):
    code = "duplicate-name"


_said: ContextVar[tuple | None] = ContextVar("_said", default=None)  # what the progress hook was last told (`_stage`)


def _stage(stage: str, part: "Part", check: str | None = None, board: str | None = None) -> None:
    """Tell the progress hook (`run_context.on_stage`) what starts; a hook that takes no check is told the part."""
    hook = on_stage.get()
    if hook is None:
        return
    _said.set((stage, part, check, board))
    if check is None:
        hook(stage, part)
    else:
        hook(stage, part, check=check, board=board)


@contextmanager
def solving(what: str):
    """The progress hook told that the analysis `what` is being solved, then again what it was told before (#342): an
    analysis runs for minutes inside whatever read it first. Where checks run in parallel the board names each."""
    said = _said.get()
    if said is None or said[0] != "checks" or said[3] is not None:
        yield
        return
    _stage("checks", said[1], f"{what} (solving)")
    try:
        yield
    finally:
        _stage(*said)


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
    common: bool = True  # False, its `-` is switched (a low-side output's M-), not its part's 0V

    def __post_init__(self):
        object.__setattr__(self, "_source", caller_source())

    def __str__(self) -> str:
        return f"{self.owner.path}.{self.name}"

    def __getitem__(self, i):
        # A1: a pattern's export indexed (`self.bank.posts[1]`) is that instance, forwarded through this port, and a
        # slice of it (`self.bank.posts[0:2]`) the list of them
        target = export_target(self)
        if not isinstance(target, PartPattern):
            raise ModelError(f"port {self} is a {self.kind} port, not a part pattern's export: only a pattern's export "
                             f"takes an index", path=str(self), code="bad-port", source=caller_source())
        got = target[i]
        made = [Port(self.owner, f"{self.name}[{instance._pattern[1]}]", instance, via=self, kind="part")
                for instance in (got if isinstance(i, slice) else (got,))]
        return made if isinstance(i, slice) else made[0]

    __iter__ = None  # indexing is a pattern export's; a port is never iterated

    @functools.cached_property
    def _view(self) -> "Port":
        """What a part's own code is given for this port (`self.sub.pen`): the port, or for a part or motion port the
        `Export` that stands for what it exports."""
        return Export(self) if self.kind in ("part", "motion") else self


_PORT_FIELDS = frozenset(f.name for f in dataclasses.fields(Port))


class Export(Port):
    """What `self.sub.pen` is where `pen` is a part or motion port (A1 spec §2): it stands for what the port exports,
    so every member of the exported part reads through it (`self.x.pen.bore`, `self.x.travel.to(105*mm)`), one that
    has the name of a port's own field included (fuzz B4: a NEMA's `face` port, a `load` param). The port itself, with
    its own `name`, `kind`, `owner` ..., is the `Port` in `part.ports`, which `as_port` gives for this one: code that
    is handed a port and reads it as a port (aicad's own, a kit's) takes `as_port(value)` first."""

    def __init__(self, port: Port):
        object.__setattr__(self, "_port", port)

    def __getattribute__(self, name: str):
        if name not in _PORT_FIELDS:
            return object.__getattribute__(self, name)
        port = object.__getattribute__(self, "_port")
        if isinstance(port.ref, Part):
            port.ref.record()
            if name in port.ref._ports or name in vars(port.ref):
                return getattr(port.ref, name)
        return getattr(port, name)

    def __getattr__(self, name: str):  # only reached for what neither a port nor this has
        if name.startswith("_"):
            raise AttributeError(name)  # builtin-ok: the attribute protocol (copy, pickle, hasattr) expects it
        return getattr(self._port.ref, name)

    def __getitem__(self, i):
        got = self._port[i]
        return [port._view for port in got] if isinstance(got, list) else got._view

    @property
    def _source(self) -> str | None:
        return self._port._source

    def __str__(self) -> str:
        return str(self._port)

    __repr__ = __str__


def as_port(value: object) -> object:
    """The `Port` an export stands before (`Export`), whose fields are the port's own whatever the exported part calls
    its members; anything else as it is."""
    return value._port if isinstance(value, Export) else value


def port_origin(port: Port) -> Port:
    """The port a forwarded port re-exposes, followed down to the one declared on its own part (A1)."""
    port = as_port(port)
    while port.via is not None:
        port = port.via
    return port


def export_target(value: object) -> object:
    """What an export stands for (A1 spec §2): a part port's part, part pattern or pattern instance, a motion port's
    motion (its direction stays in its own assembly's axes: `mech`'s `Exported.frame`); anything else as it is. A
    forwarded export keeps what it exports as its own `ref`."""
    value = as_port(value)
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
    """The part holding `target`: a part's or a pattern's owner, a `mech` motion's (its `frame`, the assembly whose
    axes it moves in, else its part's owner)."""
    if isinstance(target, PartPattern):
        return target.owner
    if isinstance(target, Part):
        return target._owner
    frame = target.frame if hasattr(target, "frame") else None
    if isinstance(frame, Part):
        return frame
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


def free_name(holder: "Part", name: str, target: object) -> bool:
    """Whether `holder` can export `target` as `name`: no param, feature, child, other port, class attribute (a
    `train()` method: `self.x.train` would find it) or attribute holding something else has the name."""
    return (name not in holder._param_specs and not hasattr(type(holder), name) and name not in holder._children
            and vars(holder).get(name, target) is target and not any(f._name == name for f in holder._features)
            and (name not in holder._ports or _exported_by(holder._ports[name], target)))


def export_name(holder: "Part", target: object) -> str:
    """The name `holder` exports `target` under, the one every refusal names (A1): a part's or a pattern's own name;
    a motion's kind's (`port_name`: a Slide's "travel", as `aicad help addressing` teaches) while `holder` has
    nothing else by that name (`free_name`: a `travel` param), else the attribute holding it (`self.lift`)."""
    own = _own_name(holder, target)
    name = None if isinstance(target, (Part, PartPattern)) else getattr(type(target), "port_name", None)
    return name if name is not None and free_name(holder, name, target) else own


def _fresh(level: "Part", below: str, target: object) -> str:
    """The name `level` forwards its child's export `below` (`inner.travel`) under: the export's own name while
    `level` has nothing else by it (`free_name`), else the child's name before it (`inner_travel`), numbered if that is
    taken too (fuzz B13: the advice named a port the level already had, another motion)."""
    child, name = below.split(".")[0].split("[")[0], below.split(".")[-1]
    candidates = [name, f"{child}_{name}"] + [f"{child}_{name}{n}" for n in range(2, 100)]
    return next((c for c in candidates if free_name(level, c, target)), candidates[-1])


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


def one_level(top: "Part", target: object) -> str | None:
    """How `top`'s build() names `target` through its direct child's export, one level at a time, once exported all
    the way (`self.gantry.pen`, an instance `self.bank.posts[1]`); None when it is not below `top`."""
    steps = _export_steps(top, target)
    if not steps:
        return None
    level, name, _, whole = steps[-1]
    index = f"[{target._pattern[1]}]" if whole else ""
    return f"self.{level._name}.{name}{index}"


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
    kind: str | None = None  # W1: a relation kind (`aicad.core.relations.KINDS`): the joint is a relation too
    fit: object = None  # W1: the relation's fit, as `Relation.fit`
    play: object = None  # reserved for W7 (#86), as `Relation.play`
    keep: bool = False  # reserved for W7 (#86), as `Relation.keep`

    def __post_init__(self):
        object.__setattr__(self, "_source", caller_source())
        object.__setattr__(self, "_how", "joint()")

    @functools.cached_property
    def relation(self) -> "Relation | None":
        """The relation this joint is (W1): of its `kind`, between its two ends, each port followed down to the one
        declared on its own part (`port_origin`: the face or feature it names survives), a datum anchor as it is,
        with its `fit`; None for a joint with no kind, a placement only. Made once, on first use (a cached property:
        a check's key leaves it out, `aicad.check_cache`)."""
        if self.kind is None:
            return None
        got = Relation(self.kind, _joint_end(self.anchor), _joint_end(self.moving), fit=self.fit, play=self.play,
                       keep=self.keep)
        object.__setattr__(got, "_source", self._source)
        object.__setattr__(got, "_how", self._how)
        return got


def _joint_end(end: object) -> object:
    """A joint's end as a relation's: a port followed down to the one declared on its own part; else as it is."""
    return port_origin(end) if isinstance(end, Port) else end


# The 1d name of a joint (a `mate()` is a joint with no offset, turn or flip).
Mate = Joint


def kit_class(cls) -> bool:
    """Whether the part class `cls` is a kit's ready-made part: whether the class that defines its `build()` (the
    nearest in its MRO, aicad's own `Part` base aside) is defined in the aicad package, not a user's (whose modules
    load as `aicad_project_*`, `aicad.project`). `mech.SpurGear`, `wood.ButtHinge`, `electronics.Plug`, and the cells
    card's envelopes (`CellEnvelope`, `ContactEnvelope`: context parts) are; so is a user's subclass that only sets
    their params (`class SunGear(mech.SpurGear): spec = ...`), whose build runs wholly in aicad; one that overrides
    `build()` (a hub over the gear) is the user's. A kit part's features, ports and errors name the line that
    constructed it (`Part.record`, `source_of`), and its ports are the kit's interface, which `unused-port` skips
    (fix rounds 1 and 2)."""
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


class Part(PartTree, PartPlacement, PartMarks, Node):
    # How the part is made and what of (`aicad.process`, spec §3.1): plain
    # class attributes, not params. None defers to the nearest ancestor that
    # sets one, then to the project default (`[project]` in project.toml).
    process: str | None = None  # one of `aicad.process.processes()`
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
    # a bought part of your own (no catalogue spec): its `Source` (a datasheet or catalogue page, or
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
    _signed: frozenset = frozenset()  # the params annotated `SignedLength`

    def __init_subclass__(cls, **kwargs):
        super().__init_subclass__(**kwargs)
        cls._reserved = cls._reserved | PLACEMENT_NAMES | PART_METHODS
        cls._source = _class_source(cls)
        # The module object the class was defined in, while it runs: the
        # build cache keys on the bytes that module executed, and refuses a
        # class whose module a later load has replaced.
        cls._defining_module = sys.modules.get(cls.__module__)
        # A param is an annotation with a quantity marker, or with a catalog item type (Bolt, Insert, Bearing, ...),
        # which carries a class-level `kind`, or an `OptionKind` (`Count`, `Flag`, `Choice(...)`); any other (str, int, a class of your own) is a plain class attribute.
        cls._own_params = {name: a for name, a in _annotations(cls).items()
                           if a in QUANTITY_PARAMS or isinstance(a, OptionKind) or (isinstance(a, type) and "kind" in vars(a))}
        # Those of every base count, and the default is the value the class has, as Python finds it (#66: a
        # subclass's plain `angle = 0*deg` over an inherited param), checked as the param is when a part is made
        params = {name: a for c in reversed(cls.__mro__) for name, a in vars(c).get("_own_params", {}).items()}
        specs = {name: (*(("quantity", a.dim) if a in QUANTITY_PARAMS else ("option" if isinstance(a, OptionKind) else "hardware", a)),
                        next((vars(c)[name] for c in cls.__mro__ if name in vars(c)), None))
                 for name, a in params.items()}
        for name in sorted(set(specs) & (cls._reserved | PART_ATTRIBUTES)):
            raise reserved_name_error(cls.__name__, name, cls._source)
        cls._param_specs = specs
        cls._signed = frozenset(name for name, a in params.items() if a is SignedLength)
        if "traits" in vars(cls):
            if isinstance(cls.traits, str):
                raise ModelError(f"{cls.__name__}.traits is a set of trait names, as in traits = frozenset({{...}}), "
                                 f"not one name, got {value_text(cls.traits)}", code="bad-feature-args", source=cls._source)
            cls.traits = frozenset(cls.traits)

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
            # (`mount_xs = (...)`): an unannotated class attribute names itself and its type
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
            hint = (f"; {what}: a parameter is annotated Length, Angle, Force, Pressure, Torque, Count, Flag, "
                    f"Choice(...) or a catalog type (Bolt, Insert, Bearing, Connector, Contact, WoodScrew); vary a plain attribute with a subclass (class "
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
        object.__setattr__(self, "_relations", [])  # W1: `relate()`'s relations, in order
        object.__setattr__(self, "_rests", [])  # W1: `rests()` steps, in order (`aicad.core.part_joints.Rest`)
        object.__setattr__(self, "_records", [])  # `aicad.core.noted.note`'s, in order
        object.__setattr__(self, "_held", {})  # the things and terminals it names (`aicad.core.thing.Held`)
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
        # `aicad.core.boolean.KitCall`s, in order.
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
        for name, (_, _, default) in self._param_specs.items():
            object.__setattr__(self, name, param_value(type(self), name, overrides.get(name, default), call_source))
        for name, value in fab.items():
            if value != (optional(type(self), name) if name in OPTIONAL else getattr(type(self), name)):  # external state, as `Carriage(preload=)`: the build cache keys it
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
            except BaseException as err:
                object.__setattr__(
                    self, "_partial", (list(self._features), dict(self._children), dict(self._ports))
                )
                self._reset()
                if isinstance(err, AttributeError) and not isinstance(err, AicadError):
                    raise _attribute_error(err, self) from err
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
        if kit is not None:  # a kit call's nodes: the call was never assigned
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
            if any(makes_body(f) for f in self._features):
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
        annotation = (meta.__name__ if kind == "hardware" else meta.name if kind == "option" else "SignedLength" if name in self._signed
                      else PARAM_NAMES[meta])
        return f"{name}: {annotation} = {self.__dict__.get(name)}"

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
        for name in [f._name for f in self._features] + [c.partition("[")[0] for c in self._children] + kits + list(self._held):
            self.__dict__.pop(name, None)
        object.__setattr__(self, "_kit_calls", [])
        object.__setattr__(self, "_features", [])
        object.__setattr__(self, "_children", {})
        object.__setattr__(self, "_ports", {})
        object.__setattr__(self, "_joints", [])
        object.__setattr__(self, "_relations", [])  # W1: `relate()`'s relations, in order
        object.__setattr__(self, "_rests", [])  # W1: `rests()` steps, in order (`aicad.core.part_joints.Rest`)
        object.__setattr__(self, "_records", [])  # `aicad.core.noted.note`'s, in order
        object.__setattr__(self, "_held", {})  # the things and terminals it names (`aicad.core.thing.Held`)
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
        if name in self._param_specs and not isinstance(value, (Node, PartPattern)):  # a node's: a name clash, below
            param_value(type(self), name, value, caller_source())
        if not name.startswith("_") and not _valid_attr_name(name):
            raise ModelError(
                f"'{name}' is not a valid Python identifier; part and feature names must be valid identifiers",
                path=self.path, code="bad-name", source=caller_source(),
            )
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
            self._check_name(name, "feature" if isinstance(value, Feature) else "part", caller_source())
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
            if isinstance(self, Assembly) and makes_body(value):
                raise ModelError(
                    f"an Assembly has no body, so it cannot record the {type(value).__name__} '{name}'; put it in a "
                    "Part and add that part here",
                    path=f"{self.path}.{name}", code="assembly-feature", source=caller_source(),
                )
            inline = value.inline_datums() if isinstance(value, Feature) and hasattr(value, "inline_datums") else ()
            for i, datum in enumerate(inline):  # #60: a datum made inline in Holes(...).through(Datum.frame(...))
                setattr(self, f"{name}_frame" if len(inline) == 1 else f"{name}_frame_{i}", datum)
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
        elif isinstance(value, Held) and not name.startswith("_"):
            self._check_name(name, "thing", caller_source())
            hold(self, name, value)
        elif (not name.startswith("_") and name not in self._param_specs and not isinstance(value, Node)
              and _recording.get() is not self):
            self._external[name] = value
        object.__setattr__(self, name, value)

    def __getattr__(self, name: str):
        # Only reached for missing attributes: features/ports not yet recorded.
        if name.startswith("_"):
            raise UnknownRoleError(f"{type(self).__name__} has no attribute '{name}'")
        self.record()
        if name in self.__dict__:
            return self.__dict__[name]
        if name in self._ports:
            return self._ports[name]._view
        kinds = {"features": [f._name for f in self._features], "parts": self._children, "ports": self._ports}
        listed = "; ".join(f"{kind}: {', '.join(names) or 'none'}" for kind, names in kinds.items())
        raise UnknownRoleError(f"{self.path} has no feature, part, or port '{name}' ({listed})", source=caller_source())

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
        source, ref = caller_source(), as_port(ref)
        drilled = vars(ref).get("_matched") if isinstance(ref, Feature) else None  # holes an assembly drilled in this part: it may name their port
        if _recording.get() is not (self if drilled is None else drilled.assembly):
            raise ModelError(f"{self.path}.port(): a part's ports are declared in its own build() (self.port(...)); "
                             f"{type(self).__name__} declares what its parents may use", path=self.path,
                             code="frozen-part", source=source)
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
        self._check_name(name, "port", source, ref)
        self._check_not_method(name, "port", source)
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
            for what, given in (("pins", pins), ("isolated", isolated), ("common", common)):  # one terminal: the child's
                if given is not None:
                    raise PinError(f"{what}= on a forwarded port would give the child's terminal a second {what}: "
                                   f"declare them on the child's own port {ref.owner.path}.{ref.name}",
                                   path=f"{self.path}.{name}", code="bad-pin", source=source)
            powered = ref.power if power is None else power
            pinned = ref.pins
            if pinned and (power is not None or hardware is not None):  # the child's pins held against the new
                pinned = check_pins(pinned, powered, forwarded, path=f"{self.path}.{name}")
            self._ports[name] = Port(self, name, ref.ref, via=ref, hardware=forwarded, kind=ref.kind, face=ref.face,
                                     load=loaded, own_load=load is not None, power=powered, pins=pinned,
                                     isolated=ref.isolated, common=ref.common)
            return self._ports[name]._view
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
        return self._ports[name]._view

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
                self._ports[name] = Port(self, name, ref, kind="motion")
                return self._ports[name]._view
            stray = next((p for p in parts if p._owner is not holder), None)
            if holder is None or stray is not None or not any(v is ref for v in vars(holder).values()):
                stray = stray or next(p for p in parts if p._owner is not self)
                raise ModelError(
                    f"port {path} exports a {type(ref).__name__}, which moves {stray.path}, not a child of {self.path}: a motion "
                    f"port exports a motion of this assembly's own children (declare it in the build() of the "
                    f"assembly holding {stray._name}, and export it there), or re-exports a direct child's motion "
                    f"port (self.port(\"{name}\", self.<child>.<its port>))", path=path, code="bad-port", source=source)
        elif holder is self:
            self._ports[name] = Port(self, name, ref, kind="part")
            return self._ports[name]._view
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
        self._ports[name] = Port(self, name, ref, via=via, kind=kind)
        return self._ports[name]._view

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
    def relations(self) -> list:
        """The relations this part's `build()` recorded (W1): its joints with a kind (`Joint.relation`), then its
        `relate()` calls, each in order."""
        part = self.record()
        return [j.relation for j in part._joints if j.kind is not None] + list(part._relations)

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


class Assembly(Part):
    """A node with no body of its own (spec §3.1): its `build()` records
    child parts and sub-assemblies, places them (`.at()`, `.on()`, `mate()`
    until `joint()`), and may declare params, datums (from its own origin,
    its own datums or a child's port), ports, checks and allows. From M2d
    it may also record cuts between its direct children (`Cut`, recorded
    in its graph, never in the target's own) and hold `Tool` children.
    Recording a body feature (`makes_body`) is `assembly-feature`. A
    subclass of `Part`, so everything that takes a part takes an assembly."""

    @property
    def kind(self) -> str:
        return "assembly"

    def ride(self, rider: "Part", *, on: "Part") -> None:
        """Inside `build()`: `rider` rides on `on`, a part of this assembly that carries it wherever it moves: an O-ring
        in a piston's groove, a bolt in its link, a shim on its bearing, a pad on its seat. `self.ride(self.head_ring,
        on=self.piston)`. Each is a direct child or a part exported up to one (`self.wall.sole`).

        Wherever `on` is moved, `rider` moves with it: `fluid.passages_ok` and `fluid.walls_ok`' `moved=`, a `mech` motion's
        parts (a `Slide`, a `Swing`, a `Linkage`'s link: their strokes, poses and `reach(at=)` positions), and a build
        step (`build_order`: it goes on with `on`, in that step, never one of its own; a seal pressed by its squeeze
        against what `on` slides in is no obstacle there). A rider's own riders ride too. Moving a rider alone (it
        listed in `moved=` with its own shift) moves it by that, not its host's.

        Refused (`bad-feature-args`): outside this assembly's build(), either not a part of it, a part on itself or
        on an assembly it is in (which moves it already), or a ride round in a circle, through a sub-assembly too."""
        source = caller_source()
        if _recording.get() is not self:
            raise ModelError("ride() is called inside build(), on the assembly being built: self.ride(self.ring, "
                             "on=self.piston)", path=self.path, code="bad-feature-args", source=source)
        got = []
        for what, value in (("rider", rider), ("on", on)):
            part = export_target(value)
            if isinstance(part, PartPattern) or not isinstance(part, Part) or not below(self, part):
                raise ModelError(f"ride() {what} is a part of {self.path} (a direct child, or one exported up to one: "
                                 f"self.wall.sole), got {value_text(value)}", path=self.path,
                                 code="bad-feature-args", source=source)
            got.append(part)
        rider, on = got
        if rider is on:
            raise ModelError(f"ride(): {rider.name} can't ride on itself", path=self.path, code="bad-feature-args",
                             source=source)
        if carried_by(self, on, rider):
            raise ModelError(f"ride(): {on.name} moves with {rider.name} already (it rides on it, holds it or is held "
                             f"by it), so {rider.name} can't ride on it: rides go one way", path=self.path,
                             code="bad-feature-args", source=source)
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


def part_in_build() -> "Part | None":
    """The part whose `build()` is running, None outside one: what a kit's call in a `build()` belongs to."""
    return _recording.get()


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


def _is_tool(value: object) -> bool:
    """A `Tool` part, or a pattern of one."""
    part = value.prototype if isinstance(value, PartPattern) else value
    return isinstance(part, Part) and part.kind == "tool"



def _attribute_error(err: AttributeError, part: "Part") -> Exception:
    """A plain AttributeError out of `part`'s `build()` (#36), as an error that is not one: left an AttributeError,
    a property read that recorded the part (`children`) would make Python fall back to `Part.__getattr__`, which
    records the part again, and the real error is lost under whatever that second run reports. The user's own
    typo is a `user-code-error` at the user's innermost line; one inside aicad stays a bug, raised as a
    RuntimeError naming the part."""
    is_user, source = raised_where(err)
    text = f"{type(err).__name__}: {err}"
    if is_user:
        return ModelError(text, path=part.path, code="user-code-error", source=source)
    return RuntimeError(f"{part.path}: {text} while recording build()")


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
                if (on is host or below(host, on)) and id(rider) not in seen:
                    seen.add(id(rider))
                    out.append(rider)
                    hosts.append(rider)
            owner = owner.__dict__.get("_owner")
    return tuple(out)


def carried_by(top: "Part", part: "Part", host: "Part") -> bool:
    """Whether moving `host` moves `part` or a part of the same sub-assembly, by the rides `top` and the assemblies
    below it declared: `part` is `host`, or one is in the other, or that holds for a rider of `host`'s (or of a part
    in it, or of an assembly it is in), and so on. The order the rides were declared in does not matter."""
    def tied(a: "Part", b: "Part") -> bool:
        return a is b or below(a, b) or below(b, a)

    rides = [ride for p in (top, *_descendants(top)) for ride in rides_of(p)]
    reached = [host]
    for p in reached:  # grows as riders are found
        reached += [r for r, h in rides if tied(h, p) and not any(r is x for x in reached)]
    return any(tied(p, part) for p in reached)


def _descendants(part: "Part"):
    for child in part.__dict__.get("_children", {}).values():
        yield child
        yield from _descendants(child)


def rides_of(assembly: "Part") -> list:
    """`(rider, host)` of each ride `assembly`'s build() declared (`Assembly.ride`), in order."""
    return [(r, h) for r, h, _ in assembly.__dict__.get("_rides", ())]


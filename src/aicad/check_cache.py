"""The check cache: a rebuild re-runs only the checks whose inputs changed.

The build cache keeps each part's body under its part key (`aicad.cache`), and a build whose every part hits replays
its whole verdicts (`aicad.verdicts`). Any edit misses that whole entry, though, and before this every check ran
again: on the plotter, one number changed in `Plotter.checks()` re-ran all 145 checks (47s) while 51 of its 56 parts
hit. The check cache keeps each check's result under a key over everything the check reads, and a build re-runs
only the checks whose key changed.

**What a check reads.** A check declared in a part's `checks()` (the checking part, `N`) is measured on `N`'s
evaluated subtree: the parts it names are `N`, a child, or a part exported up to one (`kernel.units.resolve`), and
many checks read the whole subtree whatever they name (`turns` sweeps every unit, `holds` walks the connection
graph, `reach` looks for every obstacle (R2: and verifies its `without=` state against every unit's screws and
sweep), `belt_ok`'s frame rule closes a loop through any part, `cables_ok`'s clip
rule `clear` and its span proposals read every part and cable below `N`: W2 fix E2). The key does not
try to tell them apart: every check is keyed on `N`'s whole subtree, by content, so a check re-runs when anything
in that subtree changed, and replays when the edit was elsewhere (another sub-assembly, or only the declarations
of other checks).

**The key** (`CheckStore.key`) is a sha256 over:

- `FORMAT`, the entry format, the aicad versions and source digest (`cache._versions`), where the aicad package is
  (a result's source may point into it), and the whole profile (checks read fields no part key holds);
- `N`'s path, the lines that made it (`source_of`, where it was constructed and first recorded), its placement
  record (`_RELATION`, by value) and its subtree digest (`_Identities.subtree`): a Merkle digest over every node
  below `N`, each node's identity, its world placement (exact floats: a result's `location` and `marks` are world
  points, `holds`' weight and `reach`'s desk are along the world's z), how it placed its children
  (`Built.placed_by`), and each child's placement record and digest, by name (not its meetings, which no check
  reads);
- the declaration, by value (`_canon`), and the declarations of the same `checks()` it reads (`_siblings`): a
  narrowed `min_wall` the other narrowed ones, `no_interference` the `threads_mate`s (its phase hint), `holds` the
  `drives`, `belt_ok`'s frame rule the `holds` and the `drives`, `tip_ok` the `screw_fits(torque=)` (its joints'
  preload), F1's `build_order` the `reach`es (its default `at=` and `empty=`) and the `step_note` records it
  prints (`_records`). A deferred check (`build_order`) is stored when the pack or `--only` runs it, and replayed by
  the next such run of an unchanged subtree.
  R3: `tip_ok`'s `measured=` dials are fields of its declaration, each by value (its reading, force,
  resolution and pose), and a `Bracket(stiffness=)` is its part's state, by value in its identity: either changed
  re-measures the check (`tests/mech/test_r3_measured.py`, `tests/parts/test_r3_bracket_stiffness.py`).

**A node's identity** (`_Identities.node`) is what the part is, not the source it came from: its classes (aicad's
by name; a user's by name with every attribute, data by value and a method by where its code is), its recorded
state by value (`vars(part)`: params, external state, every feature with its arguments, its ports, joints,
motions, specs, and the source lines that made them; not what places it in its owner, `_RELATION`, which its owner's
digest holds, nor its origin datum, made on first use, `_LAZY`), the sha256 of its evaluated body as the build
cache stores it (`Built.own_key`'s entry: body, datum frames, face roles, notes, tool boxes, drilled frames,
resolved points) and of the cut its assembly applied to it (`Built.key`'s entry), the values it inherits from
an ancestor (`process`, `material` and its density, `print_direction`, `service_temp`), and, for a cable, by path,
the other cables declared anywhere in the model that its body is solved with (`_mates`, `Cable.cache_mates`: those
through a catalogue clip it passes, riding a chain it rides, joined to it at a junction). A cable's body is solved,
not stored (`kernel.cables.cable_step` keeps the empty part's key): its own state, its waypoints' placements (below
its assembly, so in any subtree that holds it) and these mates' declarations are what the key sees of it. So an edit to one part class in a shared file re-runs
only the checks over a part it changed (a part re-evaluated to the same bytes keeps its identity), and an edit
inside a `checks()` re-runs only the checks it declares differently. Another part,
feature or port a node names is named by its path from that node (`["up", k, path]`); a check is keyed only when
nothing in `N`'s subtree names anything above `N` (`_Subtree.reach`: a drag chain naming its tray, a sibling, is
keyed for its owner's checks, not its own).

**Values** (`_canon`) are keyed by value and type, all the way down: a builtin subclass with its content (a
dict's items, a str's value), an enum member with its value, an object by every attribute (a dataclass' fields
compared or not, anything set after init, its slots; a `cached_property` left out, as derived), a shared object
or a cycle by a back reference. An object whose class keeps state out of reach (an extension type: a shape, a
deque) has no canonical form.

**User code.** Data is keyed by value and code only by name, so no user code may run while a check measures: each
check is measured under `sys.monitoring` (`_Watch`), and one during which any user code ran (a part's method a kit
calls, a function a declaration holds) is never stored. aicad's own code is in the key (`_versions`); a library's
is not (its version is fixed, as for the build cache).

**Not cached** (measured every build, as before; `CheckStore.uncached` says why):

- `check()` and a refused declaration: they measure nothing;
- a check whose subtree holds a node with no stored body: a part the build cache could not key or store (no
  cache, state that is not plain data, inputs changed in place, a dynamic import), or whose class is defined
  inside a function;
- a check of a belt or below one (`solved_by_owner`): its band is solved by its assembly, outside `N`;
- a check whose subtree or declaration holds a value with no canonical form (a shape), or names a part outside
  `N`'s subtree. A cable in `N`'s tree that shares a catalogue clip or a drag chain with a cable declared above
  `N`, or is joined to one at a junction, names it (`Cable.cache_mates`): the outer cable shapes its body, so every
  check over `N`'s tree is measured every build (`no_interference`, `turns`, `reach`, `holds`, the clip and cable
  rules: any of them may read that body), not only `cables_ok`. A check that reads a cable outside `N`'s tree
  names it in its declaration: a `cables_ok` rule names every cable its rules read (`parts.cable_checks.alongside`;
  W3: its `current` and `resistance` rules also the cables on its circuit and across a pass-through, a driver's
  motor cable for its feed, `circuit_cables`, and its `ambient`),
  a clip's and a chain's rules the cables through them, and an `electrics_ok` rule (`ElectricsRule.reads`) every
  cable declared outside the machine's tree that its circuits reach (`parts.electrics.outside_cables`: from its
  powered ports, through each cable found and across each pass-through's feeds);
- a check during which user code ran, or whose result has no exact JSON form (`verdicts.dump_check`);
- the card rules (`run_follows`: milliseconds).

A tree with no cable of its own reads no cable body, so a clip or a chain in it that an outer cable passes leaves its
checks keyed (the router's `x`: its clips and chain carry the root's cables, its own checks never read them). The one
thing such a cable moves there is a bundle's width, and it reaches a host only through the host's mount cut (a tie
slot's two slots sit a bundle's width apart): the build cache keys that cut by `mount_key`'s shapes, exact, and the
cut's digest is in the host's identity here, so a changed bundle changes the host's key and re-measures its checks
(`tests/mech/test_w2_check_cache.py`, a printed host with a `TIE_SLOT` in a cable-free sub-assembly).

A check that read project files (`read_project_file`) lists them in its entry, which replays only while each reads
the same (`verdicts._unchanged`), as the whole build's verdicts do. The lints run again whenever the whole build's
verdicts miss (a tenth of a second on the plotter; about 2s on the router, R2's CNC lints read every machined
body's B-rep).

Assumed, as the whole build's verdicts assume: a check is a function of its inputs (`Part.checks()`' contract: no
clock, environment or file opened directly), aicad's evaluation is deterministic (the build cache's bodies are), and
nothing changes aicad's own module state (a registry) behind the key."""
import collections
import dataclasses
import enum
import functools
import hashlib
import json
import sys
import threading
import types
from decimal import Decimal
from fractions import Fraction
from pathlib import PurePath

from aicad import verdicts
from aicad._build import _kind
from aicad.cache import _canonical, _profile_dump, _versions
from aicad.checks import Check, CheckResult, Declaration, MinWall, NoInterference, Reach, Refused, ThreadsMate
from aicad.core.datums import Origin
from aicad.core.graph import Node
from aicad.core.part import Part, PartPattern, Port, source_of
from aicad.core.units import Quantity
from aicad.errors import _PACKAGE
from aicad.process import material_of, print_direction_of, process_of, service_temp_of
from aicad.profile import Profile

FORMAT = 1

# A part's attributes that place it in its owner (and, for a pattern's instance, its pattern, which its owner holds):
# keyed as its relation to the tree above it, not its state
_RELATION = ("_placement", "_placed_by", "_pattern")
# and those the tree itself says (its name and owner), or that only hold the module object
_TREE = ("_owner", "_name", "_defining_module")
# made on first use, after recording, whose content is fixed: a part's origin datum (`Part.origin`: the identity
# frame; its source is whichever line first asked for it, so a build that asked and one that did not would differ)
_LAZY = ("_origin",)


class Unkeyable(Exception):
    """A value the key cannot hold (the message says which)."""


# --- canonical values ----------------------------------------------------------------------------------------------


def _in_aicad(module: str | None) -> bool:
    return module is not None and (module == "aicad" or module.startswith("aicad."))


def _chain(part) -> list:
    """`part` and its owners, up to the root."""
    out = []
    while part is not None:
        out.append(part)
        part = part.__dict__.get("_owner")
    return out


class _Context:
    """One canonical form's references: a part (or its feature, port, pattern) by its path from `base`, as
    `["up", k, "a.b"]` (k owners up from `base`, then down by names); `reach` is the largest k met. An object met
    twice is `["seen", i]` the second time (shared state, and cycles); `kept` holds every object met, so no id is
    reused while the form is made."""

    def __init__(self, base):
        self.base = base
        self.above = _chain(base) if base is not None else []
        self.reach = 0
        self.seen: dict[int, int] = {}
        self.kept: list = []

    def path(self, part) -> list:
        names, p = [], part
        while p is not None:
            for k, above in enumerate(self.above):
                if p is above:
                    self.reach = max(self.reach, k)
                    return ["up", k, ".".join(reversed(names))]
            names.append(p.__dict__.get("_name"))
            p = p.__dict__.get("_owner")
        raise Unkeyable(f"it names {getattr(part, 'path', part)}, which is not in the tree")


def _registered(owner, node) -> str | None:
    """`node`'s name when `owner` records it (a feature, or an attribute holding it); else None."""
    name = node.__dict__.get("_name")
    if any(f is node for f in owner.__dict__.get("_features", ())) or (name and vars(owner).get(name) is node):
        return name
    return None


def _canon(value, ctx: _Context) -> object:
    """`value` as JSON-ready key material, by value and type. A part in the tree, a pattern, a recorded port or
    feature: by path (`_Context.path`; its content is that node's identity). A function: by where its code is,
    with what it closes over and its defaults by value (aicad's code is keyed by `_versions`; no user code may run
    while a check measures, `_Watch`). A shape: `Unkeyable`."""
    kind = type(value)
    if value is None:
        return None
    if kind is bool:
        return ["bool", value]
    if kind is int:
        return ["int", str(value)]
    if kind is float:
        return ["float", repr(value)]
    if kind is str:
        return ["str", value]
    if kind is bytes:
        return ["bytes", value.hex()]
    if kind is complex:
        return ["complex", repr(value)]
    if kind is Quantity:
        return ["quantity", repr(float(value.value)), value.dim]
    if kind in (Decimal, Fraction):
        return [kind.__name__.lower(), str(value)]
    if kind is range:
        return ["range", value.start, value.stop, value.step]
    if isinstance(value, PurePath) and kind.__module__.startswith("pathlib"):
        return ["path", kind.__name__, str(value)]
    if isinstance(value, enum.Enum):
        return ["enum", f"{kind.__module__}.{kind.__qualname__}", value.name, _canon(value.value, ctx)]
    if isinstance(value, type):
        if not _users(value):
            return ["type", value.__module__, value.__qualname__]  # aicad's (keyed by `_versions`) or a library's
        if id(value) in ctx.seen:
            return ["seen", ctx.seen[id(value)]]
        ctx.seen[id(value)] = len(ctx.seen)
        ctx.kept.append(value)
        return ["type", value.__module__, value.__qualname__, _class_attrs(value, ctx)]
    if isinstance(value, types.ModuleType):
        return ["module", value.__name__]
    if isinstance(value, Part):
        if value.__dict__.get("_owner") is None and not any(value is p for p in ctx.above):
            return _detached(value, ctx)
        return ["part", ctx.path(value)]
    if isinstance(value, PartPattern):
        owner = value.__dict__.get("_owner")
        if not isinstance(owner, Part):
            raise Unkeyable("it holds a part pattern that is not assigned to a part")
        return ["pattern", ctx.path(owner), value.__dict__.get("_name"), [ctx.path(p) for p in value.instances]]
    if isinstance(value, Port) and isinstance(value.owner, Part) and \
            value.owner.__dict__.get("_ports", {}).get(value.name) is value:
        return ["port", ctx.path(value.owner), value.name]  # its owner's state holds it (`_state`)
    if isinstance(value, Origin) and isinstance(value.__dict__.get("_owner"), Part):
        return ["origin", ctx.path(value.__dict__["_owner"])]  # the identity frame, made on first use (`_LAZY`)
    if isinstance(value, Node) and isinstance(value.__dict__.get("_owner"), Part):
        name = _registered(value.__dict__["_owner"], value)
        if name is not None:
            return ["node", ctx.path(value.__dict__["_owner"]), name]
    if kind is tuple:  # immutable: by value, never a back reference (an equal tuple may or may not be shared)
        return ["tuple", [_canon(v, ctx) for v in value]]
    if kind is frozenset:
        return ["frozenset", _sorted(_canon(v, ctx) for v in value)]
    if id(value) in ctx.seen:
        return ["seen", ctx.seen[id(value)]]
    ctx.seen[id(value)] = len(ctx.seen)
    ctx.kept.append(value)
    if kind is list:
        return ["list", [_canon(v, ctx) for v in value]]
    if kind is set:
        return ["set", _sorted(_canon(v, ctx) for v in value)]
    if kind is dict:
        items = [[_canon(k, ctx), _canon(v, ctx)] for k, v in value.items()]
        return ["dict", sorted(items, key=lambda item: json.dumps(item[0], sort_keys=True))]
    if isinstance(value, types.FunctionType):
        code = value.__code__
        cells = [_canon(c.cell_contents, ctx) if _filled(c) else ["empty"] for c in (value.__closure__ or ())]
        return ["function", value.__module__, value.__qualname__, code.co_filename, code.co_firstlineno,
                list(code.co_freevars), cells, _canon(value.__defaults__, ctx), _canon(value.__kwdefaults__, ctx)]
    if isinstance(value, types.MethodType):
        return ["method", _canon(value.__self__, ctx), _canon(value.__func__, ctx)]
    if isinstance(value, types.BuiltinFunctionType):  # `math.cos`, `len`, a bound C method: by name and owner
        owner = value.__self__
        return ["builtin", getattr(value, "__module__", None), value.__qualname__,
                None if owner is None or isinstance(owner, types.ModuleType) else _canon(owner, ctx)]
    if isinstance(value, functools.partial):
        return ["partial", _canon(value.func, ctx), _canon(value.args, ctx), _canon(value.keywords, ctx)]
    if isinstance(value, (staticmethod, classmethod)):
        return [kind.__name__, _canon(value.__func__, ctx)]
    if isinstance(value, property):
        return ["property", _canon(value.fget, ctx), _canon(value.fset, ctx), _canon(value.fdel, ctx)]
    if type(value).__module__ == "numpy" and kind.__name__ == "ndarray" and value.dtype.kind in "biuf":
        return ["ndarray", str(value.dtype), list(value.shape), value.tobytes().hex()]
    module = getattr(kind, "__module__", "") or ""
    foreign = next((k for k in kind.__mro__ if not _plain_class(k)), None)
    if foreign is not None or not (hasattr(value, "__dict__") or hasattr(kind, "__slots__")):
        raise Unkeyable(f"it holds a {kind.__qualname__}, which has no value to key"
                        + (f" (its {foreign.__qualname__} keeps its state out of reach)" if foreign else ""))
    state = dict(vars(value)) if hasattr(value, "__dict__") else {}
    for klass in kind.__mro__:  # every attribute: a dataclass' fields compared or not (a sweep's `between`, a
        slots = getattr(klass, "__slots__", ())  # shift's `frame`), any set after init, any slot
        for slot in (slots,) if isinstance(slots, str) else slots:
            if slot not in ("__dict__", "__weakref__") and hasattr(value, slot):
                state[slot] = getattr(value, slot)
    if isinstance(value, Node):  # a node no part records: by its content, not its place in the tree
        for name in _TREE:
            state.pop(name, None)
    for name in [n for n in state if isinstance(getattr(kind, n, None), functools.cached_property)]:
        del state[name]  # derived from the rest, and there only once something asked
    form = ["object", f"{module}.{kind.__qualname__}", [[name, _canon(v, ctx)] for name, v in sorted(state.items())]]
    return form + _builtin_content(value, ctx)


# The builtin types whose content a subclass instance keeps besides its attributes (`_builtin_content`); any other
# class in an object's MRO must be defined in Python (`_plain_class`)
_BUILTINS = (dict, list, tuple, set, frozenset, str, bytes, int, float, complex)


def _plain_class(klass: type) -> bool:
    """Whether every bit of an instance's state that `klass` keeps is in its `__dict__`, its slots or a builtin's
    content: `object`, a builtin of `_BUILTINS`, or a class a `class` statement defined (`__firstlineno__`), not
    an extension's (a shape's state lives in C) nor any other builtin (a deque)."""
    return klass is object or klass in _BUILTINS or "__firstlineno__" in vars(klass) or (
        issubclass(klass, tuple) and hasattr(klass, "_fields"))  # a namedtuple: its fields are its items


def _builtin_content(value, ctx: _Context) -> list:
    """A subclass of a builtin's content, read by the builtin's own methods (an override is never run): a dict's
    items (and a defaultdict's factory), a list's, tuple's or set's items, a str's or number's value."""
    if isinstance(value, dict):
        items = [[_canon(k, ctx), _canon(v, ctx)] for k, v in dict.items(value)]
        out = [["dict", sorted(items, key=lambda item: json.dumps(item[0], sort_keys=True))]]
        if isinstance(value, collections.defaultdict):
            out.append(["factory", _canon(value.default_factory, ctx)])
        return out
    if isinstance(value, (list, tuple)):
        return [["items", [_canon(v, ctx) for v in (list.__iter__ if isinstance(value, list) else tuple.__iter__)(value)]]]
    if isinstance(value, (set, frozenset)):
        return [["items", _sorted(_canon(v, ctx) for v in (set.__iter__ if isinstance(value, set) else frozenset.__iter__)(value))]]
    for base in (str, bytes, int, float, complex):
        if isinstance(value, base):
            return [["value", _canon(base(value), ctx)]]
    return []


def _users(klass: type) -> bool:
    """Whether `klass` was defined in the user's code (a project file: `_build._kind`)."""
    module = sys.modules.get(getattr(klass, "__module__", None) or "")
    file = getattr(module, "__file__", None)
    return file is not None and _kind(file) == "user"


def _class_attrs(klass: type, ctx: _Context) -> list:
    """Every attribute `klass` itself defines: data by value, a method by where its code is."""
    return [[name, _canon(v, ctx)] for name, v in sorted(vars(klass).items())
            if name not in ("__dict__", "__weakref__", "_defining_module")]


def _sorted(items) -> list:
    return sorted(items, key=lambda item: json.dumps(item, sort_keys=True))


def _filled(cell) -> bool:
    try:
        cell.cell_contents
    except ValueError:
        return False
    return True


def _detached(part: Part, ctx: _Context) -> list:
    """A part outside the tree (a pattern's prototype, an `fdm.split` template): its classes and state by value,
    its own references from itself."""
    inner = _Context(part)
    form = ["detached", _classes(type(part), inner), _state(part, inner)]
    ctx.kept.append(inner.kept)
    return form


def _classes(cls: type, ctx: _Context) -> list:
    """A part's classes: aicad's by name (its code is in `_versions`); a user's by name with every attribute (data
    by value, a method by where its code is: none runs while a check measures)."""
    out = []
    for klass in cls.__mro__:
        if klass is object:
            continue
        if _in_aicad(klass.__module__):
            out.append(["aicad", klass.__module__, klass.__qualname__])
            continue
        out.append(["user", klass.__module__, klass.__qualname__, _class_attrs(klass, ctx)])
    return out


def _state(part: Part, ctx: _Context) -> list:
    """`part`'s recorded state by value: every attribute but its place in the tree (`_TREE`) and in its owner
    (`_RELATION`); its features and ports by content (elsewhere they are named, `_canon`)."""
    out = []
    for name, value in sorted(vars(part).items()):
        if name in _TREE or name in _RELATION or name in _LAZY:
            continue
        if name == "_features":
            out.append([name, [_feature(f, ctx) for f in value]])
        elif name == "_ports":
            out.append([name, [[k, _port(p, ctx)] for k, p in sorted(value.items())]])
        else:
            out.append([name, _canon(value, ctx)])
    return out


def _feature(feature, ctx: _Context) -> list:
    kind = type(feature)
    return ["feature", feature.__dict__.get("_name"), f"{kind.__module__}.{kind.__qualname__}",
            [[k, _canon(v, ctx)] for k, v in sorted(vars(feature).items()) if k not in _TREE]]


def _port(port: Port, ctx: _Context) -> list:
    return ["port", [[f.name, _canon(getattr(port, f.name), ctx)] for f in dataclasses.fields(port)
                     if f.name != "owner"]]


# --- the subtree ---------------------------------------------------------------------------------------------------


def _placement(trsf) -> list | None:
    """A placement's 3 x 4 matrix, each float exact (`repr`); None for none (not moved)."""
    if trsf is None:
        return None
    return [[repr(float(trsf.Value(r, c)) + 0.0) for c in range(1, 5)] for r in range(1, 4)]


def _resolved(fn, part, profile) -> object:
    """An inherited value (`process_of`, ...) as key material, or what refused it."""
    try:
        resolved = fn(part, profile)
    except Exception as err:  # builtin-ok: a value that does not resolve is keyed as such
        return ["error", type(err).__name__, getattr(err, "code", None), str(err)]
    return [_canonical(resolved.value), _canonical(getattr(resolved, "density", None))]


def _digest(material) -> str:
    return hashlib.sha256(json.dumps(material, sort_keys=True, separators=(",", ":")).encode()).hexdigest()


def _entry(cache, key: str | None) -> str | None:
    """The sha256 of the build cache's entry under `key` (a body, or a cut's), or None when it holds none."""
    data = cache.get(key) if key is not None else None
    return hashlib.sha256(data).hexdigest() if data is not None else None


def _mates(part) -> tuple | None:
    """The parts declared anywhere in the model whose declarations `part`'s evaluated body is solved with (its class's
    `cache_mates`: a cable's mates through its clips, its chains and its junctions), or None for a part with none. A
    cable's body is solved, not stored (`kernel.cables.cable_step` keeps the empty part's key), so these are what the
    key sees of it besides its own state and its waypoints' placements."""
    mates = getattr(type(part), "cache_mates", None)
    return None if mates is None else tuple(mates(part))


@dataclasses.dataclass(frozen=True)
class _Subtree:
    """A node's subtree digest; `reach`: how many owners above the node something in its subtree names (0: none)."""

    digest: str
    reach: int


class _Identities:
    """Node identities and subtree digests for one run (`run_checks`), each made once; each a value, or a string
    saying why there is none."""

    def __init__(self, cache, profile: Profile):
        self.cache = cache
        self.profile = profile
        self._memo: dict[tuple[str, int], tuple] = {}

    def _once(self, what: str, built, make):
        slot = self._memo.get((what, id(built)))
        if slot is None:
            slot = self._memo[(what, id(built))] = (built, make(built))  # the node kept: its id is not reused
        return slot[1]

    def node(self, built) -> tuple[str, int] | str:
        """`(identity, reach)` of `built`'s part alone."""
        return self._once("node", built, self._node)

    def _node(self, built) -> tuple[str, int] | str:
        part = built.part
        if "<locals>" in type(part).__qualname__:
            return f"{part.path}'s class is defined inside a function"
        cut = built.key != built.own_key
        body, cut_body = _entry(self.cache, built.own_key), _entry(self.cache, built.key) if cut else None
        if body is None or (cut and cut_body is None):
            return f"{part.path} has no stored body"
        ctx = _Context(part)
        try:
            inherited = [_resolved(lambda p, prof: process_of(p, prof, strict=False), part, self.profile),
                         _resolved(lambda p, prof: material_of(p, prof, strict=False), part, self.profile),
                         _resolved(print_direction_of, part, self.profile),
                         _resolved(service_temp_of, part, self.profile)]
            mates = _canon(_mates(part), ctx)
            return _digest(["node", _classes(type(part), ctx), _state(part, ctx), body, cut_body, inherited,
                            mates]), ctx.reach
        except Unkeyable as err:
            return f"{part.path}: {err}"
        except RecursionError:
            return f"{part.path}'s state is nested too deeply to key"

    def relation(self, built) -> tuple[object, int] | str:
        """`(form, reach)` of how `built`'s part is placed in its owner (`_RELATION`)."""
        return self._once("relation", built, self._relation)

    def _relation(self, built) -> tuple[object, int] | str:
        part = built.part
        ctx = _Context(part)
        try:
            form = [[n, _canon(part.__dict__.get(n), ctx)] for n in _RELATION]
            json.dumps(form)
            return form, ctx.reach
        except Unkeyable as err:
            return f"{part.path}: {err}"
        except RecursionError:
            return f"{part.path}'s placement is nested too deeply to key"

    def subtree(self, built) -> _Subtree | str:
        """`built`'s Merkle digest (the module docstring)."""
        return self._once("subtree", built, self._subtree)

    def _subtree(self, built) -> _Subtree | str:
        own = self.node(built)
        if isinstance(own, str):
            return own
        identity, reach = own
        children = []
        for name, child in sorted(built.children.items()):
            sub, relation = self.subtree(child), self.relation(child)
            if isinstance(sub, str):
                return sub
            if isinstance(relation, str):
                return relation
            children.append([name, relation[0], sub.digest])
            reach = max(reach, sub.reach - 1, relation[1] - 1)
        # its meetings (`Built.meetings`: a shape and a placement each) are not keyed: no check reads them (the lints
        # and `aicad measure` do; tests/test_check_cache.py holds the check modules to that), and what a meeting's
        # rule cuts is in its parts' stored bodies
        ctx = _Context(built.part)
        try:
            placed_by = _canon(built.placed_by, ctx)
        except (Unkeyable, RecursionError) as err:
            return f"{built.part.path}'s placements: {err}"
        digest = _digest(["subtree", identity, _placement(built.placement), placed_by, children])
        return _Subtree(digest, max(reach, ctx.reach, 0))


# --- user code -----------------------------------------------------------------------------------------------------


class _Watch:
    """Whether any user code ran inside a block: `sys.monitoring` PY_START and PY_RESUME events under the check
    cache's own tool id; a user frame (`_build._kind`) marks its thread's open blocks, and any other code location
    disables its own event, once per process, so a watched block costs little. Blocks nest (a build inside a check
    marks the check too) and may run on several threads: the events stay on while any block is open. Without a
    free tool id (3 and 4 both held) nothing can be told, and nothing is stored."""

    def __init__(self):
        self.tool = None
        self._monitoring = getattr(sys, "monitoring", None)
        self._open = 0
        self._lock = threading.Lock()
        self._local = threading.local()  # `ran`: one flag per open block of this thread, innermost last

    def _acquire(self) -> int | None:
        mon = self._monitoring
        with self._lock:
            if self.tool is None and mon is not None:
                for tool in (4, 3):  # by convention free: 0 debugger, 1 coverage, 2 profiler, 5 optimizer
                    if mon.get_tool(tool) is None:
                        try:
                            mon.use_tool_id(tool, _TOOL_NAME)
                        except ValueError:
                            continue
                        self.tool = tool
                        break
            if self.tool is not None:  # still ours (no other tool freed and took it), our callbacks in place
                if mon.get_tool(self.tool) != _TOOL_NAME:
                    return None
                mon.register_callback(self.tool, mon.events.PY_START, self._started)
                mon.register_callback(self.tool, mon.events.PY_RESUME, self._started)
        return self.tool

    def _started(self, code, offset):
        if _kind(code.co_filename) == "user":
            ran = getattr(self._local, "ran", None)
            if ran:
                ran[:] = [True] * len(ran)
            return None
        return self._monitoring.DISABLE

    def watch(self, run):
        """`(run(), clean)`: `clean` is True when no user code ran inside it (False when it cannot tell)."""
        tool = self._acquire()
        if tool is None:
            return run(), False
        mon = self._monitoring
        try:
            with self._lock:
                if self._open == 0:
                    mon.set_events(tool, mon.events.PY_START | mon.events.PY_RESUME)
                self._open += 1
        except ValueError:  # another tool freed this id: nothing can be told
            return run(), False
        ran = self._local.__dict__.setdefault("ran", [])
        ran.append(False)
        try:
            result = run()
        finally:
            dirty = ran.pop()
            with self._lock:
                self._open -= 1
                if self._open == 0:
                    try:
                        mon.set_events(tool, 0)
                    except ValueError:  # freed meanwhile: its events are off already
                        pass
        return result, not dirty


_TOOL_NAME = "aicad check cache"
_WATCH = _Watch()


# --- the store -----------------------------------------------------------------------------------------------------


# The declarations of the same checks() a check reads (`kernel.measure._run_part_checks`): a narrowed min_wall the
# other narrowed ones, no_interference the threads_mates (its phase hint), holds the drives (`kernel.structure._cases`),
# belt_ok's frame rule the holds and the drives (`frame_path`, `belt_frame`). By type name, as the kernel tells them.
def _siblings(decl: Declaration, declared: list) -> list:
    name = type(decl).__name__
    if isinstance(decl, MinWall):
        return [d for d in declared if isinstance(d, MinWall) and d.on is not None]
    if isinstance(decl, NoInterference):
        return [d for d in declared if isinstance(d, ThreadsMate)]
    if name == "Holds":
        return [d for d in declared if type(d).__name__ == "Drives"]
    if name == "BeltRule":
        return [d for d in declared if type(d).__name__ in ("Holds", "Drives")]
    if name == "TipOk":  # R2: the joints' torques stated beside it (`kernel.tip._torques`)
        return [d for d in declared if type(d).__name__ == "ScrewFits" and getattr(d, "torque", None) is not None]
    if name == "BuildOrder":  # F1: the reach declarations its default at= and empty= read (`kernel.build_order`)
        return [d for d in declared if isinstance(d, Reach)]
    if name in ("RigidSweep", "Swept"):  # W3: turns' pressed pairs pass only where a trips names their switch
        return [d for d in declared if type(d).__name__ == "Trips"]
    if name == "ElectricsRule" and getattr(decl, "rule", None) == "rated":  # W3 fix batch 16 (I5): the cables_ok
        # current rules whose ambient it holds its own to (`kernel.electrics.ambient_clash`)
        return [d for d in declared if type(d).__name__ == "CableRule" and d.rule == "current"]
    if name == "Trips":  # W3: its speed and accel from the drives on its slide (`kernel.trips.speeds`); fix batches 13
        # and 15: the turns whose allow= its hard stop sweeps with, and whose sweeps judge a contact present at the end
        return [d for d in declared if type(d).__name__ in ("Drives", "RigidSweep", "Swept")]
    return []


def _records(node, decl: Declaration) -> list:
    """The records of the same checks() a check reads: `build_order` its `step_note`s, which its message prints
    (F1); none for any other."""
    if type(decl).__name__ != "BuildOrder":
        return []
    from aicad.fab.declare import StepNote
    from aicad.kernel.measure import records_of

    return [r for r in records_of(node) if isinstance(r, StepNote)]


def _belted(part) -> str | None:
    """Why a check of `part` cannot be keyed for a belt: its band is solved by its assembly
    (`kernel.belts.band_step`), so a belt's own checks, or those below one, read what its owner decides."""
    while part is not None:
        if getattr(type(part), "solved_by_owner", False):
            return f"{part.path}'s band is solved by its assembly"
        part = part.__dict__.get("_owner")
    return None


def label_of(node, decl: Declaration) -> str:
    """`"<checking part>: <check label>"`, as `CheckStore`'s lists name a check."""
    try:
        label = decl.label
    except Exception:  # builtin-ok: a name for the stats never breaks a build; the check reports its own fault
        label = type(decl).__name__
    return f"{node.part.path}: {label}"


class CheckStore:
    """One `run_checks` run's view of the check cache: `key()` for each declaration, `load()` of a stored result
    and `measure()` of the rest, in `cache` (an `aicad.cache.BuildCache`: its memory and disk hold the entries
    beside the bodies). `hits` and `misses` list the replayed and the measured-and-stored checks (`label_of`);
    `uncached` the checks measured but not stored, with why."""

    def __init__(self, cache, profile: Profile):
        self.cache = cache
        self.ids = _Identities(cache, profile)
        self.hits: list[str] = []
        self.misses: list[str] = []
        self.uncached: list[tuple[str, str]] = []
        self._base = [FORMAT, verdicts.CHECK_FORMAT, _versions(), str(_PACKAGE), _profile_dump(profile)]

    def key(self, node, decl: Declaration, declared: list) -> str | None:
        """The key of `decl`'s result, declared in `node.part.checks()` beside `declared`; None (measured, not
        stored) when it cannot be keyed. Never raises: like the build cache, a fault of its own is a miss."""
        if isinstance(decl, (Check, Refused)):
            return None
        try:
            return self._key(node, decl, declared)
        except Exception as err:  # builtin-ok: the check is measured, as without a cache
            self.uncached.append((label_of(node, decl), f"its key failed: {type(err).__name__}: {err}"))
            return None

    def _key(self, node, decl: Declaration, declared: list) -> str | None:
        why = _belted(node.part)
        subtree = self.ids.subtree(node) if why is None else why
        if isinstance(subtree, str):
            why = subtree
        elif subtree.reach > 0:
            why = "a part in its tree names a part above it"
        if why is not None:
            self.uncached.append((label_of(node, decl), why))
            return None
        part = node.part
        try:
            ctx = _Context(part)
            made = [source_of(part), part.__dict__.get("_call_source"), part.__dict__.get("_recorded_at")]
            relation = [[n, _canon(part.__dict__.get(n), _Context(part))] for n in _RELATION]
            material = [*self._base, part.path, made, relation, subtree.digest, _canon(decl, ctx),
                        [_canon(d, ctx) for d in _siblings(decl, declared)]]
            records = _records(node, decl)
            if records:  # F1: build_order's step notes (no other check reads a record: their keys are unchanged)
                material.append([_canon(r, ctx) for r in records])
            if ctx.reach > 0:
                raise Unkeyable("it names a part outside the checking part's tree")
            return _digest(["check", material])
        except (Unkeyable, RecursionError) as err:
            why = str(err) if isinstance(err, Unkeyable) else "it is nested too deeply to key"
            self.uncached.append((label_of(node, decl), why))
            return None

    def load(self, key: str, label: str) -> CheckResult | None:
        """The stored result under `key`, with the project files it read added to the build's (`verdicts._reads`),
        or None."""
        data = self.cache.get(key)
        entry = verdicts.load_check(data) if data is not None else None
        if entry is None:
            return None
        result, reads = entry
        outer = verdicts._reads.get()
        if outer is not None:
            outer.extend(reads)
        self.hits.append(label)
        return result

    def measure(self, key: str | None, label: str, run) -> CheckResult:
        """`run()`'s result, stored under `key` (when not None and no user code ran inside it, `_Watch`) with the
        project files it read, which are added to the build's too."""
        reads: list = []
        outer = verdicts._reads.get()
        token = verdicts._reads.set(reads)
        try:
            result, clean = _WATCH.watch(run) if key is not None else (run(), False)
        finally:
            verdicts._reads.reset(token)
        if outer is not None:
            outer.extend(reads)
        if key is None:
            return result
        data = verdicts.dump_check(result, reads) if clean else None
        if data is None:
            self.uncached.append((label, "its result has no exact JSON form" if clean else
                                  "user code ran while it measured"))
            return result
        self.cache.put(key, data)
        self.misses.append(label)
        return result


__all__ = ["CheckStore", "FORMAT", "Unkeyable", "label_of"]

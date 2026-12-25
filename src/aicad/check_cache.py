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
rule `clear` and its span proposals read every part and cable below `N`: W2 fix E2). So a check is keyed on `N`'s
whole subtree, by content, and re-runs when anything in that subtree changed, and replays when the edit was
elsewhere (another sub-assembly, or only the declarations of other checks); M6c narrows the few checks whose reads
are exactly the parts they name to those parts' subtrees (**Narrowed**, below).

**The key** (`CheckStore.key`) is a sha256 over:

- `FORMAT`, the entry format, the aicad versions and source digest (`cache._versions`), the source of every kit
  outside aicad (`cache.kit_sources`), where the aicad package is
  (a result's source may point into it), and the whole profile (checks read fields no part key holds) less the
  fields only drawings and the fab pack read (`profile.not_checked()`: `[drawing]`, `[cnc] tolerance`);
- `N`'s path and its subtree
  digest (`_Identities.subtree`): a Merkle digest over every node below `N`, each node's identity, how it placed its
  children (`Built.placed_by`), and each child's placement record (`_RELATION`, by value), place in its assembly's
  own frame (`Built.within`, exact floats) and digest, by name (not its meetings, which no check reads);
- for a check that reads the world (`Declaration.reads_world`: `holds`' weight and `reach`'s desk are along its z),
  `N`'s own placement record and world placement. Any other check's result is the same wherever `N` stands, so a
  machine posed another way replays its sub-assemblies' (#262: two poses of the fan measured its guards against its
  rotor again, 1,026s of them): `verdicts.load_check` carries the result's world points (`location`, `marks`,
  `trail`) from where `N` stood to where it stands;
- the declaration, by value (`_canon`), and the declarations of the same `checks()` it depends on, as its type
  says (`Declaration.depends_on`: a narrowed `min_wall` the other narrowed ones, `no_interference` the
  `threads_mate`s, `holds` the `drives`, `tip_ok` the `screw_fits(torque=)`, ...), and the `step_note` records
  `build_order` prints (`_records`);
- the form it is measured at (check levels, `aicad.levels`): each form's result is kept under its own key, and a
  heavier form's stands in for a lighter one's on a miss (`CheckStore.load`). A heavy-only check (`build_order`) is
  stored when a heavy run or `--only` runs it, and replayed by the next such run of an unchanged subtree; a lighter
  run reports it above its level, current while its key is held (`aicad.check_index`).
  R3: `tip_ok`'s `measured=` dials are fields of its declaration, each by value (its reading, force,
  resolution and pose), and a `Bracket(stiffness=)` is its part's state, by value in its identity: either changed
  re-measures the check (`tests/mech/test_measured.py`, `tests/parts/test_bracket_stiffness.py`).

**Narrowed** (M6c, spec §5): a check whose reads are exactly its operands holds, in place of `N`'s subtree digest,
`CheckStore._narrowed`'s reads, so an edit elsewhere in `N`'s tree replays it (on `tests/fixtures/machine_scale`, a side
panel's edit replays all six interference checks): `no_interference(a, b)` and `fits(x, inside)` their two parts,
`gap(a, b)` its ends' owners. A face end's owner is the part whose placed body holds its ref (`Built._find_owner`:
`N`'s own port forwarding a child's face, or a face of `N`'s own `Cut`, is that child's: Task 5 review); a datum or
frame end's is the part that owns it, and one of `N`'s own (`Datum.offset` from a child's face, as itself or as a
datum port) keeps the wide key, its frame being evaluated from `N`'s tree. The reads are `N`'s own identity
(its state, its own body, its ports and joints: `inside=self`, an end on `N`, the names it resolves through) , then
for each operand, by name below `N` (`kernel.units.resolve`): the identity and placement record of each part it is
exported through (their ports are what `resolve` reads), and for each unit (a pattern's instances, in order, or the
part) its placement record, place in its assembly and subtree digest (its body as cut, every node below it).
`fits` also reads every joint in `N`'s tree with the ports it joins by content (`_jointed_faces` looks among them
all for those joining `x` to `inside`). The declaration and its siblings are keyed as for any check
(`no_interference`'s `threads_mate`s: its phase hint measures only a mate between its own two parts, whose screw
and nut are features of those parts, never of `N`: `kernel.thread_checks._child`). The check
keeps the wide key when an operand is not below `N` by name, a node on the way or in an operand names a part outside
itself (a subtree's `reach`; a pattern instance's placement record names its pattern, held by its owner), or an
operand holds a part solved with parts outside it (`_solved_elsewhere`: a cable or a belt, `solved_by_owner`, and a
drag chain's envelope). The wide key's own conditions still hold first: a narrowed check is stored only when `N`'s
whole subtree could be keyed. `min_wall` and `max_overhang` read `N`'s whole subtree, so their wide key is already
their operand's; a `check()` (with `mass()` or not) is never stored. Every other check keeps the wide key
(`tests/test_check_keys.py`).

**A node's identity** (`_Identities.node`) is what the part is, not the source it came from: its classes (aicad's
by name; a user's by name with every attribute, data by value and a method by name), its recorded
state by value (`vars(part)`: params, external state, every feature with its arguments, its ports, joints,
motions and specs; not what places it in its owner, `_RELATION`, which its owner's
digest holds, nor its origin datum, made on first use, `_LAZY`), the sha256 of its evaluated body as the build
cache stores it (`Built.own_key`'s entry: body, datum frames, face roles, notes, tool boxes, drilled frames,
resolved points) and of the cut its assembly applied to it (`Built.key`'s entry), the values it inherits from
an ancestor (`aicad.cache.inherited`: `process`, `material` and its density, ..., a kit's `grain` or `mould`), and, for a cable, by path,
the other cables declared anywhere in the model that its body is solved with (`_mates`, `Cable.cache_mates`: those
through a catalogue clip it passes, riding a chain it rides, joined to it at a junction). A cable's body is solved,
not stored (`kernel.cables.cable_step` keeps the empty part's key): its own state, its waypoints' placements (below
its assembly, so in any subtree that holds it) and these mates' declarations are what the key sees of it. So an edit to one part class in a shared file re-runs
only the checks over a part it changed (a part re-evaluated to the same bytes keeps its identity), and an edit
inside a `checks()` re-runs only the checks it declares differently. Another part,
feature or port a node names is named by its path from that node (`["up", k, path]`). When something in `N`'s
subtree or in the declaration names a part above `N` (`_Subtree.reach`: a drag chain naming its tray, a sibling; a
pump whose swing names the engine's pulley), what is named may shape what the check reads, so its key also holds the
subtree digest of `N`'s nearest owner that nothing named from inside is outside of (`CheckStore._above`): any edit
there re-measures it, and an unchanged model replays it (#19).

**Values** (`_canon`) are keyed by value and type, all the way down: a builtin subclass with its content (a
dict's items, a str's value), an enum member with its value, an object by every attribute (a dataclass' fields
compared or not, anything set after init, its slots; a `cached_property` left out, as derived), a shared object
or a cycle by a back reference. An object whose class keeps state out of reach (an extension type: a shape, a
deque) has no canonical form.

**Source lines** are in no key: a comment or a part added above moves them and changes nothing a check reads. The key
holds that there is one, which are the same line, and the lines themselves are listed in the order they are met
(`_Context.lines`), so a stored result says each by its place and is replayed with the lines as they are now
(`aicad.source_lines`). A result that names a line its key did not meet is not stored.

**User code.** Data is keyed by value and code only by name, so no user code may run while a check measures: each
check is measured under `sys.monitoring` (`_Watch`), and one during which any user code ran (a part's method a kit
calls, a function a declaration holds) is never stored; except inside a `keyed_user_code` block (`mech.every_ok`'s
test over its space), where user code from the project's own files is keyed by those files' contents, each listed in
the check's reads. aicad's own code is in the key (`_versions`); a library's
is not (its version is fixed, as for the build cache).

**Not cached** (measured every build, as before; `CheckStore.uncached` says why):

- `check()` and a refused declaration: they measure nothing;
- a check whose subtree holds a node with no stored body: a part the build cache could not key or store (no
  cache, state that is not plain data, inputs changed in place, a dynamic import), or whose class is defined
  inside a function;
- a check of a belt or below one (`solved_by_owner`): its band is solved by its assembly, outside `N`;
- a check whose subtree or declaration holds a value with no canonical form (a shape);
- a check during which user code ran, or whose result has no exact JSON form (`verdicts.dump_check`);
- the card rules (`run_follows`: milliseconds).

A cable in `N`'s tree that shares a catalogue clip or a drag chain with a cable declared above `N`, or is joined to
one at a junction, names it (`Cable.cache_mates`): the outer cable shapes its body, so every check over `N`'s tree is
keyed on the owner that holds both (`no_interference`, `turns`, `reach`, `holds`, the clip and cable rules: any of
them may read that body), not only `cables_ok`. A check that reads a cable outside `N`'s tree names it in its
declaration: a `cables_ok` rule names every cable its rules read (`parts.cable_checks.alongside`; W3: its `current`
and `resistance` rules also the cables on its circuit and across a pass-through, a driver's motor cable for its feed,
`circuit_cables`, and its `ambient`), a clip's and a chain's rules the cables through them, and an `electrics_ok`
rule (`ElectricsRule.reads`) every cable declared outside the machine's tree that its circuits reach
(`parts.electrics.outside_cables`: from its powered ports, through each cable found and across each pass-through's
feeds).

A tree with no cable of its own reads no cable body, so a clip or a chain in it that an outer cable passes leaves its
checks keyed (the router's `x`: its clips and chain carry the root's cables, its own checks never read them). The one
thing such a cable moves there is a bundle's width, and it reaches a host only through the host's mount cut (a tie
slot's two slots sit a bundle's width apart): the build cache keys that cut by `mount_key`'s shapes, exact, and the
cut's digest is in the host's identity here, so a changed bundle changes the host's key and re-measures its checks
(`tests/mech/test_check_cache.py`, a printed host with a `TIE_SLOT` in a cable-free sub-assembly).

A check that read project files (`read_project_file`) lists them in its entry, which replays only while each reads
the same (`verdicts._unchanged`), as the whole build's verdicts do. Each part's lints are kept beside its checks
(`aicad.kernel.kept_findings`); those over the whole tree run again whenever the whole build's verdicts miss.

Assumed, as the whole build's verdicts assume: a check is a function of its inputs (`Part.checks()`' contract: no
clock, environment or file opened directly), aicad's evaluation is deterministic (the build cache's bodies are), and
nothing changes aicad's own module state (a registry) behind the key."""
import collections
import contextlib
import dataclasses
import enum
import functools
import hashlib
import json
import os
import sys
import threading
import types
import typing
from pathlib import Path

from aicad import check_index, flexible, source_lines, verdicts
from aicad.errors import frame_kind as _kind
from aicad.cache import Unkeyable, _canonical, _versions, check_dump, inherited, kit_sources, scalar_key
from aicad.analysis.kits import read_through
from aicad.check_run import covering, solved_near, solved_scope
from aicad.checks import Check, CheckResult, Declaration, Fits, Gap, NoInterference, Refused
from aicad.core.datums import Datum, DatumRef, Origin
from aicad.core.graph import Node, Ref
from aicad.core.part import Part, PartPattern, Port, source_of
from aicad.kit import outside
from aicad.errors import _PACKAGE
from aicad.levels import DEFAULT, form_at, forms, lowest
from aicad.process import material_of
from aicad.profile import Profile
from aicad.project import _reading_root
from aicad.core.part_fields import optional

FORMAT = 3  # 2: check levels, a key per form (`_form_key`); 3: no source lines (`aicad.source_lines`)

# A part's attributes that place it in its owner (and, for a pattern's instance, its pattern, which its owner holds):
# keyed as its relation to the tree above it, not its state
_RELATION = ("_placement", "_placed_by", "_pattern")
# and those the tree itself says (its name and owner), or that only hold the module object
_TREE = ("_owner", "_name", "_defining_module")
# made on first use, after recording, whose content is fixed: a part's origin datum (`Part.origin`: the identity
# frame; its source is whichever line first asked for it, so a build that asked and one that did not would differ)
_LAZY = ("_origin",)


class CheckUnkeyable(Exception):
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


def _line(tree, node) -> list | None:
    """`node` and its owners' nodes, up to the evaluated `tree`; None when it is not in it."""
    if tree is None:
        return None
    parts = _chain(node.part)
    if parts.pop() is not tree.part:
        return None
    out = [tree]
    for part in reversed(parts):
        below = next((c for c in out[0].children.values() if c.part is part), None)
        if below is None:
            return None
        out.insert(0, below)
    return out


class _Context:
    """One canonical form's references: a part (or its feature, port, pattern) by its path from `base`, as
    `["up", k, "a.b"]` (k owners up from `base`, then down by names); `reach` is the largest k met. An object met
    twice is `["seen", i]` the second time (shared state, and cycles); `kept` holds every object met, so no id is
    reused while the form is made; `lines` every source line met, in order, which the form leaves out
    (`aicad.source_lines`)."""

    def __init__(self, base):
        self.base = base
        self.above = _chain(base) if base is not None else []
        self.reach = 0
        self.seen: dict[int, int] = {}
        self.kept: list = []
        self.lines: list[str] = []

    def path(self, part) -> list:
        names, p = [], part
        while p is not None:
            for k, above in enumerate(self.above):
                if p is above:
                    self.reach = max(self.reach, k)
                    return ["up", k, ".".join(reversed(names))]
            names.append(p.__dict__.get("_name"))
            p = p.__dict__.get("_owner")
        raise CheckUnkeyable(f"it names {getattr(part, 'path', part)}, which is not in the tree")


def _registered(owner, node) -> str | None:
    """`node`'s name when `owner` records it (a feature, or an attribute holding it); else None."""
    name = node.__dict__.get("_name")
    if any(f is node for f in owner.__dict__.get("_features", ())) or (name and vars(owner).get(name) is node):
        return name
    return None


def _canon(value, ctx: _Context) -> object:
    """`value` as JSON-ready key material, by value and type. A part in the tree, a pattern, a recorded port or
    feature: by path (`_Context.path`; its content is that node's identity). A function: by its name (and,
    unless it is the user's, where its code is), with what it closes over and its defaults by value (aicad's code is
    keyed by `_versions`; no user code may run while a check measures, `_Watch`). A source line: that one is
    there (`ctx.lines` has which). A shape: `CheckUnkeyable`."""
    kind = type(value)
    if value is None:
        return None
    if kind is str and source_lines.is_line(value):
        ctx.lines.append(value)
        return ["line"]
    scalar = scalar_key(value)
    if scalar is not None:
        return scalar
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
            raise CheckUnkeyable("it holds a part pattern that is not assigned to a part")
        return ["pattern", ctx.path(owner), value.__dict__.get("_name"), len(value.instances)]  # `name[i]` each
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
        return ["frozenset", _sorted(value, ctx)]
    if id(value) in ctx.seen:
        return ["seen", ctx.seen[id(value)]]
    ctx.seen[id(value)] = len(ctx.seen)
    ctx.kept.append(value)
    if kind is list:
        return ["list", [_canon(v, ctx) for v in value]]
    if kind is set:
        return ["set", _sorted(value, ctx)]
    if kind is dict:
        return ["dict", _sorted(value.items(), ctx, _item)]
    if isinstance(value, types.FunctionType):
        cells = [_canon(c.cell_contents, ctx) if _filled(c) else ["empty"] for c in (value.__closure__ or ())]
        code = value.__code__
        # the user's by name alone: its code never runs while a kept check measures, or its file is among the reads
        at = None if _kind(code.co_filename) == "user" else [code.co_filename, code.co_firstlineno]
        return ["function", value.__module__, value.__qualname__, at, list(code.co_freevars), cells, _canon(value.__defaults__, ctx), _canon(value.__kwdefaults__, ctx)]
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
        raise CheckUnkeyable(f"it holds a {kind.__qualname__}, which has no value to key"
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
        out = [["dict", _sorted(dict.items(value), ctx, _item)]]
        if isinstance(value, collections.defaultdict):
            out.append(["factory", _canon(value.default_factory, ctx)])
        return out
    if isinstance(value, (list, tuple)):
        return [["items", [_canon(v, ctx) for v in (list.__iter__ if isinstance(value, list) else tuple.__iter__)(value)]]]
    if isinstance(value, (set, frozenset)):
        return [["items", _sorted((set.__iter__ if isinstance(value, set) else frozenset.__iter__)(value), ctx)]]
    for base in (str, bytes, int, float, complex):
        if isinstance(value, base):
            return [["value", _canon(base(value), ctx)]]
    return []


def _users(klass: type) -> bool:
    """Whether `klass` was defined in the user's code (a project file: `errors.frame_kind`)."""
    module = sys.modules.get(getattr(klass, "__module__", None) or "")
    file = getattr(module, "__file__", None)
    return file is not None and _kind(file) == "user"


def _class_attrs(klass: type, ctx: _Context) -> list:
    """Every attribute `klass` itself defines: data by value, a method by name; not the line it starts at, nor the empty
    `__annotations__` Python gives a class with none the first time anything reads them."""
    return [[name, _canon(v, ctx)] for name, v in sorted(vars(klass).items())
            if name not in ("__dict__", "__weakref__", "__firstlineno__", "_defining_module")
            and (name != "__annotations__" or v)]


def _sorted(values, ctx: _Context, form=_canon) -> list:
    """The forms of `values`, which come in no order of their own, sorted; the source lines met in each go in the
    same order."""
    made = []
    for value in values:
        met = len(ctx.lines)
        item = form(value, ctx)
        made.append((json.dumps(item, sort_keys=True), ctx.lines[met:], item))
        del ctx.lines[met:]
    made.sort(key=lambda m: m[:2])
    for _, lines, _ in made:
        ctx.lines += lines
    return [item for _, _, item in made]


def _item(item, ctx: _Context) -> list:
    return [_canon(item[0], ctx), _canon(item[1], ctx)]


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
    ctx.lines += inner.lines
    return form


def _classes(cls: type, ctx: _Context) -> list:
    """A part's classes: aicad's by name (its code is in `_versions`); a user's by name with every attribute (data
    by value, a method by name: none runs while a check measures)."""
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


def _matrix(trsf) -> list | None:
    """A placement's 3 x 4 matrix; None for none (not moved)."""
    return None if trsf is None else [[float(trsf.Value(r, c)) + 0.0 for c in range(1, 5)] for r in range(1, 4)]


def _placement(trsf) -> list | None:
    """`_matrix` as key material, each float exact (`repr`)."""
    matrix = _matrix(trsf)
    return matrix and [[repr(x) for x in row] for row in matrix]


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
    mates = optional(type(part), "cache_mates")
    return None if mates is None else tuple(mates(part))


@dataclasses.dataclass(frozen=True)
class _Subtree:
    """A node's subtree digest; `reach`: how many owners above the node something in its subtree names (0: none);
    `lines`: the source lines the digest leaves out, in the order they are met."""

    digest: str
    reach: int
    lines: tuple = ()


class _Known(typing.NamedTuple):
    """What one node's part is, or how it is placed, as key material (`form`), with its `reach` and `lines`
    (`_Subtree`)."""

    form: object
    reach: int
    lines: tuple = ()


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

    def node(self, built) -> _Known | str:
        """What `built`'s part is, alone."""
        return self._once("node", built, self._node)

    def _node(self, built) -> _Known | str:
        part = built.part
        if "<locals>" in type(part).__qualname__:
            return f"{part.path}'s class is defined inside a function"
        cut = built.key != built.own_key
        body, cut_body = _entry(self.cache, built.own_key), _entry(self.cache, built.key) if cut else None
        if body is None or (cut and cut_body is None):
            return f"{part.path} has no stored body"
        ctx = _Context(part)
        try:
            density = _canonical(material_of(part, self.profile, strict=False).density)
            mates = _canon(_mates(part), ctx)
            form = ["node", _classes(type(part), ctx), _state(part, ctx), body, cut_body,
                    inherited(part, self.profile), density, mates]
            return _Known(_digest([form, source_lines.pattern(ctx.lines)]), ctx.reach, tuple(ctx.lines))
        except (CheckUnkeyable, Unkeyable) as err:
            return f"{part.path}: {err}"
        except RecursionError:
            return f"{part.path}'s state is nested too deeply to key"

    def relation(self, built) -> _Known | str:
        """How `built`'s part is placed in its owner (`_RELATION`)."""
        return self._once("relation", built, self._relation)

    def _relation(self, built) -> _Known | str:
        part = built.part
        ctx = _Context(part)
        try:
            form = [[n, _canon(part.__dict__.get(n), ctx)] for n in _RELATION]
            json.dumps(form)
            return _Known(form, ctx.reach, tuple(ctx.lines))
        except CheckUnkeyable as err:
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
        identity, reach, lines = own
        children, lines = [], [*lines]
        for name, child in sorted(built.children.items()):
            sub, relation = self.subtree(child), self.relation(child)
            if isinstance(sub, str):
                return sub
            if isinstance(relation, str):
                return relation
            children.append([name, relation.form, _placement(child.within), sub.digest])
            lines += (*relation.lines, *sub.lines)
            reach = max(reach, sub.reach - 1, relation.reach - 1)
        # its meetings (`Built.meetings`: a shape and a placement each) are not keyed: no check reads them (the lints
        # and `aicad measure` do; tests/test_check_cache.py holds the check modules to that), and what a meeting's
        # rule cuts is in its parts' stored bodies
        ctx = _Context(built.part)
        try:
            placed_by = _canon(built.placed_by, ctx)
        except (CheckUnkeyable, RecursionError) as err:
            return f"{built.part.path}'s placements: {err}"
        lines += ctx.lines
        digest = _digest(["subtree", identity, placed_by, children, source_lines.pattern(lines)])
        return _Subtree(digest, max(reach, ctx.reach, 0), tuple(lines))

    def standing(self, built) -> str | None:
        """`built`'s subtree and where it stands, in one digest, for what reads world points of it (a facet store's
        views, `aicad.analysis.kernel.stored`: its source lines too, which a stored analysis keeps as it told them);
        None when it has no digest or names a part above it."""
        sub = self.subtree(built)
        return None if isinstance(sub, str) or sub.reach > 0 else \
            _digest([sub.digest, sub.lines, _placement(built.placement)])


# --- user code -----------------------------------------------------------------------------------------------------


class _Watch:
    """Whether any user code ran inside a block: `sys.monitoring` PY_START and PY_RESUME events under the check
    cache's own tool id; a user frame (`errors.frame_kind`) marks its thread's open blocks, and any other code location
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
            excused = self._local.__dict__.get("excused")
            if excused and excused[-1].covers(code.co_filename):
                return None  # its file is in the block's reads (`keyed_user_code`)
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


class _Excused:
    """A `keyed_user_code` block's project root and the files it has found under it (memoised: a test over 100,000
    configurations starts its functions millions of times)."""

    def __init__(self, root):
        self.root = os.path.realpath(root)
        self._seen: dict = {}
        self.ran: set = set()  # the files under the root whose code started in the block

    def covers(self, filename: str, ran: bool = True) -> bool:
        got = self._seen.get(filename)
        if got is None:
            real = os.path.realpath(filename)
            got = self._seen[filename] = real.startswith(self.root + os.sep)
            if got and ran:
                self.ran.add(real)
        return got


@contextlib.contextmanager
def keyed_user_code(fn):
    """A block in which a check runs user code by design (`mech.every_ok`'s test over every configuration), keyed by
    the project's sources: the user code started inside it whose file lies under the project root of `fn` (the
    function it calls: its module's `__aicad_root__`, else the running load's) does not mark the check's `_Watch`
    (so its result may be stored), and every project source file loaded from under that root, and every file under it
    whose code started in the block, is added to the check's reads (`verdicts._reads`: its stored result replays only while each reads the same). Any other user code
    (a file outside the root, which no read covers) still marks it. Sound as far as user code is a function of its
    module's sources and the project's files read through `read_project_file` (`Part.checks()`' contract: no clock,
    environment or file opened directly). Without a root (a callable with no code, no project) nothing is excused."""
    if not isinstance(fn, types.FunctionType):  # a callable with no code of its own: nothing is excused
        yield
        return
    try:
        root = _reading_root(fn.__globals__, fn.__code__.co_filename)
    except Exception:  # no project found: nothing can be keyed
        root = None
    if root is None:
        yield
        return
    excused = _Excused(str(root))
    stack = _WATCH._local.__dict__.setdefault("excused", [])
    stack.append(excused)
    try:
        yield
    finally:
        stack.pop()
        reads = verdicts._reads.get()
        if reads is not None:
            files = {os.path.realpath(path) for module in list(sys.modules.values())
                     for path in (vars(module).get("__file__") if isinstance(module, types.ModuleType) else None,)
                     if path and path.endswith(".py") and excused.covers(path, ran=False)}
            for path in sorted(files | excused.ran):
                try:
                    digest = hashlib.sha256(Path(path).read_bytes()).hexdigest()
                except OSError:
                    digest = None
                reads.append([excused.root, path, digest])


# --- the store -----------------------------------------------------------------------------------------------------


# The declarations of the same checks() a check reads are its type's `Declaration.depends_on`; `_records` adds the
# records build_order prints.
def _records(node, decl: Declaration) -> list:
    """What a check reads beside its own declaration: `build_order` the `step_note`s of the same checks(), which its
    message prints (F1), and what a part of an assembly above holds off its seat (#20); none for any other."""
    from aicad.fab.declare import BuildOrder, StepNote

    if not isinstance(decl, BuildOrder):
        return []
    from aicad.kernel.measure import records_of
    from aicad.kernel.settle import held_outside

    held = [["held", key, [round(x, 9) + 0.0 for row in _matrix(t) for x in row]]
            for key, t in held_outside(node, decl)]
    return [r for r in records_of(node) if isinstance(r, StepNote)] + held


def _belted(part) -> str | None:
    """Why a check of `part` cannot be keyed for a belt: its band is solved by its assembly
    (`kits.mech.kernel.belts.BeltBody.draw`), so a belt's own checks, or those below one, read what its owner decides."""
    while part is not None:
        if optional(type(part), "solved_by_owner"):
            return f"{part.path}'s band is solved by its assembly"
        part = part.__dict__.get("_owner")
    return None


def _operands(node, decl: Declaration) -> list | None:
    """The parts (or part patterns) a narrowed check reads (the module docstring's **Narrowed**): `no_interference`'s
    and `fits`' two; for `gap`, each face end's placed owner (`_face_owner`: a port forwarding a child's face, or a
    face of the checking part's own `Cut`, is that child's) and each datum or frame end's owner (its frame is
    evaluated from its owner's tree). None for any other check, for a datum or frame of the checking part itself
    (offset from a child's face, perhaps: read off a part below it), or an end this cannot place (the wide
    key), nor for a gap at a position."""
    if isinstance(decl, NoInterference):
        return [decl.a, decl.b]
    if isinstance(decl, Fits):
        return [decl.x, decl.inside]
    if not isinstance(decl, Gap) or decl.at is not None:  # what a motion moves is read off its frames
        return None
    out = []
    for end in (decl.a, decl.b):
        plane = isinstance(end, (Datum, DatumRef)) or (isinstance(end, Port) and end.kind in ("datum", "frame"))
        if isinstance(end, Port) and plane:
            owner = end.owner
        elif plane:
            owner = (end.datum if isinstance(end, DatumRef) else end).__dict__.get("_owner")
        else:
            owner = _face_owner(node, end)
        if not isinstance(owner, Part) or (plane and owner is node.part):
            return None
        out.append(owner)
    return out


def _face_owner(node, end) -> "Part | None":
    """The part whose placed body holds a gap's face end (`kernel.measure._gap_faces` reads the faces of its ref,
    found by `Built._find_owner`), or None when it cannot be told. A port's must be at or below the port's owner, so
    the operand's path holds that port (and the ports it is exported through)."""
    ref = end.ref if isinstance(end, Port) else end
    if not isinstance(ref, Ref) or not isinstance(getattr(ref, "node", None), Node):
        return None
    try:
        found = node._find_owner(ref)
    except Exception:  # builtin-ok: an end this cannot place keeps the wide key
        return None
    if found is None:
        return None
    chain = _chain(found.part)
    if not any(p is node.part for p in chain):
        return None
    if isinstance(end, Port) and not any(p is end.owner for p in chain):
        return None
    return found.part


def _below(node, part) -> list | None:
    """The placed nodes from `node` (left out) down to `part`'s, by name, or None when `part` is not below it."""
    chain = []
    p = part
    while p is not None and p is not node.part:
        chain.append(p)
        p = p.__dict__.get("_owner")
    if p is None:
        return None
    out, built = [], node
    for q in reversed(chain):
        built = built.children.get(q.__dict__.get("_name"))
        if built is None or built.part is not q:
            return None
        out.append(built)
    return out


def _solved_elsewhere(built) -> str | None:
    """Why a node in a narrowed check's operand reads parts outside it, or None: a cable's or a belt's body is solved
    by its assembly (`solved_by_owner`), and any flexible body is re-solved with them (`aicad.flexible`: a drag
    chain's envelope from its tray and cables); the check keeps the wide key."""
    stack = [built]
    while stack:
        b = stack.pop()
        if getattr(type(b.part), "solved_by_owner", False) or flexible.of(b.part) is not None:
            return f"{b.part.path} is solved with parts outside it"
        stack.extend(b.children.values())
    return None


class _Asked(typing.NamedTuple):
    """What a form key was asked for: the declaration, its key without a form, the form, where the checking part
    stands, and the source lines the key leaves out (`CheckStore._base_key`)."""

    decl: Declaration
    base: str
    form: object
    stands: list | None
    lines: list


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
    `uncached` the checks measured but not stored, with why, and `unkeyed` those measured that are never keyed (a
    plain check, an analysis kit's declarations): with `uncached`, what a build measured beside its misses."""

    def __init__(self, cache, profile: Profile, tree=None):
        self.cache = cache
        self.tree = tree  # the build's root (a `Built`), which `_above` looks up a node's owners in
        self.ids = _Identities(cache, profile)
        self.hits: list[str] = []
        self.misses: list[str] = []
        self.uncached: list[tuple[str, str]] = []
        self.unkeyed: list[str] = []
        self._noted: set[str] = set()  # the labels `key` added to `uncached` (`record` leaves them out of `unkeyed`)
        self._kits = outside()
        kits = kit_sources()  # None: a kit's source cannot be keyed, so nothing its code may have measured is stored
        self.code = None if kits is None else [FORMAT, verdicts.CHECK_FORMAT, _versions(), kits, str(_PACKAGE)]
        self._base = None if kits is None else [*self.code, check_dump(profile, materials=False)]
        # the facet store's (`analysis.kernel.stored.facet_store_for`): the kits' material properties too, which the
        # analyses read
        self.profile_props = profile.material_props
        self.facet_base = None if kits is None else [*self._base, ["material_props",
                                                                   _canonical(profile.material_props)]]
        # check levels: each declaration's key without its form, `(node, decl, declared, *_base_key)` by their
        # ids (the objects kept, so no id is reused while the run lasts), and what each form key is
        self._bases: dict[tuple[int, int, int], tuple] = {}
        self._forms: dict[str, _Asked] = {}
        self._label_forms: dict[str, str] = {}  # each check's form as `key` was last asked it (`record`)
        # the last-result index (`aicad.check_index`): the root it keys under, and the forms measured this run
        self.root = None if tree is None else check_index.root_of(tree.part)
        self.measured: list[tuple] = []

    def same_kits(self) -> bool:
        """Whether the kits loaded are those `code` holds: a result a later one may have made is not stored."""
        return outside() == self._kits

    def key(self, node, decl: Declaration, declared: list, form=None, *, note: bool = True) -> str | None:
        """The key of `decl`'s result at `form` (a check level; None: the form the current run measures it at,
        `CheckRun.form_of`), declared in `node.part.checks()` beside `declared`; None (measured, not stored) when it
        cannot be keyed, why added to `uncached` unless `note` is False (a form this run does not measure). Never
        raises: like the build cache, a fault of its own is a miss."""
        if form is None:
            form = _run_form(decl)
        memo = (id(node), id(decl), id(declared))
        got = self._bases.get(memo)
        if got is None or got[0] is not node or got[1] is not decl or got[2] is not declared:
            got = (node, decl, declared, *self._base_key(node, decl, declared))
            self._bases[memo] = got
        *_, base, why, lines = got
        if base is None and why is None:  # never keyed (a plain check, an analysis's): nothing to note
            return None
        label = label_of(node, decl)
        if note:
            self._label_forms[label] = str(form)
        if base is None:
            if note:
                self.uncached.append((label, why))
                self._noted.add(label)
            return None
        key = _form_key(base, form)
        self._forms[key] = _Asked(decl, base, form, _matrix(node.placement), lines)
        return key

    def _base_key(self, node, decl: Declaration, declared: list) -> tuple[str | None, str | None, list]:
        """`(key without its form, None, the source lines it leaves out)`, or `(None, why, [])` (`why` None: never
        keyed, nothing to say). The lines are lists, one for each thing keyed (`aicad.source_lines`)."""
        if isinstance(decl, (Check, Refused)) or not decl.keyed:
            # an analysis kit's declarations (`keyed = False`) read records and circuits of the whole model, which
            # this key does not see; their solve replays from the facet store (`aicad.analysis.store`), so they
            # re-measure fast
            return None, None, []
        if self._base is None:
            return None, "a kit's source changed since it was loaded, or imports dynamically", []
        for facet, part in read_through(decl.facet_reads()):
            found = solved_near(node.part.path, facet) if part is None else covering(part.path, facet)
            if found is not None and (part is None or solved_scope(part, facet) is not None):
                # P4: a facet an analysis over parts outside this subtree solves in this run
                said = found[1].function or found[1].label
                return None, f"it reads a {facet} {said} on {found[0].part.path} solves in this run", []
        try:
            return self._key(node, decl, declared)
        except Exception as err:  # builtin-ok: the check is measured, as without a cache
            return None, f"its key failed: {type(err).__name__}: {err}", []

    def _key(self, node, decl: Declaration, declared: list) -> tuple[str | None, str | None, list]:
        why = _belted(node.part)
        subtree = self.ids.subtree(node) if why is None else why
        if isinstance(subtree, str):
            why = subtree
        if why is not None:
            return None, why, []
        part = node.part
        try:
            ctx = _Context(part)
            made = [source_of(part), part.__dict__.get("_call_source"), part.__dict__.get("_recorded_at")]
            reads, lines = self._narrowed(node, decl) or (subtree.digest, subtree.lines)
            stands = [[[n, _canon(part.__dict__.get(n), _Context(part))] for n in _RELATION],
                      _placement(node.placement)] if decl.reads_world else None
            material = [*self._base, part.path, [m is None for m in made], stands, reads,
                        _canon(decl, ctx), [_canon(d, ctx) for d in decl.depends_on(declared)]]
            if decl.material_reads:  # the analysis kits' material properties it reads (`check_dump` leaves them out)
                material.append(["materials", sorted([m, k, _canonical(v)] for m, props in
                                                     self.profile_props.items() for k, v in props.items()
                                                     if k in decl.material_reads)])
            records = _records(node, decl)
            if records:  # F1: build_order's step notes (no other check reads a record: their keys are unchanged)
                material.append([_canon(r, ctx) for r in records])
            reach = max(subtree.reach, ctx.reach)
            above = ()
            if reach > 0:
                up, owner = self._above(node, reach)
                material.append(["above", up, owner.digest])
                above = owner.lines
            material.append(source_lines.pattern(ctx.lines))
            return _digest(["check", material]), None, [ctx.lines, [m for m in made if m], lines, above]
        except (CheckUnkeyable, RecursionError) as err:
            return None, str(err) if isinstance(err, CheckUnkeyable) else "it is nested too deeply to key", []

    def _above(self, node, reach: int) -> tuple[int, _Subtree]:
        """What a check of `node` reads above it, when its tree or its declaration names a part `reach` owners up:
        `(k, subtree)`, that of its nearest owner, `k` up, that nothing named from inside is outside of."""
        line = _line(self.tree, node)
        if line is None:
            raise CheckUnkeyable("it names a part outside the tree being checked")
        up = 0
        while reach > 0:
            up += reach
            subtree = self.ids.subtree(line[up])
            if isinstance(subtree, str):
                raise CheckUnkeyable(subtree)
            reach = subtree.reach
        return up, subtree

    def heavier(self, key: str) -> list[str]:
        """The keys of the same check at its forms heavier than `key`'s, lightest first (`load`'s stand-ins)."""
        got = self._forms.get(key)
        if got is None:
            return []
        return [_form_key(got.base, f) for f in forms(got.decl) if f > got.form]

    def _narrowed(self, node, decl: Declaration) -> tuple[list, list] | None:
        """A narrowed check's reads in place of `node`'s subtree digest (the module docstring's **Narrowed**), with the
        source lines they leave out, or None
        for the wide key: a check that is not narrowed, an operand this cannot place below `node`, or one that reads
        parts outside itself."""
        operands = _operands(node, decl)
        if operands is None:
            return None
        own = self.ids.node(node)
        if isinstance(own, str) or own.reach > 0:
            return None
        out, lines = ["narrowed", own.form], [*own.lines]
        for operand in operands:
            if operand is node.part:  # the checking part itself: its own body, in its identity
                out.append(["self"])
                continue
            owner = operand.__dict__.get("_owner")
            if not isinstance(owner, Part):
                return None
            path = _below(node, owner) if owner is not node.part else []
            if path is None:
                return None
            holder = path[-1] if path else node
            if isinstance(operand, PartPattern):
                units = [holder.children.get(i.__dict__.get("_name")) for i in operand.instances]
                if any(u is None or u.part is not i for u, i in zip(units, operand.instances)):
                    return None
            else:
                unit = holder.children.get(operand.__dict__.get("_name"))
                if unit is None or unit.part is not operand:
                    return None
                units = [unit]
            between = []
            for b in path:  # the parts it is exported through (`kernel.units.resolve` reads their ports)
                identity, relation = self.ids.node(b), self.ids.relation(b)
                if isinstance(identity, str) or isinstance(relation, str) or identity.reach > 0 or \
                        relation.reach > 1:
                    return None
                between.append([identity.form, relation.form, _placement(b.within)])
                lines += (*identity.lines, *relation.lines)
            placed = []
            for u in units:
                sub, relation = self.ids.subtree(u), self.ids.relation(u)
                if isinstance(sub, str) or isinstance(relation, str) or sub.reach > 0 or relation.reach > 1:
                    return None
                if _solved_elsewhere(u) is not None:
                    return None
                placed.append([relation.form, _placement(u.within), sub.digest])
                lines += (*relation.lines, *sub.lines)
            out.append(["operand", between, placed])
        if isinstance(decl, Fits):
            joints, met = self._joints(node)
            out.append(joints)
            lines += met
        return [*out, source_lines.pattern(lines)], lines

    def _joints(self, node) -> tuple[list, list]:
        """Every joint in `node`'s subtree, with the ports it joins by content: `fits` leaves out the faces `x` is
        jointed to, found among them all (`kernel.measure._jointed_faces`)."""
        from aicad.kernel.mass import nodes

        ctx, out = _Context(node.part), []
        for built in nodes(node):
            joints = built.part.__dict__.get("_joints") or ()
            if joints:
                ports = [[_canon(p, ctx), _port(p, ctx)] for j in joints for p in (j.anchor, j.moving)
                         if isinstance(p, Port)]
                out.append([_canon(built.part, ctx), _canon(list(joints), ctx), ports])
        if ctx.reach > 0:
            raise CheckUnkeyable("a joint names a part outside the checking part's tree")
        return ["joints", out], ctx.lines

    def load(self, key: str, label: str) -> CheckResult | None:
        """The stored result under `key`, with the project files it read added to the build's (`verdicts._reads`),
        or None. On a miss, the same check's result at a heavier form stands in (check levels: it is finer), the
        lightest held first; its `level` says the form it was measured at."""
        entry, asked = None, self._forms[key]
        for k in (key, *self.heavier(key)):
            data = self.cache.get(k)
            data = source_lines.laid(data, asked.lines) if data is not None else None
            entry = verdicts.load_check(data, asked.stands) if data is not None else None
            if entry is not None:
                break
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
        return self.record(key, label, result, reads, clean)

    def record(self, key: str | None, label: str, result: CheckResult, reads: list, clean: bool) -> CheckResult:
        """`result`, measured with `reads` (`clean`: no user code ran inside it), stored under `key` as `measure`
        stores it: in this process, or by a check worker (`kernel.check_pool`), whose reads the caller adds to the
        build's. Each is noted for the last-result index (`measured`, `aicad.check_index`), keyed or not."""
        path, _, name = label.partition(": ")
        self.measured.append((path, name, self._label_forms.get(label, str(result.level or "fast")), key,
                              result.status, result.seconds))
        if key is None:
            if label not in self._noted:  # never keyed: measured every build all the same
                self.unkeyed.append(label)
            return result
        keyed = self.same_kits()
        asked = self._forms[key]
        data = verdicts.dump_check(result, reads, asked.stands) if clean and keyed else None
        exact = data is not None
        data = source_lines.lifted(data, asked.lines) if exact else None
        if data is None:
            self.uncached.append((label, "its measurement broke" if result.broke else
                                  "a kit its key lacks loaded" if not keyed else
                                  "it names a source line its key does not hold" if exact else
                                  "its result has no exact JSON form" if clean else
                                  "user code ran while it measured"))
            return result
        self.cache.put(key, data)
        self.misses.append(label)
        return result


    def write_index(self) -> None:
        """The forms this run measured, laid over the project's last-result index (`aicad.check_index`)."""
        if self.root is not None and self.measured:
            check_index.write(check_index.index_path(self.cache), self.root, self.measured)


def _form_key(base: str, form) -> str:
    """A check's key at `form`: its form-free key and the form (check levels: each form's result is kept apart)."""
    return hashlib.sha256(f"{base}:{form}".encode()).hexdigest()


def _run_form(decl: Declaration):
    """The form the current run measures `decl` at (`CheckRun.form_of`); outside a run, its form at fast, else its
    lightest."""
    from aicad.check_run import current

    run = current()
    if run is not None:
        return run.form_of(decl)
    return form_at(decl, DEFAULT) or lowest(decl)


__all__ = ["CheckStore", "FORMAT", "CheckUnkeyable", "label_of"]

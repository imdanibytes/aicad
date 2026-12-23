"""The plain helpers `aicad.core.part` builds on: what is read off a Part subclass (annotations, source lines,
held nodes, side actions), the allow flags, load words and naming. Split out of `aicad.core.part`, which re-exports
these names.

Pure Python: never imports OCP or `aicad.kernel`."""
import dataclasses
import inspect
import re
import sys
import types
from dataclasses import dataclass
from typing import TYPE_CHECKING

from aicad.core.directions import DIRECTIONS, direction, direction_name
from aicad.core.graph import Feature, FeatureInstance, ModelError, Ref
from aicad.core.options import Count, Flag
from aicad.core.units import QUANTITY_PARAMS, Quantity, value_text

if TYPE_CHECKING:
    from aicad.cards import Spec
    from aicad.core.part import Part, Port


# How a joint message names a kind of joint end (spec §3.6).
_KIND_NOUN = {"pattern": "a hole pattern", "face": "a face", "datum": "a datum", "frame": "a frame",
              "part": "a part port", "motion": "a motion port"}


def build_name(part: "Part") -> str:
    """`Head.build()`: where `part`'s exports are added, the build() of the first class in its MRO that defines one
    (a subclass that only sets what its base builds, examples/plotter's PenAxis, has none of its own:
    BeltAxis.build())."""
    owner = next((c for c in type(part).__mro__ if "build" in vars(c)), type(part))
    return f"{owner.__name__}.build()"


def export_hint(missing: list) -> str:
    """`export_gap`'s calls in words: `add self.port("pen", self.pen) in Head.build(), and self.port("pen",
    self.head.pen) in Gantry.build()` (`build_name`); empty when nothing is missing."""
    if not missing:
        return ""
    return "add " + ", and ".join(f"{call} in {build_name(level)}" for level, call in missing)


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
class Facing:
    """`part.facing("+z", at=None)` (step-by-step spec §2 A): `part`'s outer planar face whose outward normal is
    `direction` in its own axes, the outermost along it (under the point `at`, an `xyz`, when given); resolved on
    the evaluated body (`kernel.facing`)."""

    part: "Part"
    direction: tuple[float, float, float]
    at: object = None
    source: str | None = dataclasses.field(default=None, compare=False)

    def __str__(self) -> str:
        at = "" if self.at is None else f", at={self.at}"
        return f'facing("{direction_name(self.direction)}"{at})'


def _snake(name: str) -> str:
    return re.sub(r"(?<!^)(?=[A-Z])", "_", name).lower()


_MARKERS = {**{m.__name__: m for m in QUANTITY_PARAMS}, Count.name: Count, Flag.name: Flag}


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

    Each string is evaluated on its own, so one that fails costs only itself.
    On Python 3.14+ annotations are also lazy, and reading one that names
    nothing raises in the default VALUE format, so they are read in
    `annotationlib`'s FORWARDREF format (a `ForwardRef` for such a name)."""
    if sys.version_info >= (3, 14):
        import annotationlib

        raw = annotationlib.get_annotations(cls, format=annotationlib.Format.FORWARDREF)
    else:
        raw = inspect.get_annotations(cls)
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


# the class attributes a call may set for its one part (`Board(grain="y")`, `Bracket(colour="red")`), the build cache
# keying it as external state
_FAB_ATTRIBUTES = ("designation", "sku", "own_row", "shop_frame", "bought_source", "not_checked", "colour", "grain")


@dataclass(frozen=True, eq=False)
class Mark:
    """One `machined()` target: `target` (a feature, an instance or a face ref) taken to size in the step `step` by the
    process `by` (None: the shop's), from `allowance` (mm) over it, give or take `varies` (None: the blank's process
    says)."""

    target: object
    by: str | None
    step: str
    allowance: float | None
    varies: float | None
    source: str | None


@dataclass(frozen=True, eq=False)
class Action:
    """A side action or lifter of a moulded part's mould (`Part.slide`, `Part.lifter`): `kind` "slide" or "lifter",
    the `target` it forms, its `name`, its `toward` (a unit vector in the part's axes), a slide's `way` out (its
    `toward`; a lifter's is read off its mould: `aicad.kits.formed.mould.lifter_way`) and a lifter's `angle` (deg)."""

    kind: str
    target: object
    name: str
    source: str | None
    way: tuple | None
    toward: tuple
    angle: float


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


@dataclass(frozen=True, eq=False)
class Follows:
    """One `follows(spec, **roles)`: the spec and what each of its roles is bound to (in the card's
    order), and the line of the call."""

    spec: "Spec"
    roles: dict[str, object]
    source: str | None = None


@dataclass(frozen=True, eq=False)
class ScopedAllow:
    """One `allow(code, reason, on=on, with_=with_)` and its line: `on` the targets it covers (a tuple, one or more),
    `with_` the other side of a two-sided finding (a tuple, empty when not given)."""

    code: str
    reason: str
    on: tuple
    with_: tuple = ()
    source: str | None = None

    @property
    def text(self) -> str:
        """The allow's targets as written: `fins.base`, `[fins.a, fins.b]`, `fins.bosses, with_=fins.jacket` (what
        follows `on=` in a message)."""
        text = targets_text(self.on)
        return f"{text}, with_={targets_text(self.with_)}" if self.with_ else text

    def same(self, code: str, on: tuple, with_: tuple) -> bool:
        """Whether this allow is `allow(code, on=on, with_=with_)` again: the same code and the same targets on each
        side, in any order (`same_targets`)."""
        return self.code == code and same_targets(self.on, on) and same_targets(self.with_, with_)


def same_target(a: object, b: object) -> bool:
    """Whether two `allow(on=)` targets name the same thing: the same
    object, equal instances, or face refs with equal tags."""
    if a is b or (isinstance(a, FeatureInstance) and a == b):
        return True
    return isinstance(a, Ref) and isinstance(b, Ref) and a.tag == b.tag


def same_targets(a: tuple, b: tuple) -> bool:
    """Whether two lists of `allow(on=)` targets name the same things, as sets (`same_target`): order and repeats
    aside."""
    return (all(any(same_target(x, y) for y in b) for x in a)
            and all(any(same_target(x, y) for x in a) for y in b))


def targets_text(targets: tuple) -> str:
    """One target as its path, several as `[a, b]`."""
    if len(targets) == 1:
        return _allow_text(targets[0])
    return f"[{', '.join(_allow_text(t) for t in targets)}]"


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


def _allow_text(on: object) -> str:
    """How a message names an `allow(on=)` target: its path."""
    return str(on)


# `port(load=)`'s spellings beyond the six axis directions.
LOAD_WORDS = {"down": "-z", "up": "+z"}


def _load(value: object, kind: str, path: str, source: str | None) -> tuple[float, float, float]:
    """`port(load=value)` as a unit vector: an axis direction, `"down"`
    (`"-z"`), `"up"` (`"+z"`) or a non-zero `(x, y, z)`, normalised; a
    hole-pattern port takes none. `bad-port` otherwise."""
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


def _method_of(cls: type, name: str) -> type | None:
    """The class below aicad's own bases (`Part`, `Assembly` and `aicad.core`) that defines `name` as a method or
    property, or None: a port of that name could never be read, the class attribute shadowing it."""
    for klass in cls.__mro__:
        if klass.__module__.startswith("aicad.core") or klass is object:
            return None
        if isinstance(vars(klass).get(name), (types.FunctionType, property, classmethod, staticmethod)):
            return klass
    return None


def _origin_port(child: "Part") -> "Port | None":
    """The port `child` declared on its own origin (`self.port("origin",
    self.origin)`, spec §3.2), or None: a parent reaches a child's origin
    only through it."""
    origin = child.__dict__.get("_origin")
    if origin is None:
        return None
    return next((p for p in child.ports.values() if p.via is None and p.ref is origin), None)


# The `deprecated` message of `mate()` (spec §3.7).
MATE_DEPRECATED = "mate() is deprecated: use joint(), which means the same (mate() is removed in M3)"


# The tail of every `deprecated` message for a `Part` with child parts.
_PART_CHILDREN_REMOVED = "(a Part with child parts is an error from M3)"


class NodeList(list):
    """The list `self.studs = [...]` left at `self.studs` (step-by-step spec §2 C): the parts and kit calls it
    registered, as `studs[0]` ..., in order."""


def _is_kit_joint(value: object) -> bool:
    """A kit call's result (`aicad.kits.KitJoint`, which sets the marker:
    `aicad.kits` imports this module)."""
    return getattr(type(value), "_aicad_kit_joint", False) is True


def makes_body(node: object) -> bool:
    """Whether `node` is a feature that makes or changes a body (spec §3.1), which an `Assembly` refuses: every
    feature, a kit's too, but the ones an assembly records itself (a datum, a cut between children, a meeting)."""
    return isinstance(node, Feature) and node._makes_body

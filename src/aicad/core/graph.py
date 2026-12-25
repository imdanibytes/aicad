"""Feature-graph nodes and lazy references. Pure Python: nothing here
touches geometry. A reference names *which* faces (feature + role + source);
the kernel resolves it to actual faces during evaluation."""
import dataclasses
import functools
import sys
from dataclasses import dataclass

from aicad.core.pattern import PatternMixin
from aicad.core.units import value_text
from aicad.errors import AicadError, UnknownRoleError, call_args_message, caller_source
from aicad.measure_parse import PROPERTIES, SOFT_PROPERTIES
from aicad.refs.tags import Tag, between
from aicad.run_context import features_made as _made


class ModelError(AicadError):
    code = "model-error"


def note_made(node: object) -> None:
    """Remember `node` as made by the `build()` now running, if any."""
    made = _made.get()
    if made is not None:
        made.append(node)


_init_depth: dict[int, int] = {}


def _noting_made(init):
    """Wrap a node class's `__init__` so the node joins the build's `_made`
    list only once its outermost constructor has returned: a constructor
    that raised (and was caught inside `build()`) made nothing to report."""
    if getattr(init, "_noting_made", False):
        return init

    @functools.wraps(init)
    def wrapper(self, *args, **kwargs):
        key = id(self)
        _init_depth[key] = _init_depth.get(key, 0) + 1
        try:
            try:
                init(self, *args, **kwargs)
            except TypeError as err:  # Python refused the call's arguments: the model's mistake, said as one
                said = call_args_message(err, type(self))
                if said is None:
                    raise
                raise ModelError(said, code="bad-call-args", source=caller_source()) from None
        except BaseException:
            _init_depth[key] -= 1
            if _init_depth[key] == 0:
                del _init_depth[key]
            raise
        _init_depth[key] -= 1
        if _init_depth[key] == 0:
            del _init_depth[key]
            note_made(self)

    wrapper._noting_made = True
    return wrapper


class EncapsulationError(ModelError):
    code = "encapsulation"


class ReservedNameError(AicadError, AttributeError):
    """An attribute that aicad itself defines on every node (`name`, `owner`,
    `path`, and a Part's `features`, `children`, ...) was assigned, or
    declared as a param or class attribute. Also an `AttributeError`, as
    assigning a read-only property is in plain Python."""

    code = "reserved-name"


_WHY = {
    "name": ("it is the node's own name", "label"),
    "owner": ("it is the part the node belongs to", "holder"),
    "path": ("it is the node's dotted path", "route"),
    "origin": ("it is every node's own origin datum", "base"),
}

# The names `measure` reads as a property at the end of a path
# (`enclosure.lid.volume`): a part, feature or port may not take one, or
# its path would read as a measurement. A param or a plain attribute may.
# A soft property (L1: `axis`) is tried as a path first, so a name may take it.
MEASURE_NAMES = frozenset(PROPERTIES) - frozenset(SOFT_PROPERTIES)
for _name in MEASURE_NAMES:
    _WHY[_name] = (f"measure reads it as a property, as in part.{_name}", f"my_{_name}")

# A part's manufacturing process, material and (L1) print direction
# (`aicad.process`): string or tuple class attributes only, so no feature,
# child, port or param may take them. (Not in `_reserved`, which would
# refuse the class attribute itself.)
PART_ATTRIBUTES = frozenset({"process", "material", "print_direction", "service_temp", "traits"})
_WHY["process"] = ("it is the part's manufacturing process: set it as a string class attribute, "
                   'e.g. process = "fdm"', "my_process")
_WHY["material"] = ("it is the part's material: set it as a string class attribute, e.g. material = \"pla\"",
                    "my_material")
_WHY["print_direction"] = ("it is the part's print direction: set it as a class attribute, "
                           "e.g. print_direction = (0, 0, -1)", "my_print_direction")
_WHY["traits"] = ("it is what the part is to the engineering checks (aicad help traits): set it as a class "
                  'attribute, e.g. traits = frozenset({"carriage"})', "my_traits")
_WHY["service_temp"] = ("it is the part's temperature in use (E1): set it as a class attribute in °C, "
                        "e.g. service_temp = 50", "my_service_temp")

# The methods that place a part (spec §3.3): `self.child.at(...)` must
# always mean the method, so no feature, child, port, param or attribute of
# a part may take these names. `kind` (a read-only property, "part" or
# "assembly") is reserved as any property is.
PLACEMENT_NAMES = frozenset({"at", "on", "at_each"})
_WHY["at"] = ("it places a part: .at(x, y, z)", "at_pos")
_WHY["on"] = ("it places a part: .on(ref)", "on_ref")
_WHY["at_each"] = ("it places copies of a part: .at_each(poses)", "at_each_pose")
_WHY["kind"] = ("it is the node's kind, \"part\" or \"assembly\"", "variant")
# A part's own methods, which aicad calls (`params()`, `port()`, `build()`,
# ...): `self.params = ...` would shadow one and crash the build with a bare
# TypeError (M2d Task 8 fix round 1), so no feature, child, attribute or
# param may take them. A subclass still overrides `build`, `checks` and `drawing` (M9b).
PART_METHODS = frozenset({"add", "allow", "build", "checks", "drawing", "facing", "follows", "inputs_changed", "params", "port",
                          "probes", "record", "recorded_under", "sims"})
for _name in PART_METHODS:
    _WHY[_name] = (f"it is a method of every part, {_name}(), which aicad calls", f"my_{_name}")
# `Assembly.cuts` (spec M2d §1) lists the assembly's `Cut`s; a `Part` may
# still name a feature `cuts`.
_WHY["cuts"] = ("it lists an assembly's Cut nodes, as in box.cuts", "my_cuts")
# `Assembly.meetings` (spec M2d §2) lists the assembly's meetings.
_WHY["meetings"] = ("it lists an assembly's meetings, as in box.meetings", "my_meetings")


def reserved_name_error(path: str, name: str, source: str | None) -> ReservedNameError:
    why, alternative = _WHY.get(name, ("it is a read-only property of every part", f"my_{name}"))
    return ReservedNameError(
        f"'{name}' is reserved by aicad ({why}); use a different attribute, e.g. '{alternative}'",
        path=path, source=source,
    )


def _reserved_names(cls: type) -> frozenset[str]:
    """The public read-only properties `cls` inherits or defines."""
    return frozenset(
        n for klass in cls.__mro__ for n, v in vars(klass).items() if isinstance(v, property) and not n.startswith("_")
    )


class Node:
    """Anything that gets a name by assignment to `self.<name>` in a Part.
    Identity (not name) is what tags point at; the path is for display.

    Its public read-only properties (`owner`, `name`, `path`, and those a
    subclass adds) are reserved: assigning one, or shadowing one with a
    class attribute, raises `reserved-name`."""

    _name: str | None = None
    _owner: "Node | None" = None
    _source: str | None = None  # "file.py:LINE" where the user created it
    _reserved: frozenset[str] = frozenset()
    named_by_path = True  # a message shows it by its path (`units.value_text`)

    def __init_subclass__(cls, **kwargs):
        super().__init_subclass__(**kwargs)
        if "__init__" in vars(cls):
            cls.__init__ = _noting_made(vars(cls)["__init__"])
        cls._reserved = _reserved_names(cls)
        for name in sorted(cls._reserved):
            if name in vars(cls) and not isinstance(vars(cls)[name], property):
                raise reserved_name_error(cls.__name__, name, _definition_source(cls))

    def __init__(self):
        self._source = caller_source()

    @property
    def owner(self) -> "Node | None":
        """The part this node is assigned to (`self.<name> = ...`), or None."""
        return self._owner

    @property
    def name(self) -> str | None:
        """The attribute name it was assigned under, or None."""
        return self._name

    @property
    def path(self) -> str:
        if self._owner is None:
            return self._name or f"<unassigned {type(self).__name__}>"
        return f"{self._owner.path}.{self._name}"

    def __str__(self) -> str:
        return self.path


Node._reserved = _reserved_names(Node)


def _definition_source(cls: type) -> str | None:
    """`file.py:LINE` of `cls`'s `class` statement, if known."""
    line = vars(cls).get("__firstlineno__")
    module = sys.modules.get(cls.__module__)
    file = getattr(module, "__file__", None)
    return f"{file}:{line}" if file and line else caller_source()


@dataclass(frozen=True, eq=False)
class Ref:
    """A lazy reference to faces: `self.base.top`, `self.shell.inner(ref)`,
    `self.pocket.side["+u"]` (`key`: a sketch edge's key) and, for a
    pattern instance, `index`. A ref with `key` or `index` left None names
    every key or instance (`Tag.matches`)."""

    named_by_path = True  # a message shows it by its path (`units.value_text`)
    node: Node
    role: str
    source: "Ref | tuple[Ref, Ref] | None" = None
    key: str | int | None = None
    index: int | None = None

    @property
    def tag(self) -> Tag:
        if self.source is None:
            source = None
        elif isinstance(self.source, tuple):
            source = between(self.source[0].tag, self.source[1].tag)
        else:
            source = self.source.tag
        return Tag(self.node, self.role, source, key=self.key, index=self.index)

    def refs(self) -> list["Ref"]:
        """This ref plus every ref it is derived from."""
        sources = self.source if isinstance(self.source, tuple) else (self.source,) if self.source else ()
        return [self, *(r for s in sources for r in s.refs())]

    def __str__(self) -> str:
        return str(self.tag)
    def __repr__(self) -> str:  # a message quotes what it was given: a face by its name
        return str(self)


@dataclass(frozen=True, eq=False, repr=False)
class SideRef(Ref):
    """An operation's `side`: every side face, and subscriptable by a
    sketch edge key, `feature.side["+u"]` (a `Ref` with that `key`). The
    feature (`node`) checks the key: `node._side(key, index)`."""

    def __getitem__(self, key) -> Ref:
        return self.node._side(key, self.index)


@dataclass(frozen=True, eq=False, repr=False)
class WholeRef(Ref):
    """Every face a feature has on the body where the ref is used (`Fillet(r, edges_of=self.body)`), whatever their
    roles: `role` is `*`, which no face carries, so it is read by its `node` (`kernel.feature_apply._face`)."""

    role: str = "*"

    def __str__(self) -> str:
        return str(self.node)


@dataclass(frozen=True, eq=False, repr=False)
class PieceRef(Ref):
    """A `Split`'s `below` or `above` (spec §3.4): every piece on that side
    of the plane (the plain tag), and callable with a face ref for the
    pieces of that face, `split.below(ref)` (`Ref(split, "below", ref)`,
    whose tag's source is `ref.tag`; a set ref or a pattern's set role
    names the pieces of every face it names, `Tag.matches`)."""

    def __call__(self, ref: Ref) -> Ref:
        if not isinstance(ref, Ref):
            raise ModelError(
                f"{self.role}(ref) takes a face reference like self.base.side[\"+u\"], got {_shown_value(ref)}",
                path=f"{self.node.path}.{self.role}", code="bad-feature-args", source=caller_source(),
            )
        return Ref(self.node, self.role, ref, index=self.index)


def _shown_value(value: object) -> str:
    return f"a {type(value).__name__}" if isinstance(value, Node) else value_text(value)


@dataclass(frozen=True, eq=False, repr=False)
class SelectorRef(Ref):
    """A scoped world selector, `feat.face("-z")` (spec §3.4, §5.2): the
    one face role of `node` (of instance `index`, or of every instance of a
    pattern) whose nominal normal is closest to `direction`, in the part's
    own axes as modelled, within 45deg. It is resolved where it is used,
    against the owning part's local body (`kernel.evaluate.concrete_ref`),
    and is then an ordinary role `Ref`. `text` is how the direction reads
    (`"-z"`, or the rounded unit tuple); `role` is `face(<text>)`, which no
    face carries, so an unresolved selector can never match a face.
    `whole` is the set selector (`standoffs.face(+z)`) an instance
    selector was expanded from by `.on(pattern)`, whose one role every
    instance shares."""

    direction: tuple[float, float, float] = (0.0, 0.0, 1.0)
    text: str = "+z"
    whole: "SelectorRef | None" = None

    def __str__(self) -> str:
        feature = str(self.node) if self.index is None else f"{self.node}[{self.index}]"
        return f"{feature}.face({self.text})"


def _selector(feature: "Feature", direction: object, index: int | None) -> SelectorRef:
    from aicad.core.directions import DIRECTIONS, direction as unit, direction_name  # directions imports graph

    try:
        v = unit(direction, "face() direction", caller_source())
    except ModelError as err:
        err.path = feature.path
        raise
    text = direction if isinstance(direction, str) and direction in DIRECTIONS else direction_name(v)
    return SelectorRef(feature, f"face({text})", index=index, direction=v, text=text)


def _paired(names: list[str]) -> list[str]:
    """`names` with each `x[+k]` directly followed by `x[-k]` written once
    as `x[±k]`: `side[+u], side[-u]` reads `side[±u]`."""
    out, i = [], 0
    while i < len(names):
        name, after = names[i], names[i + 1] if i + 1 < len(names) else None
        head, bracket, key = name.partition("[+")
        if bracket and after == f"{head}[-{key}":
            out.append(f"{head}[±{key}")
            i += 2
            continue
        out.append(name)
        i += 1
    return out


def role_listing(feature: "Feature") -> str:
    """The roles an unknown-role message and `inspect` list (spec §3.4):
    the names the class declares (`ROLES`: a Box's or Cylinder's aliases,
    the vocabulary 1d code writes), then, after `also`, every other name its
    roles answer to (`role_names()`: canonical, keyed sides spelled out,
    `+k`/`-k` pairs as `±k`). `top, bottom, front, back, left, right; also
    start, end, side[±u], side[±v]`; `none` for a feature with no roles."""
    declared = feature.declared_roles()
    also = [name for name in feature.role_names() if name not in declared]
    text = ", ".join(declared) or "none"
    return f"{text}; also {', '.join(_paired(also))}" if also else text


class Feature(Node, PatternMixin):
    """A step in a part's feature timeline. Subclasses list their face roles
    in ROLES; `feature.<role>` returns a Ref.

    A feature placed `.at_each(poses)` or `.on(pattern)` (a `Holes`
    `.through()` several faces) is a pattern (spec §3.5): one node with
    `count` instances, `feature[i]` one of them (a `FeatureInstance`),
    `feature[a:b]` a list, and `feature.<role>` the set over every
    instance. `pattern_count` is None for a feature that is not a pattern
    (its `count` is 1)."""

    _subject_below = True  # `Diagnostic.subject` names it below its part (`bosses`), as after `self.`
    _makes_body = True  # it makes or changes its part's body, so an `Assembly` refuses it (`part_class.makes_body`)

    _apart: bool = False  # it starts a body of its own (`apart()`, `aicad.core.multibody`)
    _within: "Feature | None" = None  # a feature of the body it acts on (`within()`)

    ROLES: tuple[str, ...] = ()
    # A kit's feature: the kernel function that applies it, `"module:function"`, called as `(feature, body, datums,
    # roles, drilled)` and giving the new body (`aicad.kernel.feature_apply`, whose `local_frame`, `face_set` and
    # `join_solid` it builds with; a frame its checks read back it keeps in `drilled`, by `(feature, a name)`). A
    # subclass is applied as its base (a `Hem` as the `Flange` it is). `DERIVED_ROLES` names the roles whose faces
    # have no nominal frame, `KEEP_ENDS` those whose faces' end edges a coplanar merge keeps.
    applied_by: str | None = None
    # what `aicad inspect` adds for it, `"module:function"` of `(node, feature)`: a dict for the reply, its `lines` the
    # text's; the seconds one takes to build, a guess for a build never timed (`aicad.kernel.part_pool`)
    inspected_by: str | None = None
    build_seconds: float = 0.3
    # Set once the owning part's `record()` completes: from then on the
    # feature graph is fixed, and `.on()`, `.through()` or any attribute
    # assignment raises `frozen-feature`. `Part._reset()` clears it.
    _frozen: bool = False

    def read_profile(self, profile) -> None:
        """Read what the kernel will read of `profile`, and of what the feature's part inherits, when it evaluates
        this feature, beyond what recording it read: the part's cache key holds them (`aicad.cache.profile_reads`).
        Most features' evaluation reads nothing more."""

    def taken(self) -> tuple:
        """The bodies it uses up (`aicad.core.multibody`)."""
        return ()

    def apart(self) -> "Feature":
        """Start a body of its own beside the part's, for later features to work on and a `Combine` to bring in
        (`aicad.core.multibody`): `self.core = Extrude(...).apart()`."""
        self._apart = True
        return self

    def within(self, feature: "Feature") -> "Feature":
        """Act on the body `feature` went into, for a feature that names no face of it."""
        if not isinstance(feature, Feature):
            raise bad_feature_args(f"within() takes a feature of the body to work on, got {value_text(feature)}",
                                   caller_source())
        self._within = feature
        return self

    def _check_mutable(self) -> None:
        if self._frozen:
            raise ModelError(
                f"cannot change after {self._owner.path} was recorded; edit build() instead",
                path=self.path, code="frozen-feature", source=caller_source(),
            )

    def __setattr__(self, name: str, value) -> None:
        if name in self._reserved:
            raise reserved_name_error(self.path, name, caller_source())
        self._check_mutable()
        object.__setattr__(self, name, value)

    def __getattr__(self, name: str) -> Ref:
        if name in type(self).ROLES:
            return Ref(self, name)
        raise UnknownRoleError(
            f"{type(self).__name__} has no face '{name}' (faces: {role_listing(self)})", path=self.path,
            source=caller_source(),
        )

    def inputs(self) -> list[Ref]:
        """Refs this feature consumes; they must belong to the same part."""
        return []

    # --- patterns (spec §3.5) --------------------------------------------------------------------

    @property
    def pattern_count(self) -> int | None:
        """The number of instances of a pattern; None when this feature is
        not one."""
        return None

    @property
    def count(self) -> int:
        """The number of instances: 1 for a feature that is not a pattern."""
        n = self.pattern_count
        return 1 if n is None else n

    def __getitem__(self, index):
        if self.pattern_count is None:
            raise UnknownRoleError(
                f"{self.path} is not a pattern, so it has no [{value_text(index)}]: use its roles directly "
                f"({self.path}.<role>), or place it with .at_each() or .on(<pattern>)",
                source=caller_source(),
            )
        return PatternMixin.__getitem__(self, index)

    def __iter__(self):
        if self.pattern_count is None:
            # iter() and `for` need a TypeError for a non-iterable
            raise TypeError(f"{self.path} is not a pattern; only a pattern's instances can be iterated")  # builtin-ok
        return PatternMixin.__iter__(self)

    def _instance(self, i: int) -> "FeatureInstance":
        return FeatureInstance(self, i)

    def face(self, direction: "str | tuple") -> SelectorRef:
        """The scoped selector `feat.face("-z")` (spec §3.4): the one face
        role of this feature (of every instance, for a pattern) whose
        nominal normal is closest to `direction` (`"+x"` ... `"-z"`, or a
        non-zero `(x, y, z)`) in the part's own axes, within 45deg; none, or
        two equally close, is `reference-cardinality` when it is used. A
        method, so `face` stays free as a derived role (`round.face[a, b]`)."""
        return _selector(self, direction, None)

    def absent(self) -> dict[str, str]:
        """The roles of `ROLES` this one has no face for, each with why (a full Revolve's `start`, a plain hole's
        `seat`): the one place a feature says so, which its listings and a path read."""
        return {}

    def declared_roles(self) -> list[str]:
        """The roles of `ROLES` this feature has (not `absent()`), as `inspect` and an unknown-role message list
        them first."""
        absent = self.absent()
        return [role for role in type(self).ROLES if role not in absent]

    def role_names(self) -> list[str]:
        """Every face role of this feature by name, keyed sides spelled out
        (`side[+u]`): the declared ones unless a feature knows more."""
        return self.declared_roles()

    def role_ref(self, role: str, key: str) -> "Ref | None":
        """The face `role[key]` as a path writes it (`keep[0]`), or None for a role that takes no key of its own.
        A key it does not have is an `UnknownRoleError` saying which it has."""
        return None

    def aliases(self) -> dict[str, str]:
        """Alternative role names, alias -> canonical (none yet)."""
        return {}

    def check_complete(self) -> None:
        """Raise ModelError if a required input was never given (e.g. Holes
        without `.through()`). Called once `build()` is done, so inputs may be
        set after the feature is assigned."""


@dataclass(frozen=True)
class FeatureInstance:
    """One instance of a feature pattern, `standoffs[2]`: its roles are the
    pattern's with `index` set (`standoffs[2].top` is
    `Ref(standoffs, "top", index=2)`, `side["+u"]` keyed as well)."""

    feature: Feature
    index: int
    _subject_below = True  # `Diagnostic.subject` names it below its part (`standoffs[2]`), as after `self.`

    @property
    def path(self) -> str:
        return f"{self.feature.path}[{self.index}]"

    def __str__(self) -> str:
        return self.path

    def face(self, direction: "str | tuple") -> SelectorRef:
        """This instance's scoped selector, `posts[2].face("-z")`."""
        return _selector(self.feature, direction, self.index)

    def __getattr__(self, name: str) -> Ref:
        if name.startswith("_"):
            raise AttributeError(name)  # builtin-ok: copy, pickle and dataclasses probe private names
        ref = getattr(self.feature, name)
        if isinstance(ref, Ref) and ref.index is None and ref.source is None:
            return dataclasses.replace(ref, index=self.index)
        raise UnknownRoleError(
            f"{self.path} has no face '{name}' (faces: {role_listing(self.feature)})", path=self.path,
            source=caller_source(),
        )


# --- shared helpers over the node tree and its errors ---------------------------------------------------------------


def walk(node):
    """`node` and every node below it (`.children`, a dict), depth first: a part tree or a built tree."""
    yield node
    for child in node.children.values():
        yield from walk(child)


def root_of(node):
    """The top of `node`'s owner chain."""
    while node.owner is not None:
        node = node.owner
    return node


def is_below(node, top) -> bool:
    """Whether `top` is `node` or one of its owners."""
    while node is not None:
        if node is top:
            return True
        node = node.owner
    return False


def bad_check_args(message: str, source: str | None) -> ModelError:
    """A check's arguments are wrong (`bad-check-args`), at `source`."""
    return ModelError(message, code="bad-check-args", source=source)


def bad_feature_args(message: str, source: str | None) -> ModelError:
    """A feature's arguments are wrong (`bad-feature-args`), at `source`."""
    return ModelError(message, code="bad-feature-args", source=source)


def dict_nodes(node: dict):
    """`node` and every node below it, depth first, of a tree of dicts (`{"children": [...]}`: a build's JSON tree)."""
    yield node
    for child in node.get("children", ()):
        yield from dict_nodes(child)

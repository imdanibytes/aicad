"""A card described as data (M2e Task 4): its index entry (`card_entry`), its spec constructors with their helpers,
examples, roles, rules and conventions (`card_data`, what `aicad card NAME --json` gives and
`aicad.replies.card_text` prints), and how a part file names its first example spec (`spec_call`, for the
`card-available` hint).

A spec's helpers (`spec_helpers`, M2e card gaps A1) are the public members of its spec classes that are not `Sourced`
fields (those are its values): its methods (each with its signature and its docstring's first sentence), its
properties (one giving a `Sourced` value as `pitch: Sourced (= width)`, naming the field it is another name for, M2e
final review), and its other fields and class attributes (each with its type). `Spec`'s own members (`values()`, `label`, `card`, `roles`,
`rules`, `conventions`), the dataclass machinery and anything starting with `_` are left out.

Each spec constructor says which `Spec` class it makes: it is one, or its return annotation names one (`def
MIS_D(...) -> MisD`). Each `EXAMPLES` entry sorts under the one constructor whose class it is an instance of, the most
derived when several are. A constructor that names no `Spec` class, an example no constructor claims, or one two
constructors claim alike is a `CardError("bad-card")` naming the card and the constructor or example: a card whose
examples cannot be told apart is refused, never shown under the wrong constructor.

Pure Python: never imports OCP or `aicad.kernel`."""
import dataclasses
import importlib
import inspect
import re
import typing
from typing import NamedTuple

from aicad.cards._core import Card, CardError, Sourced, Spec
from aicad.core.units import Quantity
from aicad.errors import _plain

_SPEC_MEMBERS = frozenset({"card", "roles", "rules", "conventions", "label", "values"})  # Spec's own: no helper
_DOTTED = re.compile(r"\b(?:[A-Za-z_]\w*\.)+(?=[A-Za-z_])")  # a type's module path, `aicad.core.units.`
# a full stop before the next sentence's start, never an abbreviation's ("e.g.", "i.e.", "Fig.")
_SENTENCE_END = re.compile(r"(?<!\be\.g)(?<!\bi\.e)(?<!\b[Ff]ig)\.(?=\s+[A-Z`(\"'])")


class Helper(NamedTuple):
    """One helper of a spec (`spec_helpers`): its `name`, its `kind` (`"method"`, `"property"` or `"attribute"`),
    its `signature` (`pattern() -> list[tuple[Quantity, Quantity]]`, or `screw: Bolt` for a property or attribute),
    its `doc` (its docstring's first sentence, on one line; "" for a plain attribute) and the `owner` class's name."""

    name: str
    kind: str
    signature: str
    doc: str
    owner: str


def card_entry(card: Card) -> dict:
    """A card's index entry: `{"name", "title", "keywords", "summary"}`."""
    return {"name": card.name, "title": card.title, "keywords": list(card.keywords), "summary": card.summary}


def spec_class(card: Card, name: str, constructor) -> type[Spec]:
    """The `Spec` class the spec constructor `name` of `card` makes: itself when it is one, else its return
    annotation. A `CardError("bad-card")` when it is missing or names none."""
    if constructor is None:
        raise CardError(f"card {card.name!r} lists the spec constructor {name!r}, which {card.module} does not "
                        "define", code="bad-card")
    if isinstance(constructor, type) and issubclass(constructor, Spec):
        return constructor
    try:
        made = typing.get_type_hints(constructor).get("return")
    except Exception:  # builtin-ok: an annotation that does not resolve names no class; refused below
        made = None
    if isinstance(made, type) and issubclass(made, Spec):
        return made
    raise CardError(f"card {card.name!r}: the spec constructor {name!r} does not say which Spec class it makes; "
                    f"annotate its return (def {name}(...) -> <its Spec class>)", code="bad-card")


def spec_groups(card: Card) -> list[tuple[str, object, type[Spec], list[Spec]]]:
    """`(name, constructor, spec class, examples)` for each spec constructor of `card`, in `card.specs` order, each
    `EXAMPLES` entry under the constructor that makes it. A `CardError("bad-card")` for a constructor that names no
    `Spec` class, or an example that no one constructor claims."""
    module = importlib.import_module(card.module)
    constructors = [(name, getattr(module, name, None)) for name in card.specs]
    classes = [spec_class(card, name, c) for name, c in constructors]
    groups: list[list[Spec]] = [[] for _ in constructors]
    for example in getattr(module, "EXAMPLES", ()):
        claims = [i for i, cls in enumerate(classes) if isinstance(example, cls)]
        # the most derived: drop a constructor whose class is a base of another claimant's
        claims = [i for i in claims
                  if not any(classes[j] is not classes[i] and issubclass(classes[j], classes[i]) for j in claims)]
        if not claims:
            raise CardError(f"card {card.name!r}: no spec constructor makes the example {example} "
                            f"({type(example).__name__}); the constructors are {', '.join(card.specs) or 'none'}",
                            code="bad-card")
        if len(claims) > 1:
            names = " and ".join(constructors[i][0] for i in claims)
            raise CardError(f"card {card.name!r}: the example {example} ({type(example).__name__}) could be made by "
                            f"{names}; give each constructor its own Spec class", code="bad-card")
        groups[claims[0]].append(example)
    return [(name, c, cls, group) for (name, c), cls, group in zip(constructors, classes, groups)]


def spec_call(card: Card) -> str:
    """How a part file names the card's first example spec, for a `follows()` line: `<module>.<constructor>(...)`
    (`vesa.MIS_D(...)`), the constructor its first `EXAMPLES` entry sorts under, else the card's first spec
    constructor. A `CardError("bad-card")` as `spec_groups`, or for a card with no spec constructor."""
    short = card.module.rpartition(".")[2]
    groups = spec_groups(card)
    if not groups:
        raise CardError(f"card {card.name!r} lists no spec constructor", code="bad-card")
    first = next(iter(getattr(importlib.import_module(card.module), "EXAMPLES", ())), None)
    owner = next((name for name, _, _, group in groups if any(e is first for e in group)), groups[0][0])
    return f"{short}.{owner}(...)"


def _signature(name: str, constructor, made: type[Spec]) -> str:
    """A spec constructor's signature as `_call_text` gives it, the class it makes by its name."""
    text = _call_text(name, constructor, 0)
    if " -> " in text:
        text = text.rpartition(" -> ")[0] + f" -> {made.__name__}"
    return text


class _Shown:
    """Text shown as is in a signature, in place of an annotation or a default."""

    def __init__(self, text: str):
        self.text = text

    def __repr__(self) -> str:
        return self.text


def _type_text(hint) -> str:
    """A type as a reader writes it: `Bolt`, `list[tuple[Quantity, Quantity]]`, `Quantity | None`, its module paths
    dropped; "" for none."""
    if hint is inspect.Parameter.empty or hint is inspect.Signature.empty:
        return ""
    if isinstance(hint, str):
        return hint
    if hint is type(None):
        return "None"
    if isinstance(hint, type) and not typing.get_args(hint):
        return hint.__name__
    return _DOTTED.sub("", inspect.formatannotation(hint))


def _summary(obj) -> str:
    """The first sentence of `obj`'s docstring (inherited when it has none of its own), on one line; "" for none."""
    doc = inspect.getdoc(obj) or ""
    paragraph = " ".join(doc.strip().split("\n\n")[0].split())
    end = _SENTENCE_END.search(paragraph)
    return paragraph[:end.end()] if end else paragraph


def _default_text(value) -> str:
    """A parameter's default as a reader writes it: a `Quantity` as `31.75mm`, a tuple of them as `(0mm, 0mm)`."""
    if isinstance(value, Quantity):
        return str(value)
    if isinstance(value, tuple) and value and all(isinstance(v, Quantity) for v in value):
        return f"({', '.join(str(v) for v in value)}{',' if len(value) == 1 else ''})"
    return repr(value)


def _call_text(name: str, fn, skip: int) -> str:
    """`name(params) -> return` of the function `fn`, its first `skip` parameters (`self`, `cls`) left out, each
    type as `_type_text` gives it and each default as `_default_text` does."""
    try:
        sig = inspect.signature(fn)
    except (TypeError, ValueError):
        return f"{name}(...)"

    def shown(p: inspect.Parameter) -> inspect.Parameter:
        changes = {}
        if p.annotation is not p.empty:
            changes["annotation"] = _Shown(_type_text(p.annotation))
        if p.default is not p.empty:
            changes["default"] = _Shown(_default_text(p.default))
        return p.replace(**changes)

    params = [shown(p) for p in list(sig.parameters.values())[skip:]]
    ret = sig.return_annotation
    ret = _Shown(_type_text(ret)) if ret is not sig.empty else sig.empty
    return f"{name}{sig.replace(parameters=params, return_annotation=ret)}"


def _hints(cls: type) -> dict:
    """`cls`'s annotations, resolved (its bases' too); the raw ones where they do not resolve."""
    try:
        return typing.get_type_hints(cls)
    except Exception:  # builtin-ok: an annotation that does not resolve is shown as written
        raw = {}
        for k in reversed(cls.__mro__):
            raw.update(getattr(k, "__annotations__", {}))
        return raw


def _is_sourced(hint) -> bool:
    """Whether a field's or property's type is a `Sourced` value (or one or None)."""
    if hint is Sourced:
        return True
    args = typing.get_args(hint)
    return bool(args) and Sourced in args and all(a is Sourced or a is type(None) for a in args)


def _unwrap_classvar(hint):
    return typing.get_args(hint)[0] if typing.get_origin(hint) is typing.ClassVar and typing.get_args(hint) else hint


def _helper(cls: type, name: str, examples: list[Spec]) -> Helper | None:
    """The helper `name` of the spec class `cls`, or None when it is a `Sourced` field or class attribute."""
    hints = _hints(cls)
    owner = next((k.__name__ for k in cls.__mro__ if name in vars(k)), cls.__name__)
    static = inspect.getattr_static(cls, name, None)
    if isinstance(static, property):
        try:
            hint = typing.get_type_hints(static.fget).get("return", inspect.Signature.empty)
        except Exception:  # builtin-ok: an annotation that does not resolve is shown as written
            hint = getattr(static.fget, "__annotations__", {}).get("return", inspect.Signature.empty)
        value = None
        if examples and (_is_sourced(hint) or hint is inspect.Signature.empty):
            try:
                value = getattr(next(e for e in examples if isinstance(e, cls)), name)
            except Exception:  # builtin-ok: a property an example cannot give has no type to show
                value = None
        if _is_sourced(hint) or isinstance(value, Sourced):
            # a property giving a Sourced value (`MisD.pitch`): listed, naming the field it is another name for
            example = next((e for e in examples if isinstance(e, cls)), None)
            alias = None
            if example is not None and isinstance(value, Sourced):
                alias = next((k for k, v in example.values().items() if v is value), None)
            shown = f"{name}: Sourced" + (f" (= {alias})" if alias else "")
            return Helper(name, "property", shown, _summary(static), owner)
        if hint is inspect.Signature.empty and value is not None:
            hint = type(value)
        text = _type_text(hint)
        return Helper(name, "property", f"{name}: {text}" if text else name, _summary(static), owner)
    if isinstance(static, staticmethod):
        return Helper(name, "method", _call_text(name, static.__func__, 0), _summary(static.__func__), owner)
    if isinstance(static, classmethod):
        return Helper(name, "method", _call_text(name, static.__func__, 1), _summary(static.__func__), owner)
    if inspect.isfunction(static):
        return Helper(name, "method", _call_text(name, static, 1), _summary(static), owner)
    # a field or a class attribute: the examples' own values (no property is run)
    seen = [vars(e)[name] for e in examples if isinstance(e, cls) and name in vars(e)]
    hint = _unwrap_classvar(hints.get(name, inspect.Signature.empty))
    if _is_sourced(hint) or isinstance(static, Sourced) or any(isinstance(v, Sourced) for v in seen):
        return None
    if hint is inspect.Signature.empty:
        value = seen[0] if seen else static
        hint = type(value) if value is not None else hint
    text = _type_text(hint)
    return Helper(name, "attribute", f"{name}: {text}" if text else name, "", owner)


def spec_helpers(classes: list[type[Spec]], examples: list[Spec]) -> list[Helper]:
    """The helpers of the spec classes `classes` (a constructor's class and its examples' classes), each once: their
    fields first, then their other members in the order they are defined, a base class's before its subclass's.
    `examples` give a value's type where nothing annotates it."""
    out: dict[str, Helper] = {}
    for cls in classes:
        names = [f.name for f in dataclasses.fields(cls)] if dataclasses.is_dataclass(cls) else []
        for k in reversed(cls.__mro__):
            if isinstance(k, type) and issubclass(k, Spec) and k is not Spec:
                names += list(vars(k))
        for name in names:
            if name in out or name.startswith("_") or name in _SPEC_MEMBERS:
                continue
            helper = _helper(cls, name, examples)
            if helper is not None:
                out[name] = helper
    return list(out.values())


def _value_entry(name: str, value) -> dict:
    return {"name": name, "value": _plain(value), "source": str(value.source), "kind": value.source.kind,
            "typical": value.typical, "tolerance": [_plain(t) for t in value.tolerance] if value.tolerance else None}


def card_data(card: Card) -> dict:
    """A card as data (`aicad card NAME --json`): its index entry and `module`, then `specs`, one per spec
    constructor: `{"name", "signature", "doc", "follow", "helpers": [{"name", "signature", "doc"}], "examples":
    [{"spec", "values": [{"name", "value", "source", "kind", "typical", "tolerance"}]}], "roles": [{"name", "kind",
    "kinds", "doc", "optional"}], "rules": [{"id", "text", "source", "needs"}], "conventions": [{"id", "text",
    "source"}]}`. `doc` is the docstring's first sentence. A role's `kind` is as declared, perhaps several joined by
    " or " (`"face or part"`, M2e Task 8), and `kinds` lists them (`["face", "part"]`). The helpers (`spec_helpers`),
    roles, rules and conventions are those of its examples' spec classes and its own, each once. A
    `CardError("bad-card")` as `spec_groups`."""
    short = card.module.rpartition(".")[2]
    specs = []
    for name, constructor, made, examples in spec_groups(card):
        classes = list(dict.fromkeys([type(e) for e in examples] + [made]))
        roles, rules, conventions = {}, {}, {}
        for cls in classes:  # each once, the first class's wins
            for r in cls.roles:
                roles.setdefault(r.name, r)
            for r in cls.rules:
                rules.setdefault(r.id, r)
            for c in cls.conventions:
                conventions.setdefault(c.id, c)
        bound = ", ".join(f"{r.name}=<{r.kind}{', optional' if r.optional else ''}>" for r in roles.values())
        doc = _summary(constructor)
        specs.append({
            "name": name, "signature": _signature(name, constructor, made), "doc": doc,
            "follow": f"self.follows({short}.{name}(...)" + (f", {bound})" if bound else ")"),
            "helpers": [{"name": h.name, "signature": h.signature, "doc": h.doc}
                        for h in spec_helpers(classes, examples)],
            "examples": [{"spec": str(e), "values": [_value_entry(k, v) for k, v in e.values().items()]}
                         for e in examples],
            "roles": [{"name": r.name, "kind": r.kind, "kinds": list(r.kinds), "doc": r.doc, "optional": r.optional}
                      for r in roles.values()],
            "rules": [{"id": r.id, "text": r.text, "source": str(r.source), "needs": list(r.needs)}
                      for r in rules.values()],
            "conventions": [{"id": c.id, "text": c.text, "source": str(c.source)} for c in conventions.values()],
        })
    return {**card_entry(card), "module": card.module, "specs": specs}

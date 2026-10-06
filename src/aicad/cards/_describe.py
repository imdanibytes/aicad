"""A card described as data (M2e Task 4): its index entry (`card_entry`), its spec constructors with their examples,
roles, rules and conventions (`card_data`, what `aicad card NAME --json` gives and `aicad.replies.card_text` prints),
and how a part file names its first example spec (`spec_call`, for the `card-available` hint).

Each spec constructor says which `Spec` class it makes: it is one, or its return annotation names one (`def
MIS_D(...) -> MisD`). Each `EXAMPLES` entry sorts under the one constructor whose class it is an instance of, the most
derived when several are. A constructor that names no `Spec` class, an example no constructor claims, or one two
constructors claim alike is a `CardError("bad-card")` naming the card and the constructor or example: a card whose
examples cannot be told apart is refused, never shown under the wrong constructor.

Pure Python: never imports OCP or `aicad.kernel`."""
import importlib
import inspect
import typing

from aicad.cards._core import Card, CardError, Spec
from aicad.errors import _plain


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
    try:
        text = str(inspect.signature(constructor))
    except (TypeError, ValueError):
        return f"{name}(...)"
    if " -> " in text:  # the class by its name, not its dotted path
        text = text.rpartition(" -> ")[0] + f" -> {made.__name__}"
    return f"{name}{text}"


def _value_entry(name: str, value) -> dict:
    return {"name": name, "value": _plain(value), "source": str(value.source), "kind": value.source.kind,
            "typical": value.typical, "tolerance": [_plain(t) for t in value.tolerance] if value.tolerance else None}


def card_data(card: Card) -> dict:
    """A card as data (`aicad card NAME --json`): its index entry and `module`, then `specs`, one per spec
    constructor: `{"name", "signature", "doc", "follow", "examples": [{"spec", "values": [{"name", "value",
    "source", "kind", "typical", "tolerance"}]}], "roles": [{"name", "kind", "kinds", "doc", "optional"}], "rules":
    [{"id", "text", "source", "needs"}], "conventions": [{"id", "text", "source"}]}`. A role's `kind` is as declared,
    perhaps several joined by " or " (`"face or part"`, M2e Task 8), and `kinds` lists them (`["face", "part"]`). The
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
        doc = (getattr(constructor, "__doc__", None) or "").strip().split("\n")[0]
        specs.append({
            "name": name, "signature": _signature(name, constructor, made), "doc": doc,
            "follow": f"self.follows({short}.{name}(...)" + (f", {bound})" if bound else ")"),
            "examples": [{"spec": str(e), "values": [_value_entry(k, v) for k, v in e.values().items()]}
                         for e in examples],
            "roles": [{"name": r.name, "kind": r.kind, "kinds": list(r.kinds), "doc": r.doc, "optional": r.optional}
                      for r in roles.values()],
            "rules": [{"id": r.id, "text": r.text, "source": str(r.source), "needs": list(r.needs)}
                      for r in rules.values()],
            "conventions": [{"id": c.id, "text": c.text, "source": str(c.source)} for c in conventions.values()],
        })
    return {**card_entry(card), "module": card.module, "specs": specs}

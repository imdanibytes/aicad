"""Every card is sourced: each value names where it comes from, each rule and convention cites a source, nothing
rests on a `public` source unless its card says so, every role a rule needs is a role of its spec, every spec
constructor a card lists names the `Spec` class it makes, and every example sorts under exactly one of them.

Reads each module of `CARD_MODULES` that exists (`EXAMPLES`: the typical instances of its spec constructors;
`PUBLIC_ONLY`: the values allowed a `public` source). Vacuous while no card module exists."""
from aicad.cards import CARDS, Source, Sourced, Spec, spec_class, spec_groups
from aicad.cards._core import SOURCE_KINDS, loaded_modules as _loaded


def _examples():
    for name, module in _loaded():
        for spec in getattr(module, "EXAMPLES", ()):
            yield name, module, spec


def test_the_card_modules_that_exist_declare_examples():
    for name, module in _loaded():
        examples = getattr(module, "EXAMPLES", None)
        assert examples and all(isinstance(s, Spec) for s in examples), f"cards/{name}.py needs EXAMPLES: tuple[Spec, ...]"


def test_every_value_is_sourced():
    for name, module, spec in _examples():
        public_only = getattr(module, "PUBLIC_ONLY", frozenset())
        for field, value in spec.values().items():
            assert isinstance(value, Sourced), (spec, field)
            assert isinstance(value.source, Source) and value.source.kind in SOURCE_KINDS, (spec, field)
            if value.source.kind == "public":
                assert field in public_only, f"{spec}.{field} rests on a public source: name it in {name}.PUBLIC_ONLY"


def test_every_rule_and_convention_has_a_source():
    for name, module, spec in _examples():
        public_only = getattr(module, "PUBLIC_ONLY", frozenset())
        for item in (*spec.rules, *spec.conventions):
            assert isinstance(item.source, Source) and item.source.kind in SOURCE_KINDS, (spec, item.id)
            if item.source.kind == "public":
                assert item.id in public_only, f"{spec} {item.id} rests on a public source: name it in {name}.PUBLIC_ONLY"


def test_every_role_a_rule_needs_is_a_role_of_the_spec():
    for name, module, spec in _examples():
        roles = {r.name for r in spec.roles}
        for r in spec.rules:
            assert set(r.needs) <= roles, f"{spec} rule {r.id} needs {sorted(set(r.needs) - roles)}"


def check_constructors(name: str, module) -> None:
    """The card module `name` registers a card; each spec constructor it lists resolves to a `Spec` class (it is
    one, or its return annotation names one), and each `EXAMPLES` entry sorts under exactly one constructor. Also
    run on the toy card (`tests/cards/test_card_cli.py`), so it is not vacuous while no card module exists."""
    cards = [c for c in CARDS.values() if c.module == module.__name__]
    assert cards, f"cards/{name}.py registers no card"
    for card in cards:
        assert card.specs, f"card {card.name} lists no spec constructor"
        for constructor in card.specs:
            made = spec_class(card, constructor, getattr(module, constructor, None))
            assert isinstance(made, type) and issubclass(made, Spec), (card.name, constructor)
        groups = spec_groups(card)
        assert [g[0] for g in groups] == list(card.specs)
        for example in getattr(module, "EXAMPLES", ()):
            owners = [g[0] for g in groups if any(e is example for e in g[3])]
            assert len(owners) == 1, f"{card.name} example {example} sorts under {owners or 'no constructor'}"


def test_every_spec_constructor_names_its_spec_class_and_every_example_has_one_constructor():
    for name, module in _loaded():
        check_constructors(name, module)

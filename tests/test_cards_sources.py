"""Every card is sourced: each value names where it comes from, each rule and convention cites a source, nothing
rests on a `public` source unless its card says so, and every role a rule needs is a role of its spec.

Reads each module of `CARD_MODULES` that exists (`EXAMPLES`: the typical instances of its spec constructors;
`PUBLIC_ONLY`: the values allowed a `public` source). Vacuous while no card module exists."""
import importlib
import importlib.util

import pytest

from aicad.cards import CARD_MODULES, Sourced, Source, Spec
from aicad.cards._core import SOURCE_KINDS


def _loaded():
    for name in CARD_MODULES:
        if importlib.util.find_spec(f"aicad.cards.{name}") is not None:
            yield name, importlib.import_module(f"aicad.cards.{name}")


def _cases():
    out = []
    for name, module in _loaded():
        for spec in getattr(module, "EXAMPLES", ()):
            out.append(pytest.param(name, module, spec, id=f"{name}:{spec}"))
    return out


def test_the_card_modules_that_exist_declare_examples():
    for name, module in _loaded():
        examples = getattr(module, "EXAMPLES", None)
        assert examples and all(isinstance(s, Spec) for s in examples), f"cards/{name}.py needs EXAMPLES: tuple[Spec, ...]"


@pytest.mark.parametrize("name, module, spec", _cases())
def test_every_value_is_sourced(name, module, spec):
    public_only = getattr(module, "PUBLIC_ONLY", frozenset())
    for field, value in spec.values().items():
        assert isinstance(value, Sourced), (spec, field)
        assert isinstance(value.source, Source) and value.source.kind in SOURCE_KINDS, (spec, field)
        if value.source.kind == "public":
            assert field in public_only, f"{spec}.{field} rests on a public source: name it in {name}.PUBLIC_ONLY"


@pytest.mark.parametrize("name, module, spec", _cases())
def test_every_rule_and_convention_has_a_source(name, module, spec):
    public_only = getattr(module, "PUBLIC_ONLY", frozenset())
    for item in (*spec.rules, *spec.conventions):
        assert isinstance(item.source, Source) and item.source.kind in SOURCE_KINDS, (spec, item.id)
        if item.source.kind == "public":
            assert item.id in public_only, f"{spec} {item.id} rests on a public source: name it in {name}.PUBLIC_ONLY"


@pytest.mark.parametrize("name, module, spec", _cases())
def test_every_role_a_rule_needs_is_a_role_of_the_spec(name, module, spec):
    roles = {r.name for r in spec.roles}
    for r in spec.rules:
        assert set(r.needs) <= roles, f"{spec} rule {r.id} needs {sorted(set(r.needs) - roles)}"

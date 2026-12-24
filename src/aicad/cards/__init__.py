"""Spec cards: tables of sourced values, rules and conventions for common standards (M2e). `from aicad.cards import
vesa` imports a card module on first use; `card_index()` lists them all (`broken_modules()` those that do not
import); `card_data(card)` describes one (`aicad card NAME --json`) and `spec_call(card)` names its first example spec
for a `follows()` line (`aicad.cards._describe`).

Pure Python: never imports OCP or `aicad.kernel`, the rule `aicad.catalog` follows."""
from importlib import import_module
from importlib.util import find_spec

from aicad.cards._core import (CARD_MODULES, CARDS, ROLE_KINDS, SOURCE_KINDS, Card, CardError, Convention, Measure,
                               Outcome, Role, Rule, Source, Sourced, Spec, at_least, at_most, broken_modules,
                               card_index, equal, find_cards, get_card, plain, register_card, rule, sourced, within)
from aicad.cards._describe import Helper, card_data, card_entry, spec_call, spec_class, spec_groups, spec_helpers

__all__ = [
    "CARDS", "CARD_MODULES", "ROLE_KINDS", "SOURCE_KINDS", "Card", "CardError", "Convention", "Helper", "Measure",
    "Outcome", "Role", "Rule", "Source", "Sourced", "Spec", "at_least", "at_most", "broken_modules", "card_data",
    "card_entry", "card_index", "equal", "find_cards", "get_card", "plain", "register_card", "rule", "sourced",
    "spec_call", "spec_class", "spec_groups", "spec_helpers", "within",
]


def __getattr__(name: str):
    if name in CARD_MODULES and find_spec(f"aicad.cards.{name}") is not None:  # not written yet: no such attribute
        return import_module(f"aicad.cards.{name}")
    from aicad.errors import UnknownRoleError  # also an AttributeError, so hasattr() works

    raise UnknownRoleError(f"module 'aicad.cards' has no attribute '{name}'")

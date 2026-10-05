"""Spec cards: tables of sourced values, rules and conventions for common standards (M2e). `from aicad.cards import
vesa` imports a card module on first use; `card_index()` lists them all.

Pure Python: never imports OCP or `aicad.kernel`, the rule `aicad.catalog` follows."""
from importlib import import_module
from importlib.util import find_spec

from aicad.cards._core import (CARD_MODULES, CARDS, ROLE_KINDS, SOURCE_KINDS, Card, CardError, Convention, Measure,
                               Outcome, Role, Rule, Source, Sourced, Spec, at_least, at_most, card_index, equal,
                               find_cards, get_card, register_card, rule, sourced, within)

__all__ = [
    "CARDS", "CARD_MODULES", "ROLE_KINDS", "SOURCE_KINDS", "Card", "CardError", "Convention", "Measure", "Outcome",
    "Role", "Rule", "Source", "Sourced", "Spec", "at_least", "at_most", "card_index", "equal", "find_cards",
    "get_card", "register_card", "rule", "sourced", "within",
]


def __getattr__(name: str):
    if name in CARD_MODULES and find_spec(f"aicad.cards.{name}") is not None:  # not written yet: no such attribute
        return import_module(f"aicad.cards.{name}")
    raise AttributeError(f"module 'aicad.cards' has no attribute '{name}'")

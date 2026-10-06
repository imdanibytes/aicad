"""The `toy` fixture: the toy card module (`toy_card.py`) loaded fresh as `aicad.cards.toy` and listed in
`CARD_MODULES`, as a real card module is, so `card_index()`, `get_card("toy")` and `from aicad.cards import toy`
in a part file all find it. The module list and `sys.modules` are restored after each test, and the registry loses
the toy card (a real card registered meanwhile stays). `more_cards` adds card modules written to a temporary directory
(a broken one among them, say)."""
import importlib
import importlib.util
import sys
from pathlib import Path

import pytest

import aicad.cards
import aicad.cards._core as core

TOY_FILE = Path(__file__).with_name("toy_card.py")


@pytest.fixture
def toy(monkeypatch):
    """The toy card module, as `aicad.cards.toy`."""
    cards = core.CARDS  # the registry itself, even if a test swaps the module attribute for another dict
    saved = dict(cards)
    spec = importlib.util.spec_from_file_location("aicad.cards.toy", TOY_FILE)
    module = importlib.util.module_from_spec(spec)
    monkeypatch.setitem(sys.modules, "aicad.cards.toy", module)
    spec.loader.exec_module(module)  # registers the card
    modules = (*core.CARD_MODULES, "toy")
    monkeypatch.setattr(core, "CARD_MODULES", modules)
    monkeypatch.setattr(aicad.cards, "CARD_MODULES", modules)
    monkeypatch.setattr(aicad.cards, "toy", module, raising=False)
    yield module
    # drop the toy card and restore what a test changed; a real card first imported during the test (its module
    # now cached in sys.modules, so never registered again) stays registered
    cards.pop("toy", None)
    cards.update(saved)


@pytest.fixture
def more_cards(toy, tmp_path, monkeypatch):
    """`add(name=source, ...)`: card modules written to a directory on `aicad.cards.__path__` and listed in
    `CARD_MODULES` after the toy card, as if they shipped with aicad. A module that does not import is recorded in a
    fresh `BROKEN`, dropped after the test."""
    directory = tmp_path / "cards"
    directory.mkdir()
    added = []
    monkeypatch.setattr(core, "BROKEN", {})

    def add(**modules: str) -> None:
        for name, text in modules.items():
            (directory / f"{name}.py").write_text(text)
            added.append(name)
        importlib.invalidate_caches()
        monkeypatch.setattr(aicad.cards, "__path__", [*aicad.cards.__path__, str(directory)])
        names = (*core.CARD_MODULES, *modules)
        monkeypatch.setattr(core, "CARD_MODULES", names)
        monkeypatch.setattr(aicad.cards, "CARD_MODULES", names)

    yield add
    for name in added:  # (the toy fixture restores the registry)
        sys.modules.pop(f"aicad.cards.{name}", None)
        aicad.cards.__dict__.pop(name, None)

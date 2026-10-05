"""The `toy` fixture: the toy card module (`toy_card.py`) loaded fresh as `aicad.cards.toy` and listed in
`CARD_MODULES`, as a real card module is, so `card_index()`, `get_card("toy")` and `from aicad.cards import toy`
in a part file all find it. The registry, the module list and `sys.modules` are restored after each test."""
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
    saved = dict(core.CARDS)
    spec = importlib.util.spec_from_file_location("aicad.cards.toy", TOY_FILE)
    module = importlib.util.module_from_spec(spec)
    monkeypatch.setitem(sys.modules, "aicad.cards.toy", module)
    spec.loader.exec_module(module)  # registers the card
    modules = (*core.CARD_MODULES, "toy")
    monkeypatch.setattr(core, "CARD_MODULES", modules)
    monkeypatch.setattr(aicad.cards, "CARD_MODULES", modules)
    monkeypatch.setattr(aicad.cards, "toy", module, raising=False)
    yield module
    core.CARDS.clear()
    core.CARDS.update(saved)

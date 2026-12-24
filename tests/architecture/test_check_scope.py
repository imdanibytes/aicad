"""Every check aicad or a kit of its own declares says what it is about, so a build at `edit` runs only what one edit can
break (`aicad.levels`)."""
import dataclasses
import importlib
import pkgutil

import pytest

from aicad.core.declaration import Declaration
from aicad.levels import SCOPES, Level, forms


def _types(base=Declaration):
    for sub in base.__subclasses__():
        yield sub
        yield from _types(sub)


@pytest.fixture(scope="module")
def ours() -> list:
    for kit in pkgutil.iter_modules(importlib.import_module("aicad.kits").__path__, "aicad.kits."):
        importlib.import_module(kit.name)
    return [t for t in _types() if t.__module__.startswith("aicad.")]


def test_every_check_with_a_fast_form_says_what_it_is_about(ours):
    """One that does not would run after every edit, whatever it reads."""
    fast = [t for t in ours if not isinstance(t.levels, property) and Level.FAST in forms(t)]
    assert len(fast) > 60
    assert [t.__name__ for t in fast if not any("scope" in vars(k) for k in t.__mro__ if k is not Declaration)] == []
    assert [(t.__name__, t.scope) for t in ours if not isinstance(t.scope, property) and t.scope not in SCOPES] == []


def test_no_check_has_a_field_of_its_own_under_a_name_its_type_answers(ours):
    """`levels`, `scope` and the rest are read of every declaration: a field of that name would answer instead."""
    said = {name for name in Declaration.__annotations__ if name not in {f.name for f in dataclasses.fields(Declaration)}}
    assert {"levels", "scope", "measured_by"} <= said
    assert [(t.__name__, f.name) for t in ours if dataclasses.is_dataclass(t)
            for f in dataclasses.fields(t) if f.name in said] == []

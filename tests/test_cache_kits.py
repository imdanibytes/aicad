"""What the cached results know of the kits outside aicad (`aicad.cache.kit_sources`): an installed kit's and a
project's source are in every part's, check's and facet solve's key, and a kit edited since it was loaded (its old code
still running) keys nothing; and the `__init__.py` of each package a relative import runs is a source."""
import sys

import pytest

from aicad import Box, Part, build, min_wall, mm
from aicad import cache as cache_module
from aicad import kit as registry
from aicad.cache import BuildCache, _Scan, kit_sources, part_key
from aicad.check_cache import CheckStore
from aicad.kernel.evaluate import evaluate
from aicad.kit import Kit
from aicad.profile import Profile


class Block(Part):
    def build(self):
        self.body = Box(4 * mm, 4 * mm, 4 * mm)

    def checks(self):
        yield min_wall(1 * mm)


@pytest.fixture
def kiln(tmp_path, monkeypatch):
    """A kit package `kiln_outside/` on the path (its kit's module one inside it), as an installed package is."""
    top = tmp_path / "site" / "kiln_outside"
    top.mkdir(parents=True)
    (top / "__init__.py").write_text("", encoding="utf-8")
    (top / "rules.py").write_text("LIMIT = 1\n", encoding="utf-8")
    (top / "declare.py").write_text("from kiln_outside.rules import LIMIT\n", encoding="utf-8")
    monkeypatch.syspath_prepend(str(top.parent))
    monkeypatch.setattr(sys, "dont_write_bytecode", True)
    import kiln_outside.declare  # noqa: F401
    yield top
    for name in [n for n in sys.modules if n.partition(".")[0] == "kiln_outside"]:
        del sys.modules[name]


KIT = Kit(name="kiln", module="kiln_outside.declare")


def _installed(monkeypatch, top):
    real = cache_module._protected
    monkeypatch.setattr(cache_module, "_protected", lambda: (*real(), str(top.parent)))


def _check_key(tmp_path) -> str | None:
    cache = BuildCache(tmp_path / "cache")
    node = evaluate(Block(), cache)
    store = CheckStore(cache, Profile())
    found = list(node.part.checks())
    key = store.key(node, found[0], found)
    assert key is not None or store.facet_base is None, store.uncached
    return key


@pytest.mark.parametrize("installed", [True, False])
def test_a_kits_upgrade_misses_every_key(kiln, monkeypatch, tmp_path, installed):
    if installed:
        _installed(monkeypatch, kiln)
    without = part_key(Block(), Profile()), _check_key(tmp_path)
    keys = []
    for limit in (1, 2):
        (kiln / "rules.py").write_text(f"LIMIT = {limit}\n", encoding="utf-8")
        with registry.registered(KIT):  # loaded afresh, as a new process or a project's next build loads it
            assert "kiln_outside/rules.py" in dict(kit_sources())
            keys.append((part_key(Block(), Profile()), _check_key(tmp_path)))
    assert None not in (*without, *keys[0], *keys[1])
    for each in zip(without, *keys):
        assert len(set(each)) == 3, each


def test_a_kit_edited_since_it_was_loaded_keys_nothing(kiln, monkeypatch, tmp_path):
    """The old code is still what runs, so its results belong to neither source."""
    _installed(monkeypatch, kiln)
    with registry.registered(KIT):
        assert _check_key(tmp_path) is not None
        (kiln / "rules.py").write_text("LIMIT = 3\n", encoding="utf-8")
        assert kit_sources() is None and part_key(Block(), Profile()) is None
        store = CheckStore(BuildCache(tmp_path / "cache"), Profile())
        assert store.facet_base is None
        result = build(Block(), cache=BuildCache(tmp_path / "cache"))
        assert result.ok and not result.cache["hits"]


@pytest.mark.parametrize("line, inits", [
    ("from .sub.mod import X\n", {"outer/sub/__init__.py"}),
    ("from .sub.deep.mod import X\n", {"outer/sub/__init__.py", "outer/sub/deep/__init__.py"}),
    ("from outer.sub.mod import X\n", {"outer/__init__.py", "outer/sub/__init__.py"}),
    ("import outer.sub.mod\n", {"outer/__init__.py", "outer/sub/__init__.py"}),
])
def test_an_import_reads_every_package_it_runs(tmp_path, line, inits):
    for folder in ("outer", "outer/sub", "outer/sub/deep"):
        (tmp_path / folder).mkdir()
        (tmp_path / folder / "__init__.py").write_text("", encoding="utf-8")
        (tmp_path / folder / "mod.py").write_text("X = 2\n", encoding="utf-8")
    entry = tmp_path / "outer" / "entry.py"
    found = {p.relative_to(tmp_path).as_posix() for p, _ in _Scan(tmp_path).imports(entry, line.encode(), None)}
    assert inits <= found and any(f.endswith("/mod.py") for f in found)


def test_a_folder_with_no_init_is_no_missing_source(tmp_path):
    (tmp_path / "outer" / "sub").mkdir(parents=True)
    (tmp_path / "outer" / "sub" / "mod.py").write_text("X = 2\n", encoding="utf-8")
    entry = tmp_path / "outer" / "entry.py"
    [(found, _)] = _Scan(tmp_path).imports(entry, b"from .sub.mod import X\n", None)
    assert found.name == "mod.py"

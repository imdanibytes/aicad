"""Build-cache tests that load part code themselves (`exec`, importlib).
They live apart from `test_cache.py` because the cache fails closed on any
module that loads code dynamically (spec §5.3): these helpers would make
every part defined in `test_cache.py` uncacheable. No part here is defined
in this module, so its own uncacheability does not matter."""
import importlib.util
import sys
import textwrap

import pytest

from aicad import build
from aicad.cache import BuildCache, part_key
from aicad.kernel.faces import bounds
from aicad.profile import Profile

from .test_cache import _project, paths


def test_a_part_without_a_source_file_is_never_cached():
    namespace = {"__name__": "not_a_real_module"}
    exec(textwrap.dedent("""
        from aicad import Box, Part, mm
        class Ghost(Part):
            def build(self):
                self.body = Box(5 * mm, 5 * mm, 5 * mm)
    """), namespace)
    Ghost = namespace["Ghost"]
    assert part_key(Ghost(), Profile()) is None
    cache = BuildCache(None)
    build(Ghost(), cache=cache)
    assert paths(build(Ghost(), cache=cache)) == ([], ["ghost"])


def test_a_script_style_sibling_import_is_keyed(tmp_path, monkeypatch):
    """`import cachetest_dims` next to the part file, on sys.path the way a
    script's own directory is, below a project root that does not hold it."""
    root = _project(tmp_path / "p", {
        "parts/cachetest_dims.py": "from aicad import mm\nW = 5 * mm\n",
        "parts/cachetest_sib.py": """
            from aicad import Box, Part, mm
            import cachetest_dims


            class Sib(Part):
                def build(self):
                    self.b = Box(cachetest_dims.W, 10 * mm, 10 * mm)
        """,
    })
    monkeypatch.syspath_prepend(str(root / "parts"))
    monkeypatch.setattr(sys, "dont_write_bytecode", True)  # an edit within the second must be seen

    def load():
        for name in ("cachetest_sib", "cachetest_dims"):
            sys.modules.pop(name, None)
        spec = importlib.util.spec_from_file_location("cachetest_sib", root / "parts" / "cachetest_sib.py")
        module = importlib.util.module_from_spec(spec)
        sys.modules["cachetest_sib"] = module
        spec.loader.exec_module(module)
        return module.Sib

    try:
        cache = BuildCache(None)
        assert paths(build(load()(), cache=cache)) == ([], ["sib"])
        (root / "parts" / "cachetest_dims.py").write_text("from aicad import mm\nW = 7 * mm\n")
        result = build(load()(), cache=cache)
        assert paths(result) == ([], ["sib"])
        assert bounds(result.built.body.shape)[3] - bounds(result.built.body.shape)[0] == pytest.approx(7)
    finally:
        for name in ("cachetest_sib", "cachetest_dims"):
            sys.modules.pop(name, None)

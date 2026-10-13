"""The cache's source digest leaves out `aicad.cache.UNKEYED` (the
skills, guides, help text and front ends) on the ground that none of their
code runs while a build computes what the cache keeps. This file checks that
ground by running builds; it imports modules by name, which would make the
in-module parts of `test_cache.py` uncacheable (a dynamic import)."""
import importlib
import shutil
import sys
from pathlib import Path

from aicad.cache import BuildCache
from aicad.project import build_file


# `aicad.build`'s steps whose results the cache keeps or that compute them: loading the part's module (aicad code
# its top level runs) and constructing it, recording, the parts' checks, evaluating (the keys, the bodies and cuts,
# the entries), and the verdicts (lints, checks, card rules) with their key and entry. Not what follows them: the
# tree, the allows, the guides, skills and cards a reply points to.
_CACHED_STEPS = [("aicad.project", "_load"), ("aicad.project", "_construct"), ("aicad._build", "_record_tree"),
                 ("aicad._build", "check_parts"), ("aicad._build", "evaluate"), ("aicad._build", "_verdict_key"),
                 ("aicad._build", "_stored_verdicts"), ("aicad._build", "_verdicts"),
                 ("aicad._build", "_store_verdicts")]


def test_no_unkeyed_package_file_runs_while_a_build_computes_what_it_caches(tmp_path, monkeypatch):
    """The digest leaves out `UNKEYED` on the ground that none of its code
    runs while a cached value is computed: each skill's example (lints,
    checks, card rules, holes, a mechanism) is built with every such step
    profiled, and no function of an `UNKEYED` file may be called in one.
    Each `UNKEYED` module is imported first, so a call is a call, not its
    first import."""
    from aicad import skills
    from aicad.cache import _PACKAGE, _keyed

    package = Path(_PACKAGE)
    for file in package.rglob("*.py"):
        rel = file.relative_to(package).as_posix()
        if not _keyed(rel) and "/example/" not in rel:
            importlib.import_module(".".join(["aicad", *rel.removesuffix(".py").split("/")]).removesuffix(".__init__"))
    ran: set[str] = set()

    def note(frame, event, arg):
        if event == "call" and frame.f_code.co_filename.startswith(_PACKAGE):
            ran.add(Path(frame.f_code.co_filename).relative_to(package).as_posix())

    def profiled(fn):
        def inner(*args, **kwargs):
            outer = sys.getprofile()
            sys.setprofile(note)
            try:
                return fn(*args, **kwargs)
            finally:
                sys.setprofile(outer)
        return inner

    for module, name in _CACHED_STEPS:
        mod = importlib.import_module(module)
        monkeypatch.setattr(mod, name, profiled(getattr(mod, name)))
    for name in sorted(p.name for p in skills.PACKAGE_DIR.iterdir() if (p / "example").is_dir()):
        root = Path(shutil.copytree(skills.PACKAGE_DIR / name / "example", tmp_path / name))
        [part] = sorted((root / "parts").glob("*.py"))
        result = build_file(f"parts/{part.name}", root=root, cache=BuildCache(None))
        assert result.ok and result.cache["misses"], (name, str(result))
    assert {"kernel/evaluate.py", "kernel/lint.py", "checks.py", "cache.py", "verdicts.py"} <= ran
    assert sorted(rel for rel in ran if not _keyed(rel)) == []

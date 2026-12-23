"""Fuzz the project loader's shadow eviction (`aicad.project._evict_shadows`): for any project layout and any modules
the process holds, every module named under one of the project's top-level names and imported some other way (a
file outside aicad, the standard library and installed packages, no `__aicad_sha256__`) leaves `sys.modules`, and
so does an installed folder with no `__init__.py`; every other module stays: one under another name, one the loader
imported, one of an installed package.
`ci` profile in the suite; `--hypothesis-profile=fuzz` for more."""
import os
import sys
import sysconfig
import types

from hypothesis import given
from hypothesis import strategies as st

from aicad import project

NAMES = st.sampled_from(["lib", "parts", "variants", "util", "cfg", "helpers"])
KINDS = st.sampled_from(["foreign", "loaded", "installed", "installed-folder", "no-file"])


@given(tops=st.sets(NAMES, max_size=4),
       held=st.lists(st.tuples(NAMES, st.sampled_from(["", ".a", ".a.b"]), KINDS), max_size=10, unique_by=lambda t: t[:2]))
def test_only_foreign_modules_under_the_projects_names_are_evicted(tops, held, tmp_path_factory):
    root = tmp_path_factory.mktemp("proj")
    for name in tops:
        (root / name).mkdir()
    elsewhere = tmp_path_factory.mktemp("elsewhere")
    installed = sysconfig.get_paths()["purelib"]
    prefix = f"fuzz_{os.getpid()}_"
    made = {}
    for top, rest, kind in held:
        name = prefix + top + rest if top not in tops else top + rest
        module = types.ModuleType(name)
        if kind == "foreign":
            module.__file__ = str(elsewhere / f"{top}{rest}.py")
        elif kind == "loaded":
            module.__file__ = str(root / f"{top}{rest}.py")
            module.__aicad_sha256__ = "0" * 64
        elif kind == "installed":
            module.__file__ = os.path.join(installed, f"{top}{rest}.py")
        elif kind == "installed-folder":
            module.__path__ = [os.path.join(installed, *f"{top}{rest}".split("."))]
        made[name] = (module, kind, top in tops)
    saved = {n: sys.modules[n] for n in made if n in sys.modules}
    sys.modules.update({n: m for n, (m, _, _) in made.items()})
    try:
        project._evict_shadows(root)
        for name, (module, kind, ours) in made.items():
            evicted = name not in sys.modules
            assert evicted == (ours and kind in ("foreign", "installed-folder")), (name, kind, ours)
    finally:
        for name in made:
            sys.modules.pop(name, None)
        sys.modules.update(saved)

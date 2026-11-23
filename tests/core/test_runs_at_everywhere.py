"""Check levels (spec §3): every public function of aicad and its kits that declares a check takes `runs_at=`, the
same way (`@declares`, or `aicad.core.declaration.moved` by hand). Apart from `test_levels.py`, whose toy parts the
build cache keys by their module's code: this one imports modules by name."""
import importlib
import inspect

from aicad.core.declaration import Declaration
from aicad.kit import builtin_files


def test_every_public_function_that_declares_a_check_takes_runs_at():
    """Each public function of aicad and its kits that returns a declaration (its return annotation) takes `runs_at=`:
    wrapped by `@declares`, or passing it to `aicad.core.declaration.moved` itself."""
    names = ["aicad", "aicad.thread", *builtin_files().values()]
    # not declaring functions: one finds a declared check (`stiffness_of`), one builds the checks of a declared
    # `.checks()` (`check_of`, inside the gear specs' `@declares(many=True)`)
    helpers = {"aicad.kits.mech.check_of", "aicad.kits.vibration.stiffness_of"}
    missing = []
    for module in dict.fromkeys(names):
        for name, fn in vars(importlib.import_module(module)).items():
            if name.startswith("_") or not inspect.isfunction(fn):
                continue
            made = inspect.signature(fn).return_annotation
            if isinstance(made, type) and issubclass(made, Declaration) and not getattr(fn, "__declares__", False) \
                    and "runs_at" not in inspect.signature(fn).parameters:
                missing.append(f"{module}.{name}")
    assert sorted(set(missing) - helpers) == []

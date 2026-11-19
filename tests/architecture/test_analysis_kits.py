"""Analysis kits out of the core (analysis layer spec §2.8), as an import graph: no core module imports an analysis
kit, and no kit imports another. The kits are the registry's (`aicad.kit.kits()`, those with an analysis section), wherever they live: a kit
in `aicad.kits.<name>`, in `aicad.structure.modes` or anywhere else is covered, its package's modules with it, and a
new kit edits nothing here. The `declared` kit is the core's own facets (temperature, modulus), which the core reads.

An import counts in every spelling: `import a.b`, `from a import b` (the submodule `a.b` too), a relative import, an
import inside a function, and an `import_module("a.b")` or `__import__("a.b")` with a literal name. The core's one
way to a kit is the registry: `aicad.kit` finds the built-in kits' modules by name (one file each under
`aicad/builtin_kits/`), `load_builtin` imports them, and kernel functions are named as `"module:function"`
strings a kit gives."""
import ast

import pytest

from tests.architecture import source


def _registry() -> dict:
    """kit name -> its module, every registered kit with an analysis section but the core's own `declared` one."""
    from aicad.analysis.kits import has_analysis
    from aicad.kit import kits

    return {k.name: k.module for k in kits() if k.name != "declared" and has_analysis(k)}


def _kit_of(module: str, kits: dict) -> str | None:
    for name, root in kits.items():
        if module == root or module.startswith(root + "."):
            return name
    return None


def imported(m) -> set:
    """Every module `m` imports, in any spelling (the module docstring's)."""
    is_package = m.path.name == "__init__.py"
    out = set()
    for node in ast.walk(m.tree):
        if isinstance(node, ast.Import):
            out.update(a.name for a in node.names)
        elif isinstance(node, ast.ImportFrom):
            base = source._resolve(node, m.name, is_package)
            out.add(base)
            out.update(f"{base}.{a.name}" for a in node.names if a.name != "*")
        elif isinstance(node, ast.Call) and node.args and isinstance(node.args[0], ast.Constant) \
                and isinstance(node.args[0].value, str):
            fn = node.func
            called = fn.id if isinstance(fn, ast.Name) else fn.attr if isinstance(fn, ast.Attribute) else ""
            if called in ("import_module", "__import__"):
                out.add(node.args[0].value)
    return out


def _edges() -> list:
    """`(importer, its kit or None, imported module, the imported module's kit)`: each import of a kit's module."""
    kits = _registry()
    out = []
    for m in source.modules().values():
        own = _kit_of(m.name, kits)
        for name in sorted(imported(m)):
            theirs = _kit_of(name, kits)
            if theirs is not None and theirs != own:
                out.append((m.name, own, name, theirs))
    return out


def test_no_core_module_imports_an_analysis_kit():
    found = [(m, name) for m, own, name, _ in _edges() if own is None]
    assert not found, f"core modules importing an analysis kit (read the registry, aicad.analysis.kits): {found}"


def test_no_kit_imports_another():
    """Kits compose by facet name (`aicad.analysis.kernel.compose`), never by importing each other."""
    found = [(m, name) for m, own, name, _ in _edges() if own is not None]
    assert not found, f"analysis kits importing another kit: {found}"


def test_the_registry_has_the_built_in_kits_and_their_modules_exist():
    kits = _registry()
    assert {"electrics", "thermal"} <= set(kits)
    names = set(source.modules())
    for module in kits.values():
        assert module in names, module


def _module(text: str, name: str = "aicad.somewhere.core"):
    tree = ast.parse(text)
    return source.Module(name, source.SRC / (name.replace(".", "/") + ".py"), text, tree)


@pytest.mark.parametrize("text", [
    "import aicad.kits.thermal",
    "from aicad.kits import thermal",
    "from aicad.kits.thermal.kernel.thermal_reader import network_of",
    "def f():\n    from aicad.kits.thermal.kernel.thermal_reader import measure_temps",  # inside a function
    "from importlib import import_module\nimport_module('aicad.kits.electrics_facets.kernel.heat_reader')",
    "__import__('aicad.kits.thermal.thermal_network')",  # a module inside a kit's package
])
def test_every_spelling_of_an_import_is_caught(text):
    kits = _registry()
    assert any(_kit_of(name, kits) for name in imported(_module(text))), text


def test_a_kit_anywhere_is_covered():
    """A kit living outside `aicad.kits` (a vibration kit as `aicad.structure.modes`) is read from the registry, not
    by its path: a core module importing it is caught."""
    kits = {**_registry(), "modes": "aicad.structure.modes"}
    got = {name for name in imported(_module("from aicad.structure import modes\nimport aicad.structure.data"))}
    assert [n for n in got if _kit_of(n, kits) == "modes"] == ["aicad.structure.modes"]

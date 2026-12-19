"""No shims (open core O1, Daniel 2026-11-19: "no need for deprecations"): a module that moves takes every caller with
it, and its old path goes. So no module of aicad's is only an alias of another (`sys.modules[__name__] = ...`), and no
module-level `__getattr__` serves names from another module under this module's name. A package's `__getattr__` that
loads its own submodules on first use (`aicad.analysis`, `aicad.cards`, the CNC kit) is not a shim: every module it
names is the package's own.

Pure Python: reads the sources by `ast`, imports nothing of aicad's."""
import ast

from tests.architecture.source import modules

TOOLS = ("importlib", "aicad.errors")  # what a lazy load uses (import_module, the AttributeError raised): not a target


def _rebinds_sys_modules(tree: ast.Module) -> bool:
    """Whether the module, at its top level, assigns into `sys.modules`."""
    for node in tree.body:
        if isinstance(node, (ast.Assign, ast.AugAssign, ast.AnnAssign)):
            targets = node.targets if isinstance(node, ast.Assign) else [node.target]
            for t in targets:
                if isinstance(t, ast.Subscript) and ast.unparse(t.value) == "sys.modules":
                    return True
    return False


def _strings(node, tree: ast.Module) -> set[str]:
    """The string constants `node` holds, and those of the module-level names it reads (a `_NAMES` table)."""
    out = {n.value for n in ast.walk(node) if isinstance(n, ast.Constant) and isinstance(n.value, str)}
    read = {n.id for n in ast.walk(node) if isinstance(n, ast.Name)}
    for top in tree.body:
        if isinstance(top, ast.Assign) and any(isinstance(t, ast.Name) and t.id in read for t in top.targets):
            out |= {n.value for n in ast.walk(top.value) if isinstance(n, ast.Constant) and isinstance(n.value, str)}
    return out


def _forwards_to(name: str, tree: ast.Module, is_package: bool) -> set[str]:
    """The modules outside `name` (outside its package, for a package) that its module-level `__getattr__` serves
    names from: one that reads the asked name off a module (`getattr(<module>, name)`) or returns an imported module,
    by the modules it imports and the dotted module names among its strings (an `import_module` table). A
    `__getattr__` assigned from a call (a factory that forwards, `moved_names(...)`) is a forward to that call."""
    found = set()
    for node in tree.body:
        if isinstance(node, ast.Assign) and any(isinstance(t, ast.Name) and t.id == "__getattr__" for t in node.targets):
            found.add(ast.unparse(node.value))
        if not (isinstance(node, ast.FunctionDef) and node.name == "__getattr__" and node.args.args):
            continue
        asked = node.args.args[0].arg
        calls = [c for c in ast.walk(node) if isinstance(c, ast.Call)]
        reads = any(ast.unparse(c.func) == "getattr" and len(c.args) > 1 and ast.unparse(c.args[1]) == asked
                    for c in calls)
        loads = any(ast.unparse(c.func).endswith("import_module") for c in calls)
        if not (reads or loads):
            continue  # a value computed on first use (a lazily computed value), not another module's name
        for sub in ast.walk(node):
            if isinstance(sub, ast.ImportFrom) and sub.module and not sub.level:
                found |= {f"{sub.module}.{a.name}" for a in sub.names}
            elif isinstance(sub, ast.Import):
                found |= {a.name for a in sub.names}
        found |= {s.rstrip(".") for s in _strings(node, tree) if s.startswith("aicad.") and " " not in s}
    return {m for m in found if not (m == name or (is_package and m.startswith(name + ".")) or m.startswith(TOOLS))}


def test_no_module_only_rebinds_sys_modules():
    found = sorted(name for name, m in modules().items() if _rebinds_sys_modules(m.tree))
    assert not found, f"modules that alias another through sys.modules (move the callers and delete them): {found}"


def test_no_module_getattr_forwards_to_another_module():
    found = {name: sorted(got) for name, m in modules().items()
             if (got := _forwards_to(name, m.tree, m.path.name == "__init__.py"))}
    assert not found, f"module __getattr__s that serve another module's names (import them from there): {found}"


def test_the_detectors_catch_a_shim():
    alias = ast.parse('"""Moved."""\nimport sys\n\nfrom aicad.kits.cnc import tools as _moved\n\n'
                      'sys.modules[__name__] = _moved\n')
    assert _rebinds_sys_modules(alias)
    moved = ast.parse('def __getattr__(name):\n    from importlib import import_module\n\n'
                      '    return getattr(import_module("aicad.library.catalogue_search"), name)\n')
    assert _forwards_to("aicad.catalog", moved, True) == {"aicad.library.catalogue_search"}
    lazy = ast.parse('_NAMES = {"Kit": "aicad.kits.toy.kit"}\n\n\ndef __getattr__(name):\n'
                     '    return getattr(import_module(_NAMES[name]), name)\n')
    assert _forwards_to("aicad.kits.toy", lazy, True) == set()
    assert _forwards_to("aicad.kits.toy", ast.parse("__getattr__ = moved_names(__name__, {})\n"), False)

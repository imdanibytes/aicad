"""Kits out of the core and between each other (open core spec §4.2, analysis layer spec §2.8), as an import graph:

- a kit imports another kit's package only when it lists it in its `requires` (sewn on weld, cnc on mech);
- the core (`src/aicad` outside the kits, a skill's example project aside) imports no kit: an analysis kit never, and
  the domain kits only where `ALLOWED` records it today, exactly (a ratchet: an import added fails, one removed fails
  too, so the record is lowered with it; the spec's O2-O5 move these into their kits).

The kits are the registry's (`aicad.kit.kits()`), wherever they live: a kit in `aicad.kits.<name>`, in
`aicad.structure.modes` or anywhere else is covered, its package's modules with it, and a new kit edits nothing here.
The `declared` kit is the core's own facets (temperature, modulus), which the core reads.

An import counts in every spelling: `import a.b`, `from a import b` (the submodule `a.b` too), a relative import, an
import inside a function, an `import_module("a.b")` or `__import__("a.b")` with a literal name, and a string that is a
module's name or a `"module:attr"` (a lazy name, a measurer, a pack), docstrings aside. The core's one
way to a kit is the registry: `aicad.kit` finds the built-in kits' modules by name (one file each under
`aicad/builtin_kits/`), `load_builtin` imports them, and kernel functions are named as `"module:function"` strings a
kit gives."""
import ast
import re

import pytest

from tests.architecture import source

# core module -> (the kits it imports, why it still does)
_BY_NAME = "imports a process's module by name (O2 T3: a Process hook in its place)"
_MECH = "the core's engineering reads the mech kit's drives, belts, slides and gears (to move behind traits, O5)"
ALLOWED = {
    # named by a string the code reads by (a lazy name, a "module:attr", a module's name checked): O2/O5 lower these
    "aicad": (("cnc", "mould"), "the top-level lazy names: controller_ok from the cnc kit (O5's catalog split); Mould "
                                "and Parting from the mould kit (O2 T3)"),
    "aicad._build": (("machining", "mech", "wood"), "the mech-import hint reads a part file's imports of aicad.kits.mech; "
                     "the cnc and wood calls round a build (O2 T3: Process.build)"),
    "aicad.kernel.fab_export": (("cnc",), "KIT_PACKS names the cnc kit's controller/ pack (O2: a kit's pack section)"),
    "aicad.actions": (("sheet",), _BY_NAME),
    "aicad.cables.clip_rules": (("machining",), "a clip's printed host's tap relief reads the cnc rules (O3)"),
    "aicad.drawing.kernel.drawing": (("cast", "framing", "machining", "weld"), _BY_NAME),
    "aicad.drawing.kernel.drawing_flat": (("sheet",), _BY_NAME),
    "aicad.hole.kernel.hole_edge": (("machining",), "the cnc lints' helpers (O2 T3: kernel/lint_common.py)"),
    "aicad.kernel.cnc_brep": (("machining",), "the cnc rules' holder and pocket depth (O2 T3: kernel/lint_common.py)"),
    "aicad.kernel.export": (("sheet",), _BY_NAME),
    "aicad.kernel.fab_bom": (("framing",), _BY_NAME),
    "aicad.kernel.feature_apply": (("sheet",), _BY_NAME),
    "aicad.kernel.lint_common": (("machining",), _BY_NAME),
    "aicad.process": (("machining",), "shop_of reads the cnc rules' shop check (O3: [cnc] settings in their kit)"),
    "aicad.profile": (("cut", "machining", "wood"), "the process sections' readers (O3: settings in their kits)"),
    "aicad.supply": (("machining",), "the supply's materials read the cnc rules' metals and woods (O3)"),
    "aicad.wood_layout": (("framing",), "the wood cut list's layout packs as the sheet goods' nest does (O2 T3)"),
    "aicad.cables.cable": (("mech",), _MECH),
    "aicad.cables.ok": (("mech",), _MECH),
    "aicad.catalog_search": (("cnc",), "the catalogue's rows, the cnc kit's tools among them (O5's catalog split)"),
    "aicad.checks": (("mech",), _MECH),
    "aicad.drawing.kernel.drawing_auto": (("fluid", "mech"), "drawings dimension glands and fits (O2 drawing notes)"),
    "aicad.electrics.elec_help": (("cnc", "mech"), "the electrics page names homing and trips_ok"),
    "aicad.hole.kernel.fab_holes": (("mech",), "a hole's declared fit (mech.fits) in the hole table"),
    "aicad.kernel.access": (("mech",), _MECH),
    "aicad.kernel.belts": (("mech",), _MECH),
    "aicad.kernel.build_order": (("composite", "weld"), "a build order's permanent joins (wound plies, welds)"),
    "aicad.kernel.evaluate": (("mech",), _MECH),
    "aicad.kernel.fields": (("flex",), "render --field reads a flex mechanism's solve"),
    "aicad.kernel.flexures": (("flex",), "the flexure solve's kernel side"),
    "aicad.kernel.frame_model": (("mech",), _MECH),
    "aicad.kernel.loads": (("mech",), _MECH),
    "aicad.kernel.measure.grid": (("mech",), _MECH),
    "aicad.kernel.measure.run": (("fdm", "mech", "wood"), "the measure loop's kit checks (seams, slides, movement)"),
    "aicad.kernel.measure.sweep": (("mech",), _MECH),
    "aicad.kernel.measure.sweep_bands": (("mech",), _MECH),
    "aicad.kernel.overlaps": (("mech",), _MECH),
    "aicad.kernel.split_bores": (("mech",), _MECH),
    "aicad.kits": (("composite", "framing", "weld", "wood"), "kit joints' permanent pairs for the build order"),
    "aicad.parts": (("cnc",), "the catalogue sells the cnc kit's parts (O5's catalog split)"),
    "aicad.structure.holds": (("fdm", "mech"), "holds_ok reads print splits' seams and drives"),
    "aicad.structure.kernel.stiffness_loops": (("cnc", "mech"), "the mech kit's slides; ENDS names the cnc kit's "
                                               "ToolEnd, the stiffness ends a measure reads (O5)"),
    "aicad.structure.kernel.structure_measured": (("mech",), _MECH),
    "aicad.structure.kernel.structure_readings": (("mech",), _MECH),
    "aicad.structure.stiffness": (("mech",), _MECH),
    "aicad.thread.power": (("mech",), _MECH),
}


def _kits() -> dict:
    """kit name -> its `Kit`, every registered kit's but the core's own `declared` one."""
    from aicad.kit import kits

    return {k.name: k for k in kits() if k.name != "declared"}


def _registry() -> dict:
    return {name: k.module for name, k in _kits().items()}


def _kit_of(module: str, kits: dict) -> str | None:
    for name, root in kits.items():
        if module == root or module.startswith(root + "."):
            return name
    return None


# a string that is a module's name, or a `"module:attr"` (a kernel function, a measurer, a section's handler)
NAMED = re.compile(r"aicad(?:\.\w+)+(?::\w+)?")


def _docstrings(tree) -> set:
    """The ids of the docstring constants of `tree` (its module's, classes' and functions')."""
    out = set()
    for node in ast.walk(tree):
        if isinstance(node, (ast.Module, ast.ClassDef, ast.FunctionDef, ast.AsyncFunctionDef)) and node.body:
            first = node.body[0]
            if isinstance(first, ast.Expr) and isinstance(first.value, ast.Constant):
                out.add(id(first.value))
    return out


def imported(m) -> set:
    """Every module `m` imports, in any spelling (the module docstring's), and every module a string of it names
    (`"aicad.kits.cnc.homing"`, `"aicad.kits.cnc.homing:GRBL"`, docstrings aside): a name the code reads by is a
    dependency as much as an import."""
    is_package = m.path.name == "__init__.py"
    out = set()
    docs = _docstrings(m.tree)
    for node in ast.walk(m.tree):
        if isinstance(node, ast.Constant) and isinstance(node.value, str) and id(node) not in docs \
                and NAMED.fullmatch(node.value.strip()):
            out.add(node.value.strip().partition(":")[0])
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
        if m.name.startswith("aicad.skills."):  # a skill's example project is a user's, importing kits as one does
            continue
        own = _kit_of(m.name, kits)
        for name in sorted(imported(m)):
            theirs = _kit_of(name, kits)
            if theirs is not None and theirs != own:
                out.append((m.name, own, name, theirs))
    return out


def test_a_kit_imports_only_the_kits_it_requires():
    kits = _kits()
    found = sorted({(m, own, theirs) for m, own, _, theirs in _edges()
                    if own is not None and theirs not in kits[own].requires})
    assert not found, f"kits importing a kit they do not list in requires= (module, kit, imported kit): {found}"


def test_every_requirement_is_imported():
    """A kit's requires= names only kits it builds on: each one it imports (none listed for nothing)."""
    used = {(own, theirs) for _, own, _, theirs in _edges() if own is not None}
    idle = sorted((k.name, r) for k in _kits().values() for r in k.requires if (k.name, r) not in used)
    assert not idle, f"requires= naming a kit the kit never imports: {idle}"


def test_the_core_imports_no_kit_beyond_the_record():
    got: dict = {}
    for m, own, _, theirs in _edges():
        if own is None:
            got.setdefault(m, set()).add(theirs)
    want = {m: set(kits) for m, (kits, _) in ALLOWED.items()}
    added = {m: sorted(k - want.get(m, set())) for m, k in got.items() if k - want.get(m, set())}
    gone = {m: sorted(k - got.get(m, set())) for m, k in want.items() if k - got.get(m, set())}
    assert not added, f"core modules importing a kit (read the registry, aicad.kit, or move the code): {added}"
    assert not gone, f"core imports of a kit gone: lower ALLOWED with them: {gone}"


def test_the_core_imports_no_analysis_kit():
    from aicad.analysis.kits import has_analysis

    analysing = {name for name, k in _kits().items() if has_analysis(k)}
    assert not analysing & {k for kits, _ in ALLOWED.values() for k in kits}
    found = [(m, name) for m, own, name, theirs in _edges() if own is None and theirs in analysing]
    assert not found, f"core modules importing an analysis kit: {found}"


def test_the_registry_has_every_kit_package_and_their_modules_exist():
    import pkgutil

    import aicad.kits

    kits = _registry()
    packages = {f"aicad.kits.{m.name}" for m in pkgutil.iter_modules(aicad.kits.__path__) if not m.name.startswith("_")}
    assert packages <= set(kits.values()), sorted(packages - set(kits.values()))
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
    "RUN = 'aicad.kits.thermal.kernel.thermal_reader:network_of'",  # a "module:attr" read on first use
    "PACKS = ('aicad.kits.thermal',)",  # a module's name
])
def test_every_spelling_of_an_import_is_caught(text):
    kits = _registry()
    assert any(_kit_of(name, kits) for name in imported(_module(text))), text


def test_a_docstring_or_a_sentence_naming_a_kit_is_no_dependency():
    kits = _registry()
    text = ('"""Reads `aicad.kits.thermal`."""\ndef f():\n    """aicad.kits.thermal.kernel:run"""\n'
            '    return "see aicad.kits.thermal for more"')
    assert not [n for n in imported(_module(text)) if _kit_of(n, kits)]


def test_a_kit_anywhere_is_covered():
    """A kit living outside `aicad.kits` (a vibration kit as `aicad.structure.modes`) is read from the registry, not
    by its path: a core module importing it is caught."""
    kits = {**_registry(), "modes": "aicad.structure.modes"}
    got = {name for name in imported(_module("from aicad.structure import modes\nimport aicad.structure.data"))}
    assert [n for n in got if _kit_of(n, kits) == "modes"] == ["aicad.structure.modes"]

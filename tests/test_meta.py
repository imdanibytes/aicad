"""Meta-tests over aicad's own source: every error and diagnostic code is
a known one, and the pure-Python layers never import OCP or the kernel."""
import ast
import re
from pathlib import Path

import pytest

from aicad.diagnostics import ADVISORY, INTERNAL, allowable, stopping

SRC = Path(__file__).parents[1] / "src" / "aicad"
KEBAB = re.compile(r"^[a-z]+(-[a-z]+)*$")


def _modules():
    for path in sorted(SRC.rglob("*.py")):
        parts = path.relative_to(SRC.parent).with_suffix("").parts
        yield ".".join(parts[:-1] if parts[-1] == "__init__" else parts), path


def _const(node) -> str | None:
    return node.value if isinstance(node, ast.Constant) and isinstance(node.value, str) else None


def _codes(tree: ast.AST) -> set[str]:
    """Every code string in a module: `code = "..."` class attributes,
    `code="..."` keywords, `code="..."` parameter defaults, the code argument
    of `Diagnostic(level, code, ...)` / `diag(level, code, ...)`, and
    constants named `*CODE*` (`USER_CODE_ERROR`)."""
    found = set()
    for node in ast.walk(tree):
        if isinstance(node, ast.Assign) and len(node.targets) == 1 and isinstance(node.targets[0], ast.Name):
            name = node.targets[0].id
            if name == "code" or (name.isupper() and "CODE" in name):
                found.add(_const(node.value))
        elif isinstance(node, ast.keyword) and node.arg == "code":
            found.add(_const(node.value))
        elif isinstance(node, ast.Call) and getattr(node.func, "id", None) in ("Diagnostic", "diag", "_diag"):
            if len(node.args) > 1:
                found.add(_const(node.args[1]))
        elif isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)):
            args = node.args.args + node.args.kwonlyargs
            defaults = [None] * (len(node.args.args) - len(node.args.defaults)) + node.args.defaults
            defaults += node.args.kw_defaults
            for arg, default in zip(args, defaults):
                if arg.arg == "code" and default is not None:
                    found.add(_const(default))
    return found - {None}


def test_every_code_in_the_source_is_known():
    codes = set()
    for _, path in _modules():
        codes |= _codes(ast.parse(path.read_text()))
    # the collector really finds codes of every kind
    assert {"thin-wall", "unused-port", "unit-mismatch", "bad-profile", "user-code-error", "no-effect"} <= codes
    known = set(allowable()) | stopping() | INTERNAL | ADVISORY
    assert codes - known == set(), ("add these to allowable(), STOPPING, INTERNAL or ADVISORY in aicad.diagnostics, "
                                    "or a kit's Kit(warnings=) or Kit(stops=)")
    assert all(KEBAB.match(c) for c in codes), codes


def test_code_sets_are_disjoint_and_kebab_case():
    sets = [set(allowable()), stopping(), INTERNAL, ADVISORY]
    for i, a in enumerate(sets):
        for b in sets[i + 1:]:
            assert not (a & b), a & b
    assert all(KEBAB.match(c) for c in set().union(*sets))


# --- layering -------------------------------------------------------------------------------------

PURE = ("aicad.errors", "aicad.diagnostics", "aicad.checks", "aicad.profile", "aicad.catalog", "aicad.cards", "aicad.core",
        "aicad.refs", "aicad.client", "aicad.tree", "aicad.paths", "aicad.measure_parse", "aicad.replies",
        "aicad.mcp_server", "aicad.reference", "aicad.guides", "aicad.prompts", "aicad.kits", "aicad.lints",
        "aicad._dirs", "aicad.skills", "aicad.compare", "aicad.trace", "aicad.timing", "aicad.verdicts", "aicad.thread",
        "aicad.parts", "aicad.access", "aicad.help_pages", "aicad.structure", "aicad.help_names",
        "aicad.help_find", "aicad.fab", "aicad.cables", "aicad.electrics",
        "aicad.analysis")
PURE_MODULES = [(name, path) for name, path in _modules() if any(name == p or name.startswith(p + ".") for p in PURE)
                and ".kernel" not in name]  # a domain package's kernel side (`aicad.cables.kernel`) is not pure


def test_every_pure_layer_has_modules():
    names = {name for name, _ in PURE_MODULES}
    for layer in PURE:
        assert any(n == layer or n.startswith(layer + ".") for n in names), layer


def _imports(tree: ast.AST, module: str) -> set[str]:
    out = set()
    for node in ast.walk(tree):
        if isinstance(node, ast.Import):
            out |= {a.name for a in node.names}
        elif isinstance(node, ast.ImportFrom):
            if node.level:  # relative: resolve against this module's package
                base = module.split(".")
                package = base if Path(dict(_modules())[module]).name == "__init__.py" else base[:-1]
                package = package[: len(package) - (node.level - 1)]
                out.add(".".join(package + ([node.module] if node.module else [])))
            else:
                out.add(node.module or "")
            out |= {f"{node.module}.{a.name}" for a in node.names if node.module}
    return out


# pure modules that may use shapely's planar booleans (never OCP, the kernel or sectionproperties): the grown body's
# layout lays its ground structure over a planar space minus avoid (grown bodies plan T1, which names shapely)
SHAPELY_OK = {"aicad.core.grow_layout"}


@pytest.mark.parametrize("module, path", PURE_MODULES, ids=[name for name, _ in PURE_MODULES])
def test_pure_layers_never_import_ocp_or_the_kernel(module, path):
    """R3 plan: nor the kernel's section solve (sectionproperties, shapely), imported by `aicad.structure.kernel.warping`."""
    imported = _imports(ast.parse(path.read_text()), module)
    bad = {m for m in imported if m in ("OCP", "aicad.kernel", "sectionproperties", "shapely")
           or m.startswith(("OCP.", "aicad.kernel", "sectionproperties.", "shapely."))}
    if module in SHAPELY_OK:
        bad = {m for m in bad if m != "shapely" and not m.startswith("shapely.")}
    assert not bad, f"{module} imports {sorted(bad)}"


# --- the spec -------------------------------------------------------------------------------------

SPEC = Path(__file__).parents[1] / "docs" / "superpowers" / "specs" / "2026-09-26-aicad-design.md"


def test_spec_4_2_lists_every_code():
    """§4.2 names every code aicad reports (spec §4.2: "Every code aicad
    reports, with its level"), and the internal ones."""
    text = SPEC.read_text()
    section = text[text.index("### 4.2 Two tiers of feedback"):text.index("### 4.3 Structured results")]
    listed = set(re.findall(r"`([a-z]+(?:-[a-z]+)*)`", section))
    missing = (set(allowable()) | stopping() | INTERNAL | ADVISORY) - listed
    assert missing == set(), f"add these codes to spec §4.2: {sorted(missing)}"

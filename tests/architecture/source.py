"""A parsed view of `src/aicad` for the architecture tests (the design audit of 2026-11-08,
https://claude.ai/artifact/ETkmRFNLXu1fZWZxHU64A8): every module's AST, its imports (module-level and
function-local, relative ones resolved) and the measures the audit counted.

Pure Python: reads the source, never imports aicad. `measures()` is what `ceilings.json` records
(`tools/audit_ceilings.py`)."""
import ast
import re
from dataclasses import dataclass, field
from functools import cache
from pathlib import Path

SRC = Path(__file__).resolve().parents[2] / "src" / "aicad"

# the subpackages the import graph is drawn between; a top-level module is its own node
SUBPACKAGES = ("core", "catalog", "cards", "refs", "thread", "hole", "parts", "kits", "structure", "fab", "drawing",
               "sim", "kernel", "skills", "guides", "cables", "electrics", "processes", "analysis")

MILESTONE_TAG = re.compile(r"\b(R[1-3] (?:fix|batch)|batch \d+|probe [a-z]\b|fix batch|review:)")


@dataclass
class Module:
    name: str           # dotted: aicad.kernel.lint
    path: Path
    text: str
    tree: ast.AST
    top: set = field(default_factory=set)    # imported modules, module level
    lazy: set = field(default_factory=set)   # imported modules, inside a function

    @property
    def lines(self) -> int:
        return self.text.count("\n") + 1

    @property
    def package(self) -> str:
        """The import-graph node: `aicad.<subpackage>` for a module inside one, else the module itself."""
        parts = self.name.split(".")
        return ".".join(parts[:2]) if len(parts) > 1 and parts[1] in SUBPACKAGES else self.name


def _name_of(path: Path) -> str:
    parts = path.relative_to(SRC.parent).with_suffix("").parts
    return ".".join(parts[:-1] if parts[-1] == "__init__" else parts)


def _resolve(node: ast.ImportFrom, module: str, is_package: bool) -> str:
    if not node.level:
        return node.module or ""
    base = module.split(".") if is_package else module.split(".")[:-1]
    base = base[: len(base) - (node.level - 1)]
    return ".".join(base + ([node.module] if node.module else []))


def _imports(m: Module):
    is_package = m.path.name == "__init__.py"

    def visit(node, inside: bool):
        for child in ast.iter_child_nodes(node):
            fn = isinstance(child, (ast.FunctionDef, ast.AsyncFunctionDef, ast.Lambda))
            if isinstance(child, ast.Import):
                (m.lazy if inside else m.top).update(a.name for a in child.names)
            elif isinstance(child, ast.ImportFrom):
                (m.lazy if inside else m.top).add(_resolve(child, m.name, is_package))
            elif isinstance(child, ast.If) and _type_checking(child):
                continue  # typing-only imports are not dependencies
            visit(child, inside or fn)

    visit(m.tree, False)


def _type_checking(node: ast.If) -> bool:
    t = node.test
    return (isinstance(t, ast.Name) and t.id == "TYPE_CHECKING") or (
        isinstance(t, ast.Attribute) and t.attr == "TYPE_CHECKING")


def is_alias(tree: ast.Module) -> bool:
    """Whether a module is only an alias shim: an old path kept as the module that moved (its docstring, `import
    sys`, `from <pkg> import <mod> as _moved`, `sys.modules[__name__] = _moved`, nothing else). A module with code of
    its own beside such a line is a module, read like any other (E7 review: a core module could opt out by it)."""
    body = list(tree.body)
    if body and isinstance(body[0], ast.Expr) and isinstance(body[0].value, ast.Constant) and \
            isinstance(body[0].value.value, str):
        body = body[1:]
    if len(body) != 3:
        return False
    imp, frm, assign = body
    return (isinstance(imp, ast.Import) and [a.name for a in imp.names] == ["sys"]
            and isinstance(frm, ast.ImportFrom) and len(frm.names) == 1 and frm.names[0].asname == "_moved"
            and isinstance(assign, ast.Assign) and ast.unparse(assign) == "sys.modules[__name__] = _moved")


@cache
def modules() -> dict[str, Module]:
    out = {}
    for path in sorted(SRC.rglob("*.py")):
        text = path.read_text(encoding="utf-8")
        tree = ast.parse(text)
        if is_alias(tree):
            continue  # an old path kept as an alias of the module that moved: not a module of its own
        m = Module(_name_of(path), path, text, tree)
        _imports(m)
        out[m.name] = m
    return out


def internal(names) -> set[str]:
    return {n for n in names if n == "aicad" or n.startswith("aicad.")}


def owner(name: str) -> str:
    """The import-graph node an imported name belongs to."""
    parts = name.split(".")
    if len(parts) > 1 and parts[1] in SUBPACKAGES:
        return ".".join(parts[:2])
    mods = modules()
    while parts and ".".join(parts) not in mods:
        parts.pop()
    return ".".join(parts) or name


def package_graph(lazy: bool = True) -> dict[str, set[str]]:
    """Subpackage -> the subpackages it imports (module-level, and function-local when `lazy`); only edges between
    two subpackages (`aicad.<sub>`), top-level modules left out."""
    graph: dict[str, set[str]] = {}
    for m in modules().values():
        src = m.package
        if src.count(".") != 1 or src.split(".")[1] not in SUBPACKAGES:
            continue
        for imported in internal(m.top | (m.lazy if lazy else set())):
            dst = owner(imported)
            if dst != src and dst.count(".") == 1 and dst.split(".")[1] in SUBPACKAGES:
                graph.setdefault(src, set()).add(dst)
    return graph


def cycles(graph: dict[str, set[str]]) -> list[tuple[str, str]]:
    """The pairs of nodes that reach each other (both directions of a strongly connected component)."""
    def reach(a):
        seen, todo = set(), [a]
        while todo:
            for b in graph.get(todo.pop(), ()):
                if b not in seen:
                    seen.add(b)
                    todo.append(b)
        return seen

    reached = {a: reach(a) for a in graph}
    return sorted((a, b) for a in graph for b in reached[a] if a < b and a in reached.get(b, ()))


def defs(m: Module, kinds=(ast.FunctionDef, ast.ClassDef)) -> list[ast.AST]:
    return [n for n in m.tree.body if isinstance(n, kinds)]


def getattr_defaults() -> list[tuple[str, str, str]]:
    """Every `getattr(x, "name", default)` with a literal name: (module, source of x, name)."""
    out = []
    for m in modules().values():
        for node in ast.walk(m.tree):
            if (isinstance(node, ast.Call) and isinstance(node.func, ast.Name) and node.func.id == "getattr"
                    and len(node.args) == 3 and isinstance(node.args[1], ast.Constant)
                    and isinstance(node.args[1].value, str)):
                out.append((m.name, ast.unparse(node.args[0]), node.args[1].value))
    return out


def reused_basenames() -> dict[str, list[str]]:
    """Module file names (not `__init__.py`, not the per-package `help.py`) used in more than one package."""
    seen: dict[str, list[str]] = {}
    for m in modules().values():
        if m.path.name not in ("__init__.py", "help.py"):
            seen.setdefault(m.path.name, []).append(m.name)
    return {k: v for k, v in sorted(seen.items()) if len(v) > 1}


def copied_functions() -> list[list[tuple[str, str]]]:
    """Module-level functions whose bodies are the same in more than one module (docstrings left out, parameters and
    the function's own name renamed, bodies under 40 characters ignored): each group as `[(module, name), ...]`."""
    found: dict[tuple[str, str], list] = {}
    for m in modules().values():
        for d in defs(m, ast.FunctionDef):
            body = [b for b in d.body if not (isinstance(b, ast.Expr) and isinstance(b.value, ast.Constant))]
            if not body or d.decorator_list:
                continue
            text, sig = ast.unparse(ast.Module(body=body, type_ignores=[])), ast.unparse(d.args)
            names = [a.arg for a in d.args.posonlyargs + d.args.args + d.args.kwonlyargs]
            for i, a in enumerate(names):
                text, sig = re.sub(rf"\b{a}\b", f"_a{i}", text), re.sub(rf"\b{a}\b", f"_a{i}", sig)
            text = re.sub(rf"\b{d.name}\b", "_self", text)
            if len(text) >= 40:
                found.setdefault((sig, text), []).append((m.name, d.name))
    return [v for v in found.values() if len({mod for mod, _ in v}) > 1]


def context_var_modules() -> dict[str, int]:
    out = {}
    for m in modules().values():
        n = sum(1 for node in ast.walk(m.tree) if isinstance(node, ast.Call)
                and getattr(node.func, "id", getattr(node.func, "attr", None)) == "ContextVar")
        if n:
            out[m.name] = n
    return out


def milestone_tags() -> dict[str, int]:
    out = {}
    for m in modules().values():
        n = len(MILESTONE_TAG.findall(m.text))
        if n:
            out[m.name] = n
    return out


# the one core module that names the analysis kits: their list (analysis layer spec §2.8)
KIT_LIST = "aicad.analysis.builtin_kits"


def _kit_calls(m: Module) -> list:
    return [n for n in ast.walk(m.tree) if isinstance(n, ast.Call) and getattr(n.func, "id", None) == "AnalysisKit"]


def _strings(node) -> list:
    return [n.value for n in ast.walk(node) if isinstance(n, ast.Constant) and isinstance(n.value, str)]


@cache
def kit_terms() -> dict[str, tuple]:
    """Each analysis kit under `aicad.kits` (a module calling `AnalysisKit(...)`, read from the source): its module,
    its codes (`Code("...")`'s first argument) and its `words`, the terms the core never names
    (tests/architecture/test_analysis_kits.py; the registry's `kits.words()` holds the same and more)."""
    out = {}
    for m in modules().values():
        if not m.name.startswith("aicad.kits."):
            continue
        for call in _kit_calls(m):
            kw = {k.arg: k.value for k in call.keywords}
            name = kw["name"].value if isinstance(kw.get("name"), ast.Constant) else m.name
            codes = [c.args[0].value for c in ast.walk(kw["codes"]) if isinstance(c, ast.Call) and c.args
                     and isinstance(c.args[0], ast.Constant)] if "codes" in kw else []
            words = _strings(kw["words"]) if "words" in kw else []
            out[name] = tuple(dict.fromkeys((m.name, *codes, *words)))
    return out


def term_pattern(terms) -> re.Pattern:
    """A whole-word match of any of `terms` (a word joined by `-` or `_` to another is another word: `heat-set`,
    `M3_HEATSET`, `printed-near-heat` are not `heat`), in any case."""
    alts = sorted({re.escape(t) for t in terms}, key=len, reverse=True)
    return re.compile(r"(?<![\w-])(?:" + "|".join(alts) + r")(?![\w-])", re.I)


def kit_term_counts(terms=None) -> dict[str, int]:
    """Core module -> how often it names an analysis kit's terms (`kit_terms`), in its code, strings, docstrings and
    comments alike; the kits themselves (`aicad.kits`), the kit list (`KIT_LIST`) and alias shims (skipped by
    `modules`) aside."""
    terms = [t for ts in kit_terms().values() for t in ts] if terms is None else terms
    if not terms:
        return {}
    pattern = term_pattern(terms)
    return {m.name: n for m in modules().values()
            if not (m.name == "aicad.kits" or m.name.startswith("aicad.kits.")) and m.name != KIT_LIST
            and (n := len(pattern.findall(m.text)))}


@cache
def measures() -> dict[str, int]:
    """The counts `ceilings.json` caps: each may only go down."""
    mods = modules().values()
    gets = getattr_defaults()
    return {
        "lazy_internal_imports": sum(len(internal(m.lazy)) for m in mods),
        "package_cycles": len(cycles(package_graph())),
        "reused_basenames": len(reused_basenames()),
        "getattr_default_calls": len(gets),
        "getattr_default_names": len({g[2] for g in gets}),
        "modules_over_1500_lines": sum(1 for m in mods if m.lines > 1500),
        "copied_functions": sum(len(g) for g in copied_functions()),
        "context_var_modules": len(context_var_modules()),
        "milestone_tags": sum(milestone_tags().values()),
        # analysis layer spec §2.8: the core names no analysis kit (the kit list and the recorded exceptions aside)
        "core_kit_terms": sum(kit_term_counts().values()),
        "kernel_line_share_pct": round(100 * sum(m.lines for m in mods if m.name.startswith("aicad.kernel"))
                                       / sum(m.lines for m in mods)),
    }

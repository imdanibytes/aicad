"""What a kit may rely on (`public.txt`, one module a line) and what one reaches beyond it (`beyond`): a kit that keeps
to the list works with the next release, or the changelog says what to change.

`gone`: what it imports that this aicad no longer has. Pure Python: reads a kit's source and never runs it."""
import ast
from importlib import import_module
from importlib.util import find_spec
from pathlib import Path

LIST = Path(__file__).with_name("public.txt")
_AICAD = Path(__file__).parents[2]


def public() -> frozenset:
    """The modules a kit may import."""
    lines = (line.partition("#")[0].strip() for line in LIST.read_text(encoding="utf-8").splitlines())
    return frozenset(line for line in lines if line)


def _is_module(name: str) -> bool:
    at = _AICAD.joinpath(*name.split("."))
    return at.with_suffix(".py").is_file() or at.is_dir()


def imported(tree: ast.AST) -> list:
    """`(module, name or None, line)` of each of aicad's things a module's `tree` imports (an import of a submodule from
    its package is the submodule's), a `"module:function"` string aside: a kit names its own so."""
    out = []
    for node in ast.walk(tree):
        if isinstance(node, ast.Import):
            out += [(a.name, None, node.lineno) for a in node.names]
        elif isinstance(node, ast.ImportFrom) and not node.level:
            for a in node.names:
                whole = f"{node.module}.{a.name}"
                out.append((whole, None, node.lineno) if node.module.startswith("aicad") and _is_module(whole)
                           else (node.module, a.name, node.lineno))
    return [i for i in out if i[0].partition(".")[0] == "aicad"]


def names_of(text: str) -> list:
    """The names a module's source gives at its top level, private ones aside (a function, a class, an assignment, the
    keys of a `_LAZY` table)."""
    out: set = set()
    for node in ast.parse(text).body:
        if isinstance(node, (ast.FunctionDef, ast.ClassDef)):
            out.add(node.name)
            continue
        targets = node.targets if isinstance(node, ast.Assign) else [node.target] if isinstance(node, ast.AnnAssign) else []
        for t in (n for target in targets for n in ast.walk(target)):
            if isinstance(t, ast.Name) and isinstance(t.ctx, ast.Store):
                out.add(t.id)
                if t.id == "_LAZY":
                    out.update(c.value for c in ast.walk(node.value) if isinstance(c, ast.Constant)
                               and isinstance(c.value, str) and c.value.isidentifier() and c.value != "aicad")
    return sorted(n for n in out if not n.startswith("_"))


def gone(files) -> dict:
    """`"module.name"` -> `["file:line", ...]`, each name `files` import that the aicad installed does not have: what to
    change for this release. Imports the modules named."""
    out: dict = {}
    for file in files:
        for module, name, line in imported(ast.parse(Path(file).read_text(encoding="utf-8"))):
            if name == "*":
                continue
            try:
                there = name is None or hasattr(import_module(module), name)
            except ImportError:
                there = False
            if not there:
                out.setdefault(module if name is None else f"{module}.{name}", []).append(f"{Path(file).name}:{line}")
    return dict(sorted(out.items()))


def sources(module: str) -> list:
    """The Python files of the kit `module` (its package's, or the one module)."""
    spec = find_spec(module)
    if spec is None or not spec.origin:
        raise ModuleNotFoundError(f"no module {module!r}")
    file = Path(spec.origin)
    return sorted(file.parent.rglob("*.py")) if file.name == "__init__.py" else [file]


def beyond(files, kits: tuple = ("aicad.kits",)) -> dict:
    """aicad's module -> `["file:line", ...]`, each import in `files` of one that is not `public()`, or of a private
    name (`_x`). `kits`: the packages other kits live in, whose own names are theirs to keep (a kit's `requires`)."""
    ok, out = public(), {}
    for file in files:
        for module, name, line in imported(ast.parse(Path(file).read_text(encoding="utf-8"))):
            if any(module == k or module.startswith(k + ".") for k in kits):
                continue
            if module not in ok or (name is not None and name.startswith("_")):
                said = module if name is None or not name.startswith("_") else f"{module}.{name}"
                out.setdefault(said, []).append(f"{Path(file).name}:{line}")
    return dict(sorted(out.items()))

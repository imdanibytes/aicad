"""The project's own part classes, read from its source without running it (the `project` source).

Every `.py` file under the project root (hidden folders, `__pycache__`, `out`, `tests` and virtual environments left
out; `[catalog] local = ["parts", "lib"]` in project.toml narrows it to those folders) is parsed, never imported: a
class is a part when one of its bases is `Part`, `Assembly` or `Tool`, a part class aicad or a kit exports (by name),
or another part class of the project (found until nothing new is). Its params are its annotated class attributes
whose annotation is a quantity (`Length`, `Angle`, `Force`, `Pressure`, `Torque`) or a catalogue type (`Bolt`, ...),
each with its default's source text; its summary is its docstring's first line, else its module's.

A project module imports another by its path from the root (`from parts.knob import Knob`), so that is an entry's
`use`. Pure Python: never imports OCP or `aicad.kernel`, and never runs the project's code."""
import ast
import os
import re
import tomllib
from pathlib import Path

from aicad.library.entry import CatalogEntry, first_line

SKIP = ("__pycache__", "out", "tests", "venv", "node_modules")
ROOTS = ("Part", "Assembly", "Tool")
_UNIT = re.compile(r"\b(\d+(?:\.\d+)?) \* (mm|cm|m|um|inch|deg|rad|N|kN|Pa|kPa|MPa|bar|Nm)\b")
QUANTITIES = ("Length", "Angle", "Force", "Pressure", "Torque")


def project_root(start=None) -> Path | None:
    """The project root above `start` (default the working directory): the nearest directory holding project.toml,
    else None (no project: no local entries)."""
    here = Path(start or os.getcwd()).resolve()
    for d in (here, *here.parents):
        if (d / "project.toml").is_file():
            return d
    return None


def _folders(root: Path) -> list[Path]:
    try:
        data = tomllib.loads((root / "project.toml").read_text(encoding="utf-8"))
    except (OSError, tomllib.TOMLDecodeError):
        return [root]
    local = (data.get("catalog") or {}).get("local")
    if isinstance(local, list) and all(isinstance(x, str) for x in local):
        return [root / x for x in local]
    return [root]


def files(root: Path) -> list[Path]:
    out = []
    for folder in _folders(root):
        if folder.is_file() and folder.suffix == ".py":
            out.append(folder)
            continue
        for dirpath, dirnames, filenames in os.walk(folder):
            dirnames[:] = sorted(d for d in dirnames if not d.startswith((".", "_")) and d not in SKIP)
            out += [Path(dirpath) / f for f in sorted(filenames) if f.endswith(".py")]
    return out


def _base_name(node: ast.expr) -> str:
    if isinstance(node, ast.Name):
        return node.id
    if isinstance(node, ast.Attribute):
        return node.attr
    if isinstance(node, ast.Subscript):
        return _base_name(node.value)
    return ""


def _params(cls: ast.ClassDef, hardware: frozenset) -> tuple:
    out = []
    for node in cls.body:
        if isinstance(node, ast.AnnAssign) and isinstance(node.target, ast.Name):
            annotation = _base_name(node.annotation) or (node.annotation.value if isinstance(node.annotation, ast.Constant)
                                                         and isinstance(node.annotation.value, str) else "")
            annotation = annotation.rsplit(".", 1)[-1]
            if annotation in QUANTITIES or annotation in hardware:
                text = _UNIT.sub(r"\1\2", ast.unparse(node.value)) if node.value else "required"
                out.append((node.target.id, text))
    return tuple(out)


def classes(root: Path, known: frozenset = frozenset(), hardware: frozenset = frozenset()) -> list[tuple]:
    """`(file, ClassDef, module docstring, is_assembly)` of each part class under `root`, in file order."""
    found = []
    for path in files(root):
        try:
            tree = ast.parse(path.read_text(encoding="utf-8"), filename=str(path))
        except (OSError, SyntaxError, ValueError):
            continue  # a file that does not parse is the build's to report
        doc = ast.get_docstring(tree)
        found += [(path, node, doc) for node in tree.body if isinstance(node, ast.ClassDef)]
    parts = set(ROOTS) | set(known)
    assemblies = {"Assembly"}
    marked: dict[int, bool] = {}
    changed = True
    while changed:
        changed = False
        for path, node, _ in found:
            bases = [_base_name(b) for b in node.bases]
            if id(node) not in marked and any(b in parts for b in bases):
                marked[id(node)] = any(b in assemblies for b in bases)
                parts.add(node.name)
                if marked[id(node)]:
                    assemblies.add(node.name)
                changed = True
    return [(path, node, doc, marked[id(node)]) for path, node, doc in found if id(node) in marked]


def entries(root, known: frozenset = frozenset(), hardware: frozenset = frozenset()) -> list[CatalogEntry]:
    root = Path(root)
    out = []
    for path, node, doc, assembly in classes(root, known, hardware):
        rel = path.relative_to(root).as_posix() if path.is_relative_to(root) else str(path)
        module = ".".join(Path(rel).with_suffix("").parts)
        out.append(CatalogEntry(id=f"project:{rel}:{node.name}", name=node.name, kind="assembly" if assembly else "part",
                         origin="local", source="project", summary=first_line(ast.get_docstring(node)) or
                         first_line(doc), use=f"from {module} import {node.name}",
                         params=_params(node, hardware), file=rel, ref=f"{rel}:{node.name}"))
    return out

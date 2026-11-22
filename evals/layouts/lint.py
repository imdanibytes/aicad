"""The layout linter: does a project follow its layout's rules card (`cards/<layout>.md`)? Reads the code's AST only.

`lint(project, layout, main_stem)` returns the broken rules as strings, empty when the project follows its card.
"""
import ast
from pathlib import Path


def _classes(path: Path) -> list[str]:
    try:
        tree = ast.parse(path.read_text())
    except SyntaxError as e:
        return [f"<syntax error {e.lineno}>"]
    return [n.name for n in tree.body if isinstance(n, ast.ClassDef)]


def _py(folder: Path) -> list[Path]:
    return sorted(p for p in folder.rglob("*.py") if "__pycache__" not in p.parts and ".aicad" not in p.parts)


def lint(project: Path, layout: str, main_stem: str) -> list[str]:
    out = []
    parts = project / "parts"
    files = [p for p in _py(parts) if p.name != "__init__.py"] if parts.is_dir() else []
    if [p.name for p in files] != [f"{main_stem}.py"]:
        out.append(f"parts/ must hold only {main_stem}.py, has {[p.relative_to(project).as_posix() for p in files]}")
    elif len(_classes(files[0])) > 1:
        out.append(f"parts/{main_stem}.py defines {_classes(files[0])}: only the main assembly")
    home = {"A": "lib", "B": "model"}[layout]
    stray = [p.relative_to(project).as_posix() for p in _py(project)
             if p.relative_to(project).parts[0] not in ("parts", home)]
    if stray:
        out.append(f"code outside parts/ and {home}/: {stray}")
    folder = project / home
    if not folder.is_dir():
        return [*out, f"no {home}/"]
    mods = [p for p in _py(folder) if p.name != "__init__.py"]
    if layout == "A":
        if any(p.parent != folder for p in mods):
            out.append("lib/ has sub-folders")
        if not 3 <= len(mods) <= 8:
            out.append(f"lib/ has {len(mods)} modules, the card asks 3 to 8")
    else:
        for p in mods:
            rel, cls = p.relative_to(project).as_posix(), _classes(p)
            if p.name == "dims.py":
                if cls:
                    out.append(f"{rel} defines classes {cls}")
            elif len(cls) != 1:
                out.append(f"{rel} defines {len(cls)} classes {cls}, the card asks one")
        for d in sorted({p.parent for p in mods}):
            if d != folder and not (d / "assembly.py").exists():
                out.append(f"{d.relative_to(project).as_posix()}/ has no assembly.py")
    return out

"""A kit's manifest: what an installed kit owns, read without importing it (`aicad.kit`: Installed and loaded). TOML, one
file a kit, written from the kit's declaration by `python -m aicad.kit manifest MODULE` and never by hand:

    module = "aicad.kits.rf"
    [names]
    facet = ["beam", "resonance"]        # each kind of name its sections own (their `owned`), sorted
    "settings section" = ["rf"]

A built-in kit's is `aicad/builtin_kits/<name>.kit`. An outside kit's lies beside the module its entry point names:
`kit.toml` in a package, `<module>.kit.toml` beside a one-file module. `register` refuses a kit that owns a name its
manifest leaves out.

Pure Python: never imports OCP or `aicad.kernel`."""
import json
import tomllib
from dataclasses import dataclass
from importlib import import_module
from pathlib import Path

from aicad import kit as registry
from aicad.kit import KitError

FILE = "kit.toml"


@dataclass(frozen=True)
class Manifest:
    """`module`, the kit's; `names`, kind of name -> the names it owns."""

    module: str
    names: dict


def read_file(path: Path) -> Manifest:
    """The manifest at `path`; one that does not read as one is `bad-kit`, naming it."""
    try:
        data = tomllib.loads(path.read_text(encoding="utf-8"))
    except (OSError, UnicodeDecodeError, tomllib.TOMLDecodeError) as err:
        raise KitError(f"{path}: the kit's manifest does not read: {err}") from None
    module, names = data.get("module"), data.get("names", {})
    if not (isinstance(module, str) and module and isinstance(names, dict)
            and all(isinstance(v, list) and all(isinstance(n, str) for n in v) for v in names.values())):
        raise KitError(f"{path}: a kit's manifest gives module, a string, and [names], a list of names for each kind")
    return Manifest(module, {what: tuple(v) for what, v in names.items()})


def place(module: str, root) -> Path | None:
    """Where `module`'s manifest lies, its package installed under `root` (None: nowhere, no such module there)."""
    if root is None:
        return None
    at = Path(root).joinpath(*module.split("."))
    if at.is_dir():
        return at / FILE
    return at.with_name(f"{at.name}.{FILE}") if at.with_name(f"{at.name}.py").is_file() else None


def beside(module: str, root) -> Manifest | None:
    """The manifest beside `module`, installed under `root`; None where it ships none."""
    path = place(module, root)
    if path is None or not path.is_file():
        return None
    made = read_file(path)
    if made.module != module:
        raise KitError(f"{path}: the manifest is of {made.module}, not of {module}, which the entry point names")
    return made


def text(kit) -> str:
    """`kit`'s manifest, as its file holds it."""
    names = registry.owned(kit)
    lines = [f"module = {json.dumps(kit.module)}", "[names]"]
    lines += [f"{json.dumps(what)} = [\n" + "".join(f"    {json.dumps(n, ensure_ascii=False)},\n" for n in sorted(names[what])) + "]"
              for what in sorted(names)]
    return "\n".join(lines) + "\n"


def write(module: str) -> Path:
    """Write the manifest of the kit `module` registers, beside it (a built-in's: its `.kit` file); its path."""
    registry._STATE["writing"] = True
    try:
        import_module(module)
    finally:
        registry._STATE["writing"] = False
    made = next((k for k in registry.KITS.values() if k.module == module), None)
    if made is None:
        raise KitError(f"{module} registers no kit")
    if registry.installed().get(made.name) == module and registry.builtin(made.name):
        path = registry.FOLDER / f"{made.name}{registry.SUFFIX}"
    else:
        file = Path(import_module(module).__file__)
        path = file.with_name(FILE) if file.name == "__init__.py" else file.with_name(f"{file.stem}.{FILE}")
    path.write_text(text(made), encoding="utf-8")
    return path

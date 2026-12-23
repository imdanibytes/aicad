"""The catalog's built-in sources: aicad's catalogue rows (`rows`), and the parametric part classes and rows that aicad
and every kit export (`parts`).

- `rows`: every row `aicad.library.catalogue_search.all_items` gives (the bolts, bearings, motors, cables, ... aicad has long had).
- `parts`: each `Part` class in the `__all__` of `aicad`, `aicad.parts` and every kit module (each module in
  `aicad.kits`, and every registered kit's, wherever it lives: its `Kit.parts` module, else its own), with its params
  and their defaults; and each catalogue row a kit exports that `all_items` does not hold (an UPPERCASE name whose
  value is a frozen dataclass with a `name`: the cabinet kit's `GLAND_M16`). A kit under `aicad.kits` is found here
  by its exports alone; any other by its registered `Kit`.

Both are read once while the kit registry stands (`aicad.kit.per_registry`). Pure Python: never imports OCP or `aicad.kernel`."""
import dataclasses
import pkgutil
import re
from collections import Counter
from importlib import import_module

import aicad.kits as kits_package
from aicad.catalog import import_name
from aicad.library.catalogue_search import all_items, module_of
from aicad.core.part import Assembly, Part
from aicad.core.units import value_text
from aicad.kit import every_kit, per_registry
from aicad.library.entry import CatalogEntry, first_line

Entry = CatalogEntry


def _own(value, name: str):
    """A field of `value`'s own (a dataclass row's), else of its class or one it derives from, else None."""
    own = vars(value) if hasattr(value, "__dict__") else {}
    return own[name] if name in own else getattr(type(value), name, None)


def _imported(item) -> str | None:
    """The name `item` is imported by: a bought-in row's own (the core's, `aicad.parts`, or a kit's), else the
    catalog's."""
    return item.import_name if _own(item, "bought_in") else import_name(item)


def _row_entry(item) -> Entry:
    imported, mod = _imported(item), module_of(item) if _own(item, "bought_in") else "aicad"
    words = tuple(str(a) for a in item.aliases or ())
    summary = str(_own(item, "what") or "") or item.kind.replace("_", " ")
    return Entry(id=f"{item.kind}:{item.name}", name=item.name,
                 kind=item.kind, origin="builtin", source=mod, summary=summary,
                 use=f"from {mod} import {imported}" if imported else f"aicad catalog {item.name}", words=words,
                 ref="row")


@per_registry
def _rows() -> tuple:
    """Each catalogue row's entry and the row. A name two rows share (a ball screw and its nut are both sold as
    SFU1204) stays the one's it is imported by; the other's entry is named as it is imported (`NUT_1204`)."""
    made = [(_row_entry(item), item) for item in all_items()]
    count = Counter(e.name for e, _ in made)
    out = []
    for e, item in made:
        imported = _imported(item)
        if count[e.name] > 1 and imported and imported != e.name:
            e = dataclasses.replace(e, name=imported, words=(*e.words, item.name))
        out.append((e, item))
    return tuple(out)


def rows(root=None) -> list[Entry]:
    return [e for e, _ in _rows()]


@per_registry
def _row_ids() -> frozenset:
    return frozenset(e.id for e, _ in _rows())


def is_row(e: Entry) -> bool:
    """Whether `e` is one of the catalogue's rows (aicad's, `aicad.parts`' or a kit's `Kit.rows`): found by
    `aicad.library.catalogue_search.lookup`'s rules, not by the parts catalog's word match."""
    return e.origin == "builtin" and e.ref == "row" and e.id in _row_ids()


def kit_modules() -> list[str]:
    """Every kit module: each module in `aicad.kits` (a package or a one-file kit, not its `_` private modules), then
    each registered kit's (`aicad.kit`: its `parts` module, else its own) not among them."""
    out = [f"aicad.kits.{m.name}" for m in pkgutil.iter_modules(kits_package.__path__) if not m.name.startswith("_")]
    for kit in every_kit():
        module = kit.parts or kit.module
        if module not in out and kit.name != "declared":
            out.append(module)
    return out


def param_text(value) -> str:
    if value is None:
        return "required"
    name = _own(value, "name") if dataclasses.is_dataclass(value) else None
    return name if isinstance(name, str) else value_text(value)


def class_entry(cls, module: str, attr: str, origin: str = "builtin", source: str | None = None) -> Entry:
    """A part class's entry: its params (`_param_specs`) with their defaults."""
    params = tuple((name, param_text(spec[2])) for name, spec in cls._param_specs.items())
    kind = "assembly" if issubclass(cls, Assembly) else "part"
    prefix = module.rsplit(".", 1)[-1] if module.startswith("aicad.kits.") else ""
    return Entry(id=f"{module}:{attr}", name=f"{prefix}.{attr}" if prefix else attr, kind=kind, origin=origin,
                 source=source or module, summary=first_line(cls.__doc__),
                 use=(f"from aicad.kits import {prefix}  # {prefix}.{attr}" if prefix else f"from {module} import {attr}"),
                 params=params, words=(attr,) if prefix else (), ref=f"{module}:{attr}")


@per_registry
def _parts() -> tuple:
    held = {id(item) for _, item in _rows()}
    out, seen = [], set()
    for module in ("aicad", "aicad.parts", *kit_modules()):
        try:
            mod = import_module(module)
        except Exception:  # a kit that does not import is the kit's own tests' to report, not the catalog's
            continue
        # a lazy export (one that loads the kernel) is not read, loaded or not, so the list is a fresh process's
        lazy = {*(vars(mod).get("_LAZY") or ()), *(vars(mod).get("_NAMES") or ())}
        for attr in vars(mod).get("__all__") or ():
            value = None if attr in lazy else vars(mod).get(attr)
            if isinstance(value, type) and issubclass(value, Part):
                if value in (Part,) or value.__name__ in ("Assembly", "Tool") or id(value) in seen:
                    continue
                seen.add(id(value))
                out.append((class_entry(value, module, attr), value))
            elif (attr.isupper() and dataclasses.is_dataclass(value) and not isinstance(value, type)
                  and not getattr(value, "bought_in", False)  # a bought-in row is the catalogue's, held or not
                  and type(value).__name__ != "Kit"
                  and isinstance(_own(value, "name"), str) and id(value) not in held
                  and id(value) not in seen and module.startswith("aicad.kits")):
                seen.add(id(value))
                kind = _own(value, "kind")
                if not isinstance(kind, str):
                    kind = _kind_of(type(value).__name__)
                prefix = module.rsplit(".", 1)[-1]
                what = _own(value, "what") or value.name
                out.append((Entry(id=f"{module}:{attr}", name=f"{prefix}.{attr}", kind=kind, origin="builtin",
                                  source=module, summary=str(what), use=f"from aicad.kits import {prefix}  # "
                                  f"{prefix}.{attr}", words=(attr, value.name), ref="row"), value))
    return tuple(out)


def _kind_of(class_name: str) -> str:
    """`GlandRow` -> "gland", `FanSpec` -> "fan"."""
    base = re.sub(r"(Row|Spec|Item|Data)$", "", class_name) or class_name
    return re.sub(r"(?<!^)(?=[A-Z])", "_", base).lower()


def parts(root=None) -> list[Entry]:
    return [e for e, _ in _parts()]


def get(entry: Entry, root=None):
    """The row or class a built-in entry stands for."""
    for pool in (_rows(), _parts()):
        for e, value in pool:
            if e.id == entry.id:
                return value
    return None

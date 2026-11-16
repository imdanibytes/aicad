"""The analysis layer (spec `docs/superpowers/specs/2026-11-15-aicad-analysis-layer-design.md`): analyses as plugins
that declare the facets they read and write, run in dependency order on one backbone of the assembly, two-way only
where a loop is declared `Coupled`. Not a blackboard: the order comes from the declarations, never from what fired
first, so a result is the same whatever order analyses are listed in.

- `kits`: the registry of analysis kits (`AnalysisKit`, `register`): each kit declares its facets, plugins, views,
  solvers, readers, codes, material properties, help topic and tables, and the core iterates it (spec §2.8).
- `facets`: `Facet`, `FACETS` (every kit's), the checks that read them (`READERS`); `AnalysisError`.
- `entity_keys`: `PartKey`, `PortKey`, `CableKey`, `MemberKey`, `CoordKey` (each an `EntityKey`).
- `plugin`: the `Plugin` protocol, `Coupled`, `FacetValue`, `FacetView` (`undeclared-read`).
- `scheduler`: `schedule` (one writer per facet, Tarjan, name-ordered ties, `analysis-loop`) and `run`.
- `backbone`: `Backbone`, the per-run model plugins read.
- `fallbacks`: the core's facets (`temperature`, `modulus`) and their declared writers.
- `kernel`: the backbone read from a part tree, and the readers the checks call (not imported here).

Names are read lazily (PEP 562): importing the package loads none of them, and no kit. `aicad help analyses` prints
the registry. Pure Python: never imports OCP or `aicad.kernel` (tests/architecture)."""
from importlib import import_module

_NAMES = {
    "Backbone": "backbone",
    **dict.fromkeys(("CableKey", "CoordKey", "EntityKey", "MemberKey", "PartKey", "PortKey"), "entity_keys"),
    **dict.fromkeys(("FACETS", "READERS", "AnalysisError", "Facet", "Shape", "facet_named", "shape_of"), "facets"),
    **dict.fromkeys(("FALLBACKS", "DeclaredModulus", "DeclaredTemperature"), "fallbacks"),
    **dict.fromkeys(("Coupled", "FacetValue", "FacetView", "Plugin"), "plugin"),
    **dict.fromkeys(("Schedule", "run", "schedule"), "scheduler"),
    **dict.fromkeys(("AnalysisKit", "register"), "kits"),
}

__all__ = sorted(_NAMES)


def __getattr__(name: str):
    module = _NAMES.get(name)
    if module is None:
        raise AttributeError(f"module 'aicad.analysis' has no attribute '{name}'")  # builtin-ok: the attribute protocol
    value = getattr(import_module(f"aicad.analysis.{module}"), name)
    globals()[name] = value
    return value


def __dir__() -> list:
    return sorted(set(globals()) | set(_NAMES))

"""The analysis layer (spec `docs/superpowers/specs/2026-11-15-aicad-analysis-layer-design.md`): analyses as plugins
that declare the facets they read and write, run in dependency order on one backbone of the assembly, two-way only
where a loop is declared `Coupled`. Not a blackboard: the order comes from the declarations, never from what fired
first, so a result is the same whatever order analyses are listed in.

- `facets`: the registry (`Facet`, `FACETS`, the checks that read them: `READERS`); `AnalysisError`.
- `entity_keys`: `PartKey`, `PortKey`, `CableKey`, `MemberKey`, `CoordKey` (each an `EntityKey`).
- `plugin`: the `Plugin` protocol, `Coupled`, `FacetValue`, `FacetView` (`undeclared-read`).
- `scheduler`: `schedule` (one writer per facet, Tarjan, name-ordered ties, `analysis-loop`) and `run`.
- `backbone`: `Backbone`, the per-run model plugins read.
- `fallbacks`: the declared writers of `temperature` and `modulus`.
- `kernel`: the backbone read from a part tree, and the readers the checks call (not imported here).

`aicad help analyses` prints the registry. Pure Python: never imports OCP or `aicad.kernel` (tests/architecture)."""
from aicad.analysis.backbone import Backbone
from aicad.analysis.entity_keys import CableKey, CoordKey, EntityKey, MemberKey, PartKey, PortKey
from aicad.analysis.facets import FACETS, READERS, AnalysisError, Facet, facet_named
from aicad.analysis.fallbacks import FALLBACKS, DeclaredModulus, DeclaredTemperature
from aicad.analysis.plugin import Coupled, FacetValue, FacetView, Plugin
from aicad.analysis.scheduler import Schedule, run, schedule

__all__ = ["Backbone", "CableKey", "CoordKey", "Coupled", "DeclaredModulus", "DeclaredTemperature", "EntityKey",
           "FACETS", "FALLBACKS", "Facet", "FacetValue", "FacetView", "MemberKey", "PartKey", "Plugin", "PortKey",
           "READERS", "AnalysisError", "Schedule", "facet_named", "run", "schedule"]

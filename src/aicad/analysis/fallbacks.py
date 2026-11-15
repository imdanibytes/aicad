"""The fallback writers (analysis layer spec §2.2, §2.6): what a facet is when no requested analysis writes it, the
numbers aicad read before the layer existed, so every result stays identical. Each is a plugin like any other,
reading no facet: `temperature` from a part's `service_temp` (25°C when none is declared) and a cable's
`cables_ok(ambient=)`; `modulus` from `aicad.structure.data`'s table.

Pure Python: never imports OCP or `aicad.kernel`."""
from dataclasses import dataclass
from typing import ClassVar

from aicad.analysis.plugin import FacetValue
from aicad.checks import Input


def _declared(view, attribute: str) -> tuple:
    found = view.attribute(attribute)
    return {k: float(v) for k, (v, _) in found.items()}, {k: origin for k, (_, origin) in found.items()}


@dataclass(frozen=True)
class DeclaredTemperature:
    """`temperature`'s fallback: each part's `service_temp` (its own, else an owner's, else 25°C: origin
    "project"); each cable at `ambient` (`cables_ok(ambient=)`, °C; None: no cable is given one)."""

    ambient: float | None = None
    name: ClassVar[str] = "declared.temperature"
    version: ClassVar[int] = 1
    reads: ClassVar[tuple] = ()
    writes: ClassVar[tuple] = ("temperature",)
    source: ClassVar[str | None] = None
    views: ClassVar[tuple] = ("service_temp",)

    def solve(self, view) -> dict:
        values, origins = _declared(view, "service_temp")
        assumed = ()
        if self.ambient is not None:
            for k in view.entities("cable"):
                values[k], origins[k] = float(self.ambient), "cables_ok(ambient=)"
            assumed = (Input("ambient", float(self.ambient), "declared", "cables_ok(ambient=), in °C"),)
        return {"temperature": FacetValue(values, self.name, origins, assumed)}


@dataclass(frozen=True)
class DeclaredModulus:
    """`modulus`'s fallback: each part's material's Young's modulus in MPa from `aicad.structure.data` (a part
    with no data in aicad has none)."""

    name: ClassVar[str] = "declared.modulus"
    version: ClassVar[int] = 1
    reads: ClassVar[tuple] = ()
    writes: ClassVar[tuple] = ("modulus",)
    source: ClassVar[str | None] = None
    views: ClassVar[tuple] = ("modulus",)

    def solve(self, view) -> dict:
        values, origins = _declared(view, "modulus")
        return {"modulus": FacetValue(values, self.name, origins)}


FALLBACKS = {"declared.temperature": DeclaredTemperature, "declared.modulus": DeclaredModulus}

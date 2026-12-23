"""The core's facets and their fallback writers (analysis layer spec §2.2, §2.6), registered as the `declared` kit
(`aicad.kit`, `aicad.kit.CORE`, the first kit loaded): `temperature`, `air` and `modulus`, which aicad's own
checks read, and what each is when no requested analysis writes it, the numbers aicad read before the layer existed, so
every result stays identical. Each fallback is a plugin like any other, reading no facet: `temperature` from a part's
`service_temp` (25°C when none is declared) and a cable's `cables_ok(ambient=)`; `air` from `electrics_ok(ambient=)`;
`modulus` from `aicad.structure.data`'s table. Their solves are the reads their keys would make, so the facet
store keeps none (`stored=False`). Their views (`service_temp`, `modulus`) are given on every analysis subtree too, so a kit's solve
reads the core's fallbacks without declaring them.

Pure Python: never imports OCP or `aicad.kernel`."""
from dataclasses import dataclass
from typing import ClassVar

from aicad.analysis.facets import Facet, Reader
from aicad.analysis.kits import KitView
from aicad.kit import Kit, register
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
class DeclaredAir:
    """`air`'s fallback: the air round each part at `ambient` (`electrics_ok(ambient=)`, °C; None: no part is given
    one)."""

    ambient: float | None = None
    name: ClassVar[str] = "declared.air"
    version: ClassVar[int] = 1
    reads: ClassVar[tuple] = ()
    writes: ClassVar[tuple] = ("air",)
    source: ClassVar[str | None] = None
    views: ClassVar[tuple] = ()

    def solve(self, view) -> dict:
        if self.ambient is None:
            return {"air": FacetValue({}, self.name)}
        said = "electrics_ok(ambient=)"
        parts = view.entities("part")
        return {"air": FacetValue(dict.fromkeys(parts, float(self.ambient)), self.name, dict.fromkeys(parts, said),
                                  (Input("ambient", float(self.ambient), "declared", f"{said}, in °C"),))}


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


FALLBACKS = {"declared.temperature": DeclaredTemperature, "declared.air": DeclaredAir,
             "declared.modulus": DeclaredModulus}

KIT = register(Kit(
    name="declared", module=__name__,
    summary="the core's facets: a part's or a cable's temperature, the air round a part and a part's modulus, "
            "as aicad always read them",
    facets=(
        Facet("temperature", ("part", "cable"), "°C", fallback="declared.temperature", tol=0.01,
              means="a part's or a cable's temperature in use; by default a part's service_temp (25°C when none is "
                    "declared) and a cable's cables_ok(ambient=)"),
        Facet("air", ("part",), "°C", fallback="declared.air", tol=0.01,
              means="the temperature of the air round a part (the room's, or its enclosure's); by default a check's "
                    "own electrics_ok(ambient=)"),
        Facet("modulus", ("part",), "MPa", fallback="declared.modulus",
              means="a part's Young's modulus; by default its material's in aicad.structure.data (aicad help "
                    "materials)"),
    ),
    fallbacks=(DeclaredTemperature, DeclaredAir, DeclaredModulus), stored=False,
    # on any subtree, so a kit's solve reads the core's fallbacks without declaring a view of its own
    views=(KitView("service_temp", "aicad.analysis.kernel.backbone_reader:service_temps"),
           KitView("modulus", "aicad.analysis.kernel.backbone_reader:moduli")),
    readers=(
        Reader("cables_ok: current", ("temperature[cable]",),
               "each conductor's, terminal's and socket's rating read at the cable's temperature (ambient= by "
               "default)", ("aicad.cables.kernel.cable_lengths",)),
        Reader("electrics_ok: supply, volts", ("air[part]",),
               "a supply's derating curve and a contact's 40°C read at the air round it (ambient= by default)",
               ("aicad.electrics.kernel.electrics_measured",)),
        Reader("electrics_ok: rated", ("temperature[cable]",),
               "each link's rating read at its cable's temperature, as cables_ok reads it",
               ("aicad.electrics.kernel.electrics_measured",)),
        Reader("cables_ok: clip rules and span offers", ("temperature[part]",),
               "a clip's host's temperature against the clip's and its adhesive's range (a stepper's 50°C beside one)",
               ("aicad.cables.kernel.clip_measured", "aicad.cables.kernel.span_measured")),
        Reader("holds_ok, belt_ok: frame", ("temperature[part]",),
               "each printed member's k_temp below its HDT (a stepper's 50°C beside one, unless declared)",
               ("aicad.structure.kernel.structure_measured",)),
    ),
))

"""The core's facets and their fallback writers (analysis layer spec §2.2, §2.6), registered as the `declared` kit
(`aicad.kit`, `aicad.kit.CORE`, the first kit loaded): `temperature`, `mean_temperature`, `air`, `modulus` and `strength`, which
aicad's own checks read, and what each is when no requested analysis writes it. Each fallback is a plugin like any other:
`temperature` from a part's `service_temp` (25°C when none is declared) and a cable's `cables_ok(ambient=)`; `mean_temperature`
from its `temperature`; `air` from
`electrics_ok(ambient=)`; `modulus` and `strength` from `aicad.structure.data`'s figures at the part's `temperature`,
solved or declared. Their solves are the reads their keys would make, so the facet store keeps none (`stored=False`).
Their views (`service_temp`; the room figures `modulus` and `strength`; `heat`, the curves both fall by) are given on
every analysis subtree too, so a kit's solve reads the core's fallbacks without declaring them.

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
class SameThroughout:
    """`mean_temperature`'s fallback: each part's `temperature`, solved or declared, as one all through it."""

    name: ClassVar[str] = "declared.mean_temperature"
    version: ClassVar[int] = 1
    reads: ClassVar[tuple] = ("temperature",)
    writes: ClassVar[tuple] = ("mean_temperature",)
    source: ClassVar[str | None] = None
    views: ClassVar[tuple] = ()

    def solve(self, view) -> dict:
        read = view.read("temperature")

        def parts(found: dict) -> dict:
            return {k: v for k, v in found.items() if k.kind == "part"}

        return {"mean_temperature": FacetValue(parts(read.values), read.writer, parts(read.origins), read.assumed, "",
                                               parts(read.missing), parts(read.bands))}


def _heated(view, facet: str, writer: str, share: str) -> dict:
    """`facet` from the view of its name (each part's room figure) times what its material's heat curve keeps of it
    (`structure.data.Heat`'s `share`) at the part's `temperature`. A part whose temperature is refused has none."""
    heat, temps = view.attribute("heat"), view.read("temperature").values
    values, origins = {}, {}
    for k, (room, origin) in view.attribute(facet).items():
        if k in temps:
            kept = getattr(heat[k][0], share)(temps[k])
            values[k] = float(room) * kept
            origins[k] = origin if kept == 1.0 else f"{origin}, x{kept:.2g} at {temps[k]:g}°C"
    return {facet: FacetValue(values, writer, origins)}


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
    """`modulus`'s fallback: each part's material's Young's modulus (MPa, `aicad.structure.data`) at the part's
    `temperature` (a part with no data in aicad has none)."""

    name: ClassVar[str] = "declared.modulus"
    version: ClassVar[int] = 2
    reads: ClassVar[tuple] = ("temperature",)
    falls: ClassVar[tuple] = ("temperature",)
    writes: ClassVar[tuple] = ("modulus",)
    source: ClassVar[str | None] = None
    views: ClassVar[tuple] = ("modulus", "heat")

    def solve(self, view) -> dict:
        return _heated(view, "modulus", self.name, "stiffness_at")


@dataclass(frozen=True)
class DeclaredStrength:
    """`strength`'s fallback: each part's material's strength (MPa: a metal's yield, a print's in-plane tensile
    strength, `aicad.structure.data`) at the part's `temperature`."""

    name: ClassVar[str] = "declared.strength"
    version: ClassVar[int] = 1
    reads: ClassVar[tuple] = ("temperature",)
    falls: ClassVar[tuple] = ("temperature",)
    writes: ClassVar[tuple] = ("strength",)
    source: ClassVar[str | None] = None
    views: ClassVar[tuple] = ("strength", "heat")

    def solve(self, view) -> dict:
        return _heated(view, "strength", self.name, "strength_at")


FALLBACKS = {f.name: f for f in (DeclaredTemperature, SameThroughout, DeclaredAir, DeclaredModulus, DeclaredStrength)}

KIT = register(Kit(
    name="declared", module=__name__,
    summary="the core's facets: a part's or a cable's temperature, the air round a part, and a part's modulus and strength",
    facets=(
        Facet("temperature", ("part", "cable", "thing", "flow_port"), "°C", fallback="declared.temperature", tol=0.01,
              means="a part's (its hottest place's), a cable's, a thing's (a room's) or a flow port's temperature in use; by default a part's service_temp (25°C when none is "
                    "declared) and a cable's cables_ok(ambient=)"),
        Facet("mean_temperature", ("part",), "°C", fallback="declared.mean_temperature", tol=0.01,
              means="a part's mean temperature, which it grows by; its temperature unless an analysis reads the part as "
                    "hotter in one place than another"),
        Facet("air", ("part",), "°C", fallback="declared.air", tol=0.01,
              means="the temperature of the air round a part (the room's, or its enclosure's); by default a check's "
                    "own electrics_ok(ambient=)"),
        Facet("modulus", ("part",), "MPa", fallback="declared.modulus",
              means="a part's Young's modulus; by default its material's in aicad.structure.data (aicad help "
                    "materials) at its temperature"),
        Facet("strength", ("part",), "MPa", fallback="declared.strength",
              means="a part's strength, a metal's yield or a print's in-plane tensile strength; by default its "
                    "material's in aicad.structure.data (aicad help materials) at its temperature"),
    ),
    fallbacks=(DeclaredTemperature, SameThroughout, DeclaredAir, DeclaredModulus, DeclaredStrength), stored=False,
    # on any subtree, so a kit's solve reads the core's fallbacks without declaring a view of its own
    views=(KitView("service_temp", "aicad.analysis.kernel.backbone_reader:service_temps"),
           KitView("modulus", "aicad.analysis.kernel.backbone_reader:moduli"),
           KitView("strength", "aicad.analysis.kernel.backbone_reader:strengths"),
           KitView("heat", "aicad.analysis.kernel.backbone_reader:heats")),
    packs=("aicad.cables.kernel.fab_harness",), exports=(("cables", "aicad.cables.kernel.harness:export_cables"),),
    diagrams=(("wiring", "aicad.electrics.kernel.drawing_wiring:write_wiring"),),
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
        Reader("holds_ok, belt_ok: frame", ("strength[part]", "modulus[part]", "temperature[part]"),
               "each member's and joint's strength and stiffness at its temperature (a stepper's 50°C for the "
               "strength of a part beside one, unless declared)", ("aicad.structure.kernel.structure_measured",)),
        Reader("screw_fits(load=), grown_ok", ("strength[part]", "modulus[part]"),
               "each part's strength at its temperature, and its stiffness where the check reads one",
               ("aicad.hole.kernel.hole_checks", "aicad.kernel.grow.check")),
    ),
))

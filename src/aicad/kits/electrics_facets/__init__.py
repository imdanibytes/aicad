"""The electrics kit (analysis layer spec §4 row P2, §2.8): the W3 circuits read as facets, each a plugin like any
other and each its facet's fallback writer, so they need no asking: `aicad analyse --facet heat` reads them on any
model. Registered as the `electrics` analysis kit (`KIT`).

- `electrics.current` writes `current[cable]`: the circuit walk's current (the loads beyond the cable), else its
  `Cable(current=)`, as `cables_ok` reads it (`cable_current`).
- `electrics.resistance` writes `resistance[cable]` at 20°C: its loop, out and back over its length, at IEC 60228
  class 5's ohms per km (`cables.rules.loop_resistance`). `at` is 20 only (P7 adds `at="temperature"`).
- `electrics.losses` reads both and writes `heat[part]`: each cable's I²R (one loop: a pair of cores out and back), each
  pass-through's (1 − η)/η × its output (a supply's catalogue efficiency, or a `Power.into(efficiency=)`'s), plus each
  `thermal.source(part, W)` stated. A part that draws power and has no loss figure (a motor, a driver set by share=)
  has no value: `missing-input` naming it and the line that states it. A part that draws nothing gives 0 W.

What they read is the backbone's (the kernel side, `aicad.kits.electrics_facets.kernel.heat_reader`): `cable_current` and
`cable_resistance` (cable -> (value or None, origin or why)), `losses` (part -> ((η, output W) or None, origin or why)),
`stated_heat` (part -> (W, its lines)) and `leaf` (the parts with no children). Values in plain floats: A, Ω, W.

Pure Python: never imports OCP or `aicad.kernel`."""
from dataclasses import dataclass
from typing import ClassVar

from aicad.analysis.entity_keys import CableKey, PartKey
from aicad.analysis.facets import Facet
from aicad.analysis.kits import AnalysisKit, Table, KitView, register
from aicad.analysis.plugin import FacetValue
from aicad.checks import Input


def _known(view, attribute: str) -> tuple:
    """`(values, origins, missing)` of a backbone attribute whose value is None where it is not known (its origin then
    says why)."""
    values, origins, missing = {}, {}, {}
    for k, (v, origin) in view.attribute(attribute).items():
        if v is None:
            missing[k] = origin
        else:
            values[k], origins[k] = v, origin
    return values, origins, missing


@dataclass(frozen=True)
class CircuitCurrent:
    """`current[cable]` from the W3 circuits (`electrics.current`, the fallback writer of `current`)."""

    name: ClassVar[str] = "electrics.current"
    version: ClassVar[int] = 1
    reads: ClassVar[tuple] = ()
    writes: ClassVar[tuple] = ("current",)
    source: ClassVar[str | None] = None
    views: ClassVar[tuple] = ("cable_current",)

    def solve(self, view) -> dict:
        values, origins, missing = _known(view, "cable_current")
        return {"current": FacetValue({k: float(v) for k, v in values.items()}, self.name, origins, (), "", missing)}


@dataclass(frozen=True)
class CableResistance:
    """`resistance[cable]` at 20°C (`electrics.resistance`, the fallback writer of `resistance`)."""

    name: ClassVar[str] = "electrics.resistance"
    version: ClassVar[int] = 1
    reads: ClassVar[tuple] = ()
    writes: ClassVar[tuple] = ("resistance",)
    source: ClassVar[str | None] = None
    views: ClassVar[tuple] = ("cable_resistance",)

    def solve(self, view) -> dict:
        values, origins, missing = _known(view, "cable_resistance")
        assumed = (Input("conductor temperature", "20°C", "declared",
                         "IEC 60228's resistance per km is at 20°C (electrics.resistance, at=20)"),)
        return {"resistance": FacetValue({k: float(v) for k, v in values.items()}, self.name, origins, assumed, "",
                                         missing)}


def through_loss(eta: float, out_watts: float) -> float:
    """A pass-through's loss, W: its input less its output, `out / η − out` = (1 − η)/η × out."""
    return (1.0 - eta) / eta * out_watts


@dataclass(frozen=True)
class ElectricLosses:
    """`heat[part]` (`electrics.losses`, the fallback writer of `heat`): I²R per cable, pass-through losses and stated
    heats, per leaf part. Each value's origin says how it was found; a part with none says why and how to state it."""

    name: ClassVar[str] = "electrics.losses"
    version: ClassVar[int] = 1
    reads: ClassVar[tuple] = ("current", "resistance")
    writes: ClassVar[tuple] = ("heat",)
    source: ClassVar[str | None] = None
    views: ClassVar[tuple] = ("leaf", "losses", "stated_heat")

    def solve(self, view) -> dict:
        current, resistance = view.read("current"), view.read("resistance")
        losses, loss_origins, unknown = _known(view, "losses")
        stated = view.attribute("stated_heat")
        values, origins, missing = {}, {}, {}
        for key in view.attribute("leaf"):
            parts, words, why = [], [], None
            cable = CableKey(key.path)
            if view.has(cable):
                if cable in current.values and cable in resistance.values:
                    amps, ohms = current.values[cable], resistance.values[cable]
                    parts.append(amps * amps * ohms)
                    words.append(f"I²R {amps:.4g}A² x {ohms:.4g}Ω")
                else:
                    gone = current.missing.get(cable) if cable not in current.values else resistance.missing.get(cable)
                    why = gone or f"{key}: its current or resistance is not known"
            if key in losses:
                eta, out = losses[key]
                parts.append(through_loss(eta, out))
                words.append(f"(1 - {eta:g})/{eta:g} x {out:.4g}W out ({loss_origins[key]})")
            elif key in unknown:
                why = unknown[key]
            if key in stated:
                watts, line = stated[key]
                parts.append(float(watts))
                words.append(f"stated {float(watts):g}W ({line})")
                why = None  # a stated heat stands for the figure it has not (a loss, a cable's current)
            if why is not None:
                missing[key] = why
                continue
            values[key] = float(sum(parts))
            origins[key] = " + ".join(words) if words else "draws no power: 0W"
        return {"heat": FacetValue(values, self.name, origins, (), "", missing)}


ELECTRICS = {"electrics.current": CircuitCurrent, "electrics.resistance": CableResistance,
             "electrics.losses": ElectricLosses}


def electrics_fallbacks() -> dict:
    """facet -> its electrics fallback writer."""
    return {"current": CircuitCurrent(), "resistance": CableResistance(), "heat": ElectricLosses()}


_KERNEL = "aicad.kits.electrics_facets.kernel.heat_reader"

KIT = register(AnalysisKit(
    name="electrics", module=__name__,
    summary="current, resistance and heat from the W3 circuits, each its facet's fallback (no asking needed)",
    facets=(
        Facet("current", ("cable",), "A", fallback="electrics.current",
              means="a cable's current: the circuit walk's (the loads beyond it), else its Cable(current=), as "
                    "cables_ok reads it"),
        Facet("resistance", ("cable",), "Ω", fallback="electrics.resistance",
              means="a cable's loop resistance at 20°C, out and back over its length (IEC 60228 class 5 per km)"),
        Facet("heat", ("part",), "W", mapping="conservative", fallback="electrics.losses",
              means="the heat a part gives off in use: a cable's I²R, a pass-through's (1 − η)/η × its output (a "
                    "supply's or a Power.into(efficiency=)'s), plus any thermal.source(part, W) stated; a powered part "
                    "with no loss figure has none until it is stated (missing-input)"),
    ),
    fallbacks=(CircuitCurrent, CableResistance, ElectricLosses),
    views=(KitView("cable_current", f"{_KERNEL}:currents"),
           KitView("cable_resistance", f"{_KERNEL}:resistances", keyed="identity"),
           KitView("losses", f"{_KERNEL}:losses"),
           KitView("stated_heat", f"{_KERNEL}:stated_heat"),
           KitView("stated_twice", f"{_KERNEL}:stated_twice")),
    model=f"{_KERNEL}:heat_of",
    tables=(Table("heat", total=True, default=True), Table("current"), Table("resistance")),
    asking="the electrics facets (current, resistance, heat) need none: the circuits write them.",
    words=("electrics_facets", "heat_reader", "heat"),
))

__all__ = ["KIT", "CableResistance", "CircuitCurrent", "ELECTRICS", "ElectricLosses", "PartKey", "electrics_fallbacks",
           "through_loss"]

"""The electrics kit (analysis layer spec §4 row P2, §2.8): the W3 circuits read as facets, each a plugin like any
other and each its facet's fallback writer, so they need no asking: `aicad analyse --facet heat` reads them on any
model. Registered as the `electrics` analysis kit (`KIT`).

- `electrics.current` writes `current[cable]`: the circuit walk's current (the loads beyond the cable), else its
  `Cable(current=)`, as `cables_ok` reads it (`cable_current`).
- `electrics.resistance` writes `resistance[cable]` at 20°C: its loop, out and back over its length, at IEC 60228
  class 5's ohms per km (`cables.rules.loop_resistance`).
- `resistance(at="temperature")` in checks() (P7) asks for `electrics.hot_resistance` instead: R = R₂₀(1 + 0.00393(T −
  20)), copper's temperature coefficient, at each cable's own `temperature`, read `Coupled`: with a `thermal.network`
  of the same checks() that is a loop (the network's heat holds the cable's I²R), solved as one coupling group
  (`aicad.analysis.scheduler`).
- `electrics.losses` reads both and writes `heat[part]`: each cable's I²R (one core's, times the cores that carry its
  current: `cable_carriers`, 2 for a pair, 4 for a stepper's), each
  pass-through's (1 − η)/η × its output (a supply's catalogue efficiency, or a `Power.into(efficiency=)`'s), each
  load's loss figure by what it is (heat round two, `loss_data`: a stepper's windings 2·I²R, a driver's bridges, a
  governor, a contactor's coil and poles, a spindle's body, a part's `heat_share` of its draw), plus each
  `thermal.source(part, W)` stated, which stands for the loss figure where the part has one. A part that draws power
  and has no loss figure (a board with no draw) has no value: `missing-input` naming it and the line that states it.
  A part that draws nothing gives 0 W.

What they read is the backbone's (the kernel side, `aicad.kits.electrics_facets.kernel.heat_reader`): `cable_current` and
`cable_resistance` (cable -> (value or None, origin or why)), `cable_carriers` (cable -> (its cores that carry its
current, which)), `losses` (part -> ((η, output W) or None, origin or why)),
`stated_heat` (part -> (W, its lines)) and `leaf` (the parts with no children). Values in plain floats: A, Ω, W.

Pure Python: never imports OCP or `aicad.kernel`."""
from dataclasses import dataclass
from typing import ClassVar

from aicad.analysis.entity_keys import CableKey, PartKey
from aicad.analysis.facets import Facet, Reader
from aicad.analysis.kits import KitView, Solver, Table
from aicad.kit import Kit, register
from aicad.analysis.plugin import Coupled, FacetValue
from aicad.checks import Declaration, Input, Measured, moved
from aicad.core.graph import ModelError
from aicad.core.units import value_text
from aicad.errors import caller_source

ALPHA_CU = 0.00393  # 1/K: annealed copper's temperature coefficient of resistance at 20°C (IEC 60028; Cirris)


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


def at_temperature(r20: float, t: float) -> float:
    """A copper conductor's resistance at `t` °C from its `r20` at 20°C: R₂₀(1 + 0.00393(T − 20))."""
    return r20 * (1.0 + ALPHA_CU * (t - 20.0))


@dataclass(frozen=True)
class HotResistance:
    """`resistance[cable]` at each cable's own `temperature` (`electrics.hot_resistance`, P7), read `Coupled` (with no
    network, a cable reads `temperature`'s fallback: a `cables_ok(ambient=)` in the same checks() where there is one,
    else none, and then it stays at 20°C, its origin saying so)."""

    source: str | None = None
    name: ClassVar[str] = "electrics.hot_resistance"
    version: ClassVar[int] = 1
    reads: ClassVar[tuple] = (
        Coupled("temperature", why="a conductor's resistance rises with its temperature, and its I²R heats it"),)
    carries_bands: ClassVar[bool] = True
    rises: ClassVar[tuple] = ("temperature",)
    writes: ClassVar[tuple] = ("resistance",)
    views: ClassVar[tuple] = ("cable_resistance",)

    def solve(self, view) -> dict:
        r20, origins20, missing = _known(view, "cable_resistance")
        temps = view.read("temperature")
        values, origins, bands = {}, {}, {}
        for k, r in r20.items():
            if k in temps.values:
                t, band, said = temps.values[k], temps.bands.get(k), f"at its {temps.values[k]:.1f}°C ({temps.writer})"
            else:
                t, band, said = 20.0, None, "at 20°C: no analysis here solves its temperature"
            values[k] = at_temperature(float(r), t)
            origins[k] = f"{origins20[k]}; {said}: x(1 + {ALPHA_CU:g}(T - 20))"
            if band is not None:
                bands[k] = (at_temperature(float(r), band[0]), at_temperature(float(r), band[1]))
        how = "each cable's own temperature, solved with its heat (resistance(at=\"temperature\"))"
        assumed = (Input("conductor temperature", how, "derived",
                         f"R = R20(1 + {ALPHA_CU:g}(T - 20)): copper's temperature coefficient (IEC 60028)"),)
        return {"resistance": FacetValue(values, self.name, origins, assumed, "", missing, bands)}


@dataclass(frozen=True, eq=False)
class ResistanceAnalysis(Declaration):
    """`resistance(at="temperature")`'s declaration: the cables' resistance at their solved temperature. Heavy alone
    (run by `aicad analyse`, `--level heavy` or `--only electrics.resistance`); a `thermal.network` of the same checks()
    reads it through its heat, so the two are one coupling group."""

    measured_by = Measured("aicad.kits.electrics_facets.kernel.resistance_reader:measure_resistance")

    levels = ("heavy",)
    analysis = True
    keyed = False

    def default_name(self) -> str:
        return "electrics.resistance"


def resistance(*, at="temperature", name: str | None = None, runs_at: str | None = None) -> ResistanceAnalysis:
    """The cables' resistance at their own temperature, in `checks()` (P7): `yield resistance(at="temperature")` rates
    each cable at its temperature, solved together with a `thermal.network` of the same checks() (its I²R heats it,
    its heat warms it: a coupling group, swept until no cable moves 0.01K). R = R₂₀(1 + 0.00393(T − 20)). Without it every cable is at
    20°C (IEC 60228's figure)."""
    line = caller_source()
    if at != "temperature" or not isinstance(at, str):
        raise ModelError(f"resistance(at=) takes \"temperature\": each cable's own, solved with its heat (without "
                         f"it each cable is at 20°C, IEC 60228's); got {value_text(at)}", code="bad-check-args",
                         source=line)
    return moved(ResistanceAnalysis(name=name, source=line, function="electrics.resistance"), runs_at)


def through_loss(eta: float, out_watts: float) -> float:
    """A pass-through's loss, W: its input less its output, `out / η − out` = (1 − η)/η × out."""
    return (1.0 - eta) / eta * out_watts


@dataclass(frozen=True)
class ElectricLosses:
    """`heat[part]` (`electrics.losses`, the fallback writer of `heat`): I²R per cable, pass-through losses and stated
    heats, per leaf part (and per assembly a heat is stated on). Each value's origin
    says how it was found; a part with none says why and how to state it."""

    name: ClassVar[str] = "electrics.losses"
    version: ClassVar[int] = 4
    reads: ClassVar[tuple] = ("current", "resistance")
    rises: ClassVar[tuple] = ("current", "resistance")
    writes: ClassVar[tuple] = ("heat",)
    source: ClassVar[str | None] = None
    views: ClassVar[tuple] = ("leaf", "cable_carriers", "losses", "rule_losses", "stated_heat")

    def solve(self, view) -> dict:
        current, resistance = view.read("current"), view.read("resistance")
        losses, loss_origins, unknown = _known(view, "losses")
        ruled = view.attribute("rule_losses")
        stated = view.attribute("stated_heat")
        carriers = view.attribute("cable_carriers")
        values, origins, missing = {}, {}, {}
        for key in view.attribute("leaf"):
            parts, words, why = [], [], None
            cable = CableKey(key.path)
            if view.has(cable):
                if cable in current.values and cable in resistance.values:
                    amps, ohms = current.values[cable], resistance.values[cable] / 2.0  # one core of the loop
                    n, which = carriers[cable]
                    parts.append(n * amps * amps * ohms)
                    words.append(f"I²R ({amps:.4g}A)² x {ohms:.4g}Ω a core x {n:.3g} {which}")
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
                stands = f", for the assumed {ruled[key][0]:.3g}W" if key in ruled else ""
                words.append(f"stated {float(watts):g}W ({line}{stands})")
                why = None  # a stated heat stands for the figure it has not (a loss, a cable's current)
            elif key in ruled:
                watts, how = ruled[key]
                parts.append(float(watts))
                words.append(how)
            if why is not None:
                missing[key] = why
                continue
            values[key] = float(sum(parts))
            origins[key] = " + ".join(words) if words else "draws no power: 0W"
        for key, (watts, line) in stated.items():  # stated on an assembly: its own entry, never dropped
            if key not in values:
                values[key], origins[key] = float(watts), f"stated {float(watts):g}W ({line})"
        return {"heat": FacetValue(values, self.name, origins, (), "", missing)}


ELECTRICS = {"electrics.current": CircuitCurrent, "electrics.resistance": CableResistance,
             "electrics.losses": ElectricLosses}


def electrics_fallbacks() -> dict:
    """facet -> its electrics fallback writer."""
    return {"current": CircuitCurrent(), "resistance": CableResistance(), "heat": ElectricLosses()}


_KERNEL = "aicad.kits.electrics_facets.kernel.heat_reader"

KIT = register(Kit(
    name="electrics", module=__name__, requires=("devices", "wiring"),
    summary="current, resistance and heat from the W3 circuits, each its facet's fallback (no asking needed)",
    facets=(
        Facet("current", ("cable",), "A", fallback="electrics.current",
              means="a cable's current: the circuit walk's (the loads beyond it), else its Cable(current=), as "
                    "cables_ok reads it"),
        Facet("resistance", ("cable",), "Ω", fallback="electrics.resistance",
              means="a cable's loop resistance at 20°C, out and back over its length (IEC 60228 class 5 per km)"),
        Facet("heat", ("part", "thing"), "W", mapping="conservative", fallback="electrics.losses", total=True,
              means="the heat a part gives off in use: a cable's I²R over the cores that carry its current, a pass-through's (1 − η)/η × its output (a "
                    "supply's or a Power.into(efficiency=)'s), plus any thermal.source(part, W) stated; a powered part "
                    "with no loss figure has none until it is stated (missing-input)"),
    ),
    fallbacks=(CircuitCurrent, CableResistance, ElectricLosses),
    views=(KitView("cable_current", f"{_KERNEL}:currents"),
           KitView("cable_resistance", f"{_KERNEL}:resistances", keyed="identity"),
           KitView("cable_carriers", f"{_KERNEL}:carriers"),
           KitView("losses", f"{_KERNEL}:losses"),
           KitView("rule_losses", f"{_KERNEL}:rule_losses"),
           KitView("stated_heat", f"{_KERNEL}:stated_heat"),
           KitView("stated_twice", f"{_KERNEL}:stated_twice")),
    model=f"{_KERNEL}:heat_of",
    # HotResistance is asked for by resistance(at="temperature") (its solver), not by its own name: help's "yield
    # <plugin name>(...)" would misspell it, so it is listed by the solver and the asking paragraph
    solvers=(Solver(ResistanceAnalysis, "aicad.kits.electrics_facets.kernel.resistance_reader:resistance_plugin",
                    writes=("resistance",), reads=("temperature",), plugins=("electrics.hot_resistance",), tables=("resistance",),
                    kind="cable", json_key="resistances",
                    absent="no resistance(at=) in any checks(): each cable at 20°C (from aicad.kits.electrics_facets "
                           "import resistance; yield resistance(at=\"temperature\"))"),),
    readers=(Reader("electrics.resistance", ("temperature[cable]",),
                    "with at=\"temperature\", each cable's resistance at its own temperature, read Coupled: with a "
                    "thermal.network of the same checks(), one coupling group (P7)"),),
    tables=(Table("heat", total=True, default=True), Table("current"), Table("resistance")),
    asking="the electrics facets (current, resistance, heat) need none: the circuits write them. To rate the cables "
           "at their own temperature, yield resistance(at=\"temperature\") beside a thermal.network (from "
           "aicad.kits.electrics_facets import resistance): the two are solved as one coupling group.",
))

__all__ = ["ALPHA_CU", "KIT", "CableResistance", "CircuitCurrent", "ELECTRICS", "ElectricLosses", "HotResistance",
           "PartKey", "ResistanceAnalysis", "at_temperature", "electrics_fallbacks", "resistance", "through_loss"]

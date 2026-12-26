"""The circuit kit, `from aicad.kits import circuit`: electronic circuits solved by a separate program (ngspice), in the design
they are part of.

    class Divider(Assembly):
        def build(self):
            self.supply = circuit.Supply(volts=12 * V, within=0.05)
            self.top, self.low = circuit.Resistor(ohms=10e3, within=0.01), circuit.Resistor(ohms=2.2e3, within=0.01)
            self.ground = circuit.Ground()
            connect(self.supply.plus, self.top.a)
            connect(self.top.b, self.low.a)
            connect(self.low.b, self.supply.minus, self.ground.pin)
            limit(self.low.a, "voltage", at_least=1.9 * V, at_most=2.5 * V)

Components (`components`) are things, joined at their pins by `connect`. Every voltage, current and heat is a facet, so a
`limit` holds it at rest and in every sim, and what warms a part is in its temperature. `circuit.starts_ok` is for the first
moments after the supplies come on, `circuit.loses_ok` for what it wastes on the way to its loads, `circuit.temps_ok` for whether
the circuit was solved as warm as it gets.

Pure Python: the kernel side is `aicad.kits.circuit.kernel`."""
from dataclasses import dataclass

from aicad.analysis.facets import Facet, Reader
from aicad.analysis.kits import Code, KitView, Solver, Table
from aicad.checks import Declaration, Measured, moved
from aicad.core.connect import FlowPort
from aicad.core.graph import ModelError
from aicad.core.units import Quantity, is_number, require, value_text
from aicad.errors import caller_source
from aicad.kit import Kit, register
from aicad.kits.circuit.components import (ELECTRIC, Between, Capacitor, Component, CurrentDraw, Device, Diode, Ground, Inductor, Lead,
                                           Resistor, SineWave, SquareWave, Supply, Switch)
from aicad.kits.circuit.cores import T90_26, T106_26, CoilCore, GaussLoss, PowerLoss
from aicad.kits.circuit.solved import GIVEN, CircuitSolve, DeclaredCircuit
from aicad.kits.circuit.spice_run import NGSPICE


@dataclass(frozen=True, eq=False)
class StartsOk(Declaration):
    """`circuit.starts_ok(...)`: the function's own words."""

    measured_by = Measured("aicad.kits.circuit.kernel.checks_measured:measure_starts")
    scope = "assembly"

    subject: object = None
    by: Quantity | None = None
    at_least: Quantity | None = None
    at_most: Quantity | None = None
    never_over: Quantity | None = None
    keyed = False

    def default_name(self) -> str:
        return f"circuit.starts_ok({self.subject.path.split('.', 1)[-1]})"

    def facet_reads(self) -> tuple:
        return tuple((f, None) for f in (*GIVEN, "resistance"))


@dataclass(frozen=True, eq=False)
class LosesOk(Declaration):
    """`circuit.loses_ok(...)`: the function's own words."""

    measured_by = Measured("aicad.kits.circuit.kernel.checks_measured:measure_loses")
    scope = "assembly"

    loads: tuple = ()
    at_most: Quantity | None = None
    efficiency: float | None = None
    keyed = False

    def default_name(self) -> str:
        return f"circuit.loses_ok({', '.join(c.path.split('.', 1)[-1] for c in self.loads)})"

    def facet_reads(self) -> tuple:
        return tuple((f, None) for f in (*GIVEN, "resistance"))


@dataclass(frozen=True, eq=False)
class CircuitTempsOk(Declaration):
    """`circuit.temps_ok(...)`: the function's own words."""

    measured_by = Measured("aicad.kits.circuit.kernel.checks_measured:measure_temps")
    scope = "assembly"
    keyed = False

    def default_name(self) -> str:
        return "circuit.temps_ok"

    def facet_reads(self) -> tuple:
        return (("temperature", None),)


def starts_ok(subject, *, by, at_least=None, at_most=None, never_over=None, name: str | None = None,
              runs_at: str | None = None) -> StartsOk:
    """What happens as every supply comes on at once, with nothing stored in any capacitor or inductor. `subject`, a pin
    (`self.out.a`): from `by` on, and for as long again, its voltage is from `at_least` to `at_most`, and never at any moment over
    `never_over`. `subject`, a component (`self.fuse`): no more than `never_over` amps pass in any of its pins (an inrush) up
    to twice `by`. Read in every sim that says something of a component."""
    line, where = caller_source(), "circuit.starts_ok"
    pin = isinstance(subject, FlowPort) and subject.flow == "electric"
    if not pin and (not isinstance(subject, Component) or isinstance(subject, Ground)):
        raise ModelError(f"{where} takes a pin (self.load.plus) or a component (self.fuse), got {value_text(subject)}",
                         code="bad-check-args", source=line)
    by = require(by, "time", f"{where} by", line)
    held = {n: None if v is None else require(v, "voltage" if pin else "current", f"{where} {n}", line)
            for n, v in (("at_least", at_least), ("at_most", at_most), ("never_over", never_over))}
    if not by.value > 0 or not any(v is not None for v in held.values()):
        raise ModelError(f"{where} takes by=, a time over 0, and at_least=, at_most= or never_over=", code="bad-check-args", source=line)
    if not pin and (held["never_over"] is None or held["at_least"] is not None or held["at_most"] is not None):
        raise ModelError(f"{where} of a component holds the most amps in it: never_over=3 * A", code="bad-check-args", source=line)
    return moved(StartsOk(subject=subject, by=by, **held, name=name, source=line, function=where), runs_at)


def loses_ok(*loads, at_most=None, efficiency: float | None = None, name: str | None = None, runs_at: str | None = None) -> LosesOk:
    """What the circuit that feeds `loads` (its components they are: `self.load`) turns into heat on the way, everything in it but
    them, is `at_most` so many watts; `efficiency`, what the loads take as a share of that and the losses together, is at least
    this. Over what each value may be, in the state the circuit goes on in, and in every sim that says something of a component."""
    line, where = caller_source(), "circuit.loses_ok"
    if not loads or not all(isinstance(c, Component) and not isinstance(c, Ground) for c in loads):
        raise ModelError(f"{where} takes the components that are fed (self.load), got {value_text(loads)}", code="bad-check-args", source=line)
    at_most = None if at_most is None else require(at_most, "power", f"{where} at_most", line)
    if at_most is None and efficiency is None:
        raise ModelError(f"{where} takes at_most=, watts, or efficiency=, a share", code="bad-check-args", source=line)
    if efficiency is not None and (not is_number(efficiency) or not 0 < efficiency < 1):
        raise ModelError(f"{where} efficiency= is a share over 0 and under 1 (0.9), got {value_text(efficiency)}", code="bad-check-args", source=line)
    return moved(LosesOk(loads=loads, at_most=at_most, efficiency=efficiency, name=name, source=line, function=where), runs_at)


def temps_ok(*, name: str | None = None, runs_at: str | None = None) -> CircuitTempsOk:
    """Every component held by a part of this assembly is as warm as its circuit was solved for: its part's temperature (its
    `service_temp`, or what a thermal analysis of the same checks() solves), with its range, is within the `celsius=` of the
    circuit's components. A transistor drops more as it warms, so a circuit solved at 25°C says little of one at 90°C."""
    return moved(CircuitTempsOk(name=name, source=caller_source(), function="circuit.temps_ok"), runs_at)


_READER = "aicad.kits.circuit.kernel.circuit_reader"

KIT = register(Kit(
    name="circuit", module=__name__, requires=("wiring",),
    summary="electronic circuits solved by ngspice: voltages, currents and heat, over what each value may be",
    flows=(ELECTRIC,),
    facets=(
        Facet("voltage", ("flow_port",), "V", tol=1e-6, means="a pin's voltage from its circuit's ground, on average; circuit.solve"),
        Facet("voltage_least", ("flow_port",), "V", tol=1e-6, means="the lowest a pin's voltage goes, over a wave; circuit.solve"),
        Facet("voltage_most", ("flow_port",), "V", tol=1e-6, means="the highest a pin's voltage goes, over a wave; circuit.solve"),
        Facet("voltage_swing", ("flow_port",), "V", tol=1e-6,
              means="how far a pin's voltage goes from its lowest to its highest, its ripple; circuit.solve"),
        Facet("current_in", ("flow_port",), "A", mapping="conservative", tol=1e-9,
              means="the current into a component at a pin, on average; circuit.solve"),
        Facet("peak_volts", ("thing",), "V", tol=1e-6, means="the most volts across a component's pins at any moment; circuit.solve"),
        Facet("peak_amps", ("thing",), "A", tol=1e-9, means="the most amps in any pin of a component at any moment; circuit.solve"),
        Facet("emf", ("thing",), "V", fallback="circuit.declared",
              means="what a circuit.Supply gives with nothing drawn (a wave's peak); by default its volts="),
        Facet("draw", ("thing",), "A", fallback="circuit.declared", span=(0.0, float("inf")),
              means="what a circuit.CurrentDraw takes; by default its amps="),
        Facet("closed", ("thing",), "1", fallback="circuit.declared", span=(0.0, 1.0),
              means="whether a circuit.Switch is on, 1 or 0; by default its on="),
    ),
    fallbacks=(DeclaredCircuit,), plugins=(CircuitSolve,),
    views=(KitView("circuits", f"{_READER}:circuits"),),
    model=f"{_READER}:shown",
    solvers=(Solver(None, f"{_READER}:circuit_plugin", writes=CircuitSolve.writes, reads=CircuitSolve.reads,
                    plugins=("circuit.solve",)),),
    readers=(Reader("circuit.starts_ok", ("emf[thing]", "draw[thing]", "closed[thing]", "resistance[cable]"),
                    "what each component is, from which it solves the first moments after the supplies come on"),
             Reader("circuit.loses_ok", ("emf[thing]", "draw[thing]", "closed[thing]", "resistance[cable]"),
                    "what each component is, from which it solves what the circuit loses, over what each value may be"),
             Reader("circuit.temps_ok", ("temperature[part]",),
                    "each component's part's, against the temperatures its circuit was solved at")),
    codes=(Code("circuit-start", "circuit.starts_ok: a voltage or a current past its limit as the supplies come on", analysis_only=False),
           Code("circuit-losses", "circuit.loses_ok: a circuit wastes more than it may", analysis_only=False),
           Code("circuit-warmth", "circuit.temps_ok: a part warmer or colder than its circuit was solved at", analysis_only=False)),
    tables=tuple(Table(f, hide_zero=False, default=f in ("voltage", "peak_amps"))
                 for f in ("voltage", "voltage_least", "voltage_most", "voltage_swing", "current_in", "peak_volts", "peak_amps")),
    programs=(NGSPICE,),
    asking="A circuit needs no asking: a design with a circuit.Component in it has its voltages, currents and heat "
           "(aicad help circuit).",
))

__all__ = ["KIT", "Between", "Capacitor", "CircuitTempsOk", "CoilCore", "Component", "CurrentDraw", "Device", "Diode", "GaussLoss", "Ground",
           "Inductor", "Lead", "LosesOk", "PowerLoss", "Resistor", "SineWave", "SquareWave", "StartsOk", "Supply", "Switch", "T106_26",
           "T90_26", "loses_ok", "starts_ok", "temps_ok"]

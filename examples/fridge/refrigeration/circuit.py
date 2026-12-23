"""The refrigerant's circuit: the things it passes through, and what it does in one state (`Cycle`)."""
from dataclasses import dataclass
from typing import ClassVar

from scipy.optimize import brentq

from aicad import FlowPort, Part, Thing
from aicad.analysis.entity_keys import EntityKey, PartKey
from aicad.analysis.facets import AnalysisError
from aicad.analysis.plugin import Coupled, FacetValue
from aicad.core.connect import Flow, junctions
from aicad.core.graph import ModelError
from refrigeration import r134a

REFRIGERANT = Flow("refrigerant", across=("refrigerant_pressure",), through=("refrigerant_flow",), same=("fluid",),
                   help="a sealed circuit's refrigerant, at one pressure where two things meet")


class Compressor(Part):
    """What a compressor is to its circuit, whatever its body: `swept` m³ a revolution, `turns` a second, the share
    `fills` of it that each stroke takes in, the share `efficiency` of its power that presses the gas, and the share `warms`
    of its power its own shell gives off."""

    swept = 3.0e-6
    turns = 50.0
    fills = 0.65
    efficiency = 0.55
    warms = 0.35

    def circuit(self):
        self.suction = FlowPort("refrigerant", fluid="R134a")
        self.discharge = FlowPort("refrigerant")
        self.shell = FlowPort("heat")


class Coil(Part):
    """An evaporator or a condenser: `passes` W/K from the refrigerant to its own metal."""

    passes = 25.0

    def circuit(self):
        self.inlet = FlowPort("refrigerant")
        self.outlet = FlowPort("refrigerant")
        self.skin = FlowPort("heat")


class Capillary(Thing):
    """The narrow tube that lets the pressure down. It passes what the compressor pumps: its bore is not sized here."""

    def build(self):
        self.inlet = FlowPort("refrigerant")
        self.outlet = FlowPort("refrigerant")


@dataclass(frozen=True)
class Loop:
    """One closed circuit, by its parts."""

    compressor: Compressor
    condenser: Coil
    evaporator: Coil

    def ends(self) -> tuple:
        """The flow ports on the high side, and on the low."""
        return (self.compressor.discharge, self.condenser.inlet, self.condenser.outlet), \
            (self.evaporator.inlet, self.evaporator.outlet, self.compressor.suction)


def loops(sub) -> tuple:
    """Each compressor's `Loop`, followed from its discharge round to its suction."""
    met = {end: junction for junction in junctions(sub.top, "refrigerant") for end in junction.ends}
    found = {}
    for built in sub.nodes:
        if not isinstance(built.part, Compressor):
            continue
        at, passed = built.part.discharge, []
        while True:
            onward = [e for e in met[at].ends if e is not at]
            if len(onward) != 1:
                raise ModelError(f"the circuit of {built.part.path} is not one closed loop: {at} is joined to "
                                 f"{len(onward)} others", path=at.path, code="bad-connection", source=built.part._source)
            thing = onward[0].owner
            if thing is built.part:
                break
            passed.append(thing)
            at = thing.outlet if onward[0] is thing.inlet else thing.inlet
        kinds = [type(t) for t in passed if not isinstance(t, Coil)]
        if len(passed) != 3 or not isinstance(passed[1], Capillary) or kinds != [Capillary] \
                or onward[0] is not built.part.suction:
            raise ModelError(f"the circuit of {built.part.path} goes condenser, capillary, evaporator and back to its suction, "
                             f"got {', '.join(t.path for t in passed)}", path=built.part.path, code="bad-connection",
                             source=built.part._source)
        found[PartKey(built.part.path)] = (Loop(built.part, passed[0], passed[2]), "")
    return found, {}


def cycle(loop: Loop, cold: float, warm: float) -> dict:
    """What the circuit does with its evaporator's metal at `cold` °C and its condenser's at `warm`: the two temperatures the
    refrigerant boils and condenses at, where what the coils pass is what the refrigerant carries."""
    c = loop.compressor

    def at(boils: float, condenses: float) -> tuple:
        flow = c.swept * c.turns * c.fills * r134a.density(boils)
        power = flow * r134a.lifted(boils, condenses) / c.efficiency
        taken = flow * (r134a.vapour(boils) - r134a.liquid(condenses))
        return flow, power, taken, taken + power * (1 - c.warms)

    def condensing(boils: float) -> float:
        return brentq(lambda t: loop.condenser.passes * (t - warm) - at(boils, t)[3], warm, r134a.HOTTEST, xtol=1e-9)

    try:
        boils = brentq(lambda t: loop.evaporator.passes * (cold - t) - at(t, condensing(t))[2], r134a.COLDEST, cold, xtol=1e-9)
        condenses = condensing(boils)
    except ValueError:
        raise AnalysisError(f"refrigeration.cycle: {c.path} has no steady state with its evaporator at {cold:.0f}°C and its "
                            f"condenser at {warm:.0f}°C (R134a from {r134a.COLDEST:g} to {r134a.HOTTEST:g}°C)", path=c.path,
                            code="not-converged") from None
    flow, power, taken, given = at(boils, condenses)
    return {"boils": boils, "condenses": condenses, "flow": flow, "power": power, "taken": taken, "given": given}


@dataclass(frozen=True)
class Cycle:
    """Each circuit while its thermostat has it on. Off, both sides are taken to be at the evaporator's own pressure."""

    source: str | None = None
    name: ClassVar[str] = "refrigeration.cycle"
    version: ClassVar[int] = 1
    reads: ClassVar[tuple] = ("running", Coupled("temperature", why="the coils' own warmth sets the pressures"))
    writes: ClassVar[tuple] = ("heat", "draws", "refrigerant_pressure", "refrigerant_flow")
    views: ClassVar[tuple] = ("refrigerant_loops", "thermostats")

    def solve(self, view) -> dict:
        running, warmth = view.read("running").values, view.read("temperature").values
        rules = {}
        for k, (rule, _) in view.attribute("thermostats").items():
            if rule.runs in rules:
                raise AnalysisError(f"{self.name}: {k.path} and {rules[rule.runs].path} both run {rule.runs.path}: one says "
                                    f"when", path=k.path, code="bad-connection")
            rules[rule.runs] = k
        heat, draws, pressure, passing = {}, {}, {}, {}
        for key, (loop, _) in view.attribute("refrigerant_loops").items():
            if loop.compressor not in rules:
                raise AnalysisError(f"{self.name}: nothing says when {key.path} runs: Thermostat(runs=...)", path=key.path,
                                    code="missing-input")
            on = running[rules[loop.compressor]] > 0.5
            metal = [warmth.get(PartKey(p.path), 20.0) for p in (loop.evaporator, loop.condenser)]
            got = cycle(loop, *metal) if on else {"boils": metal[0], "condenses": metal[0], "flow": 0.0, "power": 0.0,
                                                  "taken": 0.0, "given": 0.0}
            heat |= {PartKey(loop.evaporator.path): -got["taken"], PartKey(loop.condenser.path): got["given"],
                     key: loop.compressor.warms * got["power"]}
            draws[key] = got["power"]
            for ends, t in zip(loop.ends(), (got["condenses"], got["boils"])):
                for end in ends:
                    k = EntityKey("flow_port", end.path)
                    pressure[k] = r134a.pressure(t)
                    passing[k] = got["flow"] * (1 if end.name in ("inlet", "suction") else -1)
        return {n: FacetValue(v, self.name) for n, v in zip(self.writes, (heat, draws, pressure, passing))}


def cycle_plugin(sub) -> Cycle | None:
    return Cycle() if loops(sub)[0] else None

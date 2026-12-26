"""The circuits of a design solved (`CircuitSolve`, `circuit.solve`): every junction's voltage, every pin's current, and what each
component turns into heat, which is the `heat` facet's, so that whatever works out temperatures has it.

It stands ready: a design with a component in it needs no line in checks(). Components that share a junction other than the
ground's are one circuit, and each circuit is solved by itself. In a sim in time a circuit is taken to have settled at every
moment, for it does so in far less time than anything warms; its first moments are `circuit.starts_ok`'s.

Pure Python: never imports OCP or `aicad.kernel`."""
from collections.abc import Mapping
from dataclasses import dataclass, replace
from functools import lru_cache
from typing import ClassVar

import numpy as np

from aicad.analysis.entity_keys import CableKey, EntityKey
from aicad.analysis.facets import AnalysisError
from aicad.analysis.plugin import FacetValue
from aicad.checks import Input
from aicad.kits.circuit.components import OPEN
from aicad.kits.circuit.spice_run import NGSPICE, CircuitCase
from aicad.kits.circuit.spread import CircuitSpread, ValueRange, solve_over

GIVEN = ("emf", "draw", "closed")  # what a sim may say of a component
SWINGS = 1e-3  # the share of the most volts in a circuit by which a voltage may move and still be one voltage


@dataclass(frozen=True)
class CircuitOf:
    """One circuit of a design: its `elements`, and the junction of each one's pins (0 the ground's)."""

    elements: tuple
    nodes: tuple
    taps: tuple = ()  # `(flow port's path, its junction)` of what only names a junction: the ground's pin, a board's terminal


@dataclass(frozen=True)
class DeclaredCircuit:
    """What a sim may give of a component, as the component itself says it."""

    name: ClassVar[str] = "circuit.declared"
    version: ClassVar[int] = 1
    reads: ClassVar[tuple] = ()
    writes: ClassVar[tuple] = GIVEN
    source: ClassVar[str | None] = None
    views: ClassVar[tuple] = ("circuits",)

    def solve(self, view) -> dict:
        values, bands = {f: {} for f in GIVEN}, {f: {} for f in GIVEN}
        for circuit, _ in view.attribute("circuits").values():
            for e in circuit.elements:
                if e.facet in values:
                    key = EntityKey("thing", e.path)
                    values[e.facet][key] = e.value
                    if e.span("value"):
                        bands[e.facet][key] = e.span("value")
        return {f: FacetValue(values[f], self.name, {k: f"{k.path}'s own" for k in values[f]}, bands=bands[f]) for f in GIVEN}


def case_of(circuit: CircuitOf, read) -> tuple:
    """`(CircuitCase, its ranges)` of `circuit`, `read(facet, key)` giving `(value, band or None)` of what the design or a sim
    says of a component."""
    elements, ranges = [], []
    for i, e in enumerate(circuit.elements):
        value, band = e.value, None
        if e.facet == "resistance":
            value, band = read("resistance", CableKey(e.cable))
        elif e.facet:
            value, band = read(e.facet, EntityKey("thing", e.path))
        if e.facet == "closed":
            e, value = replace(e, ohms=0.0), e.ohms if value >= 0.5 else OPEN
        if e.facet == "resistance" and not value > 0:
            raise AnalysisError(f"{e.path}: {e.cable} has no resistance to solve with", path=e.path, code="missing-input")
        if band is None and e.facet not in GIVEN:
            band = e.span("value")
        elements.append(replace(e, value=float(value)))
        if band is not None and band[1] > band[0]:
            ranges.append(ValueRange(i, *map(float, band)))
        ranges += [ValueRange(i, low, high, field) for field, low, high in e.spans if field != "value"]
    cold, hot = min(e.celsius[0] for e in elements), max(e.celsius[1] for e in elements)
    if hot > cold:
        ranges.append(ValueRange(None, cold, hot))
    return CircuitCase(tuple(elements), circuit.nodes, (cold + hot) / 2), tuple(ranges)


@lru_cache(maxsize=256)
def _solved(case: CircuitCase, ranges: tuple):
    """Solved once a process: the same circuit is asked for at every step of a sim in time."""
    return solve_over(case, ranges)


def assumed(case: CircuitCase, got: CircuitSpread, ranges: tuple, settled: tuple) -> tuple:
    """What a reader of the answer should know it rests on."""
    warm = next((r for r in ranges if r.of is None), None)
    said = f"{case.celsius:g}°C" if warm is None else f"{warm.low:g} to {warm.high:g}°C"
    out = [Input("circuit warmth", said, "assumed", "each component's celsius=: circuit.temps_ok holds a design to it")]
    if ranges:
        out.append(Input("circuit range", f"{len(ranges)} values that may differ, in {got.trials} trials", "derived", "each at both "
                         "its ends, then all at the ends that raise and lower each result: tried, not proven"))
    if case.waved and (flat := [e.path for e in case.elements if e.kind == "inductor" and e.coil is None]):
        out.append(Input("circuit coil", ", ".join(flat), "assumed", "the same inductance at any current and no loss in its core: "
                         "falls= gives its datasheet's curve, turns= and core= both"))
    if bare := [e.path for e in case.elements if e.coil and e.coil.core is None]:
        out.append(Input("circuit core", ", ".join(bare), "assumed", "no loss in its core: turns= and core= give it"))
    if begun := [f"{e.path} at {e.begins:g}" for e in case.elements if e.begins is not None]:
        out.append(Input("circuit begins", ", ".join(begun), "assumed", "of the states it could go on in, the one it comes to from there"))
    if got.left_out:
        out.append(Input("circuit model", f"ngspice does not know {got.left_out}", "assumed", "left out of the model"))
    return (*out, *(i for i in settled if i.name != "program"))


@dataclass(frozen=True)
class CircuitSolve:
    """The module's analysis."""

    source: str | None = None
    name: ClassVar[str] = "circuit.solve"
    version: ClassVar[int] = 2
    reads: ClassVar[tuple] = (*GIVEN, "resistance")
    writes: ClassVar[tuple] = ("voltage", "voltage_least", "voltage_most", "voltage_swing", "current_in", "peak_volts",
                               "peak_amps", "heat", "current")
    views: ClassVar[tuple] = ("circuits",)
    carries_bands: ClassVar[bool] = True
    program: ClassVar = NGSPICE

    def solve(self, view) -> dict:
        given = {f: view.read(f) for f in self.reads}

        def read(facet: str, key) -> tuple:
            return given[facet].of(key), given[facet].bands.get(key)
        out = _Written()
        for circuit, _ in view.attribute("circuits").values():
            case, ranges = case_of(circuit, read)
            answer = _solved(case, ranges)
            out.add(case, circuit.taps, answer.value, assumed(case, answer.value, ranges, answer.inputs))
        return {f: FacetValue(out.values[f], self.name, assumed=tuple(dict.fromkeys(out.assumed)), bands=out.bands[f],
                              doubts=out.doubts if f == "voltage" else {}) for f in self.writes}


class _Written:
    """The facets as the circuits of a design are solved one after another."""

    def __init__(self):
        self.values: Mapping = {f: {} for f in CircuitSolve.writes}
        self.bands: Mapping = {f: {} for f in CircuitSolve.writes}
        self.doubts: dict = {}
        self.assumed: list = []

    def add(self, case: CircuitCase, taps: tuple, got: CircuitSpread, said: tuple) -> None:
        self.assumed.extend(said)
        rows = zip(got.figures, got.low, got.high)

        def next_rows(n: int) -> list:
            return [next(rows) for _ in range(n)]
        volts = [next_rows(case.count) for _ in range(4)]  # each junction's mean, least, most and swing
        most = max(float(np.abs(got.nominal.volts).max()), 1e-9)
        for path, n in (*taps, *((f"{e.path}.{pin}", n) for e, at in zip(case.elements, case.nodes) for pin, n in zip(e.pins, at))):
            key = EntityKey("flow_port", path)
            for facet, one in zip(("voltage", "voltage_least", "voltage_most", "voltage_swing"), volts):
                self._put(facet, key, one[n])
            if volts[2][n][0] - volts[1][n][0] > SWINGS * most:
                self.doubts[key] = (f"its voltage goes from {volts[1][n][0]:.4g}V to {volts[2][n][0]:.4g}V and back, and voltage is "
                                    f"its mean: limit voltage_least, voltage_most or voltage_swing")
        for e in case.elements:
            for pin, amps in zip(e.pins, next_rows(len(e.pins))):
                self._put("current_in", EntityKey("flow_port", f"{e.path}.{pin}"), amps)
        for e in case.elements:
            heat, across, through = next_rows(3)
            key = EntityKey("thing", e.path)
            self._put("peak_volts", key, across)
            self._put("peak_amps", key, through)
            heat = tuple(max(float(x), 0.0) for x in heat)  # a device that gives power, a solar cell, warms by none
            if e.cable:  # the steady current that warms it as much; its heat is its cable's own, which reads this
                self._put("current", CableKey(e.cable), tuple((w / e.value) ** 0.5 for w in heat))
            else:
                self._put("heat", key, heat)

    def _put(self, facet: str, key, row: tuple) -> None:
        value, low, high = map(float, row)
        self.values[facet][key] = value
        if high > low:
            self.bands[facet][key] = (low, high)


__all__ = ["CircuitOf", "CircuitSolve", "DeclaredCircuit", "GIVEN", "assumed", "case_of"]

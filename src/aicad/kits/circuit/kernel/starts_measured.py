"""`circuit.starts_ok` and `circuit.temps_ok` measured."""
import numpy as np

from aicad.analysis.entity_keys import PartKey
from aicad.analysis.givens import holder_of
from aicad.analysis.kernel.backbone_reader import reading
from aicad.checks import FAIL, PASS
from aicad.core.connect import FlowPort
from aicad.core.graph import ModelError, root_of
from aicad.core.units import A, V
from aicad.kernel.measure.base import check_result
from aicad.kits.circuit.kernel.circuit_reader import circuits_of, components
from aicad.kits.circuit.solved import assumed, case_of
from aicad.kits.circuit.spread import solve_over


def _seconds(t: float) -> str:
    return next(f"{t * k:.3g}{u}" for k, u in ((1, "s"), (1e3, "ms"), (1e6, "µs"), (1e9, "ns")) if t * k >= 1 or u == "ns")


def _pin_figures(node: int, by: float):
    """What is read of a pin: its least and its most from `by` on, and its most at any time."""
    def read(got) -> np.ndarray:
        volts = got.volts[node]
        late = volts[got.times >= by * (1 - 1e-9)]
        return np.array([late.min(), late.max(), volts.max()])
    return read, lambda got: np.full(3, max(float(np.abs(got.volts).max()), 1e-9))


def _amps_figures(i: int):
    def read(got) -> np.ndarray:
        return np.array([np.abs(got.amps[i]).max()])
    return read, lambda got: np.maximum(read(got), 1e-9)


def measure_starts(node, decl, call):
    subject, root = decl.subject, root_of(node.part)
    pin = isinstance(subject, FlowPort)
    found = None
    for circuit in circuits_of(root):
        for path, n in (*circuit.taps, *((f"{e.path}.{p}", n) for e, at in zip(circuit.elements, circuit.nodes)
                                         for p, n in zip(e.pins, at))) if pin else ():
            if path == subject.path:
                found = circuit, n
        for i, e in enumerate(() if pin else circuit.elements):
            if e.path == subject.path:
                found = circuit, i
    if found is None:
        raise ModelError(f"{decl.label}: {subject.path} is in no circuit of {root.path}", code="bad-check-args", source=decl.source)
    circuit, which = found

    def said(facet: str, key) -> tuple:
        got = reading(key, facet, root, call.profile)
        return got.values[key], got.bands.get(key)
    case, ranges = case_of(circuit, said)
    by = decl.by.value
    read, scale = _pin_figures(which, by) if pin else _amps_figures(which)
    answer = solve_over(case, ranges, over=2 * by, read=read, scale=scale)
    got = answer.value
    inputs = (*(i for i in answer.inputs if i.name == "program"), *assumed(case, got, ranges, answer.inputs))

    def result(status, words, value, limit, code=None):
        return check_result(node, decl, status, words, value, limit, code=code, inputs=inputs)
    most = float(got.high[-1])
    if pin:
        low, high = float(got.low[0]), float(got.high[1])
        words = f"from {_seconds(by)} on it is {low:.4g} to {high:.4g}V, and at most {most:.4g}V on the way"
        for limit, value, wrong in ((decl.at_least, low, decl.at_least is not None and low < decl.at_least.value),
                                    (decl.at_most, high, decl.at_most is not None and high > decl.at_most.value),
                                    (decl.never_over, most, decl.never_over is not None and most > decl.never_over.value)):
            if wrong:
                return result(FAIL, f"{words}: past the {limit}", value * V, limit, "circuit-start")
        return result(PASS, words, (low if decl.at_least is not None else most) * V, decl.at_least or decl.never_over or decl.at_most)
    words = f"takes at most {most:.4g}A as it starts"
    wrong = most > decl.never_over.value
    return result(FAIL if wrong else PASS, words, most * A, decl.never_over, "circuit-start" if wrong else None)


def measure_temps(node, decl, call):
    by_path = {c.path: c for c in components(node.part)}
    if not by_path:
        raise ModelError(f"{decl.label}: {node.part.path} has no circuit", code="bad-check-args", source=decl.source)
    worst = None
    for circuit in circuits_of(root_of(node.part)):
        own = [by_path[e.path] for e in circuit.elements if e.path in by_path]
        cold, hot = min(e.celsius[0] for e in circuit.elements), max(e.celsius[1] for e in circuit.elements)
        for part in dict.fromkeys(map(holder_of, own)):
            key = PartKey(part.path)
            got = reading(key, "temperature", part, call.profile)
            low, high = got.bands.get(key, (got.values[key],) * 2)
            past = max(high - hot, cold - low)
            if worst is None or past > worst[0]:
                worst = past, part, low, high, cold, hot
    past, part, low, high, cold, hot = worst
    words = f"{part.path} is {low:.1f} to {high:.1f}°C, and its circuit is solved at {cold:g} to {hot:g}°C"
    if past > 0.05:
        return check_result(node, decl, FAIL, f"{words}: give a component of it celsius=({min(cold, low):.0f}, {high + 1:.0f})", round(high, 2),
                       hot, code="circuit-warmth")
    return check_result(node, decl, PASS, words, round(high, 2), hot)


__all__ = ["measure_starts", "measure_temps"]

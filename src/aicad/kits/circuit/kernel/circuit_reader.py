"""The circuits of a design (`circuits`, the view `circuit.solve` reads): its components and where their pins meet."""
from aicad.analysis.entity_keys import EntityKey
from aicad.analysis.facets import AnalysisError
from aicad.analysis.kernel.subtree import analysis_backbone
from aicad.analysis.kits import default_fallbacks
from aicad.core.connect import junctions
from aicad.core.thing import things_of
from aicad.kits.circuit.components import Component, Ground
from aicad.kits.circuit.solved import CircuitOf, CircuitSolve


def components(top) -> list:
    """Every component in `top`'s tree."""
    return [t for t in things_of(top) if isinstance(t, Component)]


def circuit_plugin(sub) -> CircuitSolve | None:
    return CircuitSolve() if components(sub.top) else None


def _junctions(top) -> tuple:
    """`(flow port -> its junction's number, 0 the ground's; the flow ports that only name one)`. A pin joined to nothing is
    refused."""
    at, taps, last = {}, [], 0
    for junction in junctions(top, "electric"):
        owners = [end._owner for end in junction.ends]
        pins = [end for end, o in zip(junction.ends, owners) if isinstance(o, Component)]
        if len(pins) == 1 and not isinstance(pins[0]._owner, Ground):
            raise AnalysisError(f"{pins[0].path} is joined to nothing: connect it to another pin, or to the ground",
                                path=pins[0].path, source=pins[0]._owner._source, code="missing-input")
        if not pins:
            continue
        grounded = any(isinstance(o, Ground) for o in owners)
        last += not grounded
        for end, o in zip(junction.ends, owners):
            at[end] = 0 if grounded else last
            if not isinstance(o, Component) or isinstance(o, Ground):
                taps.append(end)
    return at, taps


def circuits_of(top) -> list:
    """The circuits of `top`'s tree, each a `CircuitOf`, its junctions numbered from 1 in the design's order. One with no ground
    is refused: its voltages are from nothing."""
    at, taps = _junctions(top)
    found = [(c, c.element(), [at[getattr(c, pin)] for pin in c.pins]) for c in components(top) if not isinstance(c, Ground)]
    group = {n: n for n in at.values() if n}

    def find(n: int) -> int:
        while group[n] != n:
            n = group[n]
        return n
    for _, _, pins in found:
        own = [find(n) for n in pins if n]
        for n in own[1:]:
            group[find(n)] = find(own[0])
    members: dict = {}
    for c, element, pins in found:
        live = [n for n in pins if n]
        if live:  # one with every pin at the ground does nothing
            members.setdefault(find(live[0]), []).append((c, element, pins))
    out = []
    for root, own in members.items():
        if all(n for _, _, pins in own for n in pins):
            first = own[0][0]
            raise AnalysisError(f"nothing in the circuit of {first.path} is at a circuit.Ground: join one to where its voltages "
                                f"are measured from", path=first.path, source=first._source, code="missing-input")
        number = {0: 0}
        for _, _, pins in own:
            for n in pins:
                number.setdefault(n, len(number))
        out.append(CircuitOf(tuple(e for _, e, _ in own), tuple(tuple(number[n] for n in pins) for _, _, pins in own),
                             tuple((t.path, number[at[t]]) for t in taps if at[t] and find(at[t]) == root)))
    if out:
        grounds = tuple((t.path, 0) for t in taps if not at[t])
        out[0] = CircuitOf(out[0].elements, out[0].nodes, out[0].taps + grounds)
    return out


def circuits(sub) -> tuple:
    """The view: each circuit by its first component."""
    return {EntityKey("thing", c.elements[0].path): (c, "") for c in circuits_of(sub.top)}, {}


SHOWN = ("voltage", "voltage_least", "voltage_most", "voltage_swing", "current_in", "peak_volts", "peak_amps")


def shown(node, profile) -> dict:
    """What `aicad analyse` prints of a design's circuits, with no line asking."""
    return analysis_backbone(node, profile).solve(SHOWN, fallbacks=default_fallbacks()) if components(node.part) else {}

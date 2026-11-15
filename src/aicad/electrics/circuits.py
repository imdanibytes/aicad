"""Circuits (W3 spec §2, plan Decisions 3 and 8 to 13): the cables that join ports make circuits, and each cable's
current is found once, by walking its circuit from its source.

- **Nodes and components.** A node is a cable end's port, followed down to the port it forwards (`port_origin`); the
  cables are the edges. A port many cables end at (a supply's screw block) is one node; a junction (one cable's end,
  the next one's start) falls out as a shared node. Components by union-find.
- **The source.** In each component, the ports whose `power.role` is `"out"` (a power circuit) or `"signal_out"` (a
  signal circuit). None: a W1 run (no power anywhere, `cable_current`'s rules) or an unfed load. Two or more: refused,
  naming both ports, except several signal outputs on one input (two NC switches in series): one signal circuit,
  each of its cables held to every input's pull-up, and `electrics_ok`'s `wired` holds the input to `shared=True`.
- **The tree.** Breadth-first over the cables from the source; a cable that reaches a node already reached closes a
  loop, refused naming the two cables.
- **The loads.** Every `Power.into` or `"signal_in"` port in the component. What each draws (Decision 3), at the
  circuit's volts `U`: `amps` when given; else `watts / U`; else, for a pass-through, `share ×` its feeds' currents
  or their watts `/ (efficiency × U)`, its feeds (its own `out` ports) walked first (a pass-through feeding itself is
  refused); a signal input `SIGNAL_AMPS` (Decision 13); a mains input "not checked: mains".
- **A set current**: on a circuit from a `Power.out(..., set_by="motor")` port, a load whose own
  figure is over the port's `amps` (a motor wound for 2A on a driver that sets at most 1.25A) draws `amps`: the
  driver holds it there, so every check reads the one figure (`Load.asked` keeps the load's own, for `wired`'s
  `driver-current` and `drives`).
- **Each cable's current** is the sum of the loads beyond it from the source (its subtree): a daisy chain carries more
  nearer the source, a star each branch its own. A given `Cable(current=)` wins (Decision 12), the circuit's own
  figure stated beside it.

A refusal is text naming its cables or ports, kept in `Circuits.refusals` and raised by the checks that read the walk,
never at record time: a model with a loop still records and renders. One circuit per cable (Decision 11).

Pure Python: never imports OCP or `aicad.kernel`."""
from collections import deque
from dataclasses import dataclass, field

from aicad.cards._core import Source
from aicad.core.part import port_origin
from aicad.core.units import A, Quantity, value_text

# a signal input's pull-up current where its port states none (`Power.signal("in", amps=)`, E7): the least pull-up a
# controller's input carries in the research's survey, 1kΩ at 5V (grbl's wiki gives 1 to 4.7kΩ)
PULL_UP = Source("grbl wiki, Wiring Limit Switches", "a 1 to 4.7kΩ pull-up on each input: 5V over the least, "
                 "1kΩ, is 5mA", "typical", url="https://github.com/gnea/grbl/wiki/Wiring-Limit-Switches",
                 note="derived: 5V / 1kΩ (docs/superpowers/research/reports/Limit switches and homing.md)")
GRBL_PULL_UP = PULL_UP  # its old name
SIGNAL_AMPS = 0.005 * A  # a signal input's pull-up current (Decision 13): fit-checked, not rated
SIGNAL_RULE = "signal: 5mA (grbl's pull-up)"  # what a cable to an input that states none is held to


@dataclass(frozen=True)
class CircuitLoad:
    """A port a circuit feeds: `amps` what it draws (None: not found, `rule` says why and what to give), `rule` how
    that figure was found, `source` where it comes from. `basis` where the figure comes from (one of
    `aicad.core.power.BASES`, or "declared": a figure of your own; `rated` lists each not its maker's), `asked` the
    load's own figure where its source holds it lower (a motor's winding on a driver set under it), `peak` its
    short-term draw over `amps` (a servo's stall), reported and never counted."""

    port: object
    amps: Quantity | None
    rule: str
    source: Source
    basis: str = "declared"
    asked: Quantity | None = None
    peak: Quantity | None = None


@dataclass(frozen=True)
class Current:
    """A cable's current: `amps` (None: no load beyond it has a figure), `rule` how it was found (the loads beyond it,
    or "given 4A; the circuit's 2A"), `source` where it comes from, `given` whether it is the cable's `current=`."""

    amps: Quantity | None
    rule: str
    source: Source
    given: bool = False


@dataclass(frozen=True)
class Draw:
    """What a source port gives: `amps` all its circuit's loads at once (those with a figure), `watts` that at its
    volts (None: an output with no rail volts, a driver's motor output), `loads` each `Load`."""

    port: object
    amps: Quantity
    watts: Quantity | None
    loads: tuple


@dataclass(eq=False)
class Circuit:
    """One source and the cables and loads it reaches: `kind` "power" or "signal", `volts` the source's (None: a
    driver's motor output). `sources` every output on it: the source alone, or on a signal circuit several signal
    outputs on one input (two NC switches in series), the first by name its `source`."""

    source: object
    cables: tuple
    loads: tuple
    volts: Quantity | None
    kind: str
    sources: tuple = ()
    currents: dict = field(default_factory=dict, repr=False)  # id(cable) -> Current (the walk's own)


def _label(port) -> str:
    """A port's path below the model's root (`a.dc_in`)."""
    return str(port).split(".", 1)[-1]


def _cable_label(cable) -> str:
    """A cable's path below the model's root (`x.z_cable`), as `_label` names a port (Task 5's M5)."""
    return cable.path.split(".", 1)[-1]


def _power(ports) -> object:
    """The power of a node: the first `power=` among the ports that reach it (a forwarded port keeps its child's)."""
    return next((p.power for p in ports if getattr(p, "power", None) is not None), None)


def _fix_source(power, port) -> Source:
    """A load's figure's `Source`: the port's `Power(source=)` text, else the port itself, its kind from the Power's
    `basis` (W3: a maker's or a standard's figure is labelled so, anything else typical, its basis in the
    note), never "typical" for every figure."""
    text = getattr(power, "source", None) or f"{_label(port)}'s Power"
    basis = power.draw_basis
    kind = basis if basis in ("maker", "standard") else "typical"
    return Source(text, "the port's power=", kind, note=f"given with the port's Power(...), basis {basis}")


def cables_below(part) -> tuple:
    """Every `Cable` in `part`'s recorded tree, in tree order."""
    from aicad.cables.cable import Cable

    out = []

    def walk(p):
        for child in p.children.values():
            if isinstance(child, Cable):
                out.append(child)
            elif child.kind == "assembly":
                walk(child)

    walk(part)
    return tuple(out)


class Circuits:
    """The circuits of a recorded tree (`circuits(root)`). `of(cable)` its `Circuit` (None: on no powered circuit, or
    refused), `current(cable)` its `Current` (None likewise), `draw(port)` a source port's `Draw` (None for a port that
    is not an `out`, or whose circuit is refused), `signals()` the signal circuits, `refusals` each refusal's text, `refused(cable)` the one its
    circuit has (None)."""

    def __init__(self, root):
        self.root = root
        every = cables_below(root)
        # fab gaps 2026-11-07: a return wire (`returns=True`: a neutral, a coil's A2) is not walked: it carries back
        # the current its source end gives, or its load end draws (`_returns`)
        self.cables = tuple(c for c in every if not getattr(c, "returns", False))
        self.returns = tuple(c for c in every if getattr(c, "returns", False))
        self.refusals: list[str] = []
        self._circuits: list[Circuit] = []
        self._of: dict = {}  # id(cable) -> Circuit
        self._refused: dict = {}  # id(cable) -> text
        self._by_source: dict = {}  # id(origin port) -> Circuit
        self._walk()
        self._returns()

    def _returns(self) -> None:
        """Each return wire's circuit and current: at an end on a source's port, all that circuit's draw; else at
        an end on a load's port, that load's; else on no circuit (None)."""
        for cable in self.returns:
            origins = [port_origin(p) for p in cable.ends]
            found = None
            for o in origins:
                circuit = self._by_source.get(id(o))
                if circuit is not None:
                    found = (circuit, _summed(list(circuit.loads)))
                    break
            if found is None:
                for circuit in self._circuits:
                    load = next((ld for ld in circuit.loads if any(port_origin(ld.port) is o for o in origins)), None)
                    if load is not None:
                        found = (circuit, _summed([load]))
                        break
            if found is None:
                continue
            circuit, current = found
            circuit.currents[id(cable)] = Current(current.amps, f"the return of {current.rule}", current.source)
            self._of[id(cable)] = circuit

    # --- the walk --------------------------------------------------------------------------------------------------

    def _walk(self) -> None:
        nodes: dict = {}  # id(origin) -> [the first port a cable names for it, every port that reaches it]
        parent: dict = {}

        def find(k):
            while parent[k] != k:
                parent[k] = parent[parent[k]]
                k = parent[k]
            return k

        for cable in self.cables:
            for port in cable.ends:
                origin = port_origin(port)
                entry = nodes.setdefault(id(origin), [port, []])
                entry[1].append(port)
                parent.setdefault(id(origin), id(origin))
            a, b = (find(id(port_origin(p))) for p in cable.ends)
            if a != b:
                parent[b] = a
        groups: dict = {}
        for cable in self.cables:
            groups.setdefault(find(id(port_origin(cable.ends[0]))), []).append(cable)
        self._nodes = nodes
        self._root_of = {k: find(k) for k in nodes}
        self._trees: dict = {}  # id(source origin) -> its tree, every one walked before any load is found
        self._shared: dict = {}  # id(first source) -> every signal output's id, on a circuit with several
        for cables in groups.values():
            members = {id(port_origin(p)) for c in cables for p in c.ends}
            sources = [k for k in members if (pw := _power(nodes[k][1])) is not None
                       and pw.role in ("out", "signal_out")]
            if not sources:
                continue
            if len(sources) > 1 and self._parallel(sources, nodes, find):
                # W4: contacts in parallel (a momentary start and a contactor's hold-in, each a pass-through fed
                # from one circuit, onto one coil): one circuit, walked from the first by name, each contact held to
                # every load; the circuit feeding them counts it once (`_through`)
                ordered = sorted(sources, key=lambda k: str(nodes[k][0]))
                tree = self._tree(ordered[0], cables)
                if tree is not None:
                    self._trees[ordered[0]] = tree
                    self._shared[ordered[0]] = tuple(ordered)
                continue
            if len(sources) > 1 and all(_power(nodes[k][1]).role == "signal_out" for k in sources):
                # several signal outputs on one input (two NC switches in series, or each to one input): one
                # signal circuit, walked from the first by name; `wired` holds the input to shared=True
                ordered = sorted(sources, key=lambda k: str(nodes[k][0]))
                tree = self._tree(ordered[0], cables)
                if tree is not None:
                    self._trees[ordered[0]] = tree
                    self._shared[ordered[0]] = tuple(ordered)
                continue
            if len(sources) > 1:
                names = " and ".join(_label(nodes[k][0]) for k in sorted(sources, key=lambda k: str(nodes[k][0])))
                both = ("both give power" if all(_power(nodes[k][1]).role == "out" for k in sources)
                        else "are a power output and a signal output")
                self._refuse(cables, f"two sources on one circuit: {names} {both}, joined by "
                                     f"{', '.join(_cable_label(c) for c in cables)}: a circuit has one source; take "
                                     f"the cable off one of them, or give each its own loads")
                continue
            tree = self._tree(sources[0], cables)
            if tree is not None:
                self._trees[sources[0]] = tree
        self._stack: list = []
        for tree in list(self._trees.values()):
            self._solve(tree)

    def _parallel(self, sources, nodes, find) -> bool:
        """W4: several mains pass-through outputs (`passes=`) whose own inputs all sit on one circuit: contacts in
        parallel, never two sources."""
        roots = set()
        for k in sources:
            pw = _power(nodes[k][1])
            if pw is None or pw.role != "out" or not pw.ac or pw.passes is None:
                return False
            port = nodes[k][0]
            owner = port_origin(port).owner
            feed = getattr(owner, "ports", {}).get(pw.passes)
            key = None if feed is None else id(port_origin(feed))
            if key is None or key not in nodes:
                return False
            roots.add(find(key))
        return len(roots) == 1

    def _volts_of(self, source: int, seen=()) -> Quantity | None:
        """W4: a source node's volts: its own, else (a pass-through's output, `passes=`) those of the circuit at its
        part's `passes` port, followed up as far as it goes; None where none is found (a loop of passes, an input with
        no cable)."""
        power = _power(self._nodes[source][1])
        if isinstance(power.volts, Quantity):
            return power.volts
        if power.passes is None or source in seen:
            return None
        owner = port_origin(self._nodes[source][0]).owner
        feed = getattr(owner, "ports", {}).get(power.passes)
        if feed is None:
            return None
        key = id(port_origin(feed))
        root = self._root_of.get(key)
        if root is None:
            return None
        up = next((k for k in self._trees if self._root_of.get(k) == root), None)
        return None if up is None else self._volts_of(up, (*seen, source))

    def _refuse(self, cables, text: str) -> None:
        if text not in self.refusals:
            self.refusals.append(text)
        for c in cables:
            self._refused.setdefault(id(c), text)
            self._of.pop(id(c), None)

    def _tree(self, source: int, cables: list):
        """`(source, order, below, cables)`: the breadth-first tree from `source` (`below`: node -> [(cable,
        child node)]), or None when a cable closes a loop (refused)."""
        adjacent: dict = {}
        for c in cables:
            a, b = (id(port_origin(p)) for p in c.ends)
            adjacent.setdefault(a, []).append((c, b))
            adjacent.setdefault(b, []).append((c, a))
        reached_by = {source: None}
        below: dict = {source: []}
        used = set()
        order, todo = [source], deque([source])
        while todo:
            here = todo.popleft()
            for c, there in adjacent.get(here, ()):
                if id(c) in used:
                    continue
                used.add(id(c))
                if there in reached_by:
                    first = reached_by[there]
                    other = first if first is not None else next(
                        (d for d, _ in adjacent[there] if d is not c), None)
                    if there != here and other is not None and other is not c:
                        how = f"{_cable_label(c)} and {_cable_label(other)} both reach {_label(self._nodes[there][0])}"
                    else:
                        how = f"{_cable_label(c)} ends where it starts, at {_label(self._nodes[there][0])}"
                    fix = "take one of them out" if " both reach " in how else "take it out"
                    self._refuse(cables, f"a loop in the circuit from {_label(self._nodes[source][0])}: {how}: a "
                                         f"circuit is a tree from its source; {fix}")
                    return None
                reached_by[there] = c
                below[here].append((c, there))
                below[there] = []
                order.append(there)
                todo.append(there)
        return source, order, below, tuple(cables)

    def _solve(self, tree) -> Circuit:
        source, order, below, cables = tree
        if source in self._by_source:
            return self._by_source[source]
        self._stack.append(source)
        src_port = self._nodes[source][0]
        power = _power(self._nodes[source][1])
        kind = "power" if power.role == "out" else "signal"
        volts = self._volts_of(source)
        loads = {}
        for k in order:
            pw = _power(self._nodes[k][1])
            if pw is not None and pw.role in ("into", "signal_in"):
                loads[k] = self._load(self._nodes[k][0], pw, volts, cables, power if kind == "power" else None,
                                      src_port)
        sums: dict = {}

        def beyond(k) -> list:
            if k not in sums:
                sums[k] = ([loads[k]] if k in loads else []) + [x for _, child in below[k] for x in beyond(child)]
            return sums[k]

        shared = self._shared.get(source, (source,))
        circuit = Circuit(src_port, cables, tuple(loads[k] for k in order if k in loads), volts, kind,
                          tuple(self._nodes[k][0] for k in shared))
        for k in reversed(order):
            for c, child in below[k]:
                # several signal outputs: any cable may carry every input's pull-up, so each is held to them all
                circuit.currents[id(c)] = _summed(beyond(child) if len(shared) == 1 else list(circuit.loads))
        self._stack.pop()
        for k in shared:
            self._by_source[k] = circuit
        self._circuits.append(circuit)
        for c in cables:
            if id(c) not in self._refused:
                self._of[id(c)] = circuit
        return circuit

    def _load(self, port, pw, volts, cables, source=None, source_port=None) -> CircuitLoad:
        """What the load `port` draws (Decision 3); `source` the circuit's `Power.out` (None on a signal circuit):
        one that sets the current (`set_by="motor"`) holds a load over its `amps` there."""
        src = _fix_source(pw, port)
        name, basis = _label(port), pw.draw_basis
        if pw.role == "signal_in":
            if pw.amps is not None:  # its own pull-up (E7), as its board states it
                return CircuitLoad(port, pw.amps, f"{name}: signal: {value_text(pw.amps)} (its own pull-up)", src,
                                   basis)
            return CircuitLoad(port, SIGNAL_AMPS, f"{name}: {SIGNAL_RULE}", PULL_UP, "typical")
        if pw.ac and pw.ac_amps:  # W4: its maker's input current at rated load, at the circuit's volts
            if volts is None:
                return CircuitLoad(port, None, f"{name}: its circuit's volts are not found (a pass-through's passes= reaches "
                                        f"no source)", src, basis)
            got, how = pw.ac_draw(volts)
            if pw.rated is not None and pw.feeds:  # at its load: its feeds' watts over its rating, where known
                out = self._feed_watts(port, pw, cables)
                if out is not None:
                    frac = min(1.0, out / pw.rated.value)
                    return CircuitLoad(port, got * frac, f"{name} draws {how} x its load, {out:.4g}W of its "
                                                  f"{pw.rated.value:g}W ({frac:.0%}) = {got.value * frac:.3g}A",
                                src, basis)
                return CircuitLoad(port, got, f"{name} draws {how}, at rated load (its feeds' draw not known)", src, basis)
            return CircuitLoad(port, got, f"{name} draws {how}", src, basis)
        if pw.ac and pw.amps is None and pw.watts is None and not pw.feeds:
            return CircuitLoad(port, None, f"{name}: its mains draw is not given: Power.into(..., ac=True, ac_amps=((115*V, "
                                    f"6.8*A), (230*V, 3.4*A))) from its maker", src, basis)
        if pw.amps is not None:
            top = None if source is None or source.set_by != "motor" else source.amps
            if top is not None and pw.amps.value > top.value + 1e-9:
                said = source.source or "its power="
                held = Source(said, f"{_label(source_port)}'s Power.out(set_by=\"motor\")",
                              source.draw_basis if source.draw_basis in ("maker", "standard") else "typical",
                              note=f"the most it sets, basis {source.draw_basis}")
                return CircuitLoad(port, top, f"{name} draws {top}, the most {_label(source_port)} sets (its own {pw.amps}: "
                                       f"held lower)", held, source.draw_basis, asked=pw.amps, peak=pw.peak)
            return CircuitLoad(port, pw.amps, f"{name} draws {pw.amps} (its power=)", src, basis, peak=pw.peak)
        if pw.watts is not None:
            if volts is None:
                return CircuitLoad(port, None, f"{name} gives watts= ({pw.watts}) and its source sets no volts: give "
                                        f"Power.into(..., amps=)", src, basis)
            return CircuitLoad(port, pw.watts / volts, f"{name} draws {pw.watts} / {volts} = {pw.watts / volts}", src, basis)
        if pw.feeds and (pw.share is not None or pw.efficiency is not None):
            return self._through(port, pw, volts, src, cables)
        return CircuitLoad(port, None, f"{name}'s draw is not found: give Power.into(..., amps=) or watts=", src, basis)

    def _feed_watts(self, port, pw, cables) -> float | None:
        """W4: the watts a mains input's feeds give (each feed circuit's draw at its volts), or None where any is not
        known (no cable, a load with no figure, no rail volts)."""
        owner, total = port_origin(port).owner, 0.0
        for feed in pw.feeds:
            out = owner.ports.get(feed) if hasattr(owner, "ports") else None
            if out is None or out.power is None or out.power.role != "out":
                return None
            key = id(port_origin(out))
            if key in self._stack or key not in self._nodes:
                return None if key in self._stack else 0.0
            tree = self._tree_for(key)
            if tree is None:
                return None
            solved = self._solve(tree)
            if any(ld.amps is None for ld in solved.loads) or solved.volts is None:
                return None
            total += self.draw_of(solved).watts.value
        return total

    def _through(self, port, pw, volts, src, cables) -> CircuitLoad:
        """A pass-through's draw: `share ×` its feeds' currents, or their watts over `efficiency × U`."""
        name, owner = _label(port), port_origin(port).owner
        draws, missing = [], []
        for feed in pw.feeds:
            out = owner.ports.get(feed) if hasattr(owner, "ports") else None
            out_pw = None if out is None else out.power
            if out is None or out_pw is None or out_pw.role != "out":
                missing.append(f"{feed} is not an out port of {owner.path.split('.', 1)[-1]}")
                continue
            key = id(port_origin(out))
            if key in self._stack:
                text = (f"a pass-through feeds itself: {name} draws through {_label(out)}, whose circuit holds "
                        f"{name}: a driver's output feeds a load of its own, not its own input")
                self._refuse(cables, text)
                return CircuitLoad(port, None, text, src)
            if key not in self._nodes:
                missing.append(f"{_label(out)} has no cable")
                continue
            tree = self._tree_for(key)
            if tree is None:
                missing.append(f"{_label(out)}'s circuit is refused")
                continue
            solved = self._solve(tree)
            refused = next((self._refused[id(c)] for c in solved.cables if id(c) in self._refused), None)
            unknown = [ld.rule for ld in solved.loads if ld.amps is None]
            if refused is not None:  # (Task 5's I2): a refused feed is no figure, never 0A
                missing.append(f"{_label(out)}'s circuit is refused")
            elif unknown:  # a load beyond it with no figure: the pass-through's draw is not known either
                missing.append(f"{_label(out)} feeds a load with no figure ({'; '.join(unknown)})")
            else:
                draws.append((out, solved))
        basis = pw.draw_basis
        # W4: a contact in parallel with others onto one load (a start button and a hold-in) carries the load once
        # between them: each counts its share, so the circuit feeding them counts it once
        n_par = max((len(self._shared.get(id(port_origin(c.source)), ())) for _, c in draws), default=0)
        if missing:
            return CircuitLoad(port, None, f"{name} draws through {', '.join(pw.feeds)}, not known: {'; '.join(missing)}",
                        src, basis)
        if not draws:
            return CircuitLoad(port, None, f"{name} draws through {', '.join(pw.feeds)}: {'; '.join(missing)}", src, basis)
        if pw.share is not None:
            if isinstance(pw.share, float):  # one share for every feed
                amps = sum((self.draw_of(c).amps.value for _, c in draws), 0.0)
                feeds = ", ".join(f"{_label(o)} {self.draw_of(c).amps}" for o, c in draws)
                if n_par > 1:
                    got = amps * pw.share / n_par * A
                    return CircuitLoad(port, got, f"{name} draws {pw.share:g} x {feeds} / {n_par} (in parallel with "
                                           f"{n_par - 1} other contact{'s' if n_par > 2 else ''} onto it) = {got}",
                                src, basis)
                got = amps * pw.share * A
                return CircuitLoad(port, got, f"{name} draws {pw.share:g} x {feeds} = {got}", src, basis)
            # each feed at its own share (a chopper's 0.67, a linear regulator's 1.0)
            terms = [(pw.share_for(o.name), self.draw_of(c).amps, o) for o, c in draws]
            got = sum(k * a.value for k, a, _ in terms) * A
            said = " + ".join(f"{k:g} x {_label(o)} {a}" for k, a, o in terms)
            return CircuitLoad(port, got, f"{name} draws {said} = {got}", src, basis)
        watts = [self.draw_of(c).watts for _, c in draws]
        if volts is None or any(w is None for w in watts):
            return CircuitLoad(port, None, f"{name}: its feeds' watts or its own volts are not known: give "
                                    f"Power.into(..., amps=) or share=", src, basis)
        total = sum(w.value for w in watts)
        got = Quantity(total, watts[0].dim) / (pw.efficiency * volts)
        return CircuitLoad(port, got, f"{name} draws {Quantity(total, watts[0].dim)} / ({pw.efficiency:g} x {volts}) = "
                               f"{got}", src, basis)

    def _tree_for(self, key):
        """The tree from source node `key`, or None when its circuit is refused (two sources, a loop)."""
        tree = self._trees.get(key)
        if tree is None:  # a second signal output, or a second contact in parallel (W4): the first one's tree
            first = next((k for k, members in self._shared.items() if key in members), None)
            tree = None if first is None else self._trees.get(first)
        return tree

    # --- reading it ------------------------------------------------------------------------------------------------

    def draw_of(self, circuit: Circuit) -> Draw:
        amps = sum((ld.amps.value for ld in circuit.loads if ld.amps is not None), 0.0) * A
        watts = None if circuit.volts is None else amps * circuit.volts
        return Draw(circuit.source, amps, watts, circuit.loads)

    def of(self, cable) -> Circuit | None:
        return self._of.get(id(cable))

    def refused(self, cable) -> str | None:
        return self._refused.get(id(cable))

    def current(self, cable) -> Current | None:
        circuit = self.of(cable)
        if circuit is None:
            return None
        found = circuit.currents[id(cable)]
        if cable.current is None:
            return found
        given = cable.current * A
        own = "no figure" if found.amps is None else f"{found.amps}"
        return Current(given, f"given {given}; the circuit's {own} ({found.rule})",
                       Source(f"{_cable_label(cable)}'s current=", "given with Cable(current=)", "typical",
                              note=f"the circuit's own: {found.rule}"), True)

    def draw(self, port) -> Draw | None:
        origin = port_origin(port)
        pw = port.power if port.power is not None else origin.power
        if pw is None or pw.role != "out":
            return None
        circuit = self._by_source.get(id(origin))
        # (Task 5's M4): a refused circuit's source has no draw to state (None), never 0A
        if circuit is not None and any(id(c) in self._refused for c in circuit.cables):
            return None
        if circuit is None:
            if any(id(c) in self._refused for c in self.cables if any(port_origin(p) is origin for p in c.ends)):
                return None
            return Draw(port, 0 * A, None if not isinstance(pw.volts, Quantity) else 0 * A * pw.volts, ())
        return self.draw_of(circuit)

    def signals(self) -> list[Circuit]:
        return [c for c in self._circuits if c.kind == "signal"]

    def __iter__(self):
        return iter(self._circuits)


def _summed(loads: list) -> Current:
    """The current of a cable with `loads` beyond it."""
    known = [ld for ld in loads if ld.amps is not None]
    unknown = [ld for ld in loads if ld.amps is None]
    if not loads:
        return Current(0 * A, "no load beyond it", Source("the circuit walk", "no load beyond it", "typical"))
    if not known:
        return Current(None, "; ".join(ld.rule for ld in unknown), unknown[0].source)
    amps = sum((ld.amps.value for ld in known), 0.0) * A
    rule = known[0].rule if len(known) == 1 else (f"{amps} for {len(known)} loads beyond it: "
                                                    + "; ".join(ld.rule for ld in known))
    if unknown:
        rule += "; not counted: " + "; ".join(ld.rule for ld in unknown)
    titles = list(dict.fromkeys(ld.source.title for ld in known))
    source = known[0].source if len(titles) == 1 else Source("; ".join(titles), f"the {len(known)} loads beyond it",
                                                             "typical")
    return Current(amps, rule, source)


def circuits(root) -> Circuits:
    """The circuits of `root`'s recorded tree, from the cables below it (pure; cheap: the router's in 0.2ms)."""
    return Circuits(root)

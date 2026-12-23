"""Connections: how one thing acts on another. A `Flow` is a kind of connection; a thing has a `Terminal` for each
place it takes one, and `connect` joins two terminals of one kind:

    self.outlet = Terminal("fluid", at=self.nozzle.end)      # in the compressor's build()
    connect(self.compressor.outlet, self.condenser.inlet)    # in the fridge's

Terminals joined together, directly or through others, are one **net**. What a kind says is what holds there (the
convention of Modelica's connectors and of bond graphs, which is why one rule covers fluid, heat, electricity, force
and shafts):

- `across`: the values every terminal of a net shares (pressure, temperature, voltage, displacement);
- `through`: the values that balance over a net, each terminal's counted into its thing, so they sum to zero (mass
  flow, heat, current, force);
- `carried`: the values that travel with the first `through` value, each leaving a net at the mix of what enters it
  (a fluid's enthalpy or temperature, a tracer);
- `same`: what a terminal states of itself that all its net must agree on (a fluid's name).

Each value is a facet's name (`aicad help analyses`), so an analysis reads and writes a net's values as it does any other. A
kind belongs to a kit (`Kit(flows=...)`); the core's are none of them special. A pair of things may be joined any number
of times. Relations (`core.relations`) say how two bodies touch; a connection says what passes between two things.

Pure Python: never imports OCP or `aicad.kernel`."""
from dataclasses import dataclass

from aicad.core.graph import ModelError
from aicad.core.records import Record, all_records, note
from aicad.core.thing import Held, held
from aicad.core.units import value_text
from aicad.errors import caller_source


@dataclass(frozen=True)
class Flow:
    """One kind of connection (the module docstring)."""

    name: str
    across: tuple
    through: tuple
    carried: tuple = ()
    same: tuple = ()
    help: str = ""


CORE: dict = {}
FLOWS: dict = dict(CORE)  # name -> Flow: the core's, then each registered kit's (`aicad.kit.flow_section`)


def flow(name: str, source: str | None = None) -> Flow:
    """The registered kind `name`; `bad-connection` where no kit gives it."""
    from aicad.kit import load_builtin

    load_builtin()
    if name not in FLOWS:
        raise ModelError(f"no kind of connection {value_text(name)} (kinds: {', '.join(sorted(FLOWS)) or 'none'})",
                         code="bad-connection", source=source)
    return FLOWS[name]


class Terminal(Held):
    """Where a thing takes a connection of kind `flow`: at `at` (a port, a face, a datum; None for a thing with no
    shape, or where it doesn't matter), with what its kind lets it state (`fluid="R600a"`)."""

    def __init__(self, flow: str, *, at: object = None, **stated):  # noqa: F811 - the kind's own word
        super().__init__()
        self.at = at
        self.flow = flow
        self.stated = stated

    @property
    def kind(self) -> Flow:
        return flow(self.flow, self._source)


@dataclass(frozen=True)
class Connection(Record):
    """Terminals `a` and `b` joined."""

    a: Terminal
    b: Terminal

    def check(self, holder) -> None:
        for end in (self.a, self.b):
            if not isinstance(end, Terminal):
                raise ModelError(f"connect() joins two terminals (self.pump.outlet), got {value_text(end)}",
                                 path=holder.path, code="bad-connection", source=self.source)
        if self.a is self.b:
            raise ModelError(f"connect() joins {self.a} to itself", path=holder.path, code="bad-connection",
                             source=self.source)
        if self.a.flow != self.b.flow:
            raise ModelError(f"connect() joins two terminals of one kind: {self.a} is {self.a.flow}, {self.b} is "
                             f"{self.b.flow}", path=holder.path, code="bad-connection", source=self.source)
        for name in self.a.kind.same:
            x, y = self.a.stated.get(name), self.b.stated.get(name)
            if x is not None and y is not None and x != y:
                raise ModelError(f"connect() joins {self.a} ({name} {value_text(x)}) to {self.b} ({name} "
                                 f"{value_text(y)}): one net has one {name}", path=holder.path, code="bad-connection",
                                 source=self.source)


def connect(*terminals: Terminal) -> list:
    """Join `terminals` in one net, in a build(): each to the next. Returns the `Connection`s noted."""
    source = caller_source()
    if len(terminals) < 2:
        raise ModelError("connect() joins two terminals or more", code="bad-connection", source=source)
    return [note(Connection(a, b, source=source)) for a, b in zip(terminals, terminals[1:])]


@dataclass(frozen=True)
class Net:
    """Terminals joined together: their kind and themselves, in the tree's order. A terminal joined to nothing is a
    net of one: nothing passes there."""

    flow: Flow
    terminals: tuple

    @property
    def path(self) -> str:
        """Its name: its first terminal's."""
        return self.terminals[0].path

    def stated(self, name: str):
        """What its terminals state for `name`, or None. `bad-connection` where two differ."""
        found = {t.stated[name]: t for t in self.terminals if t.stated.get(name) is not None}
        if len(found) > 1:
            (x, a), (y, b) = list(found.items())[:2]
            raise ModelError(f"{a} ({name} {value_text(x)}) and {b} ({name} {value_text(y)}) are on one net",
                             path=a.path, code="bad-connection", source=a._source)
        return next(iter(found), None)


def nets(root, kind: str) -> list:
    """The nets of `kind` in `root`'s tree, in the order of their first terminals."""
    terminals = [t for t in held(root, Terminal) if t.flow == kind]
    top = {t: t for t in terminals}

    def find(t):
        while top[t] is not t:
            top[t] = top[top[t]]
            t = top[t]
        return t

    for _, c in all_records(root, Connection):
        if c.a.flow == kind:
            top[find(c.b)] = find(c.a)
    found: dict = {}
    for t in terminals:
        found.setdefault(find(t), []).append(t)
    made = [Net(flow(kind), tuple(ts)) for ts in found.values()]
    for net in made:
        for name in net.flow.same:
            net.stated(name)
    return made

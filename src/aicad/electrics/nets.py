"""Nets (W5 spec §3): which pins of a machine are one conductor, a union-find over the nodes `(origin port, pin
name)` (a `landing.LandedPin.key`) of every cable below a root, built once per check run from the root's landings
(`nets(root)`, kept once per run by `nets_for` beside `landing.landings_for`) and read by `wiring_ok` and the outputs.

- **Nodes**: every pin a core lands on (a spare lands on none), and every pin of an internal common of a part that
  owns one (`aicad.core.pins.commons`).
- **Joined** by each landed core (its pins at both ends, each pin of a bridge: a matched, declared or unmodelled core,
  a cord's `pe=` earth among them), by a junction's pins (each an image of what its first cable lands: the cables
  there land on one node, `(junction port, "1")`), and by each part's internal commons (its non-isolated `-` pins one
  node, its `PE` pins one, within one port its `+`, `L` and `N` pins).
- **A `Net`**: its `nodes` in the order first met (the landings in tree order, each core's end a then end b, then
  the commons), `pins` the `Pin` at each node, `name` its source's pin (the first node on a source port: a signal
  output's `out`, else a `Power.out` port's pin, else the first node), `roles` the roles of its real pins (a
  junction's images left out: `real`).

A net is named by its port's path below the root and the pin, as the landing names them (`psu.dc_out.+V`,
`board.x_step.S`). Pure Python: never imports OCP or `aicad.kernel`."""
from dataclasses import dataclass

from aicad.core.part import port_origin
from aicad.core.pins import commons, pins_of


def port_label(port) -> str:
    """A port as a net names it: its owner's path below the root and its name (`board.x_step`)."""
    return str(port).split(".", 1)[-1]


def node_label(key: tuple) -> str:
    """A node `(port, pin name)` as text: `board.x_step.S`."""
    return f"{port_label(key[0])}.{key[1]}"


class _Union:
    def __init__(self):
        self.parent: dict = {}

    def add(self, k) -> None:
        self.parent.setdefault(k, k)

    def find(self, k):
        p = self.parent
        root = k
        while p[root] != root:
            root = p[root]
        while p[k] != root:
            p[k], k = root, p[k]
        return root

    def join(self, a, b) -> None:
        ra, rb = self.find(a), self.find(b)
        if ra != rb:
            self.parent[rb] = ra


@dataclass(frozen=True, eq=False)
class Net:
    """One conductor: `name` its source pin's label, `nodes` its `(port, pin name)` keys in the order met, `pins`
    `{key: Pin}`, `real` the keys of pins their port declares or derives (not a junction's images), `cores` `((landing,
    core), ...)` the cores on it."""

    name: str
    nodes: tuple
    pins: dict
    real: tuple
    cores: tuple

    @property
    def roles(self) -> frozenset:
        return frozenset(self.pins[k].role for k in self.real)

    def with_role(self, *roles) -> tuple:
        """The real nodes whose pin has one of `roles`, in order."""
        return tuple(k for k in self.real if self.pins[k].role in roles)

    def __str__(self) -> str:
        return self.name


def _source_rank(key, pin) -> int:
    port = key[0]
    power = getattr(port, "power", None)
    if power is not None and power.role == "signal_out" and pin.role == "out":
        return 0
    if power is not None and power.role == "out":
        return 1
    return 2


class Nets:
    """The nets of every cable below `root` (`nets(root)`): `of(key)` the `Net` a node is on (None: no core lands on
    it and it is in no common), iterable in the order their first nodes were met; `landings` the `Landings` read."""

    def __init__(self, landings):
        self.landings = landings
        u = _Union()
        order: dict = {}
        pins: dict = {}
        owners: dict = {}
        on: dict = {}

        def add(key, pin):
            if key not in order:
                order[key] = len(order)
                pins[key] = pin
                u.add(key)
                owner = getattr(key[0], "owner", None)
                if owner is not None:
                    owners.setdefault(id(owner), owner)

        for ld in landings:
            for core in ld.cores:
                if core.spare:
                    continue
                keys = []
                for end in (0, 1):
                    for t in core.at(end):
                        add(t.key, t.pin)
                        keys.append(t.key)
                for k in keys[1:]:
                    u.join(keys[0], k)
                if keys:
                    on.setdefault(keys[0], []).append((ld, core))
        for owner in list(owners.values()):
            for group in commons(owner):
                keys = []
                for port, pin in group:
                    key = (port_origin(port), pin.name)
                    add(key, pin)
                    keys.append(key)
                for k in keys[1:]:
                    u.join(keys[0], k)
        groups: dict = {}
        for key in order:  # in the order met
            groups.setdefault(u.find(key), []).append(key)
        self._of: dict = {}
        self._nets: list = []
        own_names: dict = {}
        for keys in groups.values():
            real = tuple(k for k in keys if _real(k, own_names))
            src = min(real or keys, key=lambda k: (_source_rank(k, pins[k]), order[k]))
            cores = tuple(x for k in keys for x in on.get(k, ()))
            net = Net(node_label(src), tuple(keys), {k: pins[k] for k in keys}, real, cores)
            self._nets.append(net)
            for k in keys:
                self._of[k] = net
        self._by_name = {n.name: n for n in self._nets}

    def of(self, key: tuple) -> Net | None:
        return self._of.get(key)

    def named(self, name: str) -> Net | None:
        return self._by_name.get(name)

    def __iter__(self):
        return iter(self._nets)

    def __len__(self) -> int:
        return len(self._nets)


def _real(key, memo: dict) -> bool:
    """Whether a node is a pin its port has (declared or derived), not a junction's image."""
    port, name = key
    names = memo.get(id(port))
    if names is None:
        names = memo[id(port)] = frozenset(p.name for p in pins_of(port))
    return name in names


def nets(root, landings=None) -> Nets:
    """The nets of every cable below `root` (pure; linear in cores), from `landings` (default: `landing.landings(root)`;
    a check run passes `landing.landings_for(root)`)."""
    if landings is None:
        from aicad.electrics.landing import landings as land

        landings = land(root)
    return Nets(landings)


def nets_for(root) -> Nets:
    """`root`'s `Nets`, joined once per check run from `landing.landings_for(root)` (the run's `nets` memo, kept
    beside the landings and joined again whenever they are new), fresh outside one. Pure: `wiring_ok` declares and
    `aicad.electrics.kernel.wiring_measured` measures from one object a run (W5 fix batch 3)."""
    from aicad.check_run import memo
    from aicad.electrics.landing import landings_for

    landed = landings_for(root)
    store = memo("nets")  # by the root's id
    if store is None:
        return nets(root, landed)
    found = store.get(id(root))
    if found is None or found[0] is not root or found[1].landings is not landed:
        found = store[id(root)] = (root, nets(root, landed))
    return found[1]


__all__ = ["Net", "Nets", "nets", "nets_for", "node_label", "port_label"]

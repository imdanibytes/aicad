"""Cables (W1 spec §3): `Cable(spec, ends=(a, b), via=[...])`, declared as a belt is, never drawn: the kernel solves its
path at every pose once its assembly has placed its other children (`aicad.cables.kernel.solve`) and builds its body, a
circle of its od swept along the path. Pure Python.

    self.z_cable = Cable("CF10_4X05C", ends=(self.x.plate.z_join, self.tray.z_motor),
                         via=[self.x.chain, self.left.clip_a])

`ends` are two frame ports: the cable leaves each along its n (a junction, a port one cable ends at and another
starts at, joins the two: the run goes on through it along its n, lead to chain; pointed back, the cable turns back
there). `via` lists, in order from `ends[0]`, the clips it is tied to (frame ports, n the way it runs through them: it
passes along n or −n, whichever turns less as built) and the drag chains it rides (`aicad.parts.DragChain`: entered by
the bracket nearer the stop before it)."""
import math
from dataclasses import dataclass

from aicad.core.part import Part, Port, export_target, port_origin
from aicad.core.units import Quantity, mm, require, value_text
from aicad.errors import AicadError, caller_source
from aicad.cables.rules import free_radius

FRAME_KINDS = ("frame",)


class CableError(AicadError):
    """A cable that cannot be declared or solved (W1 spec §3): an end or a clip that is not a frame port, or is a
    drag chain's own bracket port (it rides the chain by `via`), a via that is neither a port nor a drag chain, a
    waypoint behind an unexported child, a stock lead through a chain, a junction two cables both start or both end
    at; at the cable's line, naming the fix."""

    code = "bad-cable"


class WiringError(CableError):
    """A cable's `wiring=` or `spare=` that cannot be declared, or a landing that cannot be made (W5 spec §2,
    `bad-wiring`): an unknown core, a core named twice, a pin its port does not have, a pin two cores land on that
    their other ends do not share, a core neither named nor spare; at the cable's line, naming the fix."""

    code = "bad-wiring"


def _frame_port(port, what: str, source) -> Port:
    if isinstance(port, Port) and port.kind in FRAME_KINDS:
        _no_bracket(port, what, source)
        return port
    raise CableError(f"a cable's {what} is a frame port, with the direction the cable runs there: a Datum.point has "
                     f"none, a Datum.frame does (self.port(\"clip\", Datum.frame(at=..., normal=\"+x\")), n the way "
                     f"the cable runs); got {_got(port)}", source=source)


def _below_root(path: str) -> str:
    """A part's path as the user's assembly reads it (`bench.b` -> `b`)."""
    return path.split(".", 1)[-1]


def _got(value) -> str:
    """What was given where a frame port was wanted, in words that name the fix (W1 fix batch 4, final review m6:
    `value_text` fell back to Python's repr, `<...Block object at 0x...>`): a port of another kind, a part (one of its
    frame ports named), a face, a parameter read where a port of the same name was meant (the after-probe's stuck
    point 4: the parameter shadows the port), else the value."""
    from aicad.core.graph import Ref
    from aicad.core.part import PartPattern

    if isinstance(value, Port):
        return f"{value} (a {value.kind} port)"
    if isinstance(value, (Part, PartPattern)):
        name = _below_root(value.path)
        try:
            frames = [n for n, p in value.ports.items() if p.kind in FRAME_KINDS] if isinstance(value, Part) else []
        except AicadError:  # its own build fails: its error is its own line's
            frames = []
        ports = (f"give one of its frame ports ({', '.join(f'{name}.{n}' for n in frames)})" if frames else
                 "give a frame port on it (it has none: self.port(\"lead\", Datum.frame(...)) in its build())")
        return f"{name}, a part, not a port: {ports}"
    if isinstance(value, Ref):
        owner = getattr(value.node, "_owner", None)
        where = f"{_below_root(owner.path)}." if owner is not None else ""
        return (f"{where}{getattr(value.node, '_name', '?')}.{value.role}, a face, not a port: give a Datum.frame port "
                f"on that part")
    if getattr(value, "_aicad_slot_port", False):  # W2: a chain's slot, for placing a clip in line with it
        return (f"{value}, a chain's slot: no waypoint (the chain section already ends there): list the chain in via=, "
                f"and place a clip in line with its slot by Clip(..., at={value.chain.name}.slot(...))")
    shadow = _shadowing(value)
    if shadow is not None:
        name, param = shadow
        return (f"{value_text(value)}, {name}'s parameter {param}, not its port {param}: a parameter named like a port "
                f"shadows it ({name}.{param} reads the parameter): rename the parameter")
    return value_text(value)


def _shadowing(value) -> tuple | None:
    """`(part, parameter)` when `value` is a Length or Angle parameter of the assembly whose build() is declaring the
    cable, or of one of its children: read where a port of the same name was meant (`switch.lead`, `lead` a Length),
    since a parameter shadows a port named like it; None otherwise (a catalogue constant, `M3`, is held by many). The assembly is the innermost `self` of a part's build()
    outside aicad on the stack."""
    import sys

    from aicad.errors import _PACKAGE

    frame = sys._getframe(1)
    while frame is not None:
        holder = frame.f_locals.get("self")
        if isinstance(holder, Part) and not frame.f_code.co_filename.startswith(_PACKAGE):
            break
        frame = frame.f_back
    else:
        return None
    for part in (*holder.__dict__.get("_children", {}).values(), holder):
        if not isinstance(part, Part):
            continue
        for name, spec in part._param_specs.items():  # fix batch 5 (re-review minor 4): a Length or Angle only (a
            if spec[0] == "quantity" and part.__dict__.get(name) is value:  # catalogue constant is many parts' too)
                return ("self" if part is holder else _below_root(part.path)), name
    return None


def _no_bracket(port: Port, what: str, source) -> None:
    """Refuse a drag chain's own bracket port (`chain.moving`, `chain.fixed`, or a port forwarded from one) as an end
    or a clip (W1 review): nothing attaches a bracket to the carriage in the model, so its port is moved by the
    chain's roll, half the travel (spec §3's 75mm); a cable rides the chain through `via` instead."""
    from aicad.parts.frame import DragChain

    origin = port_origin(port)
    if not isinstance(origin.owner, DragChain):
        return
    below_root = lambda path: path.split(".", 1)[-1]  # noqa: E731 (the path the user's assembly reads it by)
    chain = below_root(origin.owner.path)
    raise CableError(f"a cable's {what} {below_root(str(port))} is {chain}'s {origin.name} bracket: a cable rides a "
                     f"chain with via=[{chain}] (in order with its clips; it enters by the bracket nearer the stop "
                     f"before it); end it (or clip it) at a port on the part beside the bracket (a junction on the "
                     f"carriage by the moving bracket, a terminal on the frame by the fixed one): a bracket's own port "
                     f"rolls with the chain, half the travel", source=source)


def _spec(spec, source):
    from aicad.cables.catalogue import CABLES, CableSpec

    if isinstance(spec, CableSpec):
        return spec
    key = spec.strip().upper() if isinstance(spec, str) else None
    if key not in CABLES:
        raise CableError(f"Cable {value_text(spec)}: aicad.parts has {', '.join(CABLES)} (aicad catalog cable); a cable "
                         f"of your own is CableSpec(name=..., od=6*mm, cores=4, k_moving=7.5, k_fixed=4, "
                         f"source=\"its datasheet\"), or flex_rated=False at 10 x d for one with none", source=source)
    return CABLES[key]


class Cable(Part):
    """`Cable(spec, *, ends, via=(), slack=0.05, loop=0*mm, length=None, current=None, span=None, terminals=(None,
    None), wiring=None, spare=None)` (W1 spec §3): a cable
    `spec` (a catalogue name, `aicad catalog cable`, or a `CableSpec`) from `ends[0]` to `ends[1]` (frame ports: it
    leaves each along its n; a port's `hardware=` is the terminal there) through `via` in order (frame ports it is
    clipped to, n the way it runs; `DragChain`s it rides). `slack` the share added to its free spans (Solid Edge's
    5%), `loop` a service loop's length, `length` a length it is already cut to (a stock lead's is its spec's),
    `current` the current through it (`2.8*A`; else a motor's winding current at its ends, Decision 20); `span` a support
    spacing of your own (W2: up to 610mm; else the IET table's for its diameter). `over` (crossings spec §1) the
    cables it lies over where it crosses them, each a `Cable` or `(cable, side)`, side one of "+x" .. "-z" (the way it
    is lifted where the two axes meet): its straight is drawn humped round each there, on the side its axis already
    lies on (under it, where it runs below). `terminals` (W3, Decision 10) what
    each end is crimped with where its port is a `Socket` (a device's block or header): a `Terminal`, its catalogue name,
    or None for the header's mating housing or the ferrule of the core's own section (`terminal_at`); at a port whose
    hardware is a `Terminal` (W1's form) only None or that terminal. `pe` (W4) a cord's green-yellow core, `(a, b)`:
    the two earth ports it runs between beside its ends (`electrics_ok`'s `earthed` walks it). `wiring` (W5 spec §2) which
    core lands on which pin where matching by role would not (`aicad.electrics.landing`): `{1: ("S", "PUL+"), "BK": ("A+",
    "1")}`, keyed by core number or colour, each `(pin at end a, pin at end b)` by name, a tuple at one end a bridge,
    None that end not landed; `spare` the cores it leaves (every core named or spare). `neutral` (fab gaps 2026-11-07) a
    mains cord's neutral core, `(a, b)`: an `N` pin at port a beside end a to one at port b beside end b (a neutral
    terminal, `aicad.parts.Splice`, to the supply's N); `returns=True` a return wire (a neutral, a contactor coil's A2)
    whose cores land on its ends' `N` pins, carrying its circuit's current back (`Circuits.current`) without joining
    its walk. A child part (`process = "none"`); its body is the
    kernel's, at every pose. Errors are `bad-cable`, at this line."""

    traits = frozenset({"cable"})  # `aicad.traits`

    process = "none"
    solved_by_owner = True  # the kernel builds its body after its assembly's placements (`kernel.cables.cable_step`)

    def cache_mates(self) -> tuple:
        """The other cables whose declarations its solved body and its rules read, wherever each is declared
        (`parts.cable_checks.alongside`): through a catalogue clip it passes (the bundle), riding a chain it rides (the
        layout) and joined to it at a junction (`end_sense`: how it arrives; the currents). Its body keeps the empty
        part's cache key (`kernel.cables.cable_step`), so the check cache names these in its identity, by path
        (`aicad.check_cache`). Crossings spec §2: also the cables it lies over (`over=`, its span-sheath mates' too),
        in turn, with theirs."""
        from aicad.cables.ok import alongside

        return alongside(self)

    def __init__(self, spec, *, ends, via=(), slack=0.05, loop=0 * mm, length=None, current=None, span=None,
                 terminals=(None, None), over=(), pe=None, wiring=None, spare=None, neutral=None, returns=False):
        from aicad.parts.frame import DragChain

        source = caller_source()
        super().__init__()
        spec = _spec(spec, source)
        if not isinstance(ends, (list, tuple)) or len(ends) != 2:
            raise CableError(f"ends is (a, b): the two frame ports the cable runs between, got {value_text(ends)}",
                             source=source)
        ends = tuple(_frame_port(p, f"end {i}", source) for i, p in enumerate(ends))
        made, seen = [], set()
        for item in (via if isinstance(via, (list, tuple)) else (via,)):
            target = export_target(item)
            if isinstance(target, DragChain):
                if id(target) in seen:
                    raise CableError(f"{item} is in via twice: a cable rides a chain once, from one bracket to the "
                                     f"other: list it once in via=", source=source)
                seen.add(id(target))
                made.append(target)
            elif _is_clip(target):  # W2: a catalogue clip, passed straight across its width at its axis
                if any(v is target for v in made):
                    raise CableError(f"{item} is in via twice: a cable passes a clip once: list it once in via=",
                                     source=source)
                made.append(target)
            elif isinstance(item, Port):
                made.append(_frame_port(item, "clip", source))
            else:
                raise CableError(f"via lists the clips (frame ports) and drag chains (DragChain) the cable passes, and "
                                 f"its catalogue clips (Clip), in order from ends[0]; got {_got(item)}", source=source)
        if spec.stock is not None and not spec.flex_rated and seen:  # fix batch 4 (m3): a rated one rides
            raise CableError(f"{spec.name} is not chain-rated ({spec.stock.source.title}: a plain lead): end it at a "
                             f"port on the carriage before the chain's moving bracket (a terminal, hardware=JST_XH), "
                             f"and run a chain cable (CF10_4X05C) from there through the chain: two Cables",
                             source=source)
        if not isinstance(slack, (int, float)) or isinstance(slack, bool) or not 0 <= slack < 1:
            raise CableError(f"slack is the share added to the free spans, 0 to under 1 (0.05: 5%), got "
                             f"{value_text(slack)}", source=source)
        loop = require(loop, "length", "Cable loop", source)
        if not (math.isfinite(loop.value) and loop.value >= 0):
            raise CableError(f"loop is a service loop's length, 0mm or more, got {loop}", source=source)
        if length is not None:
            length = require(length, "length", "Cable length", source)
            if not (math.isfinite(length.value) and length.value > 0):
                raise CableError(f"length is the length it is cut to, over 0mm, got {length}", source=source)
        if current is not None:  # fix batch 5 (cable-probe b): a current, never a bare number
            if isinstance(current, (int, float)) and not isinstance(current, bool):
                raise CableError(f"current is the current through it, in amps: current={current:g}*A (from aicad "
                                 f"import A), got {current:g}", source=source)
            if not (isinstance(current, Quantity) and current.dim == "current" and current.value >= 0
                    and math.isfinite(current.value)):  # fix batch 4 (m11): inf
                raise CableError(f"current is the current through it, a finite one (current=2.8*A), got "
                                 f"{value_text(current)}", source=source)
            current = current.value
        if span is not None:  # W2 spec §7: a support spacing of your own, never past FAA's 610mm
            from aicad.cables.clip_rules import SPAN_CAP

            span = require(span, "length", "Cable span", source)
            if not (math.isfinite(span.value) and 0 < span.value <= SPAN_CAP.value + 1e-9):
                raise CableError(f"span is the most a still span may run between its supports, over 0mm and never past "
                                 f"{SPAN_CAP.value:g}mm ({SPAN_CAP.source.title}, 11-146), got {span}", source=source)
            span = span.value
        terminals = _terminals(terminals, ends, source)
        over = _over(over, source)
        if pe is not None:  # W4: a cord's green-yellow core, from one earth terminal to another beside its ends
            if not (isinstance(pe, (list, tuple)) and len(pe) == 2 and all(isinstance(p, Port) for p in pe)):
                raise CableError(f"pe is (a, b): the two earth ports its green-yellow core runs between, beside its "
                                 f"ends (pe=(self.stud.pe, self.psu.fg)), got {value_text(pe)}", source=source)
            if not getattr(spec, "earth", False) or (spec.cores or 0) < 2:
                raise CableError(f"pe= is a cord's green-yellow core: {spec.name} has none beside its lines (a "
                                 f"CableSpec with earth=True and two cores or more: H05VV_F_3G1)", source=source)
            pe = tuple(pe)
        if neutral is not None:  # fab gaps 2026-11-07: a cord's neutral core, from an N terminal to another
            if not (isinstance(neutral, (list, tuple)) and len(neutral) == 2
                    and all(isinstance(p, Port) for p in neutral)):
                raise CableError(f"neutral is (a, b): the two ports its neutral core runs between, a beside end a and b "
                                 f"beside end b (neutral=(self.mains.nbar.n, self.psu.ac_in)), got {value_text(neutral)}",
                                 source=source)
            if (spec.cores or 0) < 2:
                raise CableError(f"neutral= is a cord's neutral core beside its line: {spec.name} has "
                                 f"{spec.cores or 0} core(s) (a cord of two or more: H05VV_F_3G1)", source=source)
            neutral = tuple(neutral)
        if not isinstance(returns, bool):
            raise CableError(f"returns is True or False: True a circuit's return (a neutral or a coil's A2, its cores "
                             f"on N pins), carrying its circuit's current back, got {value_text(returns)}", source=source)
        wiring, spare = _wiring(wiring, spare, spec, ends, pe, source)
        for name, value in (("_spec", spec), ("_ends", ends), ("_via", tuple(made)), ("_slack", float(slack)),
                            ("_loop", loop), ("_length", length), ("_current", current), ("_cable_source", source),
                            ("_span", span), ("_terminals", terminals), ("_over", over), ("_pe", pe),
                            ("_wiring", wiring), ("_spare", spare), ("_neutral", neutral), ("_returns", returns)):
            object.__setattr__(self, name, value)

    def build(self):
        """Nothing: the body is built by the kernel, after the assembly's placements."""

    def _after_assign(self, assembly, name: str) -> None:
        """Register the sheaths it makes with the assembly's other cables (sheaths spec §1: a clip they share, a span
        they run straight along between two clips). Crossings spec §1: refuse itself in `over=`."""
        from aicad.cables.sheaths import register

        if any(c is self for c, _ in self.over):
            raise CableError(f"{name} is in its own over=: a cable lies over another cable, never itself",
                             source=self.source)
        register(assembly, self)

    @property
    def material(self) -> str:
        return f"cable_{self._spec.name.lower()}"

    def own_density(self, name: str):
        """Its g/m over its section (W1 spec §1: its body weighs what the maker's table says a metre does; g/m over
        mm² is g/cm³), 0 when its weight is unpublished (no mass); None for any other material."""
        if name != self.material:
            return None
        spec = self._spec
        per_m = spec.g_per_m.value if spec.g_per_m is not None else 0.0
        return Quantity(per_m / (math.pi * (spec.od.value / 2) ** 2), "density")

    @property
    def spec(self):
        return self._spec

    @property
    def ends(self) -> tuple:
        return self._ends

    @property
    def via(self) -> tuple:
        return self._via

    @property
    def slack(self) -> float:
        return self._slack

    @property
    def loop(self) -> Quantity:
        return self._loop

    @property
    def length(self) -> Quantity | None:
        return self._length

    @property
    def current(self) -> float | None:
        return self._current

    @property
    def source(self) -> str | None:
        return self._cable_source

    @property
    def span(self) -> float | None:
        """mm: the support spacing stated with `span=` (W2), else None (the IET table's)."""
        return self.__dict__.get("_span")

    @property
    def over(self) -> tuple:
        """Crossings spec §1: `over=` as `((cable, side or None), ...)`."""
        return self.__dict__.get("_over", ())

    @property
    def pe(self) -> tuple | None:
        """W4: `pe=`, the two earth ports its green-yellow core runs between, or None."""
        return self.__dict__.get("_pe")

    @property
    def neutral(self) -> tuple | None:
        """Fab gaps 2026-11-07: `neutral=`, the two ports its neutral core (its blue) runs between, or None."""
        return self.__dict__.get("_neutral")

    @property
    def returns(self) -> bool:
        """Fab gaps 2026-11-07: `returns=True`, a circuit's return path (a neutral, a coil's A2): its cores land on
        the `N` pins of its ends, and it carries its circuit's current back without joining the circuit's walk."""
        return self.__dict__.get("_returns", False)

    @property
    def wiring(self) -> dict | None:
        """W5: `wiring=` as `{core number: (pin names at end a, pin names at end b)}` (each a tuple, `()` that end not
        landed), in core order; None: matched by role."""
        return self.__dict__.get("_wiring")

    @property
    def spare(self) -> tuple:
        """W5: `spare=` as core numbers, in order."""
        return self.__dict__.get("_spare", ())

    @property
    def terminals(self) -> tuple:
        """W3: `terminals=` as given, each a `Terminal` or None."""
        return self.__dict__.get("_terminals", (None, None))

    def terminal_at(self, i: int):
        """W3 (Decision 10): the `Terminal` end `i` is crimped with, or None (a plain end, a panel connector, a part's
        own lead): a `Terminal` port's own; at a `Socket` port the one given in `terminals=`, else the socket's mating
        housing for a header, else the ferrule of the core's own section for a block that takes ferrules."""
        return self.terminal_choice(i)[0]

    def terminal_choice(self, i: int) -> tuple:
        """`(terminal or None, why)`: `terminal_at(i)` and how it was chosen ("given with terminals=", "<socket>'s
        mate", "chosen by its core", or why none is; "" at a port that is not a socket)."""
        from aicad.cables.catalogue import Terminal

        port, given = self._ends[i], self.terminals[i]
        hw = port.hardware
        if is_socket(port):
            if given is not None:
                return given, "given with terminals="
            return socket_default(hw, self._spec)
        return (hw if isinstance(hw, Terminal) else None), ""

    @property
    def chains(self) -> tuple:
        from aicad.parts.frame import DragChain

        return tuple(v for v in self._via if isinstance(v, DragChain))

    @property
    def clamps(self) -> tuple:
        """`((chain, end, port), ...)`: its chains' external clamps (`DragChain(clamps=)`'s frame ports), each passed as
        a clip just outside its bracket (Decision 24); a bracket's own clamp is no stop."""
        return tuple((c, end, p) for c in self.chains for end, p in zip(("fixed", "moving"), c.clamps)
                     if isinstance(p, Port))

    @property
    def clips(self) -> tuple:
        """W2: its catalogue clips (`Clip`s in `via`), in order."""
        return tuple(v for v in self._via if _is_clip(v))

    @property
    def stops(self) -> tuple:
        """Its end, clip and external clamp ports (no chain): ends[0], the clips in order (a catalogue clip by its
        `cable` port, W2), the clamps, ends[1] (`route` orders the clamps along it)."""
        return (self._ends[0], *(stop_port(v) for v in self._via if isinstance(v, Port) or _is_clip(v)),
                *(p for _, _, p in self.clamps), self._ends[1])

    @property
    def holders(self) -> tuple:
        """What moves it: the parts its ends and clips sit on (a forwarded port followed down, `port_origin`) and its
        chains, once each."""
        return tuple({id(p): p for p in (*(port_origin(s).owner for s in self.stops), *self.chains)}.values())


def model_cables(part) -> tuple:
    """Every `Cable` in the model `part` belongs to, from its root down, in tree order."""
    root = part
    while root.owner is not None:
        root = root.owner
    out = []

    def walk(p):
        for child in p.children.values():
            if isinstance(child, Cable):
                out.append(child)
            elif child.kind == "assembly":
                walk(child)

    walk(root)
    return tuple(out)


def _is_clip(item) -> bool:
    from aicad.cables.clips import Clip

    return isinstance(item, Clip)


def stop_port(item):
    """The port a via item stops the cable at: a frame port itself, a catalogue clip's `cable` port (W2)."""
    return item.ports["cable"] if _is_clip(item) else item


def _same(p, q) -> bool:
    return port_origin(p) is port_origin(q)


def is_socket(port) -> bool:
    """W3 (Decision 9): whether `port`'s hardware is a `Socket` (a device's block or header): it takes any number of
    cables, in either sense, and is never a junction."""
    from aicad.electrics.device_catalogue import Socket

    return isinstance(port.hardware, Socket)


def joins(p, q) -> bool:
    """Whether ports `p` and `q` are one junction: the same port, not a `Socket` (Decision 9)."""
    return _same(p, q) and not is_socket(p) and not is_socket(q)


def socket_default(sock, spec) -> tuple:
    """`(terminal or None, why)` for a cable `spec` ending at `sock` with no `terminals=` entry (Decision 10): a header's
    mating housing; else, for a block that takes ferrules, the catalogue ferrule of the core's own section ("chosen by
    its core"); else None, saying what to give."""
    from aicad.cables.catalogue import TERMINALS
    from aicad.parts.data import PartError

    if "mate" in sock.takes:
        try:
            return TERMINALS[sock.mate] if sock.mate in TERMINALS else _named_terminal(sock.mate), f"{sock.name}'s mate"
        except PartError:
            return None, f"{sock.name}'s mate {sock.mate} is not in the catalogue: give terminals="
    mm2 = None if spec.mm2 is None else spec.mm2.value
    if "ferrule" in sock.takes and mm2 is not None:
        fits = [t for t in TERMINALS.values() if t.form == "ferrule" and t.wire is not None
                and t.wire[0] - 1e-9 <= mm2 <= t.wire[1] + 1e-9]
        if fits:
            return min(fits, key=lambda t: t.wire[1] - t.wire[0]), "chosen by its core"
    if "bare" in sock.takes:
        return None, f"a bare core into {sock.name}"
    what = "its core's section is unpublished" if mm2 is None else f"no catalogue ferrule is for {mm2:g}mm² cores"
    return None, f"{what}: give terminals= (what that end is crimped with into {sock.name})"


def _named_terminal(name: str):
    from aicad.cables.catalogue import terminal

    return terminal(name)


def _terminals(terminals, ends, source) -> tuple:
    """`terminals=` checked against the ends' ports (Decision 10): two entries, each a `Terminal`, a catalogue name or
    None; at a `Socket` port any terminal, at a `Terminal` port only None or that terminal, elsewhere only None."""
    from aicad.cables.catalogue import TERMINALS, Terminal

    if not isinstance(terminals, (list, tuple)) or len(terminals) != 2:
        raise CableError(f"terminals= is (a, b): what each end is crimped with where its port is a Socket (a Terminal, "
                         f"its catalogue name, or None for the socket's mate or the ferrule for the core), "
                         f"terminals=(\"FERRULE_15\", None); got {value_text(terminals)}", source=source)
    out = []
    for i, (entry, port) in enumerate(zip(terminals, ends)):
        if isinstance(entry, str):
            key = entry.strip().upper()
            if key not in TERMINALS:
                raise CableError(f"terminals=: end {i}'s {value_text(entry)} is not a catalogue terminal: "
                                 f"{', '.join(TERMINALS)} (aicad catalog terminal), a Terminal(...) of your own, or "
                                 f"None", source=source)
            entry = TERMINALS[key]
        elif entry is not None and not isinstance(entry, Terminal):
            raise CableError(f"terminals=: end {i} is a Terminal, its catalogue name (\"FERRULE_15\") or None, got "
                             f"{_got(entry)}", source=source)
        hw = port.hardware
        if entry is not None and not is_socket(port):
            if isinstance(hw, Terminal):
                if entry != hw:
                    raise CableError(f"terminals=: end {i}'s port {_below_root(str(port))} has its own terminal "
                                     f"{hw.name} (its hardware=): terminals= names what an end is crimped with at a "
                                     f"Socket port; give None there, or {hw.name}, or change the port's hardware=",
                                     source=source)
            else:
                what = "no hardware" if hw is None else f"hardware {getattr(hw, 'name', type(hw).__name__)}"
                raise CableError(f"terminals=: end {i}'s port {_below_root(str(port))} has {what}, not a Socket: "
                                 f"terminals= names what an end is crimped with at a Socket port; give None there, "
                                 f"and the port hardware={entry.name} for a terminal of its own", source=source)
        out.append(entry)
    return tuple(out)


def _core_key(key, spec, what: str, source) -> int:
    """A `wiring=` or `spare=` key, a core number (1 to `spec.cores`) or its colour, as the core's number."""
    n, colors = spec.cores, spec.colors
    named = f", or its colour ({', '.join(colors)})" if colors else " (it has no colours: number them)"
    if isinstance(key, int) and not isinstance(key, bool):
        if 1 <= key <= n:
            return key
        bigger = ""
        if key > n:  # a core the cable lacks: a cable with that many (W5 fix batch 3)
            from aicad.electrics.wiring_ok import bigger_cable

            other = bigger_cable(spec, key)
            bigger = f": a cable with {key} cores or more" + (f" (the catalogue's {other})" if other else "")
        raise WiringError(f"{what}: {spec.name} has {n} core{'s' if n != 1 else ''}, 1 to {n}{named}; core {key} is not "
                          f"one of them{bigger}", source=source)
    if isinstance(key, str):
        hit = next((i for i, c in enumerate(colors) if c.strip().upper() == key.strip().upper()), None)
        if hit is not None:
            return hit + 1
        raise WiringError(f"{what}: {spec.name} has no core {key!r}: name a core by its number, 1 to {n}{named}",
                          source=source)
    raise WiringError(f"{what}: a core is its number (1 to {n}){named}, got {value_text(key)}", source=source)


def _pin_names(value, k: int, end: int, source) -> tuple:
    if value is None:
        return ()
    if isinstance(value, str) and value.strip():
        return (value,)
    if isinstance(value, (tuple, list)) and value and all(isinstance(v, str) and v.strip() for v in value):
        if len(set(value)) != len(value):
            raise WiringError(f"wiring=: core {k}'s end {end} names a pin twice in its bridge {value_text(tuple(value))}: "
                              f"a bridge lands one core on two or more different pins", source=source)
        return tuple(value)
    raise WiringError(f"wiring=: core {k}'s end {end} is a pin's name (\"PUL+\"), a tuple of names (a bridge: "
                      f"(\"PUL-\", \"DIR-\")), or None (not landed), got {value_text(value)}", source=source)


def _wiring(wiring, spare, spec, ends, pe, source) -> tuple:
    """`wiring=` and `spare=` checked (W5 spec §2; `bad-wiring` at the cable's line): `({core: (a names, b names)} or
    None, (spare cores...))`. Pin names are held against an end's pins where its port has any (`pins_of`); a junction's
    (a port with none) are held when the cables are landed."""
    from collections.abc import Mapping

    from aicad.core.pins import pins_of
    from aicad.electrics.landing import RAILS, earth_core

    if wiring is None:
        if spare is not None:
            raise WiringError("spare= names the cores a declared wiring= leaves: give wiring= with it, or leave "
                              "spare= out (matched by role, the cores left over are spares)", source=source)
        return None, ()
    if not isinstance(wiring, Mapping) or not wiring:
        raise WiringError(f"wiring= is {{core: (pin at end a, pin at end b)}}, like wiring={{1: (\"S\", \"PUL+\"), 2: "
                          f"(\"D\", \"DIR+\"), 3: (\"G\", (\"PUL-\", \"DIR-\"))}}, got {value_text(wiring)}",
                          source=source)
    earth = earth_core(spec) if pe is not None else None
    out = {}
    for key, value in wiring.items():
        k = _core_key(key, spec, "wiring=", source)
        if k in out:
            raise WiringError(f"wiring= names core {k} twice ({value_text(key)} is core {k}): one entry a core",
                              source=source)
        if k == earth:
            raise WiringError(f"wiring=: core {k} is {spec.name}'s green-yellow earth, landed by pe=: leave it out",
                              source=source)
        if not (isinstance(value, (tuple, list)) and len(value) == 2):
            raise WiringError(f"wiring=: core {k} is (pin at end a, pin at end b), like {k}: (\"S\", \"PUL+\"), got "
                              f"{value_text(value)}", source=source)
        names = (_pin_names(value[0], k, 0, source), _pin_names(value[1], k, 1, source))
        if not names[0] and not names[1]:
            raise WiringError(f"wiring=: core {k} lands at neither end: name it in spare=", source=source)
        out[k] = names
    if spare is None:
        spare = ()
    items = spare if isinstance(spare, (list, tuple, set, frozenset)) else (spare,)
    spares = []
    for key in items:
        k = _core_key(key, spec, "spare=", source)
        if k in out:
            raise WiringError(f"core {k} is in wiring= and in spare=: a core lands or is a spare, not both",
                              source=source)
        if k == earth:
            raise WiringError(f"spare=: core {k} is {spec.name}'s green-yellow earth, landed by pe=: leave it out",
                              source=source)
        if k in spares:
            raise WiringError(f"spare= names core {k} twice: list it once", source=source)
        spares.append(k)
    rest = [k for k in range(1, spec.cores + 1) if k not in out and k not in spares and k != earth]
    if rest:
        listed = ", ".join(map(str, rest))
        raise WiringError(f"wiring=: {spec.name}'s core{'s' if len(rest) > 1 else ''} {listed} "
                          f"{'are' if len(rest) > 1 else 'is'} neither in wiring= nor in spare=: land "
                          f"{'each' if len(rest) > 1 else 'it'}, or spare=({listed}{',' if len(rest) == 1 else ''})",
                          source=source)
    for end, port in enumerate(ends):
        pins = {p.name: p for p in pins_of(port)}
        if not pins:
            continue
        for k, names in out.items():
            for name in names[end]:
                pin = pins.get(name)
                if pin is None:
                    raise WiringError(f"wiring=: core {k}'s end {end} names pin {name!r}, but "
                                      f"{_below_root(str(port))} has pins {', '.join(pins)}", source=source)
                if pin.role == "unused":
                    raise WiringError(f"wiring=: core {k}'s end {end} names pin {name!r} of "
                                      f"{_below_root(str(port))}, an unused pin: nothing may land on it",
                                      source=source)
    nodes = []  # per end: a pin name -> its node (a port's pins of one rail role are one node: its commons)
    for port in ends:
        pins = pins_of(port)
        nodes.append({p.name: ("rail", p.role) if p.role in RAILS else ("pin", p.name) for p in pins})
    for end in (0, 1):
        on = {}
        for k, names in out.items():
            for name in names[end]:
                on.setdefault(name, []).append(k)
        far_end = 1 - end
        node = nodes[far_end]
        for name, ks in on.items():
            for i, k in enumerate(ks):
                for j in ks[i + 1:]:
                    there = [{node.get(n, ("pin", n)) for n in out[x][far_end]} for x in (k, j)]
                    if there[0] & there[1]:
                        continue  # a doubled pair: both cores on one node at the far end too (a strip's V+(1), V+(2))
                    far = [" / ".join(out[x][far_end]) or "None" for x in (k, j)]
                    rails = {n[1] for t in there for n in t if n[0] == "rail"}
                    if len(rails) > 1:  # + and -, L and N: one pin joining them is a short
                        raise WiringError(
                            f"wiring=: pin {name!r} at end {end} takes cores {k} and {j}, which land on "
                            f"{far[0]} and {far[1]} at end {far_end}, different rails "
                            f"({', '.join(sorted(rails))}): that joins them through the cable, a short: land each "
                            f"core on its own pin at end {end}", source=source)
                    both = tuple(dict.fromkeys((*out[k][far_end], *out[j][far_end])))
                    bridge = "(" + ", ".join(f"\"{n}\"" for n in both) + ")"
                    entry = f"(\"{name}\", {bridge})" if end == 0 else f"({bridge}, \"{name}\")"
                    raise WiringError(
                        f"wiring=: pin {name!r} at end {end} takes cores {k} and {j}, which land on different nodes "
                        f"at end {far_end} ({far[0]} and {far[1]}): that joins them through the cable: bridge them "
                        f"at end {far_end} with one core ({k}: {entry}, and {j} a spare), or land both cores on one "
                        f"node at both ends (a doubled pair: the same pin, or pins of one rail on one port)",
                        source=source)
    return dict(sorted(out.items())), tuple(sorted(spares))


def _over(over, source) -> tuple:
    """`over=` checked (crossings spec §1): each item a `Cable` or `(cable, side)`, side one of
    `crossing_path.SIDES`, no cable twice (a bare `(cable, side)` is one item); as `((cable, side or None), ...)`."""
    from aicad.cables.crossing_path import SIDES

    if isinstance(over, tuple) and len(over) == 2 and isinstance(over[0], Cable) and isinstance(over[1], str):
        over = (over,)  # over=(self.b, "+z"): one cable and its side, not two items
    items = over if isinstance(over, (list, tuple)) else (over,)
    out = []
    for item in items:
        cable, side = item, None
        if isinstance(item, tuple) and len(item) == 2 and isinstance(item[0], Cable):
            cable, side = item
            if not isinstance(side, str) or side not in SIDES:
                raise CableError(f"over=: {_below_root(cable.path) if cable.owner else 'a cable'}'s side is one of "
                                 f"{', '.join(SIDES)} (the way it is lifted where the two axes meet), got "
                                 f"{value_text(side)}", source=source)
        if not isinstance(cable, Cable):
            raise CableError(f"over= lists the cables it lies over where it crosses them: a Cable, or (cable, side) "
                             f"with side one of {', '.join(SIDES)}; got {_got(item)}", source=source)
        if any(c is cable for c, _ in out):
            raise CableError(f"over=: {_below_root(cable.path) if cable.owner else 'a cable'} is in it twice: list "
                             f"it once", source=source)
        out.append((cable, side))
    return tuple(out)


def end_sense(cable) -> int:
    """How the cable arrives at its `ends[1]`: −1, along −n (it leaves that port along n, as at any end), or +1 at a
    junction where another cable starts (its `ends[0]`): the run goes on through it along n. `bad-cable` for a port
    two cables both start or both end at. A `Socket` port is never a junction (W3, Decision 9): any number of cables
    end at it, in either sense, and each arrives against its n."""
    others = [c for c in model_cables(cable) if c is not cable]
    for i, port in enumerate(cable.ends):
        for other in others:
            if joins(port, other.ends[i]):
                both = "start" if i == 0 else "end"
                raise CableError(f"{port} joins {cable.path} and {other.path}, which both {both} there: a junction "
                                 f"joins the end of one (its ends[1]) to the start of the other (its ends[0]), its n "
                                 f"the way the run goes on through it", source=cable.source)
    return 1 if any(joins(cable.ends[1], other.ends[0]) for other in others) else -1


def is_exit(port) -> bool:
    """Whether `port` is a part's own cable exit (the `lead` of a `Nema`, `Spindle` or `Servo`): the lead starts there,
    so it takes no allowance, and a span that can't turn moves its other end (Decisions 10, 17)."""
    from aicad.parts.motors import Nema
    from aicad.parts.servos import Servo
    from aicad.parts.tools import Spindle

    origin = port_origin(port)
    return origin.name == "lead" and isinstance(origin.owner, (Nema, Servo, Spindle))


# --- what moves a waypoint -----------------------------------------------------------------------------------------

def declared_motions(assembly) -> tuple:
    """The `mech` motions with parts to move (`Slide`, `Swing`, `Follower`) that `assembly`'s build() keeps: in its
    attributes (and lists of them) and its motion ports, once each."""
    from aicad.kits.mech.slide import Exported

    found = []
    for value in vars(assembly).values():
        found += [m for m in (value if isinstance(value, (list, tuple)) else (value,)) if isinstance(m, Exported)]
    found += [export_target(p) for p in assembly.ports.values() if getattr(p, "kind", None) == "motion"]
    return tuple({id(m): m for m in found if hasattr(m, "moving")}.values())


def motions_of(part, top) -> tuple[frozenset, frozenset]:
    """`(moving, rolling)`: the ids of the motions declared in `top` or below it on `part`'s line that move `part`
    (or a sub-assembly holding it), and, for a `DragChain`, those that roll it (its slide's `chains`: they move its
    moving bracket, not its fixed one).

    It stops at `top`, the cable's owner (task-1 minor 3, decided in fix batch 2), and a nested cable's k is still
    read right: a motion of a part inside a sub-assembly (or a roll of its chain) is that sub-assembly's to declare
    and export (`turns` and `cables_ok` refuse one made above it: "the Slide is made inside root.s, not one it
    exports"), so one declared above the cable's owner moves the owner, or an ancestor, whole: every waypoint of the
    cable together (a cable reaches only ports below its owner), its spans' ends never apart, and k_fixed and one
    length stay right. Walking past `top` would change no span's k, and `waypoint_motions`, its twin, would ask a
    nested cables_ok to list motions it can't name."""
    line = [part]
    while line[-1] is not top and line[-1].owner is not None:
        line.append(line[-1].owner)
    moving, rolling = set(), set()
    for k, holder in enumerate(line[1:], start=1):
        below = line[:k]
        for m in declared_motions(holder):
            if any(any(x is y for y in m.moving) for x in below):
                moving.add(id(m))
            if any(part is c for c in getattr(m, "chains", ())):
                rolling.add(id(m))
    return frozenset(moving), frozenset(rolling)


# --- the plan: what a solve reads once, as built --------------------------------------------------------------------

@dataclass(frozen=True)
class CablePlan:
    """What a cable's solve reads once, as built (W1 spec §3, §4): `signs` (+1 or −1 per clip: the sense it passes it,
    whichever turns less), `enter` (per chain id: "fixed" or "moving", the bracket nearer the stop before it), `slot`
    (per chain id: its slot's offset across the chain's width, mm), `radii` ((mm, moving) per free span: k·d + D/2
    on its centre line, `cable_rules.free_radius`: k_moving where its ends are moved by different motions, else
    k_fixed; D the cable's od, or its bundle's on a span its clips' cables share), `motions` (per free span, its two
    ends' motion ids), `arrive` (`end_sense`)."""

    signs: tuple
    enter: dict
    slot: dict
    radii: tuple
    motions: tuple
    arrive: int = -1
    rhos: tuple = ()  # W2: each free span's swept radius: d/2, or its bundle's D/2 on a span its clips' cables share


def _turns(a, b, radius: float) -> float:
    from aicad.cables.path import span

    found = span(a, b, radius)
    return math.inf if found is None else found.turns[0] + found.turns[1]


def route(cable, enter: dict) -> tuple:
    """`cable.via` with its chains' external clamps in place (Decision 24): a chain's clamp at the bracket it enters by
    just before it, the one at the bracket it leaves by just after (`enter`: id(chain) -> "fixed" or "moving").
    `((item, chain), ...)`: `chain` the clamp's chain, None for a clip or a chain."""
    out = []
    for item in cable.via:
        if isinstance(item, Port) or _is_clip(item):
            out.append((item, None))
            continue
        fixed, moving = item.clamps
        first, last = (fixed, moving) if enter[id(item)] == "fixed" else (moving, fixed)
        out += [(first, item)] if isinstance(first, Port) else []
        out.append((item, None))
        out += [(last, item)] if isinstance(last, Port) else []
    return tuple(out)


def shared_bundle(here, there):
    """`(D, cables)` when the span between two plan entries runs between two catalogue clips two or more cables pass
    both of (W2 spec §5: they leave together, laid at their bundle's radius: the cables through both, so a cable
    joining at one clip leaves the others' span theirs), else None."""
    from aicad.cables.clip_rules import bundle_d
    from aicad.cables.clips import clip_cables

    if here[0] != "held" or there[0] != "held":
        return None
    b = {id(c) for c in clip_cables(there[4])}
    both = [c for c in clip_cables(here[4]) if id(c) in b]
    if len(both) < 2:
        return None
    return bundle_d([c.spec.od.value for c in both]), both


def held_ways(way, sign: int, width: float) -> tuple:
    """`(entry, exit)`: a clip's two ways for a cable passing it `sign` (+1: along its run, −1: against it), `width`/2
    either side of its axis point `way` (W2 spec §4: straight across the clip's width; 0 for a bare port)."""
    from aicad.cables.path import Way

    d = tuple(sign * c for c in way.direction)
    half = width / 2
    return (Way(tuple(p - half * c for p, c in zip(way.point, d)), d),
            Way(tuple(p + half * c for p, c in zip(way.point, d)), d))


def plan_of(cable, ways: dict, brackets: dict, slots: dict | None = None) -> CablePlan:
    """`cable`'s plan from its stops' frames as built (`ways`: id(port) -> Way, its origin and n; a clamp's offset to
    the cable's slot) and its chains' brackets (`brackets`: id(chain) -> (the fixed bracket's Way, the moving one's),
    each its n). A chain's external clamp is a clip in `signs` (`route`'s order)."""
    from aicad.cables.path import Way

    top, spec = cable.owner, cable.spec
    enter, prev = {}, ways[id(cable.ends[0])].point
    for item in cable.via:
        if isinstance(item, Port) or _is_clip(item):
            prev = ways[id(stop_port(item))].point
            continue
        fixed, moving = brackets[id(item)]
        enter[id(item)] = "fixed" if math.dist(prev, fixed.point) <= math.dist(prev, moving.point) else "moving"
        prev = (moving if enter[id(item)] == "fixed" else fixed).point
    # the waypoints in order: (kind, the Way the cable passes it along, the ids of the motions that move it)
    seq = [("end", ways[id(cable.ends[0])], motions_of(port_origin(cable.ends[0]).owner, top)[0])]
    for item, _ in route(cable, enter):
        if isinstance(item, Port):  # a clip, or a chain's external clamp
            seq.append(("clip", ways[id(item)], motions_of(port_origin(item).owner, top)[0]))
            continue
        if _is_clip(item):  # W2: a catalogue clip, its way at its axis; passed straight across its width
            seq.append(("held", ways[id(stop_port(item))], motions_of(item, top)[0], item.width, item))
            continue
        fixed, moving = brackets[id(item)]
        rigid, rolled = motions_of(item, top)
        if enter[id(item)] == "fixed":
            seq += [("in", Way(fixed.point, tuple(-c for c in fixed.direction)), rigid), ("out", moving, rigid | rolled)]
        else:
            seq += [("in", Way(moving.point, tuple(-c for c in moving.direction)), rigid | rolled), ("out", fixed, rigid)]
    arrive = end_sense(cable)
    last = ways[id(cable.ends[1])]
    seq.append(("end", Way(last.point, tuple(arrive * c for c in last.direction)),
                motions_of(port_origin(cable.ends[1]).owner, top)[0]))
    span_of, radii, motions, rhos = {}, [], [], []
    for i in range(len(seq) - 1):
        if seq[i][0] == "in" and seq[i + 1][0] == "out":
            continue  # inside the chain
        span_of[i] = len(radii)
        moved = seq[i][2] != seq[i + 1][2]
        shared = shared_bundle(seq[i], seq[i + 1])
        if shared is None:
            radii.append((free_radius((spec.k_moving if moved else spec.k_fixed).value, spec.od.value), moved))
            rhos.append(spec.od.value / 2)
        else:  # W2 spec §5: a span two clips the same cables share is laid, swept and cleared as their bundle
            bundle, members = shared
            radii.append((max(free_radius((c.spec.k_moving if moved else c.spec.k_fixed).value, c.spec.od.value,
                                          bundle) for c in members), moved))
            rhos.append(bundle / 2)
        motions.append((seq[i][2], seq[i + 1][2]))
    signs = []
    for i, (kind, way, *rest) in enumerate(seq):
        if kind not in ("clip", "held"):
            continue
        before, after = seq[i - 1][1], seq[i + 1][1]
        if seq[i - 1][0] in ("clip", "held"):  # the clip before it, as it is passed (a held one left at its exit)
            w0 = seq[i - 1][3] / 2 if seq[i - 1][0] == "held" else 0.0
            before = held_ways(before, signs[-1], 2 * w0)[1]
        r_in, r_out = radii[span_of[i - 1]][0], radii[span_of[i]][0]
        width = rest[1] if kind == "held" else 0.0
        # W2: the clip after it read either way it may be passed (the less turning), not as its n alone
        nxt = seq[i + 1]
        afters = ([held_ways(nxt[1], s, nxt[3] if nxt[0] == "held" else 0.0)[0] for s in (1, -1)]
                  if nxt[0] in ("clip", "held") else [after])

        def turned(sign):
            entry, leave = held_ways(way, sign, width)
            return _turns(before, entry, r_in) + min(_turns(leave, a, r_out) for a in afters)

        signs.append(min((1, -1), key=turned))
    return CablePlan(tuple(signs), enter, dict(slots or {id(c): 0.0 for c in cable.chains}), tuple(radii), tuple(motions),
                arrive, tuple(rhos))

"""`wiring_ok(self)` (W5 spec §4, Decision 3): a machine's wiring held pin by pin, one declaration per rule per subject
(a cable, a net, or the machine), each measured from the root's landings (`aicad.electrics.landing`) and nets
(`aicad.electrics.nets`), landed and joined once per check run (`landing.landings_for`, `nets.nets_for`, read by the
declaration and the measures alike):

- `landed`, per cable: every core lands at both ends, or is a spare (cut back) or a cord's unmodelled neutral; the
  landing's refusal fails here (`bad-wiring`, naming the `wiring=` that lands it, or a converter where its ends carry
  different signals); every needed pin the cable leaves open (`Landing.open`) has a core from some cable at its port
  (`Landings.at`: the inlet's N, open on `w_in`, would be covered by another cable there), else it fails (offering
  `open_ok=True` only on a signal pin: a rail is never left open by choice), but for an `N` on a mains port, W4's single
  line (`NEUTRAL_RULE`: said, not failed; an ac load's optional N left open, a contactor coil's A2, is said the same
  way); a pin holding more conductors than its socket's pole takes (`Socket.per_pole`; a bridge is a link wire, pin to
  pin: its first pin holds the core and a link) fails, unless two of one section fit one twin ferrule (the socket takes
  ferrules and its `ferrule_max` and `wire` hold both: said; a socket giving neither has the fit not read, said and
  listed on `rated`), naming a twin ferrule or a bigger block. Each pin's conductors are said on the first cable (in
  tree order) that lands there.
- `cores`, per cable: the cores its landing needs (`Landing.needs`) against the cores it has: short pairs fail "N
  cores needed, the cable has M", naming a catalogue cable with more cores, or (for signal pins) `open_ok=True` on a
  pin its sheet lets stay unconnected.
- `polarity`, per net of two or more pins (or an opto's `in+` alone): no `+` with a `-`: "a short" where one part's
  own + and - meet, else "reversed" (a load's - on its supply's +; a motor's: "the motor turns backwards"); mains
  roles only with their own (`L` with `L` or a contact, `N` likewise, `PE` only with `PE`); no mains on a DC, signal
  or coil net; no two outputs; no output on a rail; an output of one named signal on an input of another fails ("step
  onto dir: swap cores 1 and 2 of x_step"; a PWM output on an analog input is `levels`' converter); an opto's `in+` on
  a `-`, or its `in-` driven by an output (but common anode: its `in+` on a `+`), fails "the opto is reversed: its LED
  never conducts", and an `in+` no output drives is open unless `open_ok`; no coil on a rail; no port's two phase
  ends on one net; per stepper winding (a motor lead's `X+`, on the net of its `X+`): both ends on one driver phase,
  else "the motor will not turn"; and per motor, on its `A+`'s net, its direction by parity (winding A reversed, B
  reversed, A and B swapped: each turns it the other way, two cancel): odd passes with the warning
  `winding-reversed`, once a motor.
- `levels`, per signal net with an input and what drives it, an output or a supply rail wired straight on (held to the
  input's window at the rail's volts; onto an `in` with no published level it fails, a rail over it destroys it): a PWM
  output on an analog input (or the reverse; each port's `Power.form`, as `electrics_ok`'s wired rule reads it) fails
  naming a converter; the output's high volts inside an `in`'s window; at an opto input (`in+`, its `OptoLevel`), its
  rated volts passes; over it fails, naming the series resistor its source gives for those volts first ("1k at 12V"),
  else `(V - V_rated) / i_typ`; under its high window (the DM556T's "4-5V when PUL-HIGH") fails; inside it, or under its
  rated volts with no window, its current is estimated from its typical current (`i_typ * (V - 1.2V) / (V_rated -
  1.2V)`; `i_max`, its best case, where no typical is published): under `i_min` fails, else passes said as estimated
  (listed on `rated`). Where either figure is unpublished (a derived pin, a level its maker gives none) the net passes
  "not read" and goes on `rated`'s list, never silently.
- `reference`, per net with a single-ended input (`in`) and an output: the input's part's `-` (its port's own, else its
  part's common, unless the port is isolated or `common=False`) and the output's part's `-` on one net (a return core,
  or a common `-` through the supplies), else "no return: the signal floats". Opto inputs are exempt (their `in-` is the
  return).
- `firmware`, once: every controller pin (on a `Board`) a core lands on, with its firmware name; a landed board signal
  pin with none is listed as a gap, passing. Read, as `rated` is, below the machine asked for only.
- `rated`, once: the derived pins on cabled ports (aicad's assumption from the port's `Power`), the nets whose level
  was not read, the opto currents only estimated and the twin ferrules not read. Listed and passing by default;
  `rated="all"` fails while any remains. These live here, not on `electrics_ok`'s `rated`: they are read from the
  landings and nets, which `electrics_ok` never reads (Decision 3).

Each result's record (`CheckResult.inputs`) carries its subject's pins, cores and nets as text: a cable's `core N`
inputs ("core 1 BK: board.x_step.S > drv_x.control.PUL+ (matched, 2 signal)") and `net N` inputs, a net's `node N`
inputs ("board.x_step.S: out step 5V") and its `cores`, for the outputs to read.

Pure Python: never imports OCP or `aicad.kernel`.

    yield from wiring_ok(self)"""
import re
from dataclasses import dataclass
from functools import cached_property

from aicad.checks import FAIL, PASS, Declaration, Input, Measured, declares, short_name
from aicad.core.graph import ModelError
from aicad.core.part import Assembly
from aicad.core.pins import _kind, joins_common, takes
from aicad.core.units import Quantity, value_text
from aicad.errors import caller_source
from aicad.traits import has
from aicad.electrics.circuits import circuits
from aicad.electrics.landing import NEUTRAL_RULE, RAILS
from aicad.electrics.nets import node_label, port_label
from aicad.core.graph import is_below as _below
from aicad.core.graph import root_of as _root

RULES = ("landed", "cores", "polarity", "levels", "reference", "firmware", "rated")
CABLE_RULES = ("landed", "cores")
NET_RULES = ("polarity", "levels", "reference")
LED_DROP = 1.2  # V: an opto's LED forward drop, the spec's (V - 1.2V) / R (W5 spec §4)
EPS = 1e-9
SIGNAL_ROLES = ("out", "in", "in+", "in-", "com", "no", "nc")
MAINS = ("L", "N", "PE")
REVERSED = "winding-reversed"


@dataclass(frozen=True, eq=False)
class WiringRule(Declaration):
    """One of `wiring_ok`'s rules (`RULES`) for `subject`: a `Cable` (`landed`, `cores`), a net's name (`polarity`,
    `levels`, `reference`: its source pin's label below the root, `board.x_step.S`) or `machine` (`firmware`, `rated`).
    `rated` "list" or "all". `reads`: the cables of the model declared outside `machine`'s tree (a landing depends on
    every cable below the root), so the check cache never stores a result they could change."""

    measured_by = Measured("aicad.electrics.kernel.wiring_measured:run_wiring")

    machine: object = None
    rule: str = ""
    subject: object = None
    rated: str = "list"
    reads: tuple = ()

    def default_name(self) -> str:
        return f"wiring_ok({self.rule}, {subject_text(self.machine, self.subject)})"


def subject_text(machine, subject) -> str:
    if subject is None or subject is machine:
        return short_name(machine)
    if isinstance(subject, str):
        return subject
    return short_name(subject)


def subjects(machine, nets) -> list:
    """`(rule, subject)` in `RULES` order: `landed` and `cores` each cable below `machine` its landing pins (not
    unpinned at both ends), `polarity` each net of two or more pins with one below `machine`, `levels` each such net
    with an output and an input, `reference` each with an output and a single-ended input, `firmware` the machine
    where a core lands on a board's pin, `rated` the machine."""
    landings = nets.landings
    cables = [ld.cable for ld in landings if _below(ld.cable, machine) and (ld.how != "unpinned" or ld.refusal)]
    # a net of two or more pins, or an opto's in+ alone (landed, no output on it: open)
    mine = [n for n in nets if (len(n.real) >= 2 or n.with_role("in+")) and _touches(n.nodes, machine)]
    out = []
    for rule in RULES:
        if rule in CABLE_RULES:
            out += [(rule, c) for c in cables]
        elif rule == "polarity":
            out += [(rule, n.name) for n in mine]
        elif rule == "levels":
            out += [(rule, n.name) for n in mine if _driven(n)]
        elif rule == "reference":
            out += [(rule, n.name) for n in mine if n.with_role("out") and n.with_role("in")]
        elif rule == "firmware":
            if _board_pins(nets, machine):
                out.append((rule, machine))
        else:
            out.append((rule, machine))
    return out


def _touches(keys, machine) -> bool:
    """Whether any of the pins `keys` (`(port, pin name)`) is on a part below `machine`."""
    return any(_below(getattr(k[0], "owner", None), machine) for k in keys)


@declares(many=True)
def wiring_ok(machine, *, rated="list") -> tuple:
    """The machine's wiring to the pin (see the module): one declaration per rule per subject. `rated` "list" (the
    pins and levels nobody published listed, passing) or "all" (failing while any remains). Yield them from the
    machine's own checks(): `yield from wiring_ok(self)`."""
    from aicad.cables.cable import model_cables
    from aicad.electrics.nets import nets_for

    source = caller_source()
    if not isinstance(machine, Assembly):
        raise ModelError(f"wiring_ok takes the machine whose wiring it checks, wiring_ok(self) in its checks(), got "
                         f"{value_text(machine)}", code="bad-check-args", source=source)
    if rated not in ("list", "all"):
        raise ModelError(f"wiring_ok rated is \"list\" (the pins and levels nobody published listed, passing) or "
                         f"\"all\" (failing while any remains), got {value_text(rated)}", code="bad-check-args",
                         source=source)
    found = nets_for(_root(machine))  # one object a run: the measures read it too
    if not any(_below(ld.cable, machine) and ld.cores for ld in found.landings):
        raise ModelError(f"wiring_ok: no cable below {machine.path} lands on a pin: give its parts' ports pins= (or "
                         f"power=, which derives them) and join them with Cables", code="bad-check-args",
                         source=source)
    reads = tuple(c for c in model_cables(machine) if not _below(c, machine))
    return tuple(WiringRule(machine, rule, subject, rated, reads, source=source)
                 for rule, subject in subjects(machine, found))


# ---- measuring ------------------------------------------------------------------------------------------------------

def _plabel(key) -> str:
    return node_label(key)


def _q(v) -> str:
    return value_text(v) if v is not None else "unpublished"


def _volts(q) -> str:
    return f"{q.value:g}V"


def _amps(q) -> str:
    return f"{q.value * 1000:g}mA"


def _end_text(terms) -> str:
    return "/".join(_plabel(t.key) for t in terms) or "-"


def _core_inputs(ld, nets) -> list:
    out = []
    for c in ld.cores:
        what = c.how if c.spare else f"{c.how}, {c.rule}"
        body = "spare: cut back and insulated at both ends" if c.spare else f"{_end_text(c.a)} > {_end_text(c.b)}"
        out.append(Input(f"core {c.number}" + (f" {c.color}" if c.color else ""), f"{body} ({what})", "derived",
                         f"the landing of {short_name(ld.cable)} ({ld.how})"))
    seen = []
    for c in ld.cores:
        for t in (*c.a, *c.b):
            n = nets.of(t.key)
            if n is not None and n not in seen:
                seen.append(n)
    for i, n in enumerate(seen):
        out.append(Input(f"net {i + 1}", f"{n.name}: {', '.join(_plabel(k) for k in n.nodes)}", "derived",
                         "the nets (aicad.electrics.nets)"))
    return out


def _pin_text(pin) -> str:
    parts = [pin.role] + ([pin.net] if pin.net else [])
    if pin.role == "out" and pin.level is not None:
        parts.append(_volts(pin.level))
    elif pin.role == "in" and pin.level is not None:
        parts.append(f"{pin.level[0].value:g} to {_volts(pin.level[1])}")
    elif pin.role == "in+" and pin.level is not None:
        v, (lo, hi) = pin.level
        low, typical = getattr(pin.level, "low", None), getattr(pin.level, "typical", None)
        parts.append((f"{low.value:g} to {_volts(v)} high" if low is not None else _volts(v))
                     + f", {_amps(lo)} to {_amps(hi)}" + (f" (typical {_amps(typical)})" if typical is not None else ""))
    if pin.firmware:
        parts.append(f"firmware {pin.firmware}")
    if pin.derived:
        parts.append("derived (assumed)")
    return " ".join(parts)


def _net_inputs(net) -> list:
    out = [Input(f"node {i + 1}", f"{_plabel(k)}: {_pin_text(net.pins[k])}"
                 + ("" if k in net.real else " (a junction's pin)"), "derived",
                 net.pins[k].source or "the port's pins") for i, k in enumerate(net.nodes)]
    if net.cores:
        out.append(Input("cores", "; ".join(f"{short_name(ld.cable)} core {c.number}" for ld, c in net.cores),
                         "derived", "the landings (aicad.electrics.landing)"))
    return out


def _is_board(port) -> bool:
    """Whether `port` is a controller board's: its owner's spec a catalogue row of kind "board" (the cnc kit's)."""
    return getattr(getattr(getattr(port, "owner", None), "spec", None), "kind", None) == "board"


def _board_pins(nets, machine) -> list:
    """`[(key, Pin)]` of every board pin below `machine` a core lands on, once each, in order."""
    out, seen = [], set()
    for ld in nets.landings:
        for c in ld.cores:
            if c.spare:
                continue
            for t in (*c.a, *c.b):
                if t.key not in seen and _is_board(t.port) and _touches((t.key,), machine) \
                        and t.pin.name in {p.name for p in _pins(t.port)}:
                    seen.add(t.key)
                    out.append((t.key, t.pin))
    return out


def _pins(port) -> tuple:
    from aicad.core.pins import pins_of

    return pins_of(port)


class Analysis:
    """What every rule of one run reads, found once per `Nets` (`analysis(nets)`): each pin's conductors over every
    cable, the first cable to land there, which open pins no cable covers, the nets' level verdicts."""

    def __init__(self, nets):
        self.nets = nets
        lands = nets.landings
        self.count: dict = {}  # key -> conductors (cores, a bridge's link wires)
        self.first: dict = {}  # key -> the first landing on it
        self.sections: dict = {}  # key -> [mm2 or None]
        for ld in lands:
            for c in ld.cores:
                if c.spare:
                    continue
                for end in (0, 1):
                    terms = c.at(end)
                    for i, t in enumerate(terms):
                        if t.pin.name not in {q.name for q in _pins(t.port)}:
                            continue  # a junction's pin: one core of each cable mates there
                        n = 1 + sum(t is a for a, _ in c.links(end))
                        self.count[t.key] = self.count.get(t.key, 0) + n
                        self.first.setdefault(t.key, ld)
                        mm2 = None if ld.cable.spec.mm2 is None else ld.cable.spec.mm2.value
                        self.sections.setdefault(t.key, []).extend([mm2] * n)
        self.levels: dict = {}  # net name -> [(status, text, unrated note or None)]
        # what could not be read, each `(the pins it is of, (what, its fix))`: `unrated` lists those below a machine
        self.unrated: list = []
        self.estimated: list = []
        for net in nets:
            if _driven(net):
                self.levels[net.name] = _levels(net, self)
        self.twins = {key: _twin_ferrule(key, self) for key, n in self.count.items() if n == 2}

    @cached_property
    def circuits(self):
        """The root's circuits (`aicad.electrics.circuits`), walked only where a net's rail volts need them."""
        return circuits(self.nets.landings.root)

    def covered(self, port, pin) -> bool:
        """Whether a core of any cable lands on `pin` of `port` (a rail role: on any pin of its role there)."""
        lands = self.nets.landings
        if pin.role in RAILS:
            return any(lands.at((port, p.name)) for p in _pins(port) if p.role == pin.role)
        return bool(lands.at((port, pin.name)))


def analysis(nets) -> Analysis:
    """`nets`' `Analysis`, made once (kept by the `Nets` object itself)."""
    found = getattr(nets, "_wiring_analysis", None)
    if found is None:
        found = Analysis(nets)
        nets._wiring_analysis = found
    return found


def measure(decl, nets) -> tuple:
    """`(status, message, code, inputs)` of `decl` (a `WiringRule`) on the root's `nets`."""
    return MEASURES[decl.rule](decl, nets, analysis(nets))


# ---- landed -----------------------------------------------------------------------------------------------------

def _socket(port):
    from aicad.electrics.device_sockets import Socket

    hw = getattr(port, "hardware", None)
    return hw if isinstance(hw, Socket) else None


@dataclass(frozen=True)
class TwinFerrule:
    """Two conductors in one twin ferrule on a pin whose socket takes one a pole (`_twin_ferrule`): their `sections`
    (mm², None unpublished), `problem` why they don't go in one (None: they do), `unread` `(why its fit is not read,
    its fix)` or None."""

    sections: tuple
    problem: str | None = None
    unread: tuple | None = None

    @property
    def text(self) -> str:
        return f"{' + '.join('?' if s is None else f'{s:g}' for s in self.sections)}mm²"


def _twin_ferrule(key, an) -> TwinFerrule | None:
    """The twin ferrule pin `key`'s two conductors take, None where its socket takes both apart, or no ferrule, or is
    not modelled. A twin ferrule is made for two conductors of one section (`TWIN_FERRULES`), and the strip's
    `ferrule_max` and `wire` hold both together."""
    sock = _socket(key[0])
    if sock is None or sock.per_pole != 1 or "ferrule" not in sock.takes:
        return None
    secs = tuple(an.sections[key])
    if None in secs:
        return TwinFerrule(secs, unread=("a core's section is unpublished", "CableSpec(..., mm2=) from its maker"))
    if abs(secs[0] - secs[1]) > EPS:
        return TwinFerrule(secs, f"a twin ferrule is made for two conductors of one section, not "
                                 f"{secs[0]:g} and {secs[1]:g}mm²: cables of one section")
    total = sum(secs)
    over = [f"its {what} {most:g}mm²" for what, most in (("ferrule_max", sock.ferrule_max), (
        "wire range to", None if sock.wire is None else sock.wire[1])) if most is not None and total > most + EPS]
    if over:
        return TwinFerrule(secs, f"a twin ferrule of {total:g}mm² is over {' and '.join(over)}: a block with more "
                                 f"conductors a pole")
    if sock.ferrule_max is None and sock.wire is None:  # nothing to hold the twin against
        return TwinFerrule(secs, unread=(f"{sock.name} gives no ferrule_max or wire range",
                                         f"Socket(..., ferrule_max=, wire=) from {sock.name}'s maker"))
    return TwinFerrule(secs)


def _conductors_unread(key, an) -> tuple | None:
    """`(what, its fix)` where the conductors on pin `key` could not be held to its terminal, else None."""
    n, twin = an.count[key], an.twins.get(key)
    if n >= 2 and _socket(key[0]) is None:
        return (f"{_plabel(key)}: {n} conductors on one pin, its port's hardware no Socket, so what it takes is not "
                f"read", "the port's hardware=, a Socket with its per_pole")
    if twin is None or twin.unread is None:
        return None
    return (f"{_plabel(key)}: 2 conductors in one twin ferrule, and {twin.unread[0]}: the strip's twin-ferrule fit "
            f"not read"), twin.unread[1]


def _conductors(key, an) -> tuple:
    """`(problem or None, note or None)` for the conductors on pin `key` against its socket."""
    sock, n, label = _socket(key[0]), an.count.get(key, 0), _plabel(key)
    if sock is None or n <= sock.per_pole:
        return None, None
    takes = f"{sock.name} takes {sock.per_pole} conductor{'' if sock.per_pole == 1 else 's'} a pole"
    twin = an.twins.get(key)
    if twin is None:
        return (f"{label} holds {n} conductors, and {takes}"
                f"{' (a twin ferrule holds two)' if 'ferrule' in sock.takes and sock.per_pole == 1 else ''}: a "
                f"terminal block with more poles bridged (a distribution block), so each conductor has its own "
                f"clamp"), None
    if twin.problem is not None:
        return (f"{label} holds 2 conductors, and {takes}; {twin.problem}, or split them over a bridged second "
                f"terminal"), None
    if twin.unread is not None:
        return None, f"{label} holds 2 conductors ({takes}): a twin ferrule ({twin.text}; its fit not read: " \
                     f"{twin.unread[0]})"
    return None, f"{label} holds 2 conductors ({takes}): crimp them in one twin ferrule ({twin.text})"


def pin_conductors(key, an) -> tuple:
    """`(problem or None, note or None)`: what the landed rule says of the conductors on pin `key` (a `(port, pin
    name)` node) against its port's socket, read by `wiring.md` (`aicad.electrics.wiring_tables`)."""
    return _conductors(key, an)


def _is_mains_neutral(port, pin) -> bool:
    power = getattr(port, "power", None)
    return pin.role == "N" and power is not None and getattr(power, "ac", False)


def _landed(decl, nets, an):
    ld = nets.landings.of(decl.subject)
    name = short_name(decl.subject)
    inputs = _core_inputs(ld, nets) if ld is not None else []
    if ld is None:
        return FAIL, f"{name}: not below the root's cables: aicad can't land it", None, inputs
    if ld.refusal is not None:
        return FAIL, ld.refusal, "bad-wiring", inputs
    problems, notes = [], []
    for c in ld.cores:
        if c.spare or c.how == "unmodelled":
            continue
        ends = [bool(c.a), bool(c.b)]
        if all(ends):
            continue
        at, off = (0, 1) if ends[0] else (1, 0)
        landed_on = _end_text(c.at(at))
        other = port_label(ld.ends[off])
        if c.how == "declared":
            notes.append(f"core {c.number} lands on {landed_on} only, its other end not landed (declared None)")
        else:
            problems.append(f"core {c.number} lands on {landed_on}, but its other end at {other} lands nowhere (the "
                            f"port has no pins and no power=): give that port pins=, or declare the core's end None "
                            f"by wiring=")
    short = {t.key for a, b, _ in ld.short for t in (*a, *b)}
    for end, t in ld.open:
        if t.key in short:
            continue  # no core left for its pair: the cores rule's
        if an.covered(t.port, t.pin):
            notes.append(f"{_plabel(t.key)} lands on another cable at {port_label(t.port)}")
            continue
        if any(o is not ld and any(tt.key == t.key for _, tt in o.open) for o in _before(nets, ld)):
            continue  # said on the first cable that leaves it open
        if _is_mains_neutral(t.port, t.pin):
            notes.append(f"{_plabel(t.key)}: {NEUTRAL_RULE}")
            continue
        may = (f", or, where its part's sheet says it may stay unconnected, Pin(\"{t.pin.name}\", ..., open_ok=True, "
               f"source=...)") if t.pin.role in SIGNAL_ROLES else ""  # a rail is never left open by choice
        problems.append(f"{_plabel(t.key)} ({t.pin.role}{' ' + t.pin.net if t.pin.net else ''}) is needed and no "
                        f"core of any cable at {port_label(t.port)} lands on it: a core to it (a cable with one more "
                        f"core, or wiring=){may}")
    for c in ld.cores:
        if c.spare:
            continue
        for t in (*c.a, *c.b):
            if an.first.get(t.key) is not ld:
                continue
            problem, note = _conductors(t.key, an)
            if problem and problem not in problems:
                problems.append(problem)
            if note and note not in notes:
                notes.append(note)
    landed = len(ld.landed)
    spares = len(ld.spares)
    neutral = [t for _, t in ld.optional_open if _is_mains_neutral(t.port, t.pin)]  # an ac load's N (a coil's A2)
    rest = [t for _, t in ld.optional_open if not _is_mains_neutral(t.port, t.pin)]
    if rest:
        notes.append("left open, optional: " + ", ".join(_plabel(t.key) for t in rest))
    notes += [f"{_plabel(t.key)}: {NEUTRAL_RULE}" for t in neutral]
    said = f"; {'; '.join(notes)}" if notes else ""
    if problems:
        return FAIL, f"{name}: " + "; ".join(problems) + said, None, inputs
    unmod = f", {len(ld.unmodelled)} unmodelled (a cord's neutral)" if ld.unmodelled else ""
    return PASS, (f"{name}: {landed} core{'' if landed == 1 else 's'} landed at both ends ({ld.how}), {spares} "
                  f"spare{'' if spares == 1 else 's'}{unmod}{said}"), None, inputs


def _before(nets, ld) -> list:
    out = []
    for o in nets.landings:
        if o is ld:
            return out
        out.append(o)
    return out


# ---- cores ------------------------------------------------------------------------------------------------------

def _usable(ld) -> int:
    from aicad.electrics.landing import earth_core

    spec = ld.cable.spec
    pe = getattr(ld.cable, "pe", None)
    return spec.cores - (1 if earth_core(spec) is not None and not pe else 0)


def bigger_cable(spec, needs: int) -> str | None:
    """The catalogue cable nearest `spec` (its flex rating, then its section, then the least od) with `needs` loaded
    cores or more, by name, or None."""
    from aicad.cables.catalogue import CABLES

    mm2 = None if spec.mm2 is None else spec.mm2.value
    found = [c for c in CABLES.values() if c.loaded_cores() >= needs and c.stock is None and not c.pins
             and c.name != spec.name]
    if not found:
        return None

    def key(c):
        sec = None if c.mm2 is None else c.mm2.value
        return (c.flex_rated != spec.flex_rated, sec is None or (mm2 is not None and sec < mm2 - EPS),
                abs((sec or 0) - (mm2 or 0)), c.od.value, c.name)

    return min(found, key=key).name


def _cores(decl, nets, an):
    ld = nets.landings.of(decl.subject)
    name = short_name(decl.subject)
    inputs = _core_inputs(ld, nets) if ld is not None else []
    if ld is None:
        return FAIL, f"{name}: not below the root's cables", None, inputs
    has = _usable(ld)
    spec = ld.cable.spec
    inputs.append(Input("needs", ld.needs, "derived", "the landing's needed pairs"))
    inputs.append(Input("has", has, "datasheet", spec.name))
    if ld.short:
        shorts = "; ".join(f"{_end_text(a)} > {_end_text(b)}" for a, b, _ in ld.short)
        other = bigger_cable(spec, ld.needs)
        use = f"a cable with {ld.needs} cores (the catalogue's {other})" if other else \
            f"a cable with {ld.needs} cores"
        signal = any(t.pin.role in SIGNAL_ROLES for a, b, _ in ld.short for t in (*a, *b))
        may = (", or, where a part's sheet says those pins may stay unconnected, Pin(..., open_ok=True, source=...) "
               "on its signal pins") if signal else ""  # a rail is never left open by choice
        return FAIL, (f"{name}: {ld.needs} cores needed, the cable has {has} ({spec.name}): no core left for "
                      f"{shorts}: {use}{may}"), None, inputs
    used = len(ld.landed) + len(ld.unmodelled)
    return PASS, (f"{name}: {ld.needs} core{'' if ld.needs == 1 else 's'} needed, {used} of its {spec.cores} "
                  f"used ({spec.name})"), None, inputs


# ---- polarity ---------------------------------------------------------------------------------------------------

def _names(net, keys) -> str:
    return ", ".join(_plabel(k) for k in keys)


def _phase_end(pin) -> tuple:
    return pin.net[0], pin.net[1]  # ("A", "+")


def _coil_kind(port) -> str | None:
    power = getattr(port, "power", None)
    return None if power is None else _kind(power)


def _is_source(port) -> bool:
    power = getattr(port, "power", None)
    return power is not None and power.role == "out"


def _is_motor(port) -> bool:
    """Whether `port` is a DC motor's terminals (a part with the trait "dc-motor", a spindle's lead; a motor lead's +/-
    pair): reversed, it turns backwards."""
    return has(getattr(port, "owner", None), "dc-motor") or _coil_kind(port) == "lead"


def _rails_crossed(net, plus, minus) -> str:
    """A `+` and a `-` on one net: "a short" where one part's own + and - meet there, else "reversed": the pins whose
    role is not the source's (a load's + on a supply's -), naming a motor's turning backwards."""
    p = net.pins
    owners = {id(getattr(k[0], "owner", None)) for k in plus} & {id(getattr(k[0], "owner", None)) for k in minus}
    if owners:
        return (f"a short: + ({_names(net, plus)}) and - ({_names(net, minus)}) on one net: land each + on a + and "
                f"each - on a - (swap the cores at one end)")
    sources = [k for k in plus + minus if _is_source(k[0])]
    roles = {p[k].role for k in sources}
    if len(roles) == 1:
        role = next(iter(roles))
        wrong = [k for k in plus + minus if p[k].role != role]
        on = sources
        said = ", ".join(f"{_plabel(k)} ({p[k].role})" for k in wrong)
        head = f"reversed: {said} on {_plabel(on[0])} ({role})"
    else:
        wrong = plus
        head = f"reversed: + ({_names(net, plus)}) on - ({_names(net, minus)})"
    if any(_is_motor(k[0]) for k in wrong):
        return f"{head}: the motor turns backwards: land its + on the + and its - on the - (swap its cores at one end)"
    return f"{head}: land each + on a + and each - on a - (swap the cores at one end)"


def _swap_cores(nets, net, o, partner) -> str | None:
    """"swap cores N and M of <cable>" for an output `o` on `net` whose own signal's input is on `partner`'s net: the
    first cable with a core on each, else None."""
    other = nets.of(partner)
    if other is None:
        return None
    for ld, c in net.cores:
        mate = next((c2 for ld2, c2 in other.cores if ld2 is ld and c2 is not c), None)
        if mate is not None:
            return f"swap cores {c.number} and {mate.number} of {short_name(ld.cable)}"
    return None


def _signals_crossed(nets, net) -> list:
    """Each output with a named signal on an input of another named signal (step onto dir), naming the swap (the
    cores to swap where one cable carries both), or, where the input's port takes no input of the output's signal,
    a converter between them (a PWM output on a 0-10V input: `levels` names the converter by the ports' forms)."""
    p = net.pins
    out = []
    for o in net.with_role("out"):
        for i in net.with_role("in", "in+"):
            so, si = p[o].net, p[i].net
            if so is None or si is None or so == si:
                continue
            # the input of `so` on i's port: where the output should land
            mine = next((q for q in _pins(i[0]) if q.role in ("in", "in+") and q.net == so), None)
            if mine is None and _crossed_forms(o, i) is not None:
                continue  # a PWM output on an analog input: levels names the converter
            swap = None if mine is None else _swap_cores(nets, net, o, (i[0], mine.name))
            fix = swap or (f"land it on {port_label(i[0])}'s {mine.name}" if mine is not None else
                           f"land it on an input of {so}, or a converter between them")
            out.append(f"{so} onto {si}: {_plabel(o)} ({so}) lands on {_plabel(i)} ({si}): {fix}")
    return out


def _opto(nets, net) -> list:
    """An opto input wired backwards (its `in+` on a `-`, its `in-` driven by an output, but common anode: its `in+`
    on a `+`), or its `in+` landed where no output drives it (open, unless `open_ok`)."""
    p = net.pins
    out = []
    minus, outs, plus = net.with_role("-"), net.with_role("out"), net.with_role("+")
    switched = net.with_role("com", "no", "nc")
    for k in net.with_role("in+"):
        cathode = next((q for q in _pins(k[0]) if q.role == "in-" and q.net == p[k].net), None)
        swap = f"swap {p[k].name} and {cathode.name}" if cathode is not None else "swap in+ and in-"
        if minus:
            more = ", ..." if len(minus) > 1 else ""
            out.append(f"{_plabel(k)} (in+ {p[k].net}) on a - ({_names(net, minus[:1])}{more}): the opto is reversed: "
                       f"its LED never conducts: {swap}")
        elif not outs and not plus and not switched and not p[k].open_ok:
            out.append(f"{_plabel(k)} (in+ {p[k].net}) has no output on its net: the opto is open, never lit: land it "
                       f"on its signal's output, or, where its sheet lets it stay unconnected, Pin(\"{p[k].name}\", "
                       f"..., open_ok=True, source=...)")
    for k in net.with_role("in-"):
        if not outs:
            continue
        anode = next((q for q in _pins(k[0]) if q.role == "in+" and q.net == p[k].net), None)
        there = None if anode is None else nets.of((k[0], anode.name))
        if there is not None and there.with_role("+"):
            continue  # common anode: its in+ on a +, its in- sunk by the output
        swap = f"swap {anode.name} and {p[k].name}" if anode is not None else "swap in+ and in-"
        out.append(f"{_plabel(k)} (in- {p[k].net}) driven by {_names(net, outs)}: the opto is reversed: its LED never "
                   f"conducts: {swap} (or, common anode, its in+ on the output's + rail)")
    return out


def _winding(nets, port, letter) -> tuple | None:
    """A motor lead's winding `letter` (its `X+` and `X-` pins) on its driver: None where it lands on no driver's
    motor output at both ends; ("short", plus, minus) both ends on one net; else ("ok", plus pin, minus pin, driver
    key of X+, driver key of X-, driver end of X+, driver end of X-)."""
    pins = _pins(port)
    plus = next((q for q in pins if q.role == "coil" and q.net == f"{letter}+"), None)
    minus = next((q for q in pins if q.role == "coil" and q.net == f"{letter}-"), None)
    if plus is None or minus is None:
        return None
    n1, n2 = nets.of((port, plus.name)), nets.of((port, minus.name))
    if n1 is None or n2 is None:
        return None
    d1 = [q for q in n1.with_role("coil") if _coil_kind(q[0]) == "motor"]
    d2 = [q for q in n2.with_role("coil") if _coil_kind(q[0]) == "motor"]
    if not d1 or not d2:
        return None
    if n1 is n2:
        return "short", plus, minus
    return "ok", plus, minus, d1[0], d2[0], n1.pins[d1[0]].net, n2.pins[d2[0]].net


def _windings(nets, net) -> tuple:
    """`(problems, notes, code)` of each stepper winding on `net` (a motor lead's `X+` here), and, on the net of the
    lead's `A+`, which way the motor turns: by parity, winding A reversed, B reversed and A and B swapped each turn
    it the other way (two of them cancel), warned once a motor (`winding-reversed`)."""
    p = net.pins
    problems, notes, code = [], [], None
    for k in net.with_role("coil"):  # each motor winding, on the net of its + end
        if _coil_kind(k[0]) != "lead" or p[k].net[1] != "+":
            continue
        letter = p[k].net[0]
        w = _winding(nets, k[0], letter)
        if w is None:
            continue
        winding = f"{port_label(k[0])}'s winding {letter} ({w[1].name} and {w[2].name})"
        if w[0] == "short":
            problems.append(f"{winding}: both ends on one net, the winding shorted: land them on its driver's "
                            f"{letter}+ and {letter}-")
            continue
        _, _, _, d1, d2, e1, e2 = w
        if e1[0] != e2[0]:
            problems.append(f"{winding} lands on {_plabel(d1)} and {_plabel(d2)}, two different driver phases: the "
                            f"motor will not turn: land the winding's two ends on one phase's + and - ({e1[0]}+ and "
                            f"{e1[0]}-, or {e2[0]}+ and {e2[0]}-), the other winding on the other phase")
            continue
        notes.append(f"{winding} on {_plabel(d1)} and {_plabel(d2)}" + (" (reversed)" if e1[1] == "-" else ""))
        if letter != "A":
            continue
        other = _winding(nets, k[0], "B")
        if other is None or other[0] != "ok" or other[5][0] != other[6][0] or other[5][0] == e1[0]:
            continue  # winding B not on one other phase: its own net says so
        flips = []
        if e1[1] == "-":
            flips.append(f"winding A reversed ({w[1].name} on {_plabel(d1)})")
        if other[5][1] == "-":
            flips.append(f"winding B reversed ({other[1].name} on {_plabel(other[3])})")
        if e1[0] != "A":
            flips.append(f"windings A and B swapped (A on the driver's phase {e1[0]})")
        if len(flips) % 2:
            code = REVERSED
            notes.append(f"{port_label(k[0])} turns the other way: swap {e1[0]}+ and {e1[0]}- or invert the axis in "
                         f"firmware ($3) ({'; '.join(flips)})")
        elif flips:
            notes.append(f"{port_label(k[0])} turns its usual way: {' and '.join(flips)} cancel")
    return problems, notes, code


def _polarity(decl, nets, an):
    net = nets.named(decl.subject)
    if net is None:
        return FAIL, f"net {decl.subject}: no longer in the wiring (re-record the model)", None, ()
    inputs = _net_inputs(net)
    p = net.pins
    roles = net.roles
    problems, notes, code = [], [], None
    plus, minus = net.with_role("+"), net.with_role("-")
    if plus and minus:
        problems.append(_rails_crossed(net, plus, minus))
    for role in MAINS:
        here = net.with_role(role)
        if not here:
            continue
        allowed = {role} | ({"com", "no", "nc"} if role != "PE" else set())
        stray = [k for k in net.real if p[k].role not in allowed and p[k].role != "unused"]
        if stray:
            problems.append(f"{role} ({_names(net, here)}) on one net with {_names(net, stray)} "
                            f"({', '.join(sorted({p[k].role for k in stray}))}): {role} lands only on {role}"
                            f"{' (or a switch contact in its line)' if role != 'PE' else ''}")
            break
    outs = net.with_role("out")
    if len(outs) > 1:
        problems.append(f"two outputs on one net ({_names(net, outs)}): each output drives an input, never another "
                        f"output")
    if outs and (plus or minus):
        problems.append(f"an output ({_names(net, outs)}) on a rail ({_names(net, plus + minus)}): an output lands on an "
                        f"input of its signal")
    problems += _signals_crossed(nets, net)
    problems += _opto(nets, net)
    coils = net.with_role("coil")
    rails = [k for k in net.real if p[k].role in RAILS]
    if coils and rails:
        problems.append(f"a motor winding's end ({_names(net, coils)}) on a rail ({_names(net, rails)}): a coil lands "
                        f"on a driver's motor output")
    by_port: dict = {}
    for k in coils:
        by_port.setdefault(id(k[0]), []).append(k)
    for ks in by_port.values():
        if len({p[k].net for k in ks}) > 1:
            problems.append(f"{_names(net, ks)}: two of {port_label(ks[0][0])}'s phase ends on one net, shorting them: "
                            f"land each on its own phase end")
    found, said, code = _windings(nets, net)
    problems += found
    notes += said
    said = f"; {'; '.join(notes)}" if notes else ""
    if problems:
        return FAIL, f"net {net.name}: " + "; ".join(problems) + said, None, inputs
    what = ", ".join(sorted(roles - {"unused"}))
    return PASS, f"net {net.name}: {len(net.real)} pins ({what}), polarity holds{said}", code, inputs


# ---- levels -----------------------------------------------------------------------------------------------------

_RESISTOR = re.compile(r"(\d+(?:\.\d+)?)\s*k\s*(?:Ω|ohm)?\s*(?:for|at)\s*\+?(\d+(?:\.\d+)?)\s*V", re.I)
INCOMPATIBLE = frozenset({("pwm", "analog"), ("analog", "pwm")})  # an output's form on an input's: a converter between


def _resistors(pin, volts: float | None = None) -> list:
    """The series resistors an opto's source gives (`["1k at 12V", "2k at 24V"]`), each once, the one for `volts`
    first; [] where it gives none."""
    found = list(dict.fromkeys((float(r), float(v)) for r, v in _RESISTOR.findall(pin.source or "")))
    if volts is not None:
        found.sort(key=lambda rv: abs(rv[1] - volts) > 1e-6)
    return [f"{r:g}k at {v:g}V" for r, v in found]


def _resistor_fix(pin, v, rated, typical, imin, imax) -> str:
    """The series resistor for an opto rated `rated` driven at `v`: its source's for `v` (the others after it), else
    (V - V_rated) / i_typ (or the middle of its range where no typical is published)."""
    said = _resistors(pin, v.value)
    match = [s for s in said if s.endswith(f" at {v.value:g}V")]
    if match:
        return f"add a series resistor: {', '.join(said)} (its source)"
    i = typical.value if typical is not None else (imin.value + imax.value) / 2
    basis = f"its typical {_amps(typical)}" if typical is not None else \
        f"the middle of its {_amps(imin)} to {_amps(imax)}"
    r = (v.value - rated.value) / i
    also = f"; its source gives {', '.join(said)}" if said else ""
    return (f"add a series resistor of about {r:.3g} ohm (({v.value:g} - {rated.value:g})V / {i * 1000:g}mA, "
            f"{basis}){also}, or an output at {_volts(rated)}")


def _form(port) -> str | None:
    power = getattr(port, "power", None)
    return None if power is None else getattr(power, "form", None)


def _crossed_forms(o, i) -> str | None:
    """A signal output on an input of a form it cannot drive (a PWM output on a 0-10V analog input: the wired rule's
    case, read from each port's Power.form), as text naming a converter, else None."""
    fo, fi = _form(o[0]), _form(i[0])
    if (fo, fi) not in INCOMPATIBLE:
        return None
    def a(word):
        return "an" if word[0] in "aeiou" else "a"

    what = "a PWM to 0-10V module" if fo == "pwm" else "an analog to PWM module"
    return (f"{_plabel(o)} to {_plabel(i)}: {a(fo)} {fo} output on {a(fi)} {fi} input: a converter between them "
            f"({what}: a part of your own with its ports' power= and pins=, each side on its own cable)")


def _opto_level(pair, v, pin, net, an) -> tuple:
    """`(status, text)` of an output at `v` on an opto input `pin` (its `OptoLevel`): at its rated volts passes; over
    it fails, naming the series resistor; inside its high window (`low` to rated) or under its rated volts with no
    window, its current estimated from its typical current (`i_typ * (V - 1.2V) / (V_rated - 1.2V)`; its i_max, its
    best case, where no typical is published) fails under i_min, else passes estimated (listed on rated); under its
    high window fails."""
    rated, (imin, imax) = pin.level
    typical, low = getattr(pin.level, "typical", None), getattr(pin.level, "low", None)
    window = f"its {low.value:g} to {_volts(rated)} high window" if low is not None else f"its rated {_volts(rated)}"
    if abs(v.value - rated.value) <= 1e-6:
        return PASS, f"{pair}: {_volts(v)}, its rated volts ({_amps(imin)} to {_amps(imax)})"
    if v.value > rated.value:
        return FAIL, (f"{pair}: {_volts(v)} on an opto input rated {_volts(rated)} with no series resistor: "
                      f"{_resistor_fix(pin, v, rated, typical, imin, imax)}")
    basis, i0 = (f"its typical {_amps(typical)}", typical.value) if typical is not None else \
        (f"its {_amps(imax)}, its best case", imax.value)
    est = i0 * max(0.0, v.value - LED_DROP) / max(EPS, rated.value - LED_DROP)
    said = f"{est * 1000:.3g}mA ((V - {LED_DROP:g}V) scaled from {basis})"
    if low is not None and v.value < low.value - EPS:
        return FAIL, (f"{pair}: {_volts(v)} under {window} (its sheet's high level; about {said}): an output at "
                      f"{_volts(rated)}, or a buffer (a 5V line driver)")
    if est < imin.value - EPS:
        return FAIL, (f"{pair}: {_volts(v)} on an opto input rated {_volts(rated)}: about {said}, under its "
                      f"{_amps(imin)}: an output at {_volts(rated)}, or a buffer")
    an.estimated.append((net.nodes, (f"net {net.name}: {pair} at {_volts(v)} under its rated {_volts(rated)}, its "
                                     f"current estimated at {said}", "the opto's current at that volts from its maker")))
    return PASS, (f"{pair}: {_volts(v)} inside {window}: about {said}, inside {_amps(imin)} to {_amps(imax)} "
                  f"(estimated; listed on wiring_ok(rated))")


def _driven(net) -> bool:
    """Whether `net` drives a signal input: an output, or a rail wired straight onto it."""
    return bool(net.with_role("out", "+") and net.with_role("in", "in+"))


def _rail_volts(net, an):
    """The volts of `net`'s rail: a source's (`Power.out`), else a header's feed (`Power.signal(supply=)`), else its
    circuit's (a switched or fused rail); None where nothing gives them."""
    powers = [k[0].power for k in net.with_role("+") if getattr(k[0], "power", None) is not None]
    given = [pw.volts for pw in powers if pw.role == "out"] + [pw.supply for pw in powers]
    found = next((v for v in given if isinstance(v, Quantity)), None)
    if found is None:
        circuits = (an.circuits.of(ld.cable) for ld, _ in net.cores)
        found = next((c.volts for c in circuits if c is not None and c.volts is not None), None)
    return found


def _levels(net, an) -> list:
    """`[(status, text)]` per driver (an output, or a rail wired straight on: its volts) and input pair of `net`; adds
    what it could not read to `an.unrated`. A rail lands on a single-ended input only where the input's published
    level takes its volts: one that gives none fails, since a rail over it destroys it."""
    out = []
    p = net.pins
    rail = sorted(net.with_role("+"), key=lambda k: not _is_source(k[0]))[:1]
    for o in (*net.with_role("out"), *rail):
        v = _rail_volts(net, an) if o in rail else p[o].level
        for i in net.with_role("in", "in+"):
            pin = p[i]
            pair = f"{_plabel(o)} to {_plabel(i)}"
            crossed = _crossed_forms(o, i)
            if crossed is not None:
                out.append((FAIL, crossed))
                continue
            if v is None or pin.level is None:
                lack = " and ".join(x for x, q in ((_plabel(o) + "'s high volts", v), (_plabel(i) + "'s level",
                                                                                         pin.level)) if q is None)
                if o in rail and pin.role == "in":  # (an opto's in+ on a rail is common anode: listed)
                    at = "" if v is None else f" ({_volts(v)})"
                    out.append((FAIL, f"{pair}: a supply rail{at} wired straight onto a signal input, and {lack} "
                                      f"unpublished: land the input on its signal's output, or give the level that "
                                      f"takes the rail (Pin(..., level=) from its maker's sheet)"))
                    continue
                an.unrated.append((net.nodes, (f"net {net.name}: {lack} unpublished, so {pair} is not read",
                                               "Pin(..., level=) from its maker's sheet")))
                out.append((PASS, f"{pair}: not read ({lack} unpublished; listed on wiring_ok(rated))"))
                continue
            if pin.role == "in":
                lo, hi = pin.level
                if takes(pin, v):
                    out.append((PASS, f"{pair}: {_volts(v)} inside its {lo.value:g} to {_volts(hi)} window"))
                else:
                    fix = ("a level shifter or a divider down to its window, or an output at its level" if v.value >
                           hi.value else "an output whose high reaches its window, or a level shifter")
                    out.append((FAIL, f"{pair}: {_volts(v)} outside its {lo.value:g} to {_volts(hi)} window: {fix}"))
                continue
            out.append(_opto_level(pair, v, pin, net, an))
    return out


def _levels_rule(decl, nets, an):
    net = nets.named(decl.subject)
    if net is None:
        return FAIL, f"net {decl.subject}: no longer in the wiring (re-record the model)", None, ()
    found = an.levels.get(net.name, [])
    text = "; ".join(t for _, t in found)
    status = FAIL if any(s == FAIL for s, _ in found) else PASS
    return status, f"net {net.name}: {text}", None, _net_inputs(net)


# ---- reference --------------------------------------------------------------------------------------------------

def _ground(port) -> list:
    """The `-` pins `port`'s signal returns to: its own, else its part's common (non-isolated ports'), as keys."""
    from aicad.core.part import port_origin

    own = [(port, q.name) for q in _pins(port) if q.role == "-"]
    if own or not joins_common(port):  # an isolated port returns through its own - or not at all
        return own
    owner = getattr(port, "owner", None)
    out = []
    for other in (getattr(owner, "_ports", None) or getattr(owner, "ports", {})).values():
        if getattr(other, "via", None) is not None or not joins_common(other):
            continue
        o = port_origin(other)
        out += [(o, q.name) for q in _pins(o) if q.role == "-"]
    return out


def _reference(decl, nets, an):
    net = nets.named(decl.subject)
    if net is None:
        return FAIL, f"net {decl.subject}: no longer in the wiring (re-record the model)", None, ()
    inputs = _net_inputs(net)
    problems, lines = [], []
    for i in net.with_role("in"):
        for o in net.with_role("out"):
            if getattr(i[0], "owner", None) is getattr(o[0], "owner", None):
                continue
            gi, go = _ground(i[0]), _ground(o[0])
            ni = {nets.of(k) for k in gi} - {None}
            no = {nets.of(k) for k in go} - {None}
            common = ni & no
            if common:
                lines.append(f"{_plabel(i)} returns to {_plabel(o)}'s - through net {min(n.name for n in common)}")
                continue
            if not gi or not go:
                lack = port_label(i[0]) if not gi else port_label(o[0])
                problems.append(f"no return: the signal floats: {lack} has no - pin to return {_plabel(o)}'s signal "
                                f"to: give its port its G/GND pin")
            else:
                problems.append(f"no return: the signal floats: {_plabel(i)}'s - ({_names(net, gi[:1])}) and "
                                f"{_plabel(o)}'s - ({_names(net, go[:1])}) are on no common net: a return core from "
                                f"{_plabel(go[0])} to {_plabel(gi[0])} (a G/GND core in the cable), or both parts fed "
                                f"from one supply's -")
    if problems:
        return FAIL, f"net {net.name}: " + "; ".join(problems), None, inputs
    return PASS, f"net {net.name}: " + "; ".join(lines), None, inputs


# ---- firmware, rated --------------------------------------------------------------------------------------------

def _firmware(decl, nets, an):
    pins = _board_pins(nets, decl.machine)
    named = [(k, q) for k, q in pins if q.firmware]
    gaps = [(k, q) for k, q in pins if not q.firmware and q.role in SIGNAL_ROLES]
    inputs = [Input(_plabel(k), q.firmware, "datasheet" if q.source and "typical" not in q.source else "typical",
                    q.source or "") for k, q in named]
    inputs += [Input(_plabel(k), "no firmware name", "derived", "a gap: the FluidNC file can't name it")
               for k, q in gaps]
    text = "; ".join(f"{_plabel(k)} {q.firmware}" for k, q in named) or "no landed pin has a firmware name"
    if gaps:
        text += ("; gaps (no firmware name: the controller file can't name them): "
                 + ", ".join(_plabel(k) for k, _ in gaps))
    return PASS, text, None, inputs


def unrated(nets, machine) -> list:
    """`[(what, its fix)]` below `machine`: the derived pins on cabled ports, the unpublished levels, the estimated
    opto currents, the twin ferrules not read."""
    an = analysis(nets)
    items, seen = [], set()
    for ld in nets.landings:
        for c in ld.cores:
            for t in (*c.a, *c.b):
                if t.pin.derived and t.key not in seen and t.pin.name in {q.name for q in _pins(t.port)}:
                    seen.add(t.key)
                    items.append(((t.key,), (f"{_plabel(t.key)} is derived from its port's Power (assumed: "
                                             f"{t.pin.role}{' ' + t.pin.net if t.pin.net else ''})",
                                             "pins= on its part's port from its maker's sheet")))
    unread = [((key,), said) for key in an.count if (said := _conductors_unread(key, an)) is not None]
    return [said for keys, said in (*items, *an.unrated, *an.estimated, *unread) if _touches(keys, machine)]


def _rated(decl, nets, an):
    every = unrated(nets, decl.machine)
    inputs = [Input(f"item {i + 1}", f"{w}: {f}", "derived", "the landings and nets") for i, (w, f) in enumerate(every)]
    if not every:
        return PASS, "every landed pin is its maker's and every signal net's level was read", None, inputs
    listed = "; ".join(f"{w}: {f}" for w, f in every)
    n = len(every)
    head = f"{n} pin{'' if n == 1 else 's'} or level{'' if n == 1 else 's'} not read"
    if decl.rated == "all":
        return FAIL, f"rated=\"all\": {head}: {listed}", None, inputs
    return PASS, f"{head} (listed; rated=\"all\" fails while any remains): {listed}", None, inputs


MEASURES = {"landed": _landed, "cores": _cores, "polarity": _polarity, "levels": _levels_rule,
            "reference": _reference, "firmware": _firmware, "rated": _rated}

__all__ = ["RULES", "WiringRule", "analysis", "measure", "wiring_ok"]

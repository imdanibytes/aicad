"""A port's terminals (W5 spec §1, Principles): `Pin`, one terminal of a port in the order the part prints them (pin 1
first), and the rules that hold a port's pins against its `Power`. Facts sit on ports: `Part.port(..., pins=)` declares
them once, on the catalogue part, each with its `source`; a port with `power=` and no `pins=` gets pins derived from
its `Power` (`pins_of`), each `derived=True` and its source "assumed: ...", so `electrics_ok`'s `rated` lists it.

`Pin(name, role, *, net=None, level=None, firmware=None, source=None, open_ok=False)`: `name` what is printed on the
part (`"PUL+"`, `"+V"`, `"13"`), `role` one of `ROLES`:

- `"+"`, `"-"`: a DC rail's positive and its return (0V, GND);
- `"L"`, `"N"`, `"PE"`: mains line, neutral, protective earth;
- `"coil"`: a motor winding's end, `net` its phase end, one of `COIL_NETS` (`"A+"`, `"A-"`, `"B+"`, `"B-"`);
- `"out"`, `"in"`: a single-ended signal, `net` the signal (`"step"`, `"dir"`, `"enable"`, `"pwm"`, `"limit"`,
  `"speed"`), referenced to its part's `-`; a derived signal pin's net is None (the port's one signal, unnamed): W5
  Task 2 matches a signal pin with net None to any single signal pin of the other direction on the far end;
- `"in+"`, `"in-"`: an isolated (opto) input's anode and cathode, `net` the signal;
- `"com"`, `"no"`, `"nc"`: a switch contact (`net` optional, the signal it makes);
- `"unused"`: a terminal nothing may land on.

`level`: an `out`'s high volts (`5*V`), an `in`'s accepted window `(low, high)` (`(2.4*V, 5.5*V)`; its low may be 0, a
0-10V analog input's `(0*V, 10*V)`), an `in+`'s `(volts, (i_min, i_max))` or `(volts, (i_min, i_max), i_typ)`, its
`volts` its rated high or its high window `(low, high)` (the DM556T's `((4*V, 5*V), (7*mA, 16*mA), 10*mA)`: "4-5V when
PUL-HIGH", "Logic signal current 7 10 16 mA"), normalised to an `OptoLevel` (a 2-tuple `(high volts, (i_min, i_max))`
whose `low` and `typical` say the rest, None where not given); no other role takes one. `firmware`: the controller's own name for the pin (`"gpio.32"`, `"i2so.1"`). `source`: where the
pin comes from (its maker's sheet). `open_ok=True`: the part works with this pin unconnected, as its `source` says (the
DM556T's ENA+ and ENA-: "By default it is left UNCONNECTED (ENABLED)"), so a cable need not land it (`needed`); it
takes a `source`, the sheet that says so.

**Agreement** (`check_pins`, run by `Part.port`): names unique in a port; each `coil` net at most once, and two `in`,
two `out` or two `in+` pins never on one net; a port's pins agree with its `Power` (`POWER_PINS`): a DC
`Power.out`/`Power.into` with volts has a `+` and a `-` (and may carry one signal beside them, a powered header's: an
`out` on a `Power.out`, an `in` on a `Power.into`, as the EiBotBoard's JP1 servo header GND, 5V_SVO and RB1 and the
servo's lead brown, red and orange); a motor output (`Power.out(None, set_by="motor")`) its `coil`s;
a motor lead (`Power.into(None)`, no feeds) its `coil`s or a `+`/`-` pair; a `Power.signal("in")` an `in` or an
`in+`/`in-` pair per net; a `Power.signal("out")` contact (or 2-wire sensor) a `com` and a `no` or `nc`, any other form
an `out`; `ac=True` an `L` and an `N`; a pole (any `passes=` output, any `Power.into` with volts None and feeds, an
`ac=True` port with volts None: one conductor through a switch, a fuse, a contactor) an `L` or an `N` when mains,
exactly one of `+` or `-` when DC; `Power.earth` a `PE`; roles outside a Power's allowed set refused. A port's socket
(`hardware.poles`, read duck-typed: core never imports `aicad.parts`) has at least as many poles as the port has pins.
Every refusal is a `bad-pin` `ModelError` at the user's line, naming the field and an example.

**Internal commons** (`commons(part)`): the nodes inside one part, pure, for the nets (W5 spec §3): its non-isolated
ports' `-` pins one node (a board's ground plane), an `isolated=True` port's `-` pins a node of their own, every `PE`
pin one node (its chassis); and, within one port, its `+` pins one node, its `L` pins one, its `N` pins one (an LRS
strip's three V+). A port declared `common=False` (`Part.port`: its `-` is not its part's 0V, a low-side switched
output whose M- is the switching MOSFET's drain, as a speed controller's spindle terminals; its `-` pin's `source`
says so, "low-side switched: M- is not GND") keeps its `-` pins out of the part's ground, a node of their own like an
isolated port's: a load reversed on it is then reversed, never a short to the part's 0V.

**Needed pins** (`needed(port, pin)`, `wired_pins(port)`): the pins a cable must land; the rest a part has but a
cable may leave (said per rule at `needed`).

Carry-overs:
- a "lead" Power (`Power.into(None)`, no feeds) is taken to be a stepper's four coil ends: no brushed or three-phase
  motors yet;
- no differential output role (an `out+`/`out-` pair driving an opto's `in+`/`in-`);
- a socket's poles are checked per port, not summed over ports that share one block.

Pure Python: never imports OCP or `aicad.kernel`."""
import math
from dataclasses import dataclass

from aicad.core.graph import ModelError
from aicad.core.units import Quantity, value_text
from aicad.errors import caller_source

ROLES = ("+", "-", "L", "N", "PE", "coil", "out", "in", "in+", "in-", "com", "no", "nc", "unused")
COIL_NETS = ("A+", "A-", "B+", "B-")
SIGNALS = ("out", "in", "in+", "in-")  # the roles that carry a named signal: `net` required
CONTACTS = ("com", "no", "nc")
DERIVED = "assumed: derived from the port's Power"  # a derived pin's source begins with it


class PinError(ModelError):
    """A `Pin`, or a port's `pins=`, that cannot be declared (`bad-pin`)."""

    code = "bad-pin"


def _bad(message: str, path: str | None = None) -> PinError:
    return PinError(message, path=path, code="bad-pin", source=caller_source())


def _text(value: object, field: str, example: str, *, who: str = "Pin") -> None:
    if not (isinstance(value, str) and value.strip()):
        raise _bad(f"{who} {field} is text like {example}, or left out, got {value_text(value)}")


def _volts(value: object, field: str, example: str, role: str, *, zero: bool = False) -> Quantity:
    """A level's volts, over 0 (`zero`: 0 or over, an input window's low end)."""
    if not isinstance(value, Quantity) or value.dim != "voltage" or not math.isfinite(value.value) \
            or value.value < 0 or (value.value == 0 and not zero):
        over = "0 or over" if zero else "over 0"
        raise _bad(f"Pin level of an {value_text(role)} pin is {example}, {field} a voltage {over}, got {value_text(value)}")
    return value


def _amps(value: object, example: str) -> Quantity:
    if not isinstance(value, Quantity) or value.dim != "current" or not math.isfinite(value.value) \
            or value.value <= 0:
        raise _bad(f"Pin level of an 'in+' pin is (volts, (i_min, i_max)[, i_typ]) like {example}, each current over "
                   f"0, got {value_text(value)}")
    return value


class OptoLevel(tuple):
    """An opto input's level (`Pin.level` of an `in+` pin): a 2-tuple `(volts, (i_min, i_max))`, `volts` its rated
    high (the top of its high window), with `low` the bottom of its high window (None: only its rated volts given)
    and `typical` its typical current (None: unpublished). Equal, and hashed, on all four."""

    def __new__(cls, volts, currents, typical=None, low=None):
        made = super().__new__(cls, (volts, tuple(currents)))
        made.typical = typical
        made.low = low
        return made

    @property
    def volts(self):
        return self[0]

    @property
    def currents(self) -> tuple:
        return self[1]

    def _all(self) -> tuple:
        return tuple(self), self.typical, self.low

    def __eq__(self, other):
        if isinstance(other, OptoLevel):
            return self._all() == other._all()
        return self.typical is None and self.low is None and tuple.__eq__(self, other)

    def __ne__(self, other):
        return not self.__eq__(other)

    def __hash__(self):
        return hash(self._all())

    def __reduce__(self):
        return OptoLevel, (self[0], self[1], self.typical, self.low)

    def __repr__(self) -> str:
        extra = "".join(f", {k}={value_text(v)}" for k, v in (("typical", self.typical), ("low", self.low))
                        if v is not None)
        return f"OptoLevel({value_text(self[0])}, {value_text(self[1])}{extra})"


def _level(role: str, level: object) -> object:
    """`level` checked for `role` and normalised (lists to tuples), else `bad-pin` naming the field."""
    if level is None:
        return None
    if role == "out":
        return _volts(level, "the output's high", "an output's high volts like level=5*V", role)
    if role == "in":
        example = "an input's accepted window (low, high) like level=(2.4*V, 5.5*V)"
        if not (isinstance(level, (tuple, list)) and len(level) == 2):
            raise _bad(f"Pin level of an 'in' pin is {example}, got {value_text(level)}")
        low = _volts(level[0], "low", example, role, zero=True)
        high = _volts(level[1], "high", example, role)
        if low.value > high.value:
            raise _bad(f"Pin level of an 'in' pin is {example}, got {value_text(tuple(level))}: the low end is over "
                       f"the high")
        return low, high
    if role == "in+":
        if isinstance(level, OptoLevel):
            return level
        example = "level=(5*V, (0.007*A, 0.016*A)) or, with its high window and typical current, level=((4*V, 5*V), " \
                  "(0.007*A, 0.016*A), 0.010*A)"
        if not (isinstance(level, (tuple, list)) and len(level) in (2, 3) and isinstance(level[1], (tuple, list))
                and len(level[1]) == 2):
            raise _bad(f"Pin level of an 'in+' pin is an opto input's (volts, (i_min, i_max)) or (volts, (i_min, i_max), "
                       f"i_typ) like {example}, got {value_text(level)}")
        said = f"(volts, (i_min, i_max)[, i_typ]) like {example}"
        low = None
        if isinstance(level[0], (tuple, list)):
            if len(level[0]) != 2:
                raise _bad(f"Pin level of an 'in+' pin is {said}: its volts a voltage or its high window (low, high), "
                           f"got {value_text(level[0])}")
            low = _volts(level[0][0], "its high window's low", said, role)
            volts = _volts(level[0][1], "its high window's high", said, role)
            if low.value > volts.value:
                raise _bad(f"Pin level of an 'in+' pin is {said}, got the high window {value_text(tuple(level[0]))}: "
                           f"its low is over its high")
        else:
            volts = _volts(level[0], "volts", said, role)
        lo, hi = _amps(level[1][0], example), _amps(level[1][1], example)
        if lo.value > hi.value:
            raise _bad(f"Pin level of an 'in+' pin is {said}, got {value_text((volts, tuple(level[1])))}: i_min is "
                       f"over i_max")
        typical = None
        if len(level) == 3:
            typical = _amps(level[2], example)
            if not lo.value <= typical.value <= hi.value:
                raise _bad(f"Pin level of an 'in+' pin is {said}, got i_typ {value_text(typical)}: outside its i_min "
                           f"to i_max {value_text(tuple(level[1]))}")
        return OptoLevel(volts, (lo, hi), typical, low)
    raise _bad(f"Pin level is for an 'out' (its high volts), 'in' (its window) or 'in+' pin (its opto's volts and "
               f"current), not a {value_text(role)} pin: leave level out, got level={value_text(level)}")


@dataclass(frozen=True)
class Pin:
    """One terminal of a port (W5 spec §1): see the module. Valid at construction; `derived` marks a pin `pins_of`
    derived from the port's Power (its source "assumed: ..."), never one a part declares."""

    name: str
    role: str
    net: str | None = None
    level: object = None
    firmware: str | None = None
    source: str | None = None
    open_ok: bool = False
    derived: bool = False

    def __post_init__(self):
        if not (isinstance(self.name, str) and self.name.strip()):
            raise _bad(f"Pin name is the terminal's name as printed on the part, text like Pin(\"PUL+\", \"in+\", "
                       f"net=\"step\") or Pin(\"13\", \"com\"), got {value_text(self.name)}")
        if self.role not in ROLES:
            raise _bad(f"Pin {self.name} role is one of {', '.join(value_text(r) for r in ROLES)} (Pin(\"+V\", \"+\")), got "
                       f"{value_text(self.role)}")
        if self.role == "coil":
            if self.net not in COIL_NETS:
                raise _bad(f"Pin {self.name} is a winding's end: its net is its phase end, one of "
                           f"{', '.join(value_text(n) for n in COIL_NETS)} (Pin(\"A+\", \"coil\", net=\"A+\")), got net="
                           f"{value_text(self.net)}")
        elif self.role in SIGNALS:
            if self.net is None and self.derived is True:
                pass  # a derived signal pin: the port's one signal, unnamed (matched by direction)
            elif not (isinstance(self.net, str) and self.net.strip()):
                raise _bad(f"Pin {self.name} is an {value_text(self.role)} signal pin: its net names the signal, like "
                           f"Pin(\"{self.name}\", \"{self.role}\", net=\"step\"), got net={value_text(self.net)}")
        elif self.role in CONTACTS:
            if self.net is not None:
                _text(self.net, "net", "net=\"limit\" (the signal the contact makes)", who=f"Pin {self.name}")
        elif self.net is not None:
            raise _bad(f"Pin {self.name} net is for a signal, coil or contact pin, not a {value_text(self.role)} pin: leave net "
                       f"out, got net={value_text(self.net)}")
        object.__setattr__(self, "level", _level(self.role, self.level))
        if self.firmware is not None:
            _text(self.firmware, "firmware", "firmware=\"gpio.32\" (the controller's own name for it)",
                  who=f"Pin {self.name}")
        if self.source is not None:
            _text(self.source, "source", "source=\"the DM556T manual, §3.1\" (where the pin comes from)",
                  who=f"Pin {self.name}")
        if not isinstance(self.open_ok, bool):
            raise _bad(f"Pin {self.name} open_ok is True where the part works with the pin unconnected (its sheet "
                       f"says so), else left out, got open_ok={value_text(self.open_ok)}")
        if self.open_ok and self.role == "unused":
            raise _bad(f"Pin {self.name} is unused: nothing lands on it, so open_ok says nothing: leave it out")
        if self.open_ok and self.source is None:
            raise _bad(f"Pin {self.name} open_ok=True says the part works with it unconnected: give the source that "
                       f"says so, like Pin(\"ENA+\", \"in+\", net=\"enable\", open_ok=True, source=\"the DM556T manual, "
                       f"§3.1: 'By default it is left UNCONNECTED (ENABLED)'\")")
        if not isinstance(self.derived, bool):
            raise _bad(f"Pin {self.name} derived is True only for a pin aicad derived from a port's Power: leave it "
                       f"out, got derived={value_text(self.derived)}")

    def __str__(self) -> str:
        return self.name if self.net is None or self.net == self.name else f"{self.name} ({self.role} {self.net})"


# ---- the pins a Power takes -------------------------------------------------------------------------------------

def _kind(power) -> str:
    """The kind of terminal set a `Power` stands for: "earth", "ac", "pole" (one conductor through a switch, fuse or
    contactor: any `passes=` output, any `Power.into` with volts None and feeds, an `ac=True` port with volts None;
    mains or DC alike, `_key` tells them apart), "motor" (a driver's motor output), "lead" (a motor's lead:
    `Power.into(None)` with no feeds), "dc", "contact" (a contact or 2-wire sensor output), "out" (any other signal
    output), "in" (a signal input)."""
    role = power.role
    if role == "earth":
        return "earth"
    if (role == "out" and power.passes is not None) or (role == "into" and power.volts is None and power.feeds):
        return "pole"
    if power.ac:
        return "pole" if power.volts is None else "ac"
    if role == "signal_in":
        return "in"
    if role == "signal_out":
        return "contact" if power.form in ("contact", "two_wire") else "out"
    if power.volts is None:
        if role == "out" and power.passes is None:
            return "motor"
        if role == "into" and not power.feeds:
            return "lead"
    return "dc"


def _key(power) -> str:
    """`_kind`, a DC pole told from a mains one ("dc_pole"): the key of `POWER_PINS`, `_EXAMPLES` and `_WHAT`."""
    kind = _kind(power)
    return "dc_pole" if kind == "pole" and not power.ac else kind


# The roles a port of each kind may carry (`unused` always may).
POWER_PINS = {
    "earth": frozenset({"PE"}),
    "ac": frozenset({"L", "N", "PE"}),
    "pole": frozenset({"L", "N", "PE"}),
    "dc_pole": frozenset({"+", "-", "PE"}),
    "motor": frozenset({"coil", "PE"}),
    "lead": frozenset({"coil", "+", "-", "PE"}),
    "dc": frozenset({"+", "-", "PE"}),
    "contact": frozenset({"com", "no", "nc", "+", "-", "PE"}),
    "out": frozenset({"out", "+", "-", "PE"}),
    "in": frozenset({"in", "in+", "in-", "+", "-", "PE"}),
}

_EXAMPLES = {
    "earth": "pins=(Pin(\"FG\", \"PE\"),)",
    "ac": "pins=(Pin(\"L\", \"L\"), Pin(\"N\", \"N\"), Pin(\"PE\", \"PE\"))",
    "pole": "pins=(Pin(\"1/L1\", \"L\"),)",
    "dc_pole": "pins=(Pin(\"1\", \"+\"),)",
    "motor": "pins=(Pin(\"A+\", \"coil\", net=\"A+\"), Pin(\"A-\", \"coil\", net=\"A-\"), Pin(\"B+\", \"coil\", "
             "net=\"B+\"), Pin(\"B-\", \"coil\", net=\"B-\"))",
    "lead": "pins=(Pin(\"BK\", \"coil\", net=\"A+\"), Pin(\"GN\", \"coil\", net=\"A-\"), Pin(\"RD\", \"coil\", "
            "net=\"B+\"), Pin(\"BL\", \"coil\", net=\"B-\"))",
    "dc": "pins=(Pin(\"+V\", \"+\"), Pin(\"GND\", \"-\"))",
    "contact": "pins=(Pin(\"C\", \"com\"), Pin(\"NC\", \"nc\"), Pin(\"NO\", \"no\"))",
    "out": "pins=(Pin(\"S\", \"out\", net=\"step\"), Pin(\"G\", \"-\"))",
    "in": "pins=(Pin(\"IO\", \"in\", net=\"limit\"), Pin(\"GND\", \"-\")) or pins=(Pin(\"PUL+\", \"in+\", "
          "net=\"step\"), Pin(\"PUL-\", \"in-\", net=\"step\"))",
}

_WHAT = {
    "earth": "a protective earth (Power.earth)", "ac": "a mains port (ac=True)",
    "pole": "a mains switch's pole (ac=True, volts None)",
    "dc_pole": "a DC switch's or fuse's pole (passes=, or Power.into(None, feeds=))",
    "motor": "a driver's motor output (Power.out(None, ...))",
    "lead": "a motor's lead (Power.into(None, amps=))", "dc": "a DC port (Power.out or Power.into with volts)",
    "contact": "a switch's contact (Power.signal(\"out\", form=\"contact\"))",
    "out": "a signal output (Power.signal(\"out\"))", "in": "a signal input (Power.signal(\"in\"))",
}


def _missing(kind: str, roles: set, pins: tuple) -> str | None:
    """What `pins` of a `kind` port lack, as a phrase, else None."""
    if kind == "earth":
        return None if "PE" in roles else "a PE pin"
    if kind == "ac":
        lack = [r for r in ("L", "N") if r not in roles]
        return " and ".join(f"an {r} pin" for r in lack) or None
    if kind == "pole":
        return None if roles & {"L", "N"} else "an L (or N) pin"
    if kind == "dc_pole":
        rails = roles & {"+", "-"}
        if len(rails) == 2:
            return "exactly one of a + or a - pin (one conductor), not both"
        return None if rails else "a + (or -) pin"
    if kind == "motor":
        return None if "coil" in roles else "its coil pins"
    if kind == "lead":
        if "coil" in roles:
            return None if not roles & {"+", "-"} else "coil pins or a +/- pair, not both"
        return None if {"+", "-"} <= roles else "its coil pins (or a + and a - pin)"
    if kind == "dc":
        lack = [r for r in ("+", "-") if r not in roles]
        return " and ".join(f"a {r} pin" for r in lack) or None
    if kind == "contact":
        if "com" not in roles:
            return "a com pin"
        return None if roles & {"no", "nc"} else "a no or nc pin"
    if kind == "out":
        return None if "out" in roles else "an out pin"
    if kind == "in":
        if not roles & {"in", "in+"}:
            return "an in pin, or an in+/in- pair"
        plus = {p.net for p in pins if p.role == "in+"}
        minus = {p.net for p in pins if p.role == "in-"}
        if plus != minus:
            odd = sorted(plus ^ minus)
            return f"an in+ and an in- pin for each opto net (net {', '.join(value_text(n) for n in odd)} has one)"
    return None


def check_pins(pins: object, power: object = None, hardware: object = None, *, path: str | None = None) -> tuple:
    """`pins=` as a tuple of `Pin`s, checked against the port's `power` and its `hardware`'s `poles` (duck-typed: a
    catalogue `Socket`), else `bad-pin` naming the field (W5 spec §1)."""
    if isinstance(pins, (str, bytes, Pin)) or not hasattr(pins, "__iter__"):
        raise _bad(f"pins= is the port's terminals in order, a tuple of aicad Pins like pins=(Pin(\"+V\", \"+\"), "
                   f"Pin(\"GND\", \"-\")), got {value_text(pins)}", path)
    pins = tuple(pins)
    stray = next((p for p in pins if not isinstance(p, Pin)), None)
    if stray is not None:
        raise _bad(f"pins= holds aicad Pins like Pin(\"+V\", \"+\"), got {value_text(stray)}", path)
    if not pins:
        raise _bad("pins= is the port's terminals, at least one Pin (pins=(Pin(\"+V\", \"+\"), Pin(\"GND\", \"-\"))): "
                   "leave pins out for a port with none", path)
    seen = set()
    for p in pins:
        if p.name in seen:
            n = sum(q.name == p.name for q in pins)
            names = ", ".join(f"\"{p.name}({i})\"" for i in range(1, n + 1))
            raise _bad(f"pins= names pin {value_text(p.name)} {n} times: each pin's name is its own on the part (printed "
                       f"{n} times on a strip: name them {names})", path)
        seen.add(p.name)
    for role in ("in", "out", "in+"):
        nets = [p.net for p in pins if p.role == role and p.net is not None]
        twice = next((n for n in nets if nets.count(n) > 1), None)
        if twice is not None:
            raise _bad(f"pins= has two {value_text(role)} pins on net {value_text(twice)}: a signal is one terminal of its "
                       f"direction on a port: give each its own net, like net=\"step\" and net=\"dir\"", path)
    coils = [p.net for p in pins if p.role == "coil"]
    twice = next((n for n in coils if coils.count(n) > 1), None)
    if twice is not None:
        raise _bad(f"pins= has two coil pins on net {value_text(twice)}: a winding end is one terminal, each of A+, A-, B+, B- "
                   f"at most once", path)
    poles = getattr(hardware, "poles", None)
    if isinstance(poles, int) and not isinstance(poles, bool) and len(pins) > poles:
        name = getattr(hardware, "name", type(hardware).__name__)
        raise _bad(f"pins= gives {len(pins)} pins, but its hardware {name} has {poles} pole{"s" if poles != 1 else ""}: one pin a pole (the "
                   f"socket's poles at least the pins): give a socket with {len(pins)} or more, or fewer pins", path)
    if power is not None:
        kind = _key(power)
        roles = {p.role for p in pins} - {"unused"}
        allowed = POWER_PINS[kind] | ({"out"} if kind == "dc" and power.role == "out" else set()) \
            | ({"in"} if kind == "dc" and power.role == "into" else set())  # a powered header's signal beside its rails
        wrong = sorted(roles - allowed)
        if wrong:
            stray = next(p for p in pins if p.role in wrong)
            raise _bad(f"pins= pin {stray.name} is a {value_text(stray.role)} pin on {_WHAT[kind]}, which takes "
                       f"{', '.join(value_text(r) for r in sorted(allowed))} (and 'unused'): {_EXAMPLES[kind]}",
                       path)
        lack = _missing(kind, roles, pins)
        if lack is not None:
            raise _bad(f"pins= of {_WHAT[kind]} needs {lack}: {_EXAMPLES[kind]}", path)
    return pins


# ---- derived pins -------------------------------------------------------------------------------------------------

def derived_pins(power, wiring: str | None = None) -> tuple:
    """The pins a port's `power` stands for, where the port declares none (W5 spec §1, Derived pins), each named by
    its role, `derived=True`, its source "assumed: ...": DC `+`, `-`; a motor output or lead its four `coil`s; a
    mains port `L`, `N` (a pole: `L`); an earth `PE`; a contact (or 2-wire sensor) `com` and `wiring`'s contact
    (`"nc"` or `"no"`; `"no"` when the part says none); another signal output `out` and `-` (and `+` where it has a
    `supply`); a signal input `in` and `-` (and `+` where its header feeds one, `supply`); a DC pole (`passes=`, or `Power.into(None, feeds=)`) a
    single `+`. A derived signal pin's net is None: the port's one signal, unnamed."""
    if power is None:
        return ()
    kind = _key(power)

    def pin(name, role, net=None, why=""):
        return Pin(name, role, net=net, source=f"{DERIVED} ({_WHAT[kind]}{why})", derived=True)

    if kind == "earth":
        return (pin("PE", "PE"),)
    if kind == "ac":
        return pin("L", "L"), pin("N", "N")
    if kind == "pole":
        return (pin("L", "L", why=": one conductor"),)
    if kind == "dc_pole":
        return (pin("+", "+", why=": one conductor"),)
    if kind in ("motor", "lead"):
        return tuple(pin(n, "coil", n) for n in COIL_NETS)
    if kind == "dc":
        return pin("+", "+"), pin("-", "-")
    if kind == "contact":
        made = wiring if wiring in ("nc", "no") else "no"
        why = f": its wiring {value_text(wiring)}" if wiring in ("nc", "no") else ": no wiring given, normally open assumed"
        return pin("com", "com", why=why), pin(made, made, why=why)
    fed = (pin("+", "+", why=": its supply"),) if power.supply is not None else ()
    if kind == "out":
        return (*fed, pin("out", "out"), pin("-", "-"))
    return (*fed, pin("in", "in"), pin("-", "-"))


def _wiring(port) -> str | None:
    """The contact a switch's wiring selects, "nc" or "no": the nearest part along `port`'s forwarding (its own owner
    first, down to `port_origin(port).owner`) whose `wiring` is "nc" or "no", else None. Any other `wiring` value
    (another kind of part's) is passed over."""
    while port is not None:
        said = getattr(getattr(port, "owner", None), "wiring", None)
        if said in ("nc", "no"):
            return said
        port = getattr(port, "via", None)
    return None


def pins_of(port) -> tuple:
    """A port's pins (W5 spec §1): those it declares (`port.pins`; a forwarded port's are its child's: a forwarding
    port may not give its own), else those derived from its `Power` (`derived_pins`, a contact's by its switch's
    `wiring`, `_wiring`), else none. Duck-typed on the port's `pins`, `power`, `via` and `owner`.

    A forwarded port's pins are those of the port it re-exposes: W5 Tasks 2 and 3 resolve a cable's end with
    `port_origin(port)` and key each node on `(origin port, pin.name)`, so one physical terminal is one node however
    many levels forward it."""
    declared = getattr(port, "pins", ())
    if declared:
        return declared
    power = getattr(port, "power", None)
    if power is None:
        return ()
    return derived_pins(power, _wiring(port))


def needed(port, pin) -> bool:
    """Whether a cable to `port` must land `pin` (W5 spec §2: a pin left over is refused unless it is not needed).
    Pure; duck-typed like `pins_of`. The rules:

    - an `unused` pin is never needed, and may never be landed;
    - on a contact port (`Power.signal("out", form="contact"/"two_wire")`): `com` and the contact the switch's
      `wiring` selects (`"nc"` or `"no"`, read from its part along the forwarding to `port_origin(port).owner`) are
      needed, the other contact optional; with no wiring said, a port with both contacts needs its `no` (normally
      open assumed, as `derived_pins` assumes) and one with a single contact needs it;
    - a pin declared `open_ok=True` is optional: its part works with it unconnected, as its `source` says (the
      DM556T's ENA+ and ENA-, "By default it is left UNCONNECTED (ENABLED)"), so a 3-core step cable lands step, dir
      and their common on four-pin E S D G and leaves ENA open (spec §7); the board's E pairs with it as optional
      (`aicad.electrics.landing`: a pair is optional when either pin is);
    - a `+` on a signal port is a rail the part offers, optional (a limit header's 5V, `Power.signal("in")`, which
      the switch on it need not take; a board's output header's 12/24V, `Power.signal("out")` with no `supply`),
      except on a signal output with a `supply` (a fed sensor's brown): that is the sensor's own feed, needed;
    - on an ac load port (`Power.into(..., ac=True)` with volts): its `N` is optional (W4 models a coil and a mains
      circuit one line a circuit: the neutral's return is a carry-over) and its `PE` is optional (earthing is held by
      `electrics_ok`'s earthed rule through its own `pe=` cores);
    - every other pin is needed."""
    role = pin.role
    if role == "unused" or pin.open_ok:
        return False
    power = getattr(port, "power", None)
    if power is None:
        return True
    kind = _kind(power)
    if kind == "contact" and role in ("no", "nc"):
        made = _wiring(port)
        if made is None:
            roles = {p.role for p in pins_of(port)}
            made = "no" if "no" in roles else "nc"
        return role == made
    if offered(port, pin):
        return False
    if kind == "ac" and power.role == "into" and role in ("N", "PE"):
        return False
    return True


def offered(port, pin) -> bool:
    """Whether `pin` is a rail its part offers (`needed` False for it): a `+` on a signal port, but for a signal
    output with a `supply` (a fed sensor's own feed). A cable from a pin that needs a feed (a sensor's brown) to one
    that offers it (a header's 5V) must land it (`aicad.electrics.landing`: such a pair is needed); a pin left open by
    choice (`open_ok`, a contact's other contact) makes its pair optional."""
    power = getattr(port, "power", None)
    return pin.role == "+" and power is not None and (
        power.role == "signal_in" or (power.role == "signal_out" and power.supply is None))


def wired_pins(port) -> tuple:
    """The pins of `port` (`pins_of`) a cable to it must land (`needed`), in the part's order."""
    return tuple(p for p in pins_of(port) if needed(port, p))


def takes(pin, volts: Quantity) -> bool:
    """Whether a signal input `pin`'s published level takes `volts`: inside an `in`'s window, at most an `in+`'s rated
    volts; False where it publishes none."""
    if pin.level is None:
        return False
    low, high = pin.level if pin.role == "in" else (Quantity(0.0, "voltage"), pin.level[0])
    return low.value - 1e-9 <= volts.value <= high.value + 1e-9


def joins_common(port) -> bool:
    """Whether `port`'s `-` pins are its part's common (its 0V): not an `isolated=True` port's, nor a `common=False`
    one's (a low-side switched output)."""
    return not getattr(port, "isolated", False) and getattr(port, "common", True) is not False


def commons(part) -> tuple:
    """The nodes inside `part` (W5 spec §1, Internal commons): groups of `(port, pin)`, each of two or more, disjoint:
    its non-isolated ports' `-` pins; each `isolated=True` (or `common=False`: a low-side switched output) port's own
    `-` pins; every `PE` pin; within one port its
    `+` pins, its `L` pins, its `N` pins. Only the ports declared on `part` itself (a forwarded port's pins are its
    child's, in the child's commons; W5 Tasks 2 and 3 key the nets' nodes on `(port_origin(port), pin.name)`, so these
    groups meet them there). Pure: reads `part.ports` (or `_ports`), each port's `pins_of`."""
    ports = getattr(part, "_ports", None)
    if ports is None:
        ports = getattr(part, "ports", {})
    ports = [p for p in ports.values() if getattr(p, "via", None) is None and getattr(p, "kind", None)
             not in ("part", "motion")]
    ground, earth, groups = [], [], []
    for port in ports:
        pins = pins_of(port)
        minus = [(port, p) for p in pins if p.role == "-"]
        if joins_common(port):
            ground.extend(minus)
        else:
            groups.append(minus)
        earth.extend((port, p) for p in pins if p.role == "PE")
        for role in ("+", "L", "N"):
            groups.append([(port, p) for p in pins if p.role == role])
    return tuple(tuple(g) for g in (ground, earth, *groups) if len(g) >= 2)

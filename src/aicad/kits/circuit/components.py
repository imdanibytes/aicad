"""What a circuit is made of, as things of a design: each has a flow port of kind `"electric"` at every pin, and `connect`
joins them.

    self.supply = circuit.Supply(volts=12 * V, ohms=0.05)
    self.top, self.low = circuit.Resistor(ohms=10e3, within=0.01), circuit.Resistor(ohms=2.2e3, within=0.01)
    self.ground = circuit.Ground()
    connect(self.supply.plus, self.top.a)
    connect(self.top.b, self.low.a)
    connect(self.low.b, self.supply.minus, self.ground.pin)

A component held by a part (made in the part's own build()) gives its heat to that part. `within` is the share its value
may be off by (0.01: 1%), and `Between(0.011, 0.02, 0.045)` a value's least, likely and most, for its ohms too; every result is
worked out over them. What it bears is said on it: `most_volts` across it and
`most_amps` through it at any moment, `most_watts` of heat; each is a limit the design is held to in every sim.

`CircuitElement` is a component as the solver takes it. Pure Python: never imports OCP or `aicad.kernel`."""
import math
import re
from dataclasses import dataclass, replace

import numpy as np

from aicad import limit
from aicad.kits.circuit.cores import Coil, CoilCore, coil_by, coil_on
from aicad.kits.wiring.cables import Cable
from aicad.core.connect import Flow, FlowPort
from aicad.core.graph import ModelError
from aicad.core.thing import Thing
from aicad.core.units import Quantity, V, in_unit, is_number, value_text

ELECTRIC = Flow("electric", across=("voltage",), through=("current_in",),
                help="pins at one voltage where they meet, and the current that passes between them")
OPEN = 1e9  # ohms of a switch that is off
BOLTZMANN = 8.617333e-5  # V/K: k/q


@dataclass(frozen=True)
class SquareWave:
    """On and off: the supply's volts for the share `on` of `every` (s), from `after` (s) on, and nothing for the rest, its edges
    `edge` (s) long. Two waves of one `every` keep their places: the second transistor of a pair comes on `after` the first is off."""

    every: Quantity
    on: float = 0.5
    edge: Quantity | None = None
    after: Quantity | None = None

    def __post_init__(self):
        period = _seconds(self.every, "SquareWave(every=)")
        edge = period / 1000 if self.edge is None else _seconds(self.edge, "SquareWave(edge=)")
        if not is_number(self.on) or not 0 < self.on < 1 or not edge < period * min(self.on, 1 - self.on):
            raise ModelError(f"a SquareWave is on for a share of its time over 0 and under 1, longer than its edges, and off for "
                             f"longer than them too: got on={value_text(self.on)}, edge {edge:g}s of {period:g}s",
                             code="bad-call-args")
        if self.after is not None and (not isinstance(self.after, Quantity) or self.after.dim != "time"
                                       or not 0 <= in_unit(self.after, "s") < period):
            raise ModelError(f"SquareWave(after=) is a time from 0 to under its every=, got {value_text(self.after)}",
                             code="bad-call-args")
        _, _, _, stays, after = self.shape
        if any(period - edge * (1 - 1e-6) < t % period < period - edge * 1e-6 for t in (after, after + edge + stays)):
            raise ModelError(f"a SquareWave's edge is under way as its every= begins again: move after= by the edge, {edge:g}s",
                             code="bad-call-args")

    @property
    def shape(self) -> tuple:
        """`("square", its period, how long it rises, how long it stays, when it begins to rise, all s)`."""
        period = in_unit(self.every, "s")
        edge = period / 1000 if self.edge is None else in_unit(self.edge, "s")
        return "square", period, edge, self.on * period - edge, 0.0 if self.after is None else in_unit(self.after, "s")


@dataclass(frozen=True)
class SineWave:
    """A sine about nothing, the supply's volts its peak, once `every` (s)."""

    every: Quantity

    def __post_init__(self):
        _seconds(self.every, "SineWave(every=)")

    @property
    def shape(self) -> tuple:
        return "sine", in_unit(self.every, "s"), 0.0, 0.0, 0.0


def wave_at(shape: tuple, times: np.ndarray) -> np.ndarray:
    """A wave of `shape` (a wave's `shape`; () for a steady one) at `times` (s), as a share of its peak."""
    if not shape:
        return np.ones_like(times)
    kind, period, edge, stays, after = shape
    if kind == "sine":
        return np.sin(2 * np.pi * times / period)
    return np.interp((times - after) % period, (0, edge, edge + stays, 2 * edge + stays, period), (0, 1, 1, 0, 0))


def wave_mean(shape: tuple) -> float:
    """What a wave of `shape` is on average, as a share of its peak."""
    return 1.0 if not shape else 0.0 if shape[0] == "sine" else (shape[2] + shape[3]) / shape[1]


def _seconds(value, what: str) -> float:
    if not isinstance(value, Quantity) or value.dim != "time" or not value.value > 0:
        raise ModelError(f"{what} is a time over 0, like 0.05 * ms, got {value_text(value)}", code="bad-call-args")
    return in_unit(value, "s")


@dataclass(frozen=True)
class Between:
    """A value by its `least`, its `likely` and its `most`: `ohms=circuit.Between(0.011, 0.02, 0.045)`. Numbers, or quantities where
    the value is one."""

    least: object
    likely: object
    most: object


@dataclass(frozen=True)
class CircuitElement:
    """One component as it is solved: `path` its name, `kind` ("resistor", "capacitor", "inductor", "supply", "draw" or
    "device"), `value` (ohms, farads, henries, volts or amps; the facet named by `facet` gives it where there is one),
    `ohms` in series with it, `spans` (a field of it or one of its model's `values`, its least, its most), a supply's `wave`
    (`wave_at`), a device's `model` (its letter, its model's name, its settings, the model's text) and the `values` (name,
    value) it gives that model, the share of its power that `heats` it, and the `celsius` it is used between. `coil`: how an inductor's flux grows (None: the same inductance at any
    current), `core_share` its core's loss as a share of its maker's usual. `begins`: the volts or amps it holds as the state it
    goes on in is looked for. `pins`: the names of its flow ports, in order."""

    path: str
    kind: str
    pins: tuple
    value: float = 0.0
    facet: str = ""
    ohms: float = 0.0
    spans: tuple = ()
    wave: tuple = ()
    model: tuple = ()
    values: tuple = ()
    heats: float = 1.0
    celsius: tuple = (25.0, 25.0)
    cable: str = ""  # a lead's
    coil: Coil | None = None
    core_share: float = 1.0
    begins: float | None = None

    def put(self, field: str, value: float) -> "CircuitElement":
        """It with `field`, its own or one of its model's `values`, at `value`."""
        if any(field == name for name, _ in self.values):
            return replace(self, values=tuple((n, value if n == field else v) for n, v in self.values))
        return replace(self, **{field: value})

    def span(self, field: str) -> tuple | None:
        return next(((low, high) for name, low, high in self.spans if name == field), None)


class Component(Thing):
    """A thing with electric pins (`pins`, in order). `within`: the share its value may be off by. What it bears:
    `most_volts` across any two of its pins and `most_amps` in any pin at any moment, `most_watts` of heat (None: not said,
    not held). `celsius`: the coldest and the hottest the circuit it is in is used at, solved at both."""

    pins = ("a", "b")
    within: float = 0.0
    ranged = False  # whether it has a value that within= is a share of
    most_volts = None
    most_amps = None
    most_watts = None
    celsius = (25.0, 25.0)
    unranged = "it has no one value of its own to be a share of"

    def build(self):
        for pin in self.pins:
            setattr(self, pin, FlowPort("electric"))
        if not 0 <= self.within < 1:
            self.refuse(f"within={self.within:g} is a share from 0 to under 1 (0.05: 5% either way)")
        if self.within and not self.ranged:
            self.refuse(f"within={self.within:g} would do nothing: {self.unranged}")
        if len(self.celsius) != 2 or not all(map(is_number, self.celsius)) or not -273 < self.celsius[0] <= self.celsius[1]:
            self.refuse(f"celsius={self.celsius} is the coldest and the hottest it is used at, in °C: (0, 60)")
        for value, facet, unit in ((self.most_volts, "peak_volts", "V"), (self.most_amps, "peak_amps", "A"),
                                   (self.most_watts, "heat", "W")):
            if value is not None:
                limit(self, facet, at_most=self.number(value, unit, "what it bears"))

    def refuse(self, why: str):
        raise ModelError(f"{type(self).__name__}: {why}", code="bad-call-args", source=self._source)

    def number(self, value, unit: str, what: str, least: float = 0.0) -> float:
        """`value` (a quantity of `unit`, or a plain number of it) over `least`, else refused."""
        got = in_unit(value, unit) if isinstance(value, Quantity) else value
        if not is_number(got) or not math.isfinite(got) or not got > least:
            self.refuse(f"{what} is {'a number' if not unit else unit} over {least:g}, got {value_text(value)}")
        return float(got)

    def valued(self, field: str, value, unit: str, what: str) -> tuple:
        """`(value, its spans as `field`)` of a number, a quantity or a `Between` of them, all over 0."""
        if not isinstance(value, Between):
            return self.number(value, unit, what), ()
        low, likely, high = (self.number(v, unit, what) for v in (value.least, value.likely, value.most))
        if not low <= likely <= high:
            self.refuse(f"{what} is Between(its least, its likely, its most), got {low:g}, {likely:g}, {high:g}")
        return likely, ((field, low, high),) if high > low else ()

    def element(self) -> CircuitElement | None:
        """It as it is solved; None for one that only names its junction (a `Ground`)."""
        raise NotImplementedError  # builtin-ok: a component of your own says what it is

    def _made(self, kind: str, value: float = 0.0, *, spans: tuple = (), **more) -> CircuitElement:
        if self.within and value:
            if any(field == "value" for field, _, _ in spans):
                self.refuse("within= and a Between are two ranges for one value: give one")
            spans = (("value", *sorted(value * (1 + sign * self.within) for sign in (-1, 1))), *spans)
        return CircuitElement(self.path, kind, tuple(self.pins), value, spans=spans, celsius=tuple(map(float, self.celsius)), **more)

    def _with_ohms(self, kind: str, value, unit: str, what: str, **more) -> CircuitElement:
        """One of a `value` with `ohms=` of its own in series."""
        value, spans = self.valued("value", value, unit, what)
        ohms, also = self.valued("ohms", self.ohms, "", "ohms=") if self.ohms else (0.0, ())
        return self._made(kind, value, spans=spans + also, ohms=ohms, **more)

    def _begins(self, unit: str) -> float | None:
        if self.begins is None:
            return None
        if not isinstance(self.begins, Quantity):
            self.refuse(f"begins= is in {unit}, like 12 * {unit}, got {value_text(self.begins)}")
        return self.number(self.begins, unit, "begins=", least=-math.inf)


class Ground(Component):
    """What every voltage is measured from: the junction its `pin` is at is at 0V. A circuit has one, or more joined by nothing
    but being at 0V."""

    pins = ("pin",)

    def element(self) -> None:
        return None


class Resistor(Component):
    """`ohms` between `a` and `b`."""

    ranged = True
    ohms = None

    def build(self):
        super().build()
        self.element()

    def element(self) -> CircuitElement:
        value, spans = self.valued("value", self.ohms, "", "ohms=")
        return self._made("resistor", value, spans=spans)


class Switch(Component):
    """A switch: `ohms` between `a` and `b` where it is `on`, 1GΩ where it is not. A sim says which: `given(self.key, closed=0)`."""

    ohms: float = 0.01
    on: bool = True

    def build(self):
        super().build()
        self.number(self.ohms, "", "ohms=")

    def element(self) -> CircuitElement:
        return self._made("resistor", 1.0 if self.on else 0.0, facet="closed", ohms=float(self.ohms))


class Lead(Component):
    """The wire of a cable of the design, `of` it: its resistance out and back (the `resistance` facet) between `a` and `b`. What
    passes in it is the cable's current, so its heat and its warmth follow from the circuit."""

    of = None

    def build(self):
        super().build()
        if not isinstance(self.of, Cable):
            self.refuse(f"of= is a cable of the design (circuit.Lead(of=self.feed)), got {value_text(self.of)}")

    def element(self) -> CircuitElement:
        return self._made("resistor", facet="resistance", cable=self.of.path)


class Capacitor(Component):
    """`farads` between `a` and `b`, with `ohms` of its own in series (its ESR). `begins`: the volts it holds as the state the
    circuit goes on in is looked for. A circuit that feeds itself has two, running and off, and is found off without it."""

    ranged = True
    farads = None
    ohms = None
    begins = None

    def build(self):
        super().build()
        self.element()

    def element(self) -> CircuitElement:
        return self._with_ohms("capacitor", self.farads, "", "farads=", begins=self._begins("V"))


class Inductor(Component):
    """`henries` between `a` and `b`, with its winding's `ohms` in series: the same at any current, unless `falls` gives its
    datasheet's curve, `((5 * A, 0.9), (10 * A, 0.7))` the shares of it left at each current. Or `turns` on a `core` (`circuit.T106_26`,
    a `circuit.CoilCore` of your own), whose maker's curves give its henries, how they fall and what the core loses. A coil that
    carries more than its curve is known to has no answer. `begins`: the amps in it, as a `Capacitor`'s."""

    ranged = True
    henries = None
    ohms = None
    falls = None
    turns: float = 0.0
    core = None
    begins = None

    def build(self):
        super().build()
        self.element()

    def element(self) -> CircuitElement:
        if self.core is None:
            if self.turns:
                self.refuse("turns= goes with core=, what they are wound on")
            coil = None if self.falls is None else coil_by(self._points())
            return self._with_ohms("inductor", self.henries, "", "henries=", coil=coil, begins=self._begins("A"))
        if not isinstance(self.core, CoilCore):
            self.refuse(f"core= is a circuit.CoilCore, got {value_text(self.core)}")
        if self.henries is not None or self.falls is not None or self.within:
            self.refuse("a coil's turns= on its core= give its henries, how they fall and how far off they may be: "
                        "leave out henries=, falls= and within=")
        turns, core = self.number(self.turns, "", "turns="), self.core
        value = core.nanohenries * 1e-9 * turns**2
        made = self._with_ohms("inductor", Between(value * (1 - core.within), value, value * (1 + core.within)), "", "turns=",
                               coil=coil_on(core, turns), begins=self._begins("A"))
        return replace(made, spans=(*made.spans, ("core_share", 1.0, core.loss_most))) if core.loss_most > 1 else made

    def _points(self) -> tuple:
        try:
            points = tuple((self.number(amps, "A", "falls='s amps"), float(share)) for amps, share in self.falls)
        except (TypeError, ValueError):
            points = ()
        amps, left = [0.0, *(p[0] for p in points)], [1.0, *(p[1] for p in points)]
        if not points or sorted(set(amps)) != amps or sorted(left, reverse=True) != left or not left[-1] > 0:
            self.refuse(f"falls= is the shares of its henries left at rising currents, ((5 * A, 0.9), (10 * A, 0.7)), got {self.falls!r}")
        return points


class Supply(Component):
    """Something that holds `plus` at `volts` over `minus` (a battery, a converter's output, a signal): steadily, or as its `wave`
    says (`SquareWave`, `SineWave`), less what its own `ohms` drop. A sim gives its volts: `given(self.battery, emf=10.5 * V)`."""

    pins = ("plus", "minus")
    ranged = True
    volts = 0 * V
    ohms = None
    wave = None

    def build(self):
        super().build()
        if self.wave is not None and not isinstance(self.wave, (SquareWave, SineWave)):
            self.refuse(f"wave= is a circuit.SquareWave or a circuit.SineWave, got {value_text(self.wave)}")
        self.element()

    def element(self) -> CircuitElement:
        wave = () if self.wave is None else self.wave.shape
        if isinstance(self.volts, Between) or in_unit(self.volts, "V") > 0:
            return self._with_ohms("supply", self.volts, "V", "volts=", facet="emf", wave=wave)
        ohms, spans = self.valued("ohms", self.ohms, "", "ohms=") if self.ohms else (0.0, ())
        return self._made("supply", in_unit(self.volts, "V"), spans=spans, facet="emf", ohms=ohms, wave=wave)


class CurrentDraw(Component):
    """Something that takes `amps` in at `plus` and out at `minus` whatever the voltage (a board, a regulator's input), down to
    0.1V, under which it takes less. The share `heats` of the power it takes becomes heat where it is. A sim gives
    what it takes: `given(self.radio, draw=0.8 * A)`."""

    pins = ("plus", "minus")
    ranged = True
    amps = None
    heats: float = 1.0

    def build(self):
        super().build()
        if not 0 <= self.heats <= 1:
            self.refuse(f"heats={self.heats:g} is a share from 0 to 1")
        self.element()

    def element(self) -> CircuitElement:
        value, spans = self.valued("value", self.amps, "A", "amps=")
        return self._made("draw", value, spans=spans, facet="draw", heats=float(self.heats))


# what a model's text may hold: its own lines, and the elements of a subcircuit. Not ngspice's commands, nor a file or a
# program it would open (`.include`, `.control`, an XSPICE `a` device)
_DOTTED = (".model", ".subckt", ".ends", ".param", ".func")
_ELEMENTS = "bcdefghijklmqrstvwx"
LETTERS = {"diode": "D", "bipolar": "Q", "mosfet": "M", "jfet": "J", "subcircuit": "X"}


class Device(Component):
    """A part its maker gives a SPICE model of: a transistor, an op amp, a regulator. `kind` is what the model describes
    ("diode", "bipolar", "mosfet", "jfet" or "subcircuit"), `model` its name, `text` the model itself (`.model` or
    `.subckt` lines, as published, with where they are from in a `*` line), `settings` what follows the name ("W=1 L=1u"),
    `values` those of them with a range: `values={"RS": circuit.Between(0.03, 0.04, 0.056)}` for a model whose line ends
    `params: RS=0.04`. `pins` are its flow ports, in the model's own order: ("drain", "gate", "source", "bulk")."""

    pins = ()
    kind: str = "subcircuit"
    model: str = ""
    text: str = ""
    settings: str = ""
    values = None
    unranged = "say which of its model's values has a range, values={\"RS\": circuit.Between(0.03, 0.04, 0.056)}"

    def build(self):
        if len(self.pins) < 2 or not all(isinstance(p, str) and p.isidentifier() for p in self.pins):
            self.refuse(f"pins= is the names of its pins in its model's order: (\"in_\", \"out\", \"common\"), got {self.pins!r}")
        super().build()
        if self.kind not in LETTERS:
            self.refuse(f"kind= is one of {', '.join(LETTERS)}, got {self.kind!r}")
        for name, given in (("model", self.model), ("settings", self.settings)):
            if "\n" in given:
                self.refuse(f"{name}= is one line")
        for line in map(str.strip, self.text.splitlines()):
            word = line.split()[0].lower() if line else ""
            if word and word[0] not in f"*+;{_ELEMENTS}" and word not in _DOTTED:
                self.refuse(f"its text has the line {line!r}: a model is made of {', '.join(_DOTTED)} lines and the elements of a "
                            f"subcircuit (put what an .include names in the text itself)")
        opens = "subckt" if self.kind == "subcircuit" else "model"
        if not self.model or not re.search(rf"^\s*\.{opens}\s+{re.escape(self.model)}(\s|\()", self.text, re.I | re.M):
            self.refuse(f"its text has no .{opens} {self.model or '<model=>'}")
        if self.values is not None and not isinstance(self.values, dict):
            self.refuse(f"values= is what it gives its model by name, {{\"RS\": 0.04}}, got {value_text(self.values)}")
        takes = re.search(rf"^\s*\.{opens}\s+{re.escape(self.model)}\b.*(\n\+.*)*", self.text, re.I | re.M).group()
        for name in self.values or ():
            if not isinstance(name, str) or not name.isidentifier():
                self.refuse(f"values= has {name!r}, which is no name")
            if self.kind == "subcircuit" and not re.search(rf"\b{name}\s*=", takes, re.I):
                self.refuse(f"its .subckt line does not take {name}: end it with params: {name}=<its usual value>")
        self.element()

    def element(self) -> CircuitElement:
        given = {name: self.valued(name, value, "", f"values= {name}") for name, value in (self.values or {}).items()}
        return self._made("device", model=(LETTERS[self.kind], self.model, self.settings, self.text.strip()),
                          values=tuple((name, value) for name, (value, _) in given.items()),
                          spans=tuple(s for _, spans in given.values() for s in spans))


class Diode(Component):
    """A diode from `a` (its anode) to `b`: it drops `drop` at `amps`, by the Shockley law with the ideality `n` (1 to 2), and
    carries no more than a leak the other way until `breaks`, its reverse breakdown (None: never). For one with a published SPICE
    model, and where its switching or its warmth matters, use that (`Device`)."""

    drop: Quantity = 0.7 * V
    amps = None
    n: float = 1.8
    breaks = None

    def build(self):
        super().build()
        self.number(self.drop, "V", "drop=")
        self.number(self.amps, "A", "amps= (the current it drops drop= at)")
        self.number(self.n, "", "n=")
        if self.breaks is not None:
            self.number(self.breaks, "V", "breaks=")

    def element(self) -> CircuitElement:
        drop, amps = in_unit(self.drop, "V"), self.number(self.amps, "A", "amps=")
        leak = amps / math.expm1(drop / (self.n * BOLTZMANN * 298.15))
        ends = "" if self.breaks is None else f" BV={self.number(self.breaks, 'V', 'breaks='):.9g} IBV={amps / 1000:.9g}"
        name = f"D{leak:.6e}N{self.n:g}{ends}".translate(str.maketrans("+-. =", "pmp__"))
        return self._made("device", model=("D", name, "", f".model {name} D(IS={leak:.9g} N={self.n:.9g} TNOM=25{ends})"))


__all__ = ["BOLTZMANN", "Between", "Capacitor", "Component", "CurrentDraw", "Device", "Diode", "ELECTRIC", "CircuitElement", "Ground", "Inductor",
           "Lead", "OPEN", "Resistor", "SineWave", "SquareWave", "Supply", "Switch", "wave_at", "wave_mean"]

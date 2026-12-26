"""Running ngspice (`NGSPICE`, an outside program: `aicad.analysis.program`) on one circuit: a `CircuitCase` written as its
netlist, the voltage of every junction and the current of every pin read back.

- `settled(case)`: the state a circuit goes on in. One with steady supplies has an operating point. One with a wave repeats:
  it is run until what every capacitor and inductor takes in over a while it gives back, then read over that while.
- `started(case, over)`: what happens from nothing stored, its supplies coming on at once.

Each answer is held to tests ngspice does not make itself, worked out here from the case: the currents that meet at every
junction add up, and every component follows its own law (a resistor's volts are its ohms times its amps, what a capacitor
takes in shows in its volts). A netlist that says something else than the design does not pass for the design.

Pure Python and numpy: never imports OCP or `aicad.kernel`."""
import re
from collections.abc import Callable
from concurrent.futures import ThreadPoolExecutor
from dataclasses import dataclass, replace
from fractions import Fraction
from math import lcm

import numpy as np

from aicad.analysis.facets import AnalysisError
from aicad.analysis.program import Program, ProgramError, ProgramRun, Settled
from aicad.kits.circuit.components import wave_at, wave_mean
from aicad.strength.frame import usable_cores

NGSPICE = Program(
    "ngspice", "ngspice", says=r"ngspice-(\d+)", tried=("42",),
    install="Ubuntu: apt install ngspice; macOS: brew install ngspice",
    failed=r"Error[: ].{0,400}|run simulation\(s\) aborted",
    unsettled=r"singular matrix[^\n]*|no convergence[^\n]*|(?i:timestep too small)[^\n]*|iteration limit reached[^\n]*")
FINE = 200  # steps of a wave's period, at least
HALVINGS = 4  # times the steps are made half as long, at most, for the highest and the lowest to settle
START = 1000  # steps of a start, at least
FIRST, MOST = 16, 16384  # periods run before the first look, and in all
TOGETHER = 256  # of the shortest wave's periods, the most that several may take to come round together
BALANCED = 1e-3  # the share of the current at a junction that may not add up
LAWFUL = 1e-2  # how far a component may be from its own law, of its volts or its charge
RETURNED = 2e-3  # the share of what a capacitor or an inductor takes in that it may keep
STEADY = 5e-3  # how much a voltage or a current may still change from one half of what is read to the other: a highest one
# comes out that much apart by where the steps fall
STEPPED = 2e-2  # how much a step half as long may change a highest or a lowest
FLUX = 1e-3  # A into the capacitor that stands for a coil's flux, a volt across the coil
LEAST_AMPS, LEAST_VOLTS = 1e-6, 1e-4  # under these a share is taken of these


@dataclass(frozen=True)
class CircuitCase:
    """A circuit to solve: its `elements` (`components.CircuitElement`), the junction of each one's pins (`nodes`, numbers, 0 the
    ground's) and how warm it is (`celsius`)."""

    elements: tuple
    nodes: tuple
    celsius: float = 25.0

    @property
    def count(self) -> int:
        return 1 + max(n for pins in self.nodes for n in pins)

    @property
    def waved(self) -> bool:
        return any(e.wave for e in self.elements)

    def name_of(self, node: int) -> str:
        """A junction in the design's words: a pin at it."""
        return next(f"{e.path}.{pin}" for e, at in zip(self.elements, self.nodes) for pin, n in zip(e.pins, at) if n == node)


@dataclass(frozen=True, eq=False)
class CircuitRun:
    """What a circuit did at `times` (s; one, 0, for an operating point): `volts` (junctions, times) and each element's
    `amps` into each pin (a list of (pins, times))."""

    case: CircuitCase
    times: np.ndarray
    volts: np.ndarray
    amps: tuple

    def across(self, i: int) -> np.ndarray:
        """The voltage of the first pin of element `i` over its second."""
        a, b = self.case.nodes[i][:2]
        return self.volts[a] - self.volts[b]

    def mean(self, values: np.ndarray) -> np.ndarray:
        """`values` (..., times) over the time it is read for."""
        if len(self.times) == 1:
            return values[..., 0]
        return np.trapezoid(values, self.times, axis=-1) / (self.times[-1] - self.times[0])

    def swing(self, values: np.ndarray) -> np.ndarray:
        """How far `values` (..., times) go from their lowest to their highest each time round, on average over the times it goes
        round: what a solver's steps let the whole wave drift by, over many, is not its swing."""
        waves = periods(self.case)
        if waves is None:
            return np.ptp(values, axis=-1)
        rounds = max(round((self.times[-1] - self.times[0]) / waves[1]), 1)
        begins = np.searchsorted(self.times, np.linspace(self.times[0], self.times[-1], rounds + 1)[:-1])
        return (np.maximum.reduceat(values, begins, axis=-1) - np.minimum.reduceat(values, begins, axis=-1)).mean(axis=-1)

    def heat(self, i: int) -> float:
        """What element `i` turns into heat, W: its resistance's, for one that stores or supplies; the power it takes, for
        one that uses it."""
        e, amps = self.case.elements[i], self.amps[i]
        if e.kind in ("capacitor", "inductor", "supply"):
            return float(self.mean(amps[0] ** 2)) * e.ohms + self.core_heat(i)
        return e.heats * self.taken(i)

    def taken(self, i: int) -> float:
        """The power element `i` takes in at its pins, on average, W."""
        return float(self.mean(sum(self.volts[n] * self.amps[i][k] for k, n in enumerate(self.case.nodes[i]))))

    def core_heat(self, i: int) -> float:
        """What the core of element `i`, an inductor, turns into heat, W, by its maker's curve: its whole swing, once every shortest
        wave of the circuit's. The curves are for a sine; and nothing in the circuit gives this heat, which is reckoned after it."""
        e, waves = self.case.elements[i], periods(self.case)
        if e.coil is None or waves is None:
            return 0.0
        return e.core_share * e.coil.watts(e.value * float(self.swing(e.coil.flux_at(self.amps[i][0]))), 1 / waves[0])

    def part(self, begin: float, end: float) -> "CircuitRun":
        """It from `begin` to `end` (shares of its time)."""
        at = self.times[0] + np.array([begin, end]) * (self.times[-1] - self.times[0])
        own = (self.times >= at[0]) & (self.times <= at[1])
        return replace(self, times=self.times[own], volts=self.volts[:, own], amps=tuple(a[:, own] for a in self.amps))


# --- what goes out -------------------------------------------------------------------------------------------------


def _supplied(e, steady: bool) -> str:
    """A supply's volts as ngspice takes them: what they are on average, where the answer sought is `steady`."""
    if steady or not e.wave:
        return f"DC {e.value * wave_mean(e.wave):.12g}"
    kind, period, edge, stays, after = e.wave
    if kind == "sine":
        return f"SIN(0 {e.value:.12g} {1 / period:.15g})"
    if after + 2 * edge + stays > period * (1 + 1e-9):  # on as its period begins: the same wave, by when it is off
        off = period - 2 * edge - stays
        return f"PULSE({e.value:.12g} 0 {after - off - edge:.12g} {edge:.12g} {edge:.12g} {off:.12g} {period:.15g})"
    return f"PULSE(0 {e.value:.12g} {after:.12g} {edge:.12g} {edge:.12g} {stays:.12g} {period:.15g})"


def _lines(i: int, e, steady: bool, stored: float | None) -> list:
    """CircuitElement `i` between its own nodes `p<i>_<pin>`, each a meter away from its junction."""
    pins = [f"p{i}_{k}" for k in range(len(e.pins))]
    if e.kind == "device":
        letter, name, settings, _ = e.model
        given = " ".join(f"{n}={v:.12g}" for n, v in e.values)
        return [f"{letter}{i} {' '.join(pins)} {name} {settings} {given}".rstrip()]
    a, b = pins
    if e.kind == "resistor":
        return [f"R{i} {a} {b} {e.value:.12g}"]
    if e.kind == "draw":
        return [f"B{i} {a} {b} I={e.value:.12g}*max(0,min(1,V({a},{b})*10))"]
    inner, more = f"q{i}" if e.ohms else b, [f"RS{i} q{i} {b} {e.ohms:.12g}"] if e.ohms else []
    if e.coil:  # its flux, in amps of the inductance it begins with, is the volts of a capacitor its own volts charge
        begun = "" if stored is None else f" IC={float(e.coil.flux_at(stored)):.12g}"
        curve = ", ".join(f"{x:.9g}, {y:.9g}" for y, x in zip(*e.coil.both_ways))
        return [f"BF{i} 0 f{i} I=V({a},{inner})*{FLUX:g}", f"CF{i} f{i} 0 {e.value * FLUX:.12g}{begun}",
                f"BL{i} {a} {inner} I=pwl(V(f{i}), {curve})", *more]
    begun = "" if stored is None else f" IC={stored:.12g}"
    what = {"capacitor": f"C{i} {a} {inner} {e.value:.12g}{begun}", "inductor": f"L{i} {a} {inner} {e.value:.12g}{begun}",
            "supply": f"V{i} {a} {inner} {_supplied(e, steady)}"}[e.kind]
    return [what, *more]


def _node(n: int) -> str:
    """A junction's name in a netlist: the ground's is ngspice's own, 0."""
    return f"n{n}" if n else "0"


def netlist(case: CircuitCase, ask: str, *, steady: bool = False, stored: tuple | None = None) -> str:
    """`case` as ngspice's input, asked for `ask` (".op", ".tran ..."). `stored`: the volts of each capacitor and the amps of
    each inductor it begins with, by element."""
    # in time, by Gear's method: the trapezoidal rule rings where an ideal switch lets go of a coil. And by the KLU solver: with
    # the older one, one in three converters of random values came to a stop at a fast edge, its steps too small to go on
    how = "RELTOL=1e-5 ABSTOL=1e-12 VNTOL=1e-8" if ask == ".op" else "RELTOL=1e-4 ABSTOL=1e-9 VNTOL=1e-6 METHOD=GEAR KLU"
    lines = ["* a circuit of an aicad design", f".options TEMP={case.celsius:.9g} {how}"]
    models: dict = {}
    for i, (e, at) in enumerate(zip(case.elements, case.nodes)):
        lines += [f"* {e.path}", *(f"VM{i}_{k} {_node(n)} p{i}_{k} 0" for k, n in enumerate(at)),
                  *_lines(i, e, steady, None if stored is None else stored[i])]
        if e.kind == "device":
            _, name, _, text = e.model
            if models.setdefault(name.lower(), text) != text:
                raise AnalysisError(f"{e.path}: two different models are called {name}: give one another name", path=e.path,
                                    code="bad-call-args")
    lines += dict.fromkeys(models.values())
    lines += [f".save v(n{n})" for n in range(1, case.count)]
    lines += [f".save i(vm{i}_{k})" for i, at in enumerate(case.nodes) for k in range(len(at))]
    return "\n".join([*lines, ask, ".end"]) + "\n"


# --- what comes back -----------------------------------------------------------------------------------------------


def read_raw(data: bytes) -> dict:
    """An ngspice raw file's one plot: name -> its values."""
    head, _, body = data.partition(b"Binary:\n")
    names = re.findall(r"^\t\d+\t(\S+)\t", head.decode(errors="replace"), re.M)
    if not names or not body or len(body) % (8 * len(names)):
        raise ProgramError("ngspice wrote no whole answer", code="program-unsettled")
    rows = np.frombuffer(body, "<f8").reshape(-1, len(names))
    return dict(zip(names, rows.T))


def _run(run: ProgramRun, case: CircuitCase, label: str, ask: str, **how) -> tuple:
    """`(its CircuitRun, what ngspice said)`."""
    (run.folder / f"{label}.cir").write_text(netlist(case, ask, **how))
    try:
        said = run.do("ngspice", "-n", "-b", "-r", f"{label}.raw", f"{label}.cir")
    except ProgramError as err:
        raise ProgramError(_worded(str(err), case), code=err.code) from None
    got = read_raw((run.folder / f"{label}.raw").read_bytes())
    try:
        volts = np.array([got[f"v(n{n})"] for n in range(1, case.count)])
        volts = np.vstack([np.zeros((1, volts.shape[1])), volts])
        amps = tuple(np.array([got[f"i(vm{i}_{k})"] for k in range(len(at))]) for i, at in enumerate(case.nodes))
    except KeyError as gone:
        raise ProgramError(f"ngspice gave no {gone}", code="program-unsettled") from None
    return CircuitRun(case, got.get("time", np.zeros(volts.shape[1])), volts, amps), said


def _worded(said: str, case: CircuitCase) -> str:
    """ngspice's words with the design's names for what it calls nodes and elements."""
    def own(m) -> str:
        i = int(m[2] or m[3])
        return case.name_of(i) if m[1] else case.elements[i].path if i < len(case.elements) else m[0]
    return re.sub(r"\b(?:(n)(\d+)|(?:vm|[a-z]{1,2})(\d+)(?:_\d+)?)\b(?=#branch|\s|$|:)", own, said)


# --- what shows that it is done ------------------------------------------------------------------------------------


def _unbalanced(got: CircuitRun) -> float:
    """The largest share of the current at any junction that does not add up."""
    left, whole = np.zeros_like(got.volts), np.zeros_like(got.volts)
    for at, amps in zip(got.case.nodes, got.amps):
        for n, one in zip(at, amps):
            left[n] += one
            whole[n] += np.abs(one)
    inner = slice(1, None)  # at the ground too, but that is the sum of the others
    return float((np.abs(left[inner]).max(axis=1) / (whole[inner].max(axis=1) + LEAST_AMPS)).max(initial=0.0))


def _law(got: CircuitRun, i: int) -> float:
    """How far element `i` is from its own law, as a share of its volts, its charge or its flux; 0 for a device, whose law is
    its model's."""
    e, amps = got.case.elements[i], got.amps[i][0]
    volts = got.across(i)
    if e.kind == "device":
        return 0.0
    most = max(float(np.abs(got.volts[list(got.case.nodes[i])]).max()), LEAST_VOLTS)
    if e.kind == "resistor":
        return float(np.abs(volts - amps * e.value).max()) / most
    if e.kind == "supply":
        return float(np.abs(volts - e.value * wave_at(e.wave, got.times) - amps * e.ohms).max()) / max(most, abs(e.value))
    if e.kind == "draw":
        return float(np.abs(amps - e.value * np.clip(volts * 10, 0, 1)).max()) / max(e.value, LEAST_AMPS)
    kept = volts - amps * e.ohms  # over a capacitor itself, or an inductor itself
    if len(got.times) == 1:
        return float(abs(amps[0])) / LEAST_AMPS if e.kind == "capacitor" else float(abs(kept[0])) / most
    held = e.coil.flux_at(amps) if e.coil else amps
    rate, state, floor = (amps, kept, LEAST_VOLTS) if e.kind == "capacitor" else (kept, held, LEAST_AMPS)
    steps = np.diff(got.times)
    taken = np.concatenate([[0.0], np.cumsum((rate[1:] + rate[:-1]) / 2 * steps)]) / e.value
    moved = state - state[0]
    return float(np.abs(moved - taken).max()) / max(float(np.abs(state).max()), floor)


def _kept(got: CircuitRun) -> float:
    """The largest share of what passes a capacitor or an inductor that it keeps over the time: what still builds up."""
    out = 0.0
    for i, e in enumerate(got.case.elements):
        if e.kind == "capacitor":
            near = [np.abs(amps[k]) for at, amps in zip(got.case.nodes, got.amps) for k, n in enumerate(at)
                    if n in got.case.nodes[i]]
            passes = max(float(got.mean(one)) for one in near)
            out = max(out, abs(float(got.mean(got.amps[i][0]))) / (passes + LEAST_AMPS))
        elif e.kind == "inductor":
            own = got.across(i) - got.amps[i][0] * e.ohms
            most = max(float(got.mean(np.abs(got.volts[n]))) for n in got.case.nodes[i])
            out = max(out, abs(float(got.mean(own))) / (most + LEAST_VOLTS))
    return out


def figures(got: CircuitRun) -> np.ndarray:
    """What a circuit is judged by, one after another: the mean, the least, the most and the swing of each junction's
    voltage; the mean current into each pin; each element's heat, the most volts across its pins and the most amps in one."""
    out = [got.mean(got.volts), got.volts.min(axis=1), got.volts.max(axis=1), got.swing(got.volts), *(got.mean(a) for a in got.amps)]
    for i, (at, amps) in enumerate(zip(got.case.nodes, got.amps)):
        own = got.volts[list(at)]
        out.append(np.array([got.heat(i), float((own.max(axis=0) - own.min(axis=0)).max()), float(np.abs(amps).max())]))
    return np.concatenate(out)


def scales(got: CircuitRun) -> np.ndarray:
    """How large each of `figures` is counted as, for a change in it to be a share: a mean, as what it is the mean of (a
    capacitor's current comes to nothing, but is no better known for that); none less than a thousandth of the most in the circuit, a swing
    than a tenth of that."""
    volts = max(float(np.abs(got.volts).max()), LEAST_VOLTS)
    amps = max(max(float(np.abs(a).max()) for a in got.amps), LEAST_AMPS)
    n = sum(len(at) for at in got.case.nodes)
    floor = np.concatenate([np.full(3 * got.case.count, volts), np.full(got.case.count, 0.1 * volts), np.full(n, amps),
                            np.tile((volts * amps, volts, amps), len(got.case.nodes))]) * 1e-3
    size = np.abs(figures(got))
    size[:got.case.count] = got.mean(np.abs(got.volts))
    size[4 * got.case.count:4 * got.case.count + n] = np.concatenate([got.mean(np.abs(a)) for a in got.amps])
    return np.maximum(size, floor)


def _change(a: CircuitRun, b: CircuitRun, read=figures, scale=scales) -> float:
    """The largest share by which any figure that `read` gives differs between two runs of a circuit, each counted as large as
    `scale` says."""
    return float((np.abs(read(a) - read(b)) / np.maximum(scale(a), scale(b))).max())


def _past(got: CircuitRun) -> float:
    """The most current in any coil with a curve, as a share of the curve's last."""
    return max((float(np.abs(a[0]).max()) / e.coil.amps[-1] for e, a in zip(got.case.elements, got.amps) if e.coil), default=0.0)


def _signs(got: CircuitRun) -> tuple:
    return (Settled("the share of the current at a junction that does not add up:", _unbalanced(got), BALANCED),
            Settled("how far a component is from its own law:", max(_law(got, i) for i in range(len(got.case.elements))), LAWFUL),
            Settled("a coil's current, as a share of the most its curve is known to:", _past(got), 1.0))


# --- the state it goes on in ----------------------------------------------------------------------------------------


def stored_in(got: CircuitRun) -> tuple:
    """What each capacitor (its volts) and inductor (its amps) holds at the end of `got`; 0 for the rest."""
    out = []
    for i, e in enumerate(got.case.elements):
        amps = float(got.amps[i][0][-1])
        out.append(float(got.across(i)[-1]) - amps * e.ohms if e.kind == "capacitor" else amps if e.kind == "inductor" else 0.0)
    return tuple(out)


def periods(case: CircuitCase) -> tuple | None:
    """`(the shortest period of its waves, the one it repeats after)`, s; None where every supply is steady."""
    every = sorted({e.wave[1] for e in case.elements if e.wave})
    if not every:
        return None
    shares = [Fraction(p / every[0]).limit_denominator(100) for p in every]
    if any(abs(float(s) * every[0] / p - 1) > 1e-9 for s, p in zip(shares, every)):
        shares = [Fraction(TOGETHER + 1)]
    whole = Fraction(lcm(*(s.numerator for s in shares)), 1)
    if whole > TOGETHER:
        raise AnalysisError(f"its waves ({', '.join(f'{p:g}s' for p in every)}) come round together only after more than "
                            f"{TOGETHER} of the shortest: solve them in circuits of their own, or give them periods that divide",
                            code="bad-call-args")
    return every[0], float(whole) * every[0]


def _repeating(run: ProgramRun, case: CircuitCase, label: str, begun: tuple | None) -> tuple:
    """`(the CircuitRun it is read over, its signs, what ngspice said)` of a circuit with waves: run on, twice as long each time,
    until its last quarter gives back what it takes in and its two halves agree."""
    short, whole = periods(case)
    if begun is None:
        begun = stored_in(_run(run, case, f"{label}-mean", ".op", steady=True)[0])
        begun = tuple(b if e.begins is None else e.begins for b, e in zip(begun, case.elements))
    count, done = FIRST, 0
    while True:
        length, read = count * whole, max(count // 4, 2) * whole
        step = short / FINE
        got, _ = _run(run, case, label, f".tran {step:.9g} {length:.15g} {length - read:.15g} {step:.9g} UIC", stored=begun)
        begun, done = stored_in(got), done + count * whole / short
        kept, change = _kept(got), _change(got.part(0, 0.5), got.part(0.5, 1))
        if kept <= RETURNED and change <= STEADY or done >= MOST:
            break
        count *= 2
    for _ in range(HALVINGS):
        step, rougher = step / 2, got
        got, said = _run(run, case, label, f".tran {step:.9g} {2 * read:.15g} {read:.15g} {step:.9g} UIC", stored=begun)
        begun, stepped = stored_in(got), _change(rougher, got)
        if stepped <= STEPPED:
            break
    signs = (Settled("the share of what it takes in that a capacitor or an inductor keeps:", max(kept, _kept(got)), RETURNED),
             Settled("the change from one half of the time read to the other:", change, STEADY),
             Settled("the change where the steps are half as long:", stepped, STEPPED))
    # its laws over one time round: what the points of a steep wave leave out adds up over many
    return got, (*_signs(got.part(0, whole / read)), *signs), said


def _settled(run: ProgramRun, case: CircuitCase, label: str, begun: tuple | None = None) -> tuple:
    if periods(case) is not None:
        return _repeating(run, case, label, begun)
    if first := next((e.path for e in case.elements if e.begins is not None), None):
        raise AnalysisError(f"{first}: begins= is for a circuit with a wave in it: a steady one is solved as it stands", path=first,
                            code="bad-call-args")
    got, said = _run(run, case, label, ".op")
    return got, _signs(got), said


def _started(run: ProgramRun, case: CircuitCase, label: str, over: float, read, scale) -> tuple:
    """`(CircuitRun, signs, said)` of the first `over` s from nothing stored, settled in what is asked of it (`_change`): a
    current that has no end as a supply comes on matters to its own peak, and to no voltage."""
    waves = periods(case)
    step = over / START if waves is None else min(over / START, waves[0] / FINE)
    empty = (0.0,) * len(case.elements)
    rough, _ = _run(run, case, label, f".tran {step:.9g} {over:.15g} 0 {step:.9g} UIC", stored=empty)
    fine, said = _run(run, case, label, f".tran {step / 2:.9g} {over:.15g} 0 {step / 2:.9g} UIC", stored=empty)
    return fine, (*_signs(fine), Settled("the change where the steps are half as long:", _change(rough, fine, read, scale), STEPPED)), said


# --- many at once --------------------------------------------------------------------------------------------------


@dataclass(frozen=True)
class Solving:
    """How the cases of one question are run: `over` (s) a start's length, None for the state a circuit goes on in; `read` and
    `scale` what is asked of a start (`_change`)."""

    run: ProgramRun
    over: float | None = None
    read: Callable = figures
    scale: Callable = scales

    def each(self, cases: list, first: int = 0, begun: tuple | None = None) -> list:
        """`(CircuitRun, signs, said)` of each of `cases`, side by side."""
        def one(k: int) -> tuple:
            label = f"c{first + k}"
            if self.over is not None:
                return _started(self.run, cases[k], label, self.over, self.read, self.scale)
            return _settled(self.run, cases[k], label, begun)
        with ThreadPoolExecutor(min(len(cases), usable_cores())) as pool:
            return list(pool.map(one, range(len(cases))))


def worst_of(signs: list) -> tuple:
    """The signs of many runs as one's: each at its worst."""
    return tuple(replace(same[0], left=max((s.left for s in same), key=lambda x: (x != x, x))) for same in zip(*signs))


LEFT_OUT = r"unrecognized parameter \(([^)]+)\)"


def left_out(said: str) -> str:
    """What ngspice said it does not know in a model, and leaves out."""
    return ", ".join(sorted(set(re.findall(LEFT_OUT, said))))


__all__ = ["CircuitCase", "CircuitRun", "NGSPICE", "Solving", "figures", "left_out", "netlist", "periods",
           "read_raw", "scales", "stored_in", "worst_of"]

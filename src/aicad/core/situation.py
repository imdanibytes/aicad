"""Situations: what happens to a design, kept apart from what it is.

A thing says how it behaves and what it must hold to, once, in its build():

    limit(self, "temperature", at_most=74 * degC)
    limit(self.outlet, "pressure", at_most=14 * bar)

A **sim** says what the outside world does, and nothing the design could work out for itself. An assembly's `sims()`
yields them, as `checks()` yields checks:

    def sims(self):
        yield Sim("normal day", given(self.room, temperature=24 * degC), given(self.plug, voltage=230 * V))
        yield Sim("door left open", given(self.room, temperature=24 * degC), over=8 * hour, phases=[
            Phase("open", given(self.door, openness=1.0), at=1 * hour, lasting=2 * minute)])

Each `given` is a facet of an entity (`aicad help analyses`), as an analysis would write it: in that sim it is the
facet's writer there. Every limit is read in every sim, in each of its phases, and at rest (no sim's givens, each facet's own fallback), so a
design with no sim is checked as it always was; every other check that reads a facet runs again in each too. A sim without `over` is a list of
settled phases; one with it runs in time, a phase's givens holding from `at` for `lasting`.

What it all stands in (its air, how warm, how high, which planet) is said for a whole sim, or a settled phase of it, by
`surroundings=Surroundings(...)` (`aicad.core.surroundings`). Every check that reads the air or gravity runs again there.

A **sweep** is not a sim: it is one sim run again with one value varied (`aicad sim`).

Pure Python: never imports OCP or `aicad.kernel`."""
from collections.abc import Callable
from dataclasses import dataclass, field, replace
from typing import Protocol, runtime_checkable

from aicad.core.graph import ModelError
from aicad.core.noted import Record, note
from aicad.core.surroundings import FACTORY, Surroundings
from aicad.core.units import Quantity, value_text
from aicad.errors import caller_source

SERVICE = "service"  # what is going on in a case that is no process's


def _bad(message: str, source: str | None) -> ModelError:
    return ModelError(message, code="bad-sim", source=source)


@runtime_checkable
class Subject(Protocol):
    """What a kit's own object is to a `given` or a `limit` (a linkage, whose `turn` a sim gives): the `part` whose tree it is
    in, and the `entity` it is, `(kind, path)` of a kind its kit reads (`Kit.entities`)."""

    part: object
    entity: tuple


@dataclass(frozen=True)
class Given:
    """`facet` of `subject` (a part, a thing, a port, a flow port) is `value` in a sim or a phase of it."""

    subject: object
    facet: str
    value: object
    source: str | None = field(default=None, compare=False)


def given(subject, **values) -> tuple:
    """One `Given` for each facet named: `given(self.room, temperature=24 * degC)`."""
    source = caller_source()
    if not values:
        raise _bad("given() names what is given: given(self.room, temperature=24 * degC)", source)
    return tuple(Given(subject, name, value, source) for name, value in values.items())


def _flat(items, what: str, source: str | None) -> tuple:
    out = []
    for item in items:
        for g in item if isinstance(item, tuple) else (item,):
            if not isinstance(g, Given):
                raise _bad(f"{what} takes given(subject, facet=value), got {value_text(g)}", source)
            out.append(g)
    seen = {}
    for g in out:
        if (id(g.subject), g.facet) in seen:
            raise _bad(f"{what} gives {g.subject}'s {g.facet} twice", source)
        seen[id(g.subject), g.facet] = g
    return tuple(out)


def _time(value, what: str, source: str | None) -> float | None:
    if value is None:
        return None
    if not isinstance(value, Quantity) or value.dim != "time" or value.value < 0:
        raise _bad(f"{what} is a time, like 2 * minute, got {value_text(value)}", source)
    return value.value


def _around(value, what: str, source: str | None) -> Surroundings:
    if value is not None and not isinstance(value, Surroundings):
        raise _bad(f"{what}'s surroundings is Surroundings(altitude=3000 * m), got {value_text(value)}", source)
    return value or Surroundings()


@dataclass(frozen=True, init=False)
class Phase:
    """One phase of a sim: its givens and `surroundings`, over the sim's own. In time, from `at` for `lasting` (seconds)."""

    name: str
    givens: tuple
    at: float | None
    lasting: float | None
    surroundings: Surroundings

    def __init__(self, name: str, *givens, at=None, lasting=None, surroundings=None):
        source = caller_source()
        object.__setattr__(self, "name", name)
        object.__setattr__(self, "givens", _flat(givens, f"phase {value_text(name)}", source))
        object.__setattr__(self, "at", _time(at, f"phase {value_text(name)}'s at", source))
        object.__setattr__(self, "lasting", _time(lasting, f"phase {value_text(name)}'s lasting", source))
        object.__setattr__(self, "surroundings", _around(surroundings, f"phase {value_text(name)}", source))


def _placed(phase: Phase, over: float | None, sim: str, source: str | None) -> None:
    """Refuse a phase in time that is not inside its sim."""
    where = f"sim {value_text(sim)}: phase {value_text(phase.name)}"
    if phase.lasting is not None and (phase.at is None or phase.lasting == 0):
        raise _bad(f"{where}: lasting= is how long it holds from its at=, more than 0", source)
    if phase.at is not None and over is not None and phase.at + (phase.lasting or 0.0) > over:
        raise _bad(f"{where} runs past the end of the sim ({over:g}s)", source)


def _apart(phases: tuple, over: float, sim: str, source: str | None) -> None:
    """Refuse two phases that give one value of one thing at the same time."""
    def end(p: Phase) -> float:
        return over if p.lasting is None else p.at + p.lasting
    for k, a in enumerate(phases):
        for b in phases[k + 1:]:
            both = {(id(g.subject), g.facet) for g in a.givens} & {(id(g.subject), g.facet) for g in b.givens}
            if both and a.at < end(b) and b.at < end(a):
                raise _bad(f"sim {value_text(sim)}: phases {value_text(a.name)} and {value_text(b.name)} give the same thing "
                           f"at the same time", source)


@dataclass(frozen=True, init=False)
class Sim:
    """A named situation (the module docstring): its givens, its `phases` (none: the one its givens describe) and,
    in time, how long it runs (`over`, seconds) and what it begins from (`start`: the food at 4 °C, a switch on), where that
    is not what its own givens settle to. `doing`: words for what the design does in it ("cooling"), for the limits that
    hold only then (`limit(during=)`)."""

    name: str
    givens: tuple
    phases: tuple
    over: float | None
    start: tuple
    doing: tuple
    surroundings: Surroundings
    source: str | None = field(compare=False)

    def __init__(self, name: str, *givens, phases=(), over=None, start=(), doing=(), surroundings=None):
        source = caller_source()
        if not isinstance(name, str) or not name:
            raise _bad(f"a sim's name says what happens, like \"hot day\", got {value_text(name)}", source)
        phases = tuple(phases)
        if not all(isinstance(s, Phase) for s in phases):
            raise _bad(f"sim {value_text(name)}: phases is a list of Phase(name, given(...))", source)
        over = _time(over, f"sim {value_text(name)}'s over", source)
        if len({s.name for s in phases}) != len(phases):
            raise _bad(f"sim {value_text(name)}: two of its phases have one name", source)
        if over is not None and over == 0:
            raise _bad(f"sim {value_text(name)}: over= is how long it runs, more than 0", source)
        for s in phases:
            _placed(s, over, name, source)
            if (s.at is None) != (over is None):
                raise _bad(f"sim {value_text(name)}: a phase's at= goes with the sim's over= (phase "
                           f"{value_text(s.name)})", source)
            if over is not None and s.surroundings:
                raise _bad(f"sim {value_text(name)}: its surroundings hold all through a sim in time: say them on the sim, not on phase "
                           f"{value_text(s.name)}", source)
        surroundings = _around(surroundings, f"sim {value_text(name)}", source)
        start = _flat(start, f"sim {value_text(name)}'s start", source)
        if start and over is None:
            raise _bad(f"sim {value_text(name)}: start= is what it begins from, for a sim in time (over=8 * hour)", source)
        doing = (doing,) if isinstance(doing, str) else tuple(doing)
        if not givens and not phases and over is None and not surroundings:
            raise _bad(f"sim {value_text(name)} gives nothing: say what happens, given(self.room, temperature=35 * degC)", source)
        if over is not None:
            _apart(phases, over, name, source)
        for k, v in (("name", name), ("givens", _flat(givens, f"sim {value_text(name)}", source)), ("phases", phases),
                     ("over", over), ("start", start), ("doing", doing), ("surroundings", surroundings), ("source", source)):
            object.__setattr__(self, k, v)

    def _with(self, *phases) -> tuple:
        """The sim's own givens with those of `phases` over them."""
        over = tuple(g for s in phases for g in s.givens)
        own = {(id(g.subject), g.facet) for g in over}
        return (*(g for g in self.givens if (id(g.subject), g.facet) not in own), *over)

    def settled(self) -> list:
        """`(label, givens)` of each settled phase, in order: a phase's givens over the sim's own."""
        return [(f"{self.name}: {s.name}", self._with(s)) for s in self.phases] or [(self.name, self.givens)]

    def cases(self) -> list:
        """A `Case` for each settled phase, in order; of a sim in time one, with its stages: from one phase's start or end
        to the next, the givens of those that hold there."""
        if self.over is None:
            around = [s.surroundings.over(self.surroundings) for s in self.phases] or [self.surroundings]
            return [Case(label, givens, self.source, doing=self.doing, surroundings=x) for (label, givens), x in zip(self.settled(), around)]
        spans = [(s, s.at, self.over if s.lasting is None else s.at + s.lasting) for s in self.phases]
        ends = sorted({x for _, a, b in spans for x in (a, b) if 0 < x < self.over} | {self.over})
        stages = []
        for a, b in zip([0.0, *ends], ends):
            on = [s for s, start, end in spans if start <= a and b <= end]
            label = ": ".join([self.name, *([" and ".join(s.name for s in on)] if on else [])])
            stages.append((b, Case(label, self._with(*on), self.source, surroundings=self.surroundings)))
        begun = {(id(g.subject), g.facet): g for g in (*self.givens, *self.start)}  # its start over what holds all through
        start = Case(f"{self.name}'s start", tuple(begun.values()), self.source, surroundings=self.surroundings) if self.start else None
        return [Case(self.name, self.givens, self.source, stages=tuple(stages), start=start, doing=self.doing,
                     surroundings=self.surroundings)]


@dataclass(frozen=True, eq=False)
class Case:
    """One state to work a design out in: what is `given` there, by its `label`. A sim makes one of each of its phases; a
    manufacturing route makes its own, of each setup. `during` names what is going on, "service" or a process's word
    ("making"): a limit is read in the cases of its own `during`, and the design's own checks and analyses, which say how it
    serves, only in "service". `tree`: how the design stands there, where it is not as
    designed, a function of an evaluated part (a `Built`) giving another (a body half machined, an arm raised). `stages`: one that
    runs in time, `(until, the Case that holds until then)` one after another, from what its own givens settle to;
    `moment` is it at one time. Compared by identity: one case, one solve."""

    label: str
    givens: tuple
    source: str | None = None
    during: str = SERVICE
    tree: Callable | None = None
    stages: tuple = ()
    start: "Case | None" = None  # what it begins from, where that is not what it settles to
    doing: tuple = ()  # its sim's words for what the design does in it
    at: float | None = None  # a moment's: its time (s), in `whole`
    whole: "Case | None" = None
    surroundings: Surroundings = Surroundings()  # what is said of them, over the run's (`aicad.profile.surroundings`)

    def moment(self, at: float) -> "Case":
        """It at `at` seconds: what is given in the stage that holds there (at a stage's end, the one that ends)."""
        stage = next((s for until, s in self.stages if at <= until), self.stages[-1][1])
        return replace(self, givens=stage.givens if at > 0 else self.givens, stages=(), at=at, whole=self)

    def every_given(self) -> tuple:
        """Every `Given` in it, at any time, once each."""
        every = (self, *(s for _, s in self.stages), *(() if self.start is None else (self.start,)))
        return tuple({id(g): g for c in every for g in c.givens}.values())

    def standing(self, wider: Surroundings) -> Surroundings:
        """What the design stands in there, `wider` being the run's: a step of its making is done on Earth."""
        return self.surroundings.over(wider) if self.during == SERVICE else FACTORY

    def reads(self, limit: "Requirement") -> bool:
        """Whether `limit` holds in it."""
        return limit.during == self.during or limit.during in self.doing


@dataclass(frozen=True)
class Requirement(Record):
    """`facet` of `subject` stays from `at_least` to `at_most` (either None) in every sim."""

    subject: object
    facet: str
    at_least: object = None
    at_most: object = None
    during: str = SERVICE

    def check(self, holder) -> None:
        if self.at_least is None and self.at_most is None:
            raise _bad(f"limit({self.subject}, {value_text(self.facet)}) gives at_least=, at_most= or both", self.source)


def limit(subject, facet: str, *, at_least=None, at_most=None, during: str = SERVICE) -> Requirement:
    """Note, in a build(), that `facet` of `subject` (the part itself, a flow port or port of it, a child) must stay
    within `at_least` and `at_most` whatever happens to the design (`during` its service; only in the sims `doing` a word: "cooling"; or in a kit's own cases)."""
    return note(Requirement(subject, facet, at_least, at_most, during, source=caller_source()))

"""Situations: what happens to a design, kept apart from what it is.

A thing says how it behaves and what it must hold to, once, in its build():

    limit(self, "temperature", at_most=74 * degC)
    limit(self.outlet, "pressure", at_most=14 * bar)

A **sim** says what the outside world does, and nothing the design could work out for itself. An assembly's `sims()`
yields them, as `checks()` yields checks:

    def sims(self):
        yield Sim("normal day", given(self.room, temperature=24 * degC), given(self.plug, voltage=230 * V))
        yield Sim("door left open", given(self.room, temperature=24 * degC), over=8 * hour, states=[
            State("open", given(self.door, openness=1.0), at=1 * hour, lasting=2 * minute)])

Each `given` is a facet of an entity (`aicad help analyses`), as an analysis would write it: in that sim it is the
facet's writer there. Every limit is read in every sim, in each of its states, and at rest (`REST`: no sim's givens,
each facet's own fallback), so a design with no sim is checked as it always was. A sim without `over` is a list of
settled states; one with it runs in time, a state's givens holding from `at` for `lasting`.

A **sweep** is not a sim: it is one sim run again with one value varied (`aicad sim`).

Pure Python: never imports OCP or `aicad.kernel`."""
from dataclasses import dataclass, field

from aicad.core.graph import ModelError
from aicad.core.records import Record, note
from aicad.core.units import Quantity, value_text
from aicad.errors import caller_source


def _bad(message: str, source: str | None) -> ModelError:
    return ModelError(message, code="bad-sim", source=source)


@dataclass(frozen=True)
class Given:
    """`facet` of `subject` (a part, a thing, a port, a terminal) is `value` in a sim or a state of it."""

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


@dataclass(frozen=True, init=False)
class State:
    """One state of a sim: its givens, over the sim's own. In time, from `at` for `lasting` (seconds)."""

    name: str
    givens: tuple
    at: float | None
    lasting: float | None

    def __init__(self, name: str, *givens, at=None, lasting=None):
        source = caller_source()
        object.__setattr__(self, "name", name)
        object.__setattr__(self, "givens", _flat(givens, f"state {name!r}", source))
        object.__setattr__(self, "at", _time(at, f"state {name!r}'s at", source))
        object.__setattr__(self, "lasting", _time(lasting, f"state {name!r}'s lasting", source))


@dataclass(frozen=True, init=False)
class Sim:
    """A named situation (the module docstring): its givens, its `states` (none: the one its givens describe) and,
    in time, how long it runs (`over`, seconds)."""

    name: str
    givens: tuple
    states: tuple
    over: float | None
    source: str | None = field(compare=False)

    def __init__(self, name: str, *givens, states=(), over=None):
        source = caller_source()
        if not isinstance(name, str) or not name:
            raise _bad(f"a sim's name says what happens, like \"hot day\", got {value_text(name)}", source)
        states = tuple(states)
        if not all(isinstance(s, State) for s in states):
            raise _bad(f"sim {name!r}: states is a list of State(name, given(...))", source)
        over = _time(over, f"sim {name!r}'s over", source)
        if len({s.name for s in states}) != len(states):
            raise _bad(f"sim {name!r}: two of its states have one name", source)
        for s in states:
            if (s.at is None) != (over is None):
                raise _bad(f"sim {name!r}: a state's at= goes with the sim's over= (state {s.name!r})", source)
        for k, v in (("name", name), ("givens", _flat(givens, f"sim {name!r}", source)), ("states", states),
                     ("over", over), ("source", source)):
            object.__setattr__(self, k, v)

    def settled(self) -> list:
        """`(label, givens)` of each settled state, in order: a state's givens over the sim's own."""
        if not self.states:
            return [(self.name, self.givens)]
        out = []
        for s in self.states:
            own = {(id(g.subject), g.facet) for g in s.givens}
            out.append((f"{self.name}: {s.name}",
                        (*(g for g in self.givens if (id(g.subject), g.facet) not in own), *s.givens)))
        return out


REST = Sim("at rest")


@dataclass(frozen=True)
class Limit(Record):
    """`facet` of `subject` stays from `at_least` to `at_most` (either None) in every sim."""

    subject: object
    facet: str
    at_least: object = None
    at_most: object = None

    def check(self, holder) -> None:
        if self.at_least is None and self.at_most is None:
            raise _bad(f"limit({self.subject}, {self.facet!r}) gives at_least=, at_most= or both", self.source)


def limit(subject, facet: str, *, at_least=None, at_most=None) -> Limit:
    """Note, in a build(), that `facet` of `subject` (the part itself, a terminal or port of it, a child) must stay
    within `at_least` and `at_most` whatever happens to the design."""
    return note(Limit(subject, facet, at_least, at_most, source=caller_source()))

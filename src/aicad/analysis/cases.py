"""Every case a design is checked in (`aicad.core.situation`), as the check run reads it: what `sims()` and `limit()`
declare becomes check declarations beside a part's own (`in_cases`), so names, filters, levels, workers and reports treat
them as they do any other.

- **At rest**: each part's own checks as they always were, and each limit (`Within`).
- **In each case** of an assembly's sims: every check on it or below it whose answer rests on something given there, or on
  what the sim says of its surroundings (`Declaration.surrounded_by`) (`InCase`:
  the same check, `run_context.active_case` being the case while it measures), and each limit again.
  One that reads every case at once (`Declaration.across_cases`: the swing between two phases) is measured once.
- **In a case that runs in time** both are measured at every moment that may be the worst, and the worst is said: each
  stage's end, and wherever anything they read is at its least or most (`cases_measured`).
- **Of each case**, one check (`CaseHolds`) that it can be read: each given is of an entity that has such a facet, in
  its unit, and something reads it. A given nobody reads is a sim that says nothing.

Pure Python: never imports OCP or `aicad.kernel`."""
from collections.abc import Callable
from dataclasses import dataclass, fields

from aicad.analysis.facets import FACETS, facet_named
from aicad.analysis.givens import givens_on, holder_of, own_key
from aicad.analysis.kits import default_fallbacks, requested, solver_for, solvers
from aicad.analysis.plugin import read_name
from aicad.core.connect import Connection, FlowPort, junctions
from aicad.core.declaration import Declaration, Measured
from aicad.core.graph import ModelError, Node, root_of
from aicad.core.noted import all_records, records_of
from aicad.core.part import Port
from aicad.core.situation import SERVICE, Case, Requirement, Sim
from aicad.core.thing import Thing, held
from aicad.core.units import value_text
from aicad.errors import AicadError
from aicad.levels import Level, forms, parse, sits_at
from aicad.profile import active_profile


def _in(label: str, case: Case | None) -> str:
    return label if case is None else f"{label} in '{case.label}'"


@dataclass(frozen=True, eq=False)
class InCase(Declaration):
    """`inner`, another declaration of the same part, measured in `case`."""

    measured_by = Measured("aicad.analysis.kernel.cases_measured:in_case")
    keyed = False
    inner: Declaration
    case: Case
    needs: Level = Level.FAST  # the level what it reads is solved at: under it, a stand-in would be read in its place

    @property
    def levels(self) -> tuple:
        return tuple(str(f) for f in forms(self.inner) if f >= self.needs) or (str(self.needs),)

    @property
    def scope(self) -> str:
        return self.inner.scope

    @property
    def analysis(self) -> bool:
        return self.inner.analysis

    @property
    def typical_seconds(self) -> float | None:
        return self.inner.typical_seconds

    def default_name(self) -> str:
        return _in(self.inner.label, self.case)

    def depends_on(self, declared: list) -> list:
        return [self.inner, *self.inner.depends_on(declared)]

    def facet_reads(self) -> tuple:
        return self.inner.facet_reads()

    def shares(self) -> object:
        return self.inner.shares() or (("case", id(self.case)) if self.case.stages else None)


@dataclass(frozen=True, eq=False)
class Within(Declaration):
    """A limit (`limit(subject, facet, at_least=, at_most=)`) read in `case` (None: at rest). `needs`: the level the
    analyses its value rests on run at, under which it is not read (a stand-in's value would be no answer)."""

    measured_by = Measured("aicad.analysis.kernel.cases_measured:within")
    scope = "assembly"
    keyed = False
    limit: Requirement
    case: Case | None = None
    needs: Level = Level.FAST
    also: bool = False  # at rest, whether a sim reads it too: where nothing is given at rest, those say

    @property
    def levels(self) -> tuple:
        return (str(self.needs),)

    def facet_reads(self) -> tuple:
        return ((self.limit.facet, None),)

    def shares(self) -> object:
        """In a sim that runs in time, its history: every limit in it reads the one."""
        return ("case", id(self.case)) if self.case is not None and self.case.stages else None

    def default_name(self) -> str:
        got = self.limit
        spec = FACETS.get(got.facet)
        ends = [f"{word} {_figure(v, spec)}" for word, v in (("at least", got.at_least), ("at most", got.at_most))
                if v is not None]
        return _in(f"{got.subject} {got.facet} {' and '.join(ends)}", self.case)


def _figure(value, spec) -> str:
    """A limit's end as it is said: a plain number (a temperature) to six figures, in its facet's unit."""
    return f"{value:.6g} {spec.unit}".removesuffix(" 1") if isinstance(value, float) and spec is not None else value_text(value)


@dataclass(frozen=True, eq=False)
class CaseHolds(Declaration):
    """That `case` says something the design can answer (`problems`: what is wrong with it, each in words)."""

    measured_by = Measured("aicad.analysis.kernel.cases_measured:case_holds")
    scope = "part"
    keyed = False
    case: Case
    problems: tuple = ()

    def default_name(self) -> str:
        return f"sim '{self.case.label}'"


def sims_of(part) -> list:
    """The `Sim`s `part`'s `sims()` yields, refused as `bad-sim` where one is not, or two have one name."""
    found = list(part.sims() or ())
    for sim in found:
        if not isinstance(sim, Sim):
            raise ModelError(f"sims() yields Sim(name, given(...)), got {value_text(sim)}", path=part.path, code="bad-sim",
                             source=part._source)
    names = [sim.name for sim in found]
    twice = next((n for n in names if names.count(n) > 1), None)
    if twice is not None:
        raise ModelError(f"sims() yields two called {twice!r}", path=part.path, code="bad-sim", source=part._source)
    return found


class Rests:
    """What each facet's value is worked out from in a design, facets and what is felt of its surroundings: by the `analyses` its checks() declare, those that stand
    ready, and the fallbacks."""

    def __init__(self, analyses: list):
        self._solvers = [(solver_for(d), sits_at(d)) for d in analyses]
        self._solvers += [(s, parse(s.level)) for _, s in solvers() if s.declaration is None]
        self._fallbacks = default_fallbacks()
        self._on: dict = {}

    def on(self, wanted) -> set:
        """The facets `wanted` and every one they are worked out from."""
        out, todo = set(), list(wanted)
        while todo:
            name = todo.pop()
            if name not in out:
                out.add(name)
                todo += self._reads(name)
        return out

    def _reads(self, name: str) -> list:
        if name not in self._on:
            self._on[name] = [r for s, _ in self._solvers if name in s.writes for r in (*_solver_reads(s), *_feels(s))]
            if name in self._fallbacks:
                self._on[name] += [read_name(r) for r in self._fallbacks[name].reads]
        return self._on[name]

    def level(self, name: str) -> Level:
        """The lightest level at which everything `name` is worked out from is solved."""
        found = self.on([name])
        return max([Level.FAST, *(level for s, level in self._solvers if found & set(s.writes))], key=lambda x: x.rank)


def _solver_reads(solver) -> list:
    """What a solver's plugin reads, as its kit says (`Solver.reads`); every facet, where it does not say."""
    return [r for r in (FACETS if solver.reads is None else solver.reads) if r not in solver.writes]


def _feels(solver) -> tuple:
    return () if solver.declaration is None else solver.declaration.surrounded_by


def _own(decl) -> tuple:
    """The facets an analysis writes: it may take some of them as given."""
    return solver_for(decl).writes


def _holds(top, part) -> bool:
    return part is top or part.path.startswith(top.path + ".")


def _named(declared: list, root) -> Callable:
    """Whether anything reads a value given of a thing or a flow port, which nothing finds unless it is named: by an
    analysis or a check (`thermal.network(ambient=self.room)`), a connection, or an analysis that stands ready for any
    design and reads the whole of it. A limit on it does not count: that reads back what was given."""
    ids = {id(getattr(d, f.name)) for _, decls in declared for d in decls for f in fields(d)}
    ids |= {id(x) for _, c in all_records(root, Connection) for end in (c.a, c.b) for x in (end, end._owner)}
    standing = {f for _, s in solvers() if s.declaration is None for f in (FACETS if s.reads is None else s.reads)}
    return lambda g: g.facet in standing or id(g.subject) in ids


def _problems(case: Case, root, read: set, named: Callable | None) -> list:
    """What is wrong with `case` on `root`'s design, where its checks read the facets `read` (`named`: `_named`)."""
    try:
        for c in (case, *(stage for _, stage in case.stages), *(() if case.start is None else (case.start,))):
            givens_on(root, c)
        case.standing(active_profile().surroundings).air()  # refused where nobody knows its figures
    except AicadError as err:
        return [str(err)]
    felt = case.surroundings.changes
    return [f"nothing in the design feels {' or '.join(sorted(felt))}, so saying '{case.surroundings.said()}' changes nothing"] * bool(
        felt and not felt & read) + [f"nothing in the design reads {whose}, so giving it changes nothing" for g in case.every_given()
            for whose in ([g.facet] if g.facet not in read else [f"{g.subject}'s {g.facet}"] if named is not None and
                          isinstance(g.subject, (Thing, FlowPort)) and not named(g) else [])]


def _checked(limit: Requirement, root) -> None:
    """Refuse a limit no value could be read against, at its line."""
    try:
        spec = facet_named(limit.facet)
        if isinstance(limit.subject, (Node, Port)) and root_of(holder_of(limit.subject)) is not root:
            raise ModelError(f"{limit.subject} is not in {root.path}", code="bad-sim")
        if own_key(limit.subject, spec) is None:
            raise ModelError(f"{limit.facet} is of a {' or a '.join(spec.per)}, and {limit.subject} is none", code="bad-sim")
        ends = [spec.value_of(v) for v in (limit.at_least, limit.at_most) if v is not None]
        if len(ends) == 2 and any(a > b for a, b in zip(*map(spec.form.flat, ends))):
            raise ModelError(f"at_least={value_text(limit.at_least)} is over at_most={value_text(limit.at_most)}", code="bad-sim")
    except AicadError as err:
        raise ModelError(f"limit({limit.subject}, {limit.facet!r}): {err}", code="bad-sim", source=limit.source) from None


def in_cases(declared: list) -> list:
    """`(what is added, the refusal or None)` for each `(part, its own declarations)` of `declared`, parents before
    children: the module docstring's."""
    parts = [part for part, _ in declared]
    added: dict = {id(part): [] for part in parts}
    refused: dict = {}
    cases: list = []  # (the assembly's path, its cases)
    for part in parts:
        try:
            for limit in records_of(part, Requirement):
                _checked(limit, root_of(part))
            if part.owner is None:
                for kind in dict.fromkeys(t.flow for t in held(part, FlowPort)):
                    junctions(part, kind)  # refused where two ends of one state different things
            found = [case for sim in sims_of(part) for case in sim.cases()]
        except (Exception, SystemExit) as err:  # sims() is the design's own code: its check run's to report
            refused[id(part)] = err
            continue
        if found:
            cases.append((part, found))
    limits = [(part, limit) for part in parts if id(part) not in refused for limit in records_of(part, Requirement)]
    if not cases and not limits:
        return [(added[id(p)], refused.get(id(p))) for p in parts]
    analyses = [d for _, decls in declared for d in decls if solver_for(d) is not None]
    rests = Rests(analyses)
    reads = {id(d): rests.on([*d.surrounded_by, *(f for f, _ in d.facet_reads()), *(f for x in requested(d, decls) for f in _own(x))])
             for _, decls in declared for d in decls}
    every = rests.on([limit.facet for _, limit in limits]).union(*reads.values())
    for part, limit in limits:
        if limit.during == SERVICE:
            also = any(_holds(top, part) for top, _ in cases)
            added[id(part)].append(Within(limit, needs=rests.level(limit.facet), also=also, source=limit.source))
    for part, limit in limits:
        said = {limit.during: [w for top, found in cases if _holds(top, part) for c in found for w in (c.during, *c.doing)]}
        if limit.during != SERVICE and limit.during not in said[limit.during]:
            words = ", ".join(value_text(w) for w in dict.fromkeys(said[limit.during]) if w != SERVICE)
            refused[id(part)] = ModelError(
                f"limit({limit.subject}, {limit.facet!r}, during={limit.during!r}) is read in no sim: "
                f"{f'the sims are doing {words}' if words else 'none is doing anything, Sim(..., doing=...)'}",
                path=part.path, code="bad-sim", source=limit.source)
    for top, found in cases:
        root = root_of(top)
        named = _named(declared, root)
        below = {id(p) for p in parts if _holds(top, p)}
        for case in found:
            problems = tuple(_problems(case, root, every, named))
            added[id(top)].append(CaseHolds(case, problems, source=case.source))
            if problems:
                continue  # said once, not by every check
            given = {g.facet for g in case.every_given()} | case.surroundings.changes
            for part, decls in declared:
                if id(part) in below and case.during == SERVICE:
                    added[id(part)] += [InCase(d, case, max((rests.level(f) for f in reads[id(d)]), key=lambda x: x.rank),
                                               source=d.source, function=d.function, runs_at=d.runs_at)
                                        for d in decls if reads[id(d)] & given and not d.across_cases]
            for part, limit in ((p, x) for p, x in limits if id(p) in below and case.reads(x)):
                added[id(part)].append(Within(limit, case, rests.level(limit.facet), source=limit.source))
    return [(added[id(p)], refused.get(id(p))) for p in parts]

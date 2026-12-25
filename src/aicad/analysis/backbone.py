"""The backbone (analysis layer spec §2.1): one model of the assembly per run, which every plugin reads and no plugin
writes. Its entities by kind (each with a stable `EntityKey`) and its declared attributes (a part's `service_temp`,
its material's modulus), each read lazily on first use, and the facets solved on it, kept by what was asked so
twenty readers share one solve (`memo("backbone")`, as `circuits_for` keeps a root's circuits).

The kernel side (`aicad.analysis.kernel`) builds it from an evaluated tree; here it is pure data.

Pure Python: never imports OCP or `aicad.kernel`."""
from collections.abc import Callable, Iterable, Mapping
from dataclasses import replace

from aicad.analysis.entity_keys import EntityKey
from aicad.analysis.facets import AnalysisError, facet_named
from aicad.analysis.march import Stage, march, remembered, switched
from aicad.analysis.plugin import FacetValue, SolvedOver, starts_as, takes
from aicad.analysis.scheduler import run, schedule
from aicad.analysis.store import _hash, canon
from aicad.core.part import solving
from aicad.core.situation import SERVICE
from aicad.run_context import active_case, case_moments


class Backbone:
    """`entities`: kind -> a function giving its keys, or the keys, each read lazily; `attributes`: name ->
    a function giving `(values, errors)`, `values` key -> `(value, origin)` and `errors` key -> the refusal its value
    raised (re-raised for that key alone, so one bad part never fails another's check)."""

    def __init__(self, entities: Mapping[str, Callable | Iterable], attributes: Mapping[str, Callable] | None = None, *,
                 digests: Mapping[str, Callable] | None = None, store=None,
                 givens: Callable | None = None, standing: Callable | None = None):
        self._entities = dict(entities)
        self._keys: dict = {}
        self._providers = dict(attributes or {})
        self._digesters = dict(digests or {})
        self._digests: dict = {}
        self._attributes: dict = {}
        self._solved: dict = {}
        self._givens = givens
        self._given: dict = {}
        self._standing = standing
        self.store = store  # P4: the run's facet store (`aicad.analysis.store.FacetStore`), or None

    def provide(self, name: str, provider: Callable, digest: Callable | None = None) -> None:
        """Add the attribute `name`, read lazily by `provider` (`(values, errors)`), unless it is there already (a
        solver's per-scope views, P3). `digest` (P4): a function giving a digest that stands for its
        value without reading it (what it is made from: a subtree's identity), or None where it cannot."""
        if name not in self._providers:
            self._providers[name] = provider
            if digest is not None:
                self._digesters[name] = digest

    def digest(self, name: str) -> str:
        """The digest of attribute `name` the facet store keys a plugin that reads it on (P4): its digester's, where
        one is given and gives one, else its value's (`(values, errors)`, read)."""
        if name not in self._digests:
            made = self._digesters[name]() if name in self._digesters else None
            if made is None:
                values, errors = self._read(name)
                made = _hash(["value", canon(values), canon(errors)])
            else:
                made = _hash(["made", made])
            self._digests[name] = made
        return self._digests[name]

    def entities(self, kind: str) -> tuple:
        return tuple(self._keys_of(kind))

    def _keys_of(self, kind: str) -> dict:
        """The keys of `kind`, sorted, as a dict's (one lookup for `has`)."""
        if kind not in self._keys:
            keys = self._entities.get(kind, ())
            self._keys[kind] = dict.fromkeys(sorted(set(keys() if callable(keys) else keys)))
        return self._keys[kind]

    def kinds(self) -> tuple:
        """The kinds it has entities of (any, none of them), sorted."""
        return tuple(sorted(self._entities))

    def has(self, key: EntityKey) -> bool:
        return key in self._keys_of(key.kind)

    def _read(self, name: str) -> tuple:
        if name not in self._attributes:
            with solving(name):
                values, errors = self._providers[name]()
            self._attributes[name] = (dict(values), dict(errors))
        return self._attributes[name]

    def attribute(self, name: str) -> Mapping:
        """`name`'s declared values: key -> (value, origin)."""
        return self._read(name)[0]

    def attribute_error(self, name: str, key: EntityKey):
        """The refusal `name`'s value for `key` raised, else None."""
        return self._read(name)[1].get(key)

    def given(self) -> Mapping:
        """What is given in the case being measured (`run_context.active_case`), facet -> {key: (value, words)}: the case's
        givens, and the values the model's things state of themselves, which hold at rest too."""
        case = active_case.get()
        if case not in self._given:
            self._given[case] = {} if self._givens is None else self._givens(case)
        return self._given[case]

    def standing(self) -> tuple:
        """The plugins of the analyses that stand ready for any design (a kit's `Solver` with no declaration), in service."""
        case = active_case.get()
        if case is not None and case.during != SERVICE:
            return ()
        if self._standing is None or callable(self._standing):
            self._standing = () if self._standing is None else tuple(self._standing())
        return self._standing

    def solve(self, wanted, plugins=(), fallbacks: Mapping | None = None) -> dict:
        """The facets `wanted` (names) as `schedule` and `run` give them, solved once per run for each ask (the
        plugins and fallbacks compared by value: their setups). A refusal is kept as a result is (P7: twenty readers
        of a coupling group that did not converge share its one solve), each case of a sim its own. In a case that runs in
        time, its whole course is solved, and read at the moment being measured (at the end, where none is)."""
        fallbacks = dict(fallbacks or {})
        wanted = (wanted,) if isinstance(wanted, str) else wanted
        case = active_case.get()
        moment, case = (None, case) if case is None or case.whole is None else (case.at, case.whole)
        ask = (case, tuple(sorted(set(wanted))), tuple(plugins), tuple(sorted(fallbacks.items(), key=lambda kv: kv[0])))
        try:
            hash(ask)
        except TypeError:
            raise AnalysisError("a plugin's setup is compared by value: make it a frozen dataclass "
                                "(@dataclass(frozen=True)) of hashable fields", code="bad-analysis") from None
        if ask not in self._solved:
            try:
                self._solved[ask] = self._settled(case, wanted, plugins, fallbacks)
            except AnalysisError as err:
                self._solved[ask] = err
        got = self._solved[ask]
        if isinstance(got, AnalysisError):
            raise got
        if case is None or not case.stages:
            return got
        read = case_moments.get()
        if read is not None:
            read |= {t for v in got.values() for t in v.course.extremes()}
        return got if moment is None else {f: v.course.at(moment) for f, v in got.items()}

    def _plan(self, wanted, plugins, fallbacks):
        return schedule(plugins, wanted=wanted, fallbacks=fallbacks, standing=self.standing(), given=self.given())

    def _settled(self, case, wanted, plugins, fallbacks) -> dict:
        """What `solve` keeps of one ask: another's, where the same analyses answer both."""
        token = active_case.set(case)
        try:
            plan = self._plan(wanted, plugins, fallbacks)
            same = (case, plan.order, tuple((f, tuple(p.name for p in ws)) for f, ws in sorted(plan.writers.items()) if len(ws) > 1))
            if same not in self._solved:
                self._solved[same] = self._in_time(case, plan, wanted, plugins, fallbacks) \
                    if case is not None and case.stages else run(plan, self, store=self.store, given=self.given())
            return self._solved[same]
        finally:
            active_case.reset(token)

    def _in_time(self, case, plan, wanted, plugins, fallbacks) -> dict:
        """Each facet at the end of `case`, with its `course` through it: from what the case's own givens settle to, its
        stages one after another, a step ending wherever one did of an analysis it reads."""
        token = active_case.set(case)
        try:
            begins = {} if case.start is None or self._givens is None else dict(self._givens(case.start))
            stated = {f: said for p in plan.order for f, said in starts_as(p).items() if said in begins}
            for f, said in stated.items():
                begins[f] = {k: v for k, v in begins[said].items() if k.kind in facet_named(f).per}
            held = {f: self._begun(f, begins, plan) for f in switched(plan)}
            given = dict(self.given())  # with what it begins from held there, where an analysis can hold it
            for f in set(remembered(plan)) & set(begins) - set(held):
                if any(f in takes(p) for p in plan.writers[f]):
                    given[f] = {**given.get(f, {}), **begins[f]}

            def start(ends) -> dict:
                """As the sim says it starts, and the rest settled round it, with what is banded at `ends`."""
                out = run(plan, self, store=self.store, given=given, held=held or None, bands=False, ends=ends)
                for f in sorted({*remembered(plan), *stated.values()} & set(out)):
                    said = {k: v for k, (v, _) in begins.get(f, {}).items() if f in held or k in out[f].values}
                    out[f] = replace(out[f], values={**out[f].values, **said},
                                     bands={k: b for k, b in out[f].bands.items() if k not in said})
                return out
            stops = {t for p in plan.order if isinstance(p, SolvedOver) for t in p.moments()}
            stages = []
            for until, stage in case.stages:
                active_case.set(stage)
                stages.append(Stage(until, self._plan(wanted, plugins, fallbacks), self, self.given()))
            active_case.set(case)  # what a step reads of another analysis is that one's course
            course = march(stages, start, stops)
        finally:
            active_case.reset(token)
        return {f: replace(v, course=course.course(f)) for f, v in course.states[-1].items()}

    @staticmethod
    def _begun(facet: str, begins: Mapping, plan) -> FacetValue:
        """How the switch `facet` stands when a sim in time starts."""
        if not begins.get(facet):
            raise AnalysisError(f"nothing says how {facet} stands at the start, and {plan.writers[facet][0].name} goes on from "
                                f"it: Sim(..., start=given(..., {facet}=0))", code="bad-sim")
        return FacetValue({k: v for k, (v, _) in begins[facet].items()}, "start")

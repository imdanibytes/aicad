"""The plugin contract (analysis layer spec §2.3, research R§5.3): a plugin declares the facets it `reads` and
`writes`, and its `solve(view)` is pure: no state, no I/O, reading only what it declared through a `FacetView`.
Its setup is its own frozen fields, held by value (the cache keys it by them, P4). A `Coupled(facet, why=)` in
`reads` marks a declared back edge: a loop solved on purpose (P7), never one that happens by accident.

Pure Python: never imports OCP or `aicad.kernel`."""
from bisect import bisect_right
from collections.abc import Callable, Mapping, Sequence
from dataclasses import dataclass, field, replace
from typing import Protocol, runtime_checkable

import numpy as np

from aicad.analysis.entity_keys import EntityKey
from aicad.analysis.facets import AnalysisError, facet_named, shape_of


@dataclass(frozen=True)
class Coupled:
    """A read that closes a loop on purpose (spec §2.4): `facet`, and `why` the loop is real."""

    facet: str
    why: str


def declared_views(plugin) -> tuple | None:
    """The backbone attributes `plugin` declares it reads (its `views`, P4: any sequence of names, given back as a
    tuple), or None where it declares none; `bad-analysis` for `views` that are not a sequence of names."""
    try:
        views = plugin.views
    except AttributeError:
        return None
    if views is None:
        return None
    if isinstance(views, (str, bytes)) or not isinstance(views, Sequence) or not all(isinstance(v, str) for v in views):
        raise AnalysisError(f"plugin {plugin.name}: views is a sequence of the backbone attributes it reads, by "
                            f"name, got {views!r}", source=plugin.source, code="bad-analysis")
    return tuple(views)


def carries_bands(plugin) -> bool:
    """Whether `plugin` works out its own bands from those of what it reads (its `carries_bands`); one that does not is
    solved again at each end of them (`scheduler.run`, `one_way`)."""
    try:
        return bool(plugin.carries_bands)
    except AttributeError:
        return False


def one_way(plugin) -> tuple:
    """`(rises, falls)`: the facets, read or remembered, that every value `plugin` writes only rises with (none of them ever
    falls because one rose), and those it only falls with (its `rises` and `falls`): their bands are then read all at one
    end together, two solves for any number of them (`scheduler._swings`). None unless it says so."""
    found = []
    for way in ("rises", "falls"):
        try:
            found.append(frozenset(getattr(plugin, way)))
        except AttributeError:
            found.append(frozenset())
    return tuple(found)


def remembers(plugin) -> tuple:
    """The facets a plugin that heeds `FacetView.now` writes and solves over them as they were (`Plugin.remembers`)."""
    try:
        return tuple(plugin.remembers)
    except AttributeError:
        return ()


def switches(plugin) -> tuple:
    """Of what `plugin` remembers, what is one thing or another and jumps between them (a thermostat's on or off: its
    `switches`): over a step in time whatever reads it sees it as it was at the start, and the step ends where it jumps."""
    try:
        return tuple(plugin.switches)
    except AttributeError:
        return ()


def starts_as(plugin) -> Mapping:
    """What `plugin` remembers that a sim states by another facet's name (its `starts_as`: `{"mean_temperature":
    "temperature"}`): a part said to start at 80°C is at 80°C all through."""
    try:
        return plugin.starts_as
    except AttributeError:
        return {}


def takes(plugin) -> frozenset:
    """The facets `plugin` writes and also takes as given (its `takes`): where a case gives one at some entities (a
    room's temperature, a held flow port's pressure), it solves the rest from them (`FacetView.given`). None unless it says so:
    a case that gives what an analysis solves is then refused."""
    try:
        return frozenset(plugin.takes)
    except AttributeError:
        return frozenset()


def read_name(read) -> str:
    """A `reads` entry's facet name: the string, or a `Coupled`'s facet."""
    return read.facet if isinstance(read, Coupled) else read


@dataclass(frozen=True)
class FacetValue:
    """One facet's values in a run: `values` by entity key (a float, or three for a vec3), the `writer` plugin's
    name, each key's provenance (`origins`: "project" for aicad's default, a part file's line for a declared
    value, the writer's name for a solved one), the `assumed` inputs (`aicad.checks.Input`s) a reader appends to
    its record, and `inputs_digest` (what it read, by value: the scheduler fills it)."""

    values: Mapping
    writer: str
    origins: Mapping = field(default_factory=dict)
    assumed: tuple = ()
    inputs_digest: str = ""
    # P2: the keys the writer could not give a value, each with why and the line that would supply it
    missing: Mapping = field(default_factory=dict)
    # P3: each value's band, key -> (low, high), where its writer solved one over its assumed parameters' ranges (a
    # vec3's, P5: ((low x, y, z), (high x, y, z)))
    bands: Mapping = field(default_factory=dict)
    # the keys whose value is outside what its writer's model covers, each with why (a flow too fast for the formula, a
    # cell too coarse): the value stands, but no limit is shown to hold by it (`not-shown`)
    doubts: Mapping = field(default_factory=dict)
    # the figures its writer is not sure of, each by a name of its own, which its bands are the reach of. In time each is one
    # figure from start to finish: a history is solved with each at places across its band (`FacetView.leaning`), and its
    # writer bands nothing there
    figures: tuple = ()
    # in a sim in time, asked for no one moment: the facet through the whole of it (a `FacetCourse`), these values its last
    course: "FacetCourse | None" = field(default=None, compare=False)

    def of(self, key: EntityKey):
        """`key`'s value, else `missing-input`: why its writer has none (`missing`), else naming the writer."""
        try:
            return self.values[key]
        except KeyError:
            why = self.missing.get(key)
            raise AnalysisError(why if why is not None else f"{key}: {self.writer} wrote no value for it",
                                path=key.path, code="missing-input") from None


MANY = 6  # the numbers of a value (a vector, a tensor) whose extremes in time are each looked for
LEVEL = 1e-9  # of a number's largest in its course: a change this small is the solve's rounding, not a turn


@dataclass(frozen=True)
class FacetCourse:
    """`facet` through a sim in time: its `values` (a `FacetValue` each) at `times` (s), the start first."""

    facet: str
    times: tuple
    values: tuple

    def extremes(self) -> set:
        """The times at which any one of its numbers, or of its bands' ends, is its least or its most: the first of
        them where it stays level (`LEVEL`), whichever its last digits favour on this machine."""
        out, flat = set(), facet_named(self.facet).form.flat
        for k in self.values[-1].values:
            held = [i for i, v in enumerate(self.values) if k in v.values]
            for end in (0, 1):
                rows = np.array([flat(self.values[i].bands[k][end] if k in self.values[i].bands else self.values[i].values[k])
                                 for i in held])
                if rows.shape[1] > MANY:  # a field: by its largest, not each of its thousands of numbers
                    rows = np.abs(rows).max(axis=1, keepdims=True)
                level = LEVEL * np.abs(rows).max(axis=0)
                least, most = rows <= rows.min(axis=0) + level, rows >= rows.max(axis=0) - level
                out |= {self.times[held[i]] for i in (*least.argmax(axis=0), *most.argmax(axis=0))}
        return out

    def at(self, time: float) -> FacetValue:
        """The facet at `time`: on the straight line between the two steps round it, each value and band."""
        i = bisect_right(self.times, time)
        if i == 0 or i == len(self.times):
            return self.values[max(0, i - 1)]
        a, b, share = self.values[i - 1], self.values[i], (time - self.times[i - 1]) / (self.times[i] - self.times[i - 1])
        if share == 0:
            return a
        values, bands, form = {}, {}, facet_named(self.facet).form
        for k, v in b.values.items():
            was = a.values.get(k)
            values[k] = v if was is None else form.between(was, v, share)
            if k in a.bands and k in b.bands:
                bands[k] = tuple(form.between(x, y, share) for x, y in zip(a.bands[k], b.bands[k]))
        return replace(b, values=values, bands=bands)


class Doubted(dict):
    """A facet's values as a check reads them: one that is doubted (`FacetValue.doubts`) is told to `tell(key, why)` when it is
    read by its key."""

    def __init__(self, values: Mapping, doubts: Mapping, tell: Callable):
        super().__init__(values)
        self._doubts, self._tell = doubts, tell

    def __getitem__(self, key):
        if key in self._doubts:
            self._tell(key, self._doubts[key])
        return super().__getitem__(key)

    def get(self, key, default=None):
        return self[key] if key in self else default


@runtime_checkable
class Plugin(Protocol):
    """An analysis (spec §2.3): `name` ("<kit>.<plugin>"), `version` (in its cache key), the facets it `reads`
    (names, or `Coupled`) and `writes`, `source` (the part file's line that asked for it, or None for aicad's own:
    refusals name it), and `solve(view) -> {facet: FacetValue}` for exactly its `writes`."""

    name: str
    version: int
    reads: tuple
    writes: tuple
    source: str | None

    def solve(self, view: "FacetView") -> dict: ...


@dataclass(frozen=True)
class SolvedOver:
    """What an analysis this run solves gives of a `facet` (`solved`), as the writer in scope of a solve of its own: laid
    over what the facet's others write there."""

    facet: str
    analysis: int  # the analysis's identity in the run: one solve of the readers per analysis
    solved: Callable = field(compare=False)
    version = 1
    reads = ()
    source = None

    @property
    def name(self) -> str:
        return f"solved.{self.facet}"

    @property
    def writes(self) -> tuple:
        return (self.facet,)

    @property
    def takes(self) -> tuple:
        return (self.facet,)  # its own solve was given it

    def moments(self) -> tuple:
        """The times (s) of the steps it was solved in, in a sim in time: who reads it steps to each of them too."""
        course = self.solved()[self.facet].course
        return () if course is None else course.times

    def solve(self, view) -> dict:
        got = self.solved()[self.facet]
        if got.course is not None:
            got = got.course.at(0.0 if view.now is None else view.now.at + view.now.lasting)
        return {self.facet: replace(got, values={k: v for k, v in got.values.items() if view.has(k)})}


@dataclass(frozen=True)
class TimeStep:
    """A step of time a solve is asked over (`aicad.analysis.march`): from `at` for `lasting` seconds, `before` the
    remembered facets as they were at its start (facet -> `FacetValue`)."""

    at: float
    lasting: float
    before: Mapping


def kinds_of(plugin) -> tuple:
    """The entity kinds `plugin` may look among: those its facets are given per. The rest of the model is none of its
    business, nor its key's: a kit it never heard of adds kinds of its own (an antenna) by being loaded."""
    names = {*map(read_name, plugin.reads), *plugin.writes}
    return tuple(sorted({kind for name in names for kind in facet_named(name).per}))


class FacetView:
    """What a plugin's `solve` sees (spec §2.3): the backbone's entities and declared attributes, and the facets it
    declared it reads. Reading any other facet raises `undeclared-read`, so the cache can trust `reads`."""

    def __init__(self, backbone, facets: Mapping, plugin: Plugin, last: Mapping | None = None,
                 given: Mapping | None = None, now: TimeStep | None = None, leans: Mapping | None = None):
        self._backbone = backbone
        self._facets = facets
        self._plugin = plugin
        self.last = last  # in a loop, what this plugin wrote the sweep before (facet -> FacetValue), else None: where a
        # slow solve may start from. It may change how long the solve takes, never its answer beyond its facets' tol.
        self._given = given or {}
        self._leans = leans or {}
        self.now = now  # the step of time asked for, None for the settled state. A plugin that heeds it says which of its
        # facets it `remembers`; every other one answers for the step's end as if it had settled there.
        self._reads = frozenset(read_name(r) for r in plugin.reads)
        views = declared_views(plugin)
        self._views = None if views is None else frozenset(views)

    def entities(self, kind: str) -> tuple:
        """The backbone's keys of `kind` ("part", "cable", ...), sorted; one its facets are not given per is refused
        (`undeclared-read`)."""
        self._look_among(kind)
        return self._backbone.entities(kind)

    def _look_among(self, kind: str) -> None:
        if kind not in (kinds := kinds_of(self._plugin)):
            raise AnalysisError(f"{self._plugin.name} looked among the {kind}s, which none of the facets it reads or "
                                f"writes is given per ({', '.join(kinds)})", source=self._plugin.source,
                                code="undeclared-read")

    def has(self, key: EntityKey) -> bool:
        """Whether `key` is an entity of the model, of a kind it may look among (`entities`)."""
        self._look_among(key.kind)
        return self._backbone.has(key)

    def attribute(self, name: str) -> Mapping:
        """A declared attribute the backbone reader collected (`service_temp`, `modulus`): key -> (value, origin).
        A plugin that declares its `views` reads only those (`undeclared-read`)."""
        if self._views is not None and name not in self._views:
            raise AnalysisError(f"{self._plugin.name} read the backbone's {name!r}, which it does not declare (views: "
                                f"{', '.join(sorted(self._views)) or 'none'}): add it to its views",
                                source=self._plugin.source, code="undeclared-read")
        return self._backbone.attribute(name)

    def read(self, facet: str) -> FacetValue:
        if facet not in self._reads:
            raise AnalysisError(f"{self._plugin.name} read {facet!r}, which it does not declare (reads: "
                                f"{', '.join(sorted(self._reads)) or 'none'}): add it to its reads",
                                source=self._plugin.source, code="undeclared-read")
        return self._facets[facet]

    __getitem__ = read

    def leaning(self, figure: str) -> float | None:
        """The place at which one of its `FacetValue.figures` is held: 0 the low end of its band, 1 the high, 0.5 as it is
        thought to be, evenly between by whatever measure suits it; None where it is as it is thought to be."""
        return self._leans.get(figure)

    def given(self, facet: str) -> Mapping:
        """What the case gives of `facet`, one the plugin declares it `takes`: key -> value, none at rest but a thing's
        own values."""
        if facet not in takes(self._plugin):
            raise AnalysisError(f"{self._plugin.name} asks what is given of {facet!r}, which it does not declare: add it "
                                f"to its takes", source=self._plugin.source, code="undeclared-read")
        return {k: v for k, (v, _) in self._given.get(facet, {}).items()}


def finite(value, shape) -> bool:
    """Whether `value` is a facet value of `shape` (a `facets.shape_of` spec): a finite float, three for a vec3, a
    grid of them for an array."""
    return shape_of(shape).valid(value)


def band_ok(band, shape) -> bool:
    """Whether `band` is a facet band of `shape`: `(low, high)`, two values of the shape, low first at every place
    (a vec3's on each axis, P5)."""
    return shape_of(shape).band_ok(band)

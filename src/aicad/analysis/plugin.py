"""The plugin contract (analysis layer spec §2.3, research R§5.3): a plugin declares the facets it `reads` and
`writes`, and its `solve(view)` is pure: no state, no I/O, reading only what it declared through a `FacetView`.
Its setup is its own frozen fields, held by value (the cache keys it by them, P4). A `Coupled(facet, why=)` in
`reads` marks a declared back edge: a loop solved on purpose (P7), never one that happens by accident.

Pure Python: never imports OCP or `aicad.kernel`."""
import math
from collections.abc import Mapping, Sequence
from dataclasses import dataclass, field
from typing import Protocol, runtime_checkable

from aicad.analysis.entity_keys import EntityKey
from aicad.analysis.facets import AnalysisError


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

    def of(self, key: EntityKey):
        """`key`'s value, else `missing-input`: why its writer has none (`missing`), else naming the writer."""
        try:
            return self.values[key]
        except KeyError:
            why = self.missing.get(key)
            raise AnalysisError(why if why is not None else f"{key}: {self.writer} wrote no value for it",
                                path=key.path, code="missing-input") from None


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


class FacetView:
    """What a plugin's `solve` sees (spec §2.3): the backbone's entities and declared attributes, and the facets it
    declared it reads. Reading any other facet raises `undeclared-read`, so the cache can trust `reads`."""

    def __init__(self, backbone, facets: Mapping, plugin: Plugin):
        self._backbone = backbone
        self._facets = facets
        self._plugin = plugin
        self._reads = frozenset(read_name(r) for r in plugin.reads)
        views = declared_views(plugin)
        self._views = None if views is None else frozenset(views)

    def entities(self, kind: str) -> tuple:
        """The backbone's keys of `kind` ("part", "cable", ...), sorted."""
        return self._backbone.entities(kind)

    def has(self, key: EntityKey) -> bool:
        """Whether `key` is an entity of the model."""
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


def finite(value, shape: str) -> bool:
    """Whether `value` is a facet value of `shape`: a finite float, or three for a vec3."""
    def number(x) -> bool:
        return isinstance(x, (int, float)) and not isinstance(x, bool) and math.isfinite(x)

    if shape == "vec3":
        return isinstance(value, tuple) and len(value) == 3 and all(number(x) for x in value)
    return number(value)


def band_ok(band, shape: str) -> bool:
    """Whether `band` is a facet band of `shape`: `(low, high)` finite numbers, low first; for a vec3 (P5) two vec3s,
    `((lx, ly, lz), (hx, hy, hz))`, low first on each axis."""
    if not (isinstance(band, tuple) and len(band) == 2 and all(finite(x, shape) for x in band)):
        return False
    if shape == "vec3":
        return all(lo <= hi for lo, hi in zip(*band))
    return band[0] <= band[1]

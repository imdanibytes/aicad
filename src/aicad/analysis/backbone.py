"""The backbone (analysis layer spec §2.1): one model of the assembly per run, which every plugin reads and no plugin
writes. Its entities by kind (each with a stable `EntityKey`) and its declared attributes (a part's `service_temp`,
its material's modulus), each read lazily on first use, and the facets solved on it, kept by what was asked so
twenty readers share one solve (`memo("backbone")`, as `circuits_for` keeps a root's circuits).

The kernel side (`aicad.analysis.kernel`) builds it from an evaluated tree; here it is pure data.

Pure Python: never imports OCP or `aicad.kernel`."""
from collections.abc import Callable, Mapping

from aicad.analysis.entity_keys import EntityKey
from aicad.analysis.facets import AnalysisError
from aicad.analysis.scheduler import run, schedule
from aicad.analysis.store import _hash, canon


class Backbone:
    """`entities`: kind -> its keys; `attributes`: name -> a function giving `(values, errors)`, `values` key ->
    `(value, origin)` and `errors` key -> the refusal its value raised (re-raised for that key alone, so one bad
    part never fails another's check)."""

    def __init__(self, entities: Mapping, attributes: Mapping[str, Callable] | None = None, *,
                 digests: Mapping[str, Callable] | None = None, store=None):
        self._entities = {kind: tuple(sorted(set(keys))) for kind, keys in entities.items()}
        self._known = {k for keys in self._entities.values() for k in keys}
        self._providers = dict(attributes or {})
        self._digesters = dict(digests or {})
        self._digests: dict = {}
        self._attributes: dict = {}
        self._solved: dict = {}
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
        return self._entities.get(kind, ())

    def kinds(self) -> tuple:
        """The kinds it has entities of (any, none of them), sorted."""
        return tuple(sorted(self._entities))

    def has(self, key: EntityKey) -> bool:
        return key in self._known

    def _read(self, name: str) -> tuple:
        if name not in self._attributes:
            values, errors = self._providers[name]()
            self._attributes[name] = (dict(values), dict(errors))
        return self._attributes[name]

    def attribute(self, name: str) -> Mapping:
        """`name`'s declared values: key -> (value, origin)."""
        return self._read(name)[0]

    def attribute_error(self, name: str, key: EntityKey):
        """The refusal `name`'s value for `key` raised, else None."""
        return self._read(name)[1].get(key)

    def solve(self, wanted, plugins=(), fallbacks: Mapping | None = None) -> dict:
        """The facets `wanted` (names) as `schedule` and `run` give them, solved once per run for each ask (the
        plugins and fallbacks compared by value: their setups). A refusal is kept as a result is (P7: twenty readers
        of a coupling group that did not converge share its one solve)."""
        fallbacks = dict(fallbacks or {})
        wanted = (wanted,) if isinstance(wanted, str) else wanted
        ask = (tuple(sorted(set(wanted))), tuple(plugins), tuple(sorted(fallbacks.items(), key=lambda kv: kv[0])))
        try:
            hash(ask)
        except TypeError:
            raise AnalysisError("a plugin's setup is compared by value: make it a frozen dataclass "
                                "(@dataclass(frozen=True)) of hashable fields", code="bad-analysis") from None
        if ask not in self._solved:
            try:
                self._solved[ask] = run(schedule(plugins, wanted=wanted, fallbacks=fallbacks), self, store=self.store)
            except AnalysisError as err:
                self._solved[ask] = err
        got = self._solved[ask]
        if isinstance(got, AnalysisError):
            raise got
        return got

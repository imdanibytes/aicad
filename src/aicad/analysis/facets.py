"""The facet registry (analysis layer spec §2.2, §2.8): every named, unit-carrying value an analysis can write per
entity, in one place (`FACETS`: each registered analysis kit's, `aicad.analysis.kits`, read in on first use), and the
checks that read them (`READERS`, every kit's, which `aicad help analyses` prints and a test holds to the code's own
reader calls).

A facet has exactly one writer in a run (OpenMDAO's promotion rule): a plugin a check asks for, else its declared
fallback, which stands for the numbers aicad read before the layer existed (a part's `service_temp`, `cables_ok`'s
`ambient=`, `structure.data`'s modulus), so every existing result stays identical. One canonical unit per facet,
checked by name: temperatures are plain °C floats, as `service_temp` and `ambient` always were.

Pure Python: never imports OCP or `aicad.kernel`."""
from dataclasses import dataclass

from aicad.errors import AicadError

KINDS = ("part", "port", "cable", "member", "coordinate", "antenna", "structure")
SHAPES = ("scalar", "vec3")
MAPPINGS = ("consistent", "conservative")


class AnalysisError(AicadError):
    """A refused analysis: two writers of one facet, an undeclared loop, an undeclared read, a missing input, or a
    plugin that broke its own declaration (`bad-analysis`)."""

    code = "bad-analysis"


@dataclass(frozen=True)
class Facet:
    """One registry entry: `name`, the entity kinds it is given `per` (a part's and a cable's temperature are one
    facet), its one canonical `unit` (by name), its `shape` ("scalar" or "vec3"), its `mapping` ("consistent":
    temperature, a shift; "conservative": a power, a force; R§1 preCICE), the `fallback` writer's name (used when no
    requested plugin writes it; None: none, a reader then refuses with `missing-input`), `tol` (equality within a
    coupling group, P7) and `version` (in every cache key: a changed meaning bumps it)."""

    name: str
    per: tuple
    unit: str
    shape: str = "scalar"
    mapping: str = "consistent"
    fallback: str | None = None
    tol: float = 0.0
    version: int = 1
    means: str = ""

    def __post_init__(self):
        bad = [k for k in self.per if k not in KINDS]
        if not self.per or bad or self.shape not in SHAPES or self.mapping not in MAPPINGS:
            raise AnalysisError(f"facet {self.name!r}: per is some of {', '.join(KINDS)}, shape one of "
                                f"{', '.join(SHAPES)}, mapping one of {', '.join(MAPPINGS)}")


@dataclass(frozen=True)
class Reader:
    """A check that reads facets (`aicad help analyses`): its `check` name, the `facets` it reads (as
    `name[kind]`), and how it reads them."""

    check: str
    facets: tuple
    how: str
    modules: tuple = ()  # the modules that read them on its behalf (a test holds this list to the code's calls)


class _Facets(dict):
    """`FACETS`: name -> `Facet`, every registered kit's (`aicad.analysis.kits`), the built-in kits read in on first
    use. A dict, so a test adds a facet of its own for a block (`monkeypatch.setitem(FACETS, ...)`)."""

    def _ready(self):
        if not _LOADED[0]:
            _LOADED[0] = True
            from aicad.analysis.kits import load_builtin

            load_builtin()

    def __getitem__(self, key):
        self._ready()
        return super().__getitem__(key)

    def __contains__(self, key):
        self._ready()
        return super().__contains__(key)

    def __iter__(self):
        self._ready()
        return super().__iter__()

    def __len__(self):
        self._ready()
        return super().__len__()

    def get(self, key, default=None):
        self._ready()
        return super().get(key, default)

    def keys(self):
        self._ready()
        return super().keys()

    def values(self):
        self._ready()
        return super().values()

    def items(self):
        self._ready()
        return super().items()


_LOADED = [False]
FACETS = _Facets()


class _Readers:
    """`READERS`: every registered kit's checks that read facets, in kit order (a sequence)."""

    def _all(self) -> tuple:
        from aicad.analysis.kits import readers

        return readers()

    def __iter__(self):
        return iter(self._all())

    def __len__(self):
        return len(self._all())

    def __getitem__(self, i):
        return self._all()[i]


READERS = _Readers()


def facet_named(name: str) -> Facet:
    """The registry's `name`, else `bad-analysis` naming the known facets."""
    found = FACETS.get(name)
    if found is None:
        raise AnalysisError(f"no facet {name!r}: aicad has {', '.join(sorted(FACETS))} (aicad help analyses)")
    return found

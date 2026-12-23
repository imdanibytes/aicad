"""The facet registry (analysis layer spec §2.2, §2.8): every named, unit-carrying value an analysis can write per
entity, in one place (`FACETS`: each registered analysis kit's, `aicad.analysis.kits`, read in on first use), and the
checks that read them (`READERS`, every kit's, which `aicad help analyses` prints and a test holds to the code's own
reader calls).

A facet has one writer for an entity in a run (OpenMDAO's promotion rule; a `total` adds its writers up): a plugin a
check asks for, else an analysis that applies to any design, else its declared fallback, which stands for the numbers aicad read before the layer existed (a part's `service_temp`, `cables_ok`'s
`ambient=`, `structure.data`'s modulus), so every existing result stays identical. One canonical unit per facet,
checked by name: temperatures are plain °C floats, as `service_temp` and `ambient` always were.

Pure Python: never imports OCP or `aicad.kernel`."""
import math
from collections.abc import Mapping
from dataclasses import dataclass

import numpy as np

from aicad.core.units import Quantity, in_unit, is_number, value_text
from aicad.errors import AicadError
from aicad.kit import load_builtin

# the entity kinds the core gives (a part's, its ports', a cable's) and those kept for kits to come; a kit adds its
# own (`Kit.entities`), so the kinds are these and every registered kit's
CORE_KINDS = ("part", "port", "cable", "member", "coordinate", "thing", "flow_port")
KINDS = CORE_KINDS  # the old name: the core's alone (a kit's are in `Kit.entities`)
MAPPINGS = ("consistent", "conservative")


ABSOLUTE_ZERO = -273.15  # °C


class AnalysisError(AicadError):
    """A refused analysis: two writers of one facet, an undeclared loop, an undeclared read, a missing input, or a
    plugin that broke its own declaration (`bad-analysis`)."""

    code = "bad-analysis"


@dataclass(frozen=True)
class Shape:
    """What one value of a facet is (spec §2.8): `dims` () a number, (3,) a vec3, (n, m) an n-by-m grid (a pattern
    over (θ, φ)), as nested tuples of floats. One type for every shape: it checks a value and a band, flattens a value
    for the facet store and its tolerance, and prints a table's cell. A kit may register its own (`Kit.shapes`,
    a subclass whose `cell` says more)."""

    name: str
    dims: tuple = ()

    def __post_init__(self):
        if not isinstance(self.dims, tuple) or not all(isinstance(d, int) and not isinstance(d, bool) and d > 0
                                                       for d in self.dims):
            raise AnalysisError(f"shape {self.name!r}: dims is a tuple of sizes over 0, got {self.dims!r}")

    @property
    def size(self) -> int:
        return math.prod(self.dims)

    def valid(self, value) -> bool:
        """Whether `value` is one finite value of this shape."""
        def ok(v, dims) -> bool:
            if not dims:
                return is_number(v)
            return isinstance(v, tuple) and len(v) == dims[0] and all(ok(x, dims[1:]) for x in v)
        return ok(value, self.dims)

    def flat(self, value) -> tuple:
        """`value`'s numbers in order, as floats."""
        if not self.dims:
            return (float(value),)
        out = []
        todo = [value]
        for _ in self.dims:
            todo = [x for v in todo for x in v]
        out.extend(float(x) for x in todo)
        return tuple(out)

    def unflat(self, numbers) -> object:
        """The value `flat` gave `numbers` for."""
        numbers = [float(x) for x in numbers]
        if len(numbers) != self.size:
            raise AnalysisError(f"shape {self.name}: {len(numbers)} numbers for {self.size}")
        if not self.dims:
            return numbers[0]
        for d in reversed(self.dims[1:]):
            numbers = [tuple(numbers[i:i + d]) for i in range(0, len(numbers), d)]
        return tuple(numbers)

    def like(self, value, numbers) -> object:
        """A value as `value` is, of the `numbers` that `flat` gives in order (a field's: on the same mesh)."""
        return self.unflat(numbers)

    def between(self, a, b, share: float) -> object:
        """The value `share` of the way from `a` to `b`."""
        was, to = np.asarray(self.flat(a), float), np.asarray(self.flat(b), float)
        return self.like(b, was + share * (to - was))

    def pack(self, values: list) -> dict:
        """`values` as the facet store keeps them: name -> a number or an array. `unpack` reads them back."""
        return {"value": np.array([self.flat(v) for v in values], dtype=float).reshape((len(values), *self.dims))}

    def unpack(self, data: Mapping, count: int) -> list:
        """The `count` values `pack` gave `data` for; a ValueError where they do not fit."""
        raw = np.asarray(data["value"], dtype=float)
        if raw.shape != (count, *self.dims):
            raise ValueError("values that do not fit their keys")  # builtin-ok: the facet store catches it, a damaged entry
        return [self.unflat(v.reshape(-1)) for v in raw]

    def band_ok(self, band) -> bool:
        """Whether `band` is `(low, high)`: two values of this shape, low at or under high at every place."""
        return (isinstance(band, tuple) and len(band) == 2 and all(self.valid(b) for b in band)
                and all(lo <= hi for lo, hi in zip(self.flat(band[0]), self.flat(band[1]))))

    def magnitude(self, value) -> float:
        """What a table sorts by: the value, a vec3's length, a grid's largest."""
        if not self.dims:
            return value
        flat = self.flat(value)
        return math.sqrt(sum(x * x for x in flat)) if self.dims == (3,) else max(flat)

    def cell(self, value, band) -> str:
        """A table's cell: a number to four figures (one decimal with its band), a vec3 per axis, a grid's size and
        range."""
        if not self.dims:
            return f"{value:.4g}" if band is None else f"{value:.1f} ({band[0]:.1f} to {band[1]:.1f})"
        if self.dims == (3,):
            text = "(" + ", ".join(f"{x:+.3f}" for x in value) + ")"
            return text if band is None else text + " (" + ", ".join(f"{lo:+.3f}..{hi:+.3f}" for lo, hi in
                                                                    zip(*band)) + ")"
        flat = self.flat(value)
        text = f"{'x'.join(map(str, self.dims))} {min(flat):.4g}..{max(flat):.4g}"
        return text if band is None else text + f" (band {min(self.flat(band[0])):.4g}..{max(self.flat(band[1])):.4g})"


SCALAR = Shape("scalar")
VEC3 = Shape("vec3", (3,))
CORE_SHAPES = {"scalar": SCALAR, "vec3": VEC3}
SHAPES: dict = dict(CORE_SHAPES)  # name -> Shape: the core's and every registered kit's


def shape_of(spec) -> Shape:
    """The `Shape` a facet's `shape` names: "scalar", "vec3", a registered name, `("array", dims)` (an n-d grid), or a
    `Shape`; `bad-analysis` otherwise."""
    if isinstance(spec, Shape):
        return spec
    if isinstance(spec, str) and spec in SHAPES:
        return SHAPES[spec]
    if isinstance(spec, tuple) and len(spec) == 2 and spec[0] == "array" and isinstance(spec[1], tuple) and spec[1]:
        return Shape(f"array{'x'.join(map(str, spec[1]))}" if all(isinstance(d, int) for d in spec[1])
                     else "array", spec[1])
    raise AnalysisError(f"no facet shape {spec!r}: scalar, vec3, ('array', (n, m)) or a kit's "
                        f"({', '.join(sorted(SHAPES))})")


@dataclass(frozen=True)
class Facet:
    """One registry entry: `name`, the entity kinds it is given `per` (a part's and a cable's temperature are one
    facet; the core's kinds or a kit's, checked when its kit registers), its one canonical `unit` (by name), its
    `shape` ("scalar", "vec3", `("array", (n, m))` or a kit's: `shape_of`), its `mapping` ("consistent": temperature,
    a shift; "conservative": a power, a force; R§1 preCICE), the `fallback` writer's name (used when no requested
    plugin writes it; None: none, a reader then refuses with `missing-input`), `tol` (equality within a coupling group,
    P7) and `version` (in every cache key: a changed meaning bumps it)."""

    name: str
    per: tuple
    unit: str
    shape: object = "scalar"
    mapping: str = "consistent"
    fallback: str | None = None
    tol: float = 0.0
    version: int = 1
    means: str = ""
    total: bool = False  # what an entity has of it is every writer's added up (heat: its losses and its friction)

    def __post_init__(self):
        if not isinstance(self.per, tuple) or not self.per or not all(isinstance(k, str) and k for k in self.per) \
                or self.mapping not in MAPPINGS or not isinstance(self.shape, (str, tuple, Shape)):
            raise AnalysisError(f"facet {self.name!r}: per is a tuple of entity kinds ({', '.join(CORE_KINDS)} or a "
                                f"kit's), shape a name, ('array', dims) or a Shape, mapping one of "
                                f"{', '.join(MAPPINGS)}")
        if not isinstance(self.shape, str) or self.shape in SHAPES:  # a kit's own named shape is checked on register
            shape_of(self.shape)

    @property
    def form(self) -> Shape:
        """Its `Shape`."""
        return shape_of(self.shape)

    def value_of(self, value) -> object:
        """`value` as a design writes it (`14 * bar`, a tuple of quantities, a plain number of `unit`) as the facet's
        own: numbers of `unit`, in its shape. Refused where it is neither."""
        def plain(v):
            if isinstance(v, tuple):
                return tuple(plain(x) for x in v)
            return in_unit(v, self.unit) if isinstance(v, Quantity) else float(v) if is_number(v) else v
        got = plain(value)
        if not self.form.valid(got):
            raise AnalysisError(f"{self.name} is a {self.form.name} in {self.unit}, got {value_text(value)}")
        if self.unit == "°C" and min(self.form.flat(got)) < ABSOLUTE_ZERO:
            raise AnalysisError(f"{self.name} is over {ABSOLUTE_ZERO:g}°C, got {value_text(value)}")
        return got


@dataclass(frozen=True)
class Reader:
    """A check that reads facets (`aicad help analyses`): its `check` name, the `facets` it reads (as
    `name[kind]`), and how it reads them."""

    check: str
    facets: tuple
    how: str
    modules: tuple = ()  # the modules that read them on its behalf (a test holds this list to the code's calls)


class _Facets(dict):
    """`FACETS`: name -> `Facet`, every registered kit's (`aicad.kit`), the built-in kits read in on first
    use. A dict, so a test adds a facet of its own for a block (`monkeypatch.setitem(FACETS, ...)`)."""

    def __getitem__(self, key):
        load_builtin()
        return super().__getitem__(key)

    def __contains__(self, key):
        load_builtin()
        return super().__contains__(key)

    def __iter__(self):
        load_builtin()
        return super().__iter__()

    def __len__(self):
        load_builtin()
        return super().__len__()

    def get(self, key, default=None):
        load_builtin()
        return super().get(key, default)

    def keys(self):
        load_builtin()
        return super().keys()

    def values(self):
        load_builtin()
        return super().values()

    def items(self):
        load_builtin()
        return super().items()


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

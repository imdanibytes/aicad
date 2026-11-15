"""P4's fuzz (analysis layer spec §2.5, §4 row P4): the facet store's keys and entries.

- Key stability: the same plugin, setup, inputs and views give the same key, whatever order the inputs' entries
  come in.
- Key sensitivity: any change to a read facet's value, band or missing entry, to a view, to the setup, to the
  plugin's version or to the entities gives a new key; a change to a read facet's origins or assumptions does not.
- A round-trip of values (scalar and vec3), origins, bands, missing entries and assumptions through `.npz`.
- The tolerance lookup of a coupled input, through `FacetStore.put`/`get`: a hit when every value is within the
  facet's `tol` (inclusive), a miss past it, the nearest slot of several.
- Early cutoff: an upstream re-solved (its setup changed) to values equal to the last (an int one time, a float the
  next) keys its downstream alike, so the downstream replays.

Run long: `uv run pytest tests/analysis/test_fuzz_p4_store.py --hypothesis-profile=fuzz`."""
import dataclasses
from dataclasses import dataclass
from typing import ClassVar

import pytest
from hypothesis import assume, given
from hypothesis import strategies as st

from aicad.analysis import Backbone, Coupled, FacetValue, PartKey, facets
from aicad.analysis import store as fs
from aicad.analysis.store import FacetStore, decode, encode, plugin_key, value_digest
from aicad.checks import Input

pytestmark = pytest.mark.fuzz

PATHS = st.lists(st.sampled_from([f"m.p{i}" for i in range(8)]), min_size=1, max_size=6, unique=True)
FLOATS = st.floats(-1e6, 1e6, allow_nan=False, allow_infinity=False)
TEXT = st.text(st.characters(codec="utf-8", exclude_categories=("Cs", "Cc")), max_size=12)


@dataclass(frozen=True)
class Reader:
    """A toy plugin: reads temperature, writes heat; its setup `gain`."""

    gain: float = 1.0
    source: str | None = None
    name: ClassVar[str] = "toy.reader"
    version: ClassVar[int] = 1
    reads: ClassVar[tuple] = ("temperature",)
    writes: ClassVar[tuple] = ("heat",)
    views: ClassVar[tuple] = ("area",)

    def solve(self, view):
        t = view.read("temperature")
        return {"heat": FacetValue({k: self.gain * v for k, v in t.values.items()}, self.name)}


@dataclass(frozen=True)
class CoupledReader(Reader):
    name: ClassVar[str] = "toy.coupled"
    reads: ClassVar[tuple] = (Coupled("temperature", why="a toy loop"),)


@st.composite
def facet_values(draw, paths=None):
    paths = paths if paths is not None else draw(PATHS)
    keys = [PartKey(p) for p in paths]
    valued = draw(st.lists(st.sampled_from(keys), unique=True)) if len(keys) > 1 else keys
    values = {k: draw(FLOATS) for k in valued}
    bands = {k: tuple(sorted((draw(FLOATS), draw(FLOATS)))) for k in draw(st.lists(st.sampled_from(valued),
                                                                                   unique=True))} if valued else {}
    missing = {k: draw(TEXT) for k in keys if k not in values and draw(st.booleans())}
    origins = {k: draw(TEXT) for k in values}
    return FacetValue(values, "toy.writer", origins, (), "", missing, bands)


def _backbone(paths, area=1.0):
    keys = [PartKey(p) for p in paths]
    return Backbone({"part": keys}, {"area": lambda: ({k: (area, "") for k in keys}, {})})


@given(facet_values(), st.floats(0.1, 10), st.randoms())
def test_the_same_inputs_give_the_same_key(fv, gain, rnd):
    paths = sorted({k.path for k in (*fv.values, *fv.missing)} | {"m.p0"})
    shuffled = list(fv.values.items())
    rnd.shuffle(shuffled)
    again = FacetValue(dict(shuffled), fv.writer, fv.origins, fv.assumed, "x", dict(reversed(fv.missing.items())),
                       dict(reversed(fv.bands.items())))
    a = plugin_key("base", Reader(gain), {"temperature": fv}, _backbone(paths))
    b = plugin_key("base", Reader(gain), {"temperature": again}, _backbone(list(reversed(paths))))
    assert a == b
    # words are not values: origins and assumptions leave the key alone
    worded = dataclasses.replace(fv, origins={k: "elsewhere" for k in fv.values},
                                 assumed=(Input("h", 5.0, "typical", "free air"),))
    assert plugin_key("base", Reader(gain), {"temperature": worded}, _backbone(paths)) == a
    # a user's line moved is not a new setup
    assert plugin_key("base", Reader(gain, source="f.py:9"), {"temperature": fv}, _backbone(paths)) == a


@given(facet_values(), st.data())
def test_any_read_value_change_gives_a_new_key(fv, data):
    paths = sorted({k.path for k in (*fv.values, *fv.missing)} | {"m.p0"})
    base = plugin_key("base", Reader(), {"temperature": fv}, _backbone(paths))
    change = data.draw(st.sampled_from(["value", "band", "missing", "view", "setup", "entities", "base", "version"]))
    inputs, backbone, plugin, b = {"temperature": fv}, _backbone(paths), Reader(), "base"
    if change == "value":
        assume(fv.values)
        k = data.draw(st.sampled_from(sorted(fv.values)))
        new = data.draw(FLOATS.filter(lambda x: x != fv.values[k]))
        inputs = {"temperature": dataclasses.replace(fv, values={**fv.values, k: new})}
    elif change == "band":
        assume(fv.values)
        k = data.draw(st.sampled_from(sorted(fv.values)))
        band = (fv.values[k] - 1.0, fv.values[k] + 2.0)
        assume(fv.bands.get(k) != band)
        inputs = {"temperature": dataclasses.replace(fv, bands={**fv.bands, k: band})}
    elif change == "missing":
        k = PartKey("m.other")
        inputs = {"temperature": dataclasses.replace(fv, missing={**fv.missing, k: "why"})}
    elif change == "view":
        backbone = _backbone(paths, area=2.0)
    elif change == "setup":
        plugin = Reader(gain=2.0)
    elif change == "entities":
        backbone = _backbone([*paths, "m.extra"])
    elif change == "base":
        b = "another aicad"
    else:
        plugin = type("Reader2", (Reader,), {"version": 2, "__module__": Reader.__module__})()
    assert plugin_key(b, plugin, inputs, backbone) != base


@given(facet_values(), st.lists(st.tuples(st.text(max_size=6), st.one_of(FLOATS, TEXT, st.integers(-99, 99)),
                                          st.sampled_from(["typical", "declared", "derived"]), TEXT), max_size=4))
def test_values_bands_missing_and_assumptions_round_trip_through_npz(tmp_path_factory, fv, assumed):
    fv = dataclasses.replace(fv, assumed=tuple(Input(*a) for a in assumed))
    vec = FacetValue({k: (v, -v, 0.5) for k, v in fv.values.items()}, "toy.vec")
    data = encode([({"temperature": fv}, {})])
    path = tmp_path_factory.mktemp("rt") / "entry.npz"
    import numpy as np

    np.savez(path, **fs.npz_store.arrays(data))
    loaded = fs.npz_store.load(path)
    [(written, coupled)] = decode(loaded)
    got = written["temperature"]
    assert coupled == {}
    assert got.values == fv.values and got.bands == fv.bands and got.missing == fv.missing
    assert got.origins == fv.origins and got.assumed == fv.assumed and got.writer == fv.writer
    assert value_digest(got) == value_digest(fv)
    # a vec3 facet keeps its three components
    facets.FACETS["toy_shift"] = facets.Facet("toy_shift", ("part",), "mm", shape="vec3")
    try:
        [(w, _)] = decode(fs.npz_store.arrays(encode([({"toy_shift": vec}, {})])) | {"format": fs.FORMAT})
        assert w["toy_shift"].values == vec.values
    finally:
        del facets.FACETS["toy_shift"]


@given(facet_values(), st.floats(1e-6, 1.0), st.data())
def test_a_coupled_input_hits_within_its_tolerance_and_misses_past_it(tmp_path_factory, fv, tol, data):
    assume(fv.values)
    paths = sorted({k.path for k in (*fv.values, *fv.missing)})
    store = FacetStore(tmp_path_factory.mktemp("tol"), "base")
    temp, builtin = facets.FACETS["temperature"], fs.BUILTIN
    facets.FACETS["temperature"] = dataclasses.replace(temp, tol=tol)
    fs.BUILTIN = (*builtin, __name__)  # the toy plugin stored, as a kit's would be
    try:
        plugin = CoupledReader()
        backbone = _backbone(paths)
        inputs = {"temperature": fv}
        key = store.key(plugin, inputs, backbone)
        assert key is not None
        written = {"heat": FacetValue({k: 1.0 for k in fv.values}, plugin.name)}
        store.put(key, plugin, written, inputs)
        k = data.draw(st.sampled_from(sorted(fv.values)))
        sign = data.draw(st.sampled_from([-1.0, 1.0]))
        # the exact key leaves the coupled values out: a shifted input has the same key
        near = dataclasses.replace(fv, values={**fv.values, k: fv.values[k] + sign * tol * 0.5})
        assert store.key(plugin, {"temperature": near}, backbone) == key
        assert store.get(key, plugin, {"temperature": near}) is not None
        assert store.get(key, plugin, {"temperature": fv}) is not None
        far = dataclasses.replace(fv, values={**fv.values, k: fv.values[k] + sign * tol * 1.5})
        assume(abs(far.values[k] - fv.values[k]) > tol)  # past it in floating point too
        assert store.get(key, plugin, {"temperature": far}) is None
        # at the boundary, through the store: a hit exactly when the difference (as floats) is at most tol
        edge = fv.values[k] + sign * tol
        got = store.get(key, plugin, {"temperature": dataclasses.replace(fv, values={**fv.values, k: edge})})
        assert (got is not None) == (abs(edge - fv.values[k]) <= tol)
        if got is not None:
            assert got["heat"].values == written["heat"].values
        # solved again at the far point, both are kept: each hits
        store.put(key, plugin, written, {"temperature": far})
        assert store.get(key, plugin, {"temperature": far}) is not None
        assert store.get(key, plugin, {"temperature": fv}) is not None
    finally:
        facets.FACETS["temperature"], fs.BUILTIN = temp, builtin


@given(facet_values(), st.floats(1e-3, 1.0), st.floats(0.05, 0.45))
def test_the_lookup_replays_the_nearest_slot_not_the_newest(tmp_path_factory, fv, tol, frac):
    assume(fv.values and all(abs(v) < 1e3 for v in fv.values.values()))
    paths = sorted({k.path for k in (*fv.values, *fv.missing)})
    store = FacetStore(tmp_path_factory.mktemp("near"), "base")
    temp, builtin = facets.FACETS["temperature"], fs.BUILTIN
    facets.FACETS["temperature"] = dataclasses.replace(temp, tol=tol)
    fs.BUILTIN = (*builtin, __name__)
    try:
        plugin, backbone = CoupledReader(), _backbone(paths)
        shifted = dataclasses.replace(fv, values={k: v + tol * 0.9 for k, v in fv.values.items()})
        key = store.key(plugin, {"temperature": fv}, backbone)
        old = {"heat": FacetValue({k: 1.0 for k in fv.values}, plugin.name)}
        new = {"heat": FacetValue({k: 2.0 for k in fv.values}, plugin.name)}
        store.put(key, plugin, old, {"temperature": fv})
        store.put(key, plugin, new, {"temperature": shifted})  # the newest
        # asked nearer the first: both are within tol, the first is nearer
        asked = dataclasses.replace(fv, values={k: v + tol * 0.9 * frac for k, v in fv.values.items()})
        assert store.get(key, plugin, {"temperature": asked})["heat"].values == old["heat"].values
        assert store.get(key, plugin, {"temperature": shifted})["heat"].values == new["heat"].values
        # other missing texts are not the same inputs: a miss
        if fv.missing:
            k = min(fv.missing)
            other = dataclasses.replace(fv, missing={**fv.missing, k: fv.missing[k] + " (else)"})
            assert store.get(key, plugin, {"temperature": other}) is None
    finally:
        facets.FACETS["temperature"], fs.BUILTIN = temp, builtin


@dataclass(frozen=True)
class Up:
    """A toy upstream: writes `level` as every part's temperature; `label` is setup that changes no value."""

    level: float = 0.0
    label: str = ""
    source: str | None = None
    name: ClassVar[str] = "toy.up"
    version: ClassVar[int] = 1
    reads: ClassVar[tuple] = ()
    writes: ClassVar[tuple] = ("temperature",)
    views: ClassVar[tuple] = ()

    def solve(self, view):
        return {"temperature": FacetValue({k: self.level for k in view.entities("part")}, self.name)}


@given(st.integers(-200, 200), TEXT, TEXT, st.booleans(), PATHS)
def test_an_upstream_re_solved_to_equal_values_leaves_its_downstream_replayed(tmp_path_factory, level, a, b, as_int,
                                                                              paths):
    assume(a != b)
    directory = tmp_path_factory.mktemp("cut")
    builtin = fs.BUILTIN
    fs.BUILTIN = (*builtin, __name__)
    try:
        first = Up(level if as_int else float(level), a)
        second = Up(float(level) if as_int else level, b)  # an int one run, a float the next: equal values
        fs.reset_counts()
        backbone = _backbone(paths)
        backbone.store = FacetStore(directory, "base")
        one = backbone.solve(("heat",), plugins=(first, Reader()))
        assert fs.COUNTS["solves"]["toy.reader"] == 1
        fs.reset_counts()
        backbone = _backbone(paths)
        backbone.store = FacetStore(directory, "base")
        two = backbone.solve(("heat",), plugins=(second, Reader()))
        assert fs.COUNTS["solves"]["toy.up"] == 1  # its setup changed: solved again
        assert fs.COUNTS["solves"]["toy.reader"] == 0 and fs.COUNTS["replays"]["toy.reader"] == 1
        assert two["heat"].values == one["heat"].values
    finally:
        fs.BUILTIN = builtin
        fs.reset_counts()

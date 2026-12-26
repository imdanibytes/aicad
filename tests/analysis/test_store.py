"""P4 (analysis layer spec §2.5, §4 row P4): the facet store on built models.

- A second run replays every plugin: the solve counter is 0.
- An edit to a part outside the network's subtree (the network on `outer.bay`, the edit to `outer.other`) leaves the
  thermal solve replayed: what it reads (the bay's subtree identity, the heat on it) is unchanged.
- An edit inside the bay that leaves the temperatures equal (a class attribute nothing thermal reads) re-solves
  thermal, and a toy plugin reading its temperatures replays (early cutoff: keyed on value digests).
- A user-written plugin is never stored; a plugin's view reads only the attributes it declares.
- `cables_ok` reads a cable's solved temperature when the run solves a `thermal.network` over it, says so, and adds
  the network's assumptions to its inputs; it is then not kept by the check cache. A plain build is unchanged.
- `aicad cache` lists the facet store and `--clear` empties it."""
import functools
from dataclasses import dataclass
from typing import ClassVar

import numpy as np
import pytest

from aicad import A, Assembly, Box, Part, V, W, build, mm
from aicad.kits.wiring import cables_ok
from aicad.kits import thermal
from aicad.analysis import Facet, FacetValue, PartKey, facets
from aicad.analysis import store as fs
from aicad.analysis.field_mesh import FIELD, Field, FieldMesh
from aicad.analysis.plugin import FacetView
from aicad.cache import BuildCache
from tests.analysis.test_thermal import Block
from tests.helpers import leave_checks_to_workers


class Other(Part):
    process = "cnc"
    material = "aluminium_6061"

    def __init__(self, size=40 * mm, **params):
        super().__init__(**params)
        self.size = size

    def build(self):
        self.body = Box(self.size, self.size, self.size)


class Bay(Assembly):
    def build(self):
        self.bottom = Block()
        self.top = Block().at(0 * mm, 0 * mm, 10 * mm)

    def checks(self):
        yield thermal.network(ambient=20)
        yield thermal.temps_ok(self.top, below=100)


class Outer(Assembly):
    bay_cls = Bay

    def __init__(self, other=40 * mm, **params):
        super().__init__(**params)
        self.other_size = other

    def build(self):
        self.bay = self.bay_cls()
        self.other = Other(size=self.other_size).at(500 * mm, 0 * mm, 0 * mm)

    def checks(self):
        yield thermal.source(self.bay.top, 5 * W)


class Noted(Block):
    note = "first"  # nothing thermal reads it: a class attribute in the bay's identity alone


def _bay_with(note: str):
    noted = type("Noted", (Noted,), {"note": note, "__module__": __name__, "__qualname__": "Noted"})

    class NotedBay(Bay):
        def build(self):
            self.bottom = Block()
            self.top = noted().at(0 * mm, 0 * mm, 10 * mm)

    NotedBay.__qualname__ = "NotedBay"
    return NotedBay


class Shifted(Bay):
    """The bay with its top block shifted 20mm along x: a smaller contact."""

    def build(self):
        self.bottom = Block()
        self.top = Block().at(20 * mm, 0 * mm, 10 * mm)


def _outer(other=40 * mm, bay=Bay):
    return type("Outer", (Outer,), {"bay_cls": bay, "__module__": __name__, "__qualname__": "Outer"})(other=other)


def _build(part, root):
    return build(part, cache=BuildCache.for_root(root), only=["thermal"])  # one line: the same call source


@pytest.fixture
def counts():
    fs.reset_counts()
    yield fs.COUNTS
    fs.reset_counts()


def _lines(result) -> dict:
    return {(c.path, c.name): c for c in result.checks}


def test_a_second_run_replays_every_plugin(tmp_path, counts):
    first = _build(_outer(), tmp_path)
    assert fs.solve_count() > 0 and counts["solves"]["thermal.network"] == 1
    assert list((tmp_path / ".aicad" / "facets").glob("*.npz"))
    fs.reset_counts()
    again = _build(_outer(), tmp_path)
    assert fs.solve_count() == 0, dict(counts["solves"])
    assert counts["replays"]["thermal.network"] >= 1 and counts["replays"]["electrics.losses"] >= 1
    assert [(c.name, c.status, c.message, c.inputs) for c in again.checks] == \
        [(c.name, c.status, c.message, c.inputs) for c in first.checks]
    assert "5W in all" in _lines(again)[("outer.bay", "thermal.network")].message


def test_what_another_process_solved_meanwhile_is_read_not_solved_again(tmp_path, counts, monkeypatch):
    """Two checks of one analysis, each in a process of its own: the second finds nothing kept, waits for the first, and reads
    what that found."""
    _build(_outer(), tmp_path)
    fs.reset_counts()
    kept, waited = fs.FacetStore.get, set()

    def get(self, key, *rest):  # nothing kept, the first time each is looked for
        first = key not in waited
        waited.add(key)
        return None if first else kept(self, key, *rest)
    monkeypatch.setattr(fs.FacetStore, "get", get)
    _build(_outer(), tmp_path)
    assert waited and fs.solve_count() == 0, dict(counts["solves"])
    assert not list((tmp_path / ".aicad" / "facets").glob("*.solving"))


def test_an_edit_outside_the_networks_subtree_leaves_its_solve_replayed(tmp_path, counts):
    _build(_outer(), tmp_path)
    fs.reset_counts()
    _build(_outer(other=60 * mm), tmp_path)  # `other` is outside outer.bay, which the network covers
    assert counts["solves"]["thermal.network"] == 0 and counts["replays"]["thermal.network"] >= 1
    fs.reset_counts()
    _build(_outer(bay=Shifted), tmp_path)  # inside the bay: re-solved
    assert counts["solves"]["thermal.network"] == 1


@dataclass(frozen=True)
class Margin:
    """A toy downstream plugin: each part's margin under 100°C (it reads `temperature`, writes `margin`)."""

    source: str | None = None
    name: ClassVar[str] = "toy.margin"
    version: ClassVar[int] = 1
    reads: ClassVar[tuple] = ("temperature",)
    writes: ClassVar[tuple] = ("margin",)
    views: ClassVar[tuple] = ()

    def solve(self, view) -> dict:
        t = view.read("temperature")
        return {"margin": FacetValue({k: 100.0 - v for k, v in t.values.items() if k.kind == "part"}, self.name)}


def _with_margin(result, root):
    """`thermal.network` and `toy.margin` solved on the bay, through the facet store the build used."""
    from aicad.kits.electrics_facets import electrics_fallbacks
    from aicad.analysis.kernel.stored import facet_store_for
    from aicad.check_cache import CheckStore, _Identities
    from aicad.check_run import CheckRun, running
    from aicad.analysis.kernel.subtree import analysis_backbone
    from aicad.kernel.mass import MassReader
    from aicad.kits.thermal.kernel.thermal_reader import _plugin, scope_attributes
    from aicad.profile import using
    from aicad.kits.thermal import NetworkAnalysis

    built, profile = result.built, result.profile
    cache = BuildCache.for_root(root)
    store = facet_store_for(cache, CheckStore(cache, profile).facet_base, functools.partial(_Identities, profile=profile))
    bay = built.children["bay"]
    with using(profile), running(CheckRun(mass=MassReader(built, profile), facets=store)):
        backbone = analysis_backbone(bay, profile)
        scope_attributes(backbone, bay, profile)
        return backbone.solve(("margin", "temperature"), plugins=(_plugin(bay, NetworkAnalysis(ambient=20.0)),
                                                                   Margin()), fallbacks=electrics_fallbacks())


def test_an_edit_that_leaves_the_temperatures_equal_re_solves_thermal_and_replays_downstream(tmp_path, counts,
                                                                                               monkeypatch):
    monkeypatch.setitem(facets.FACETS, "margin", Facet("margin", ("part",), "K"))
    monkeypatch.setattr(fs, "BUILTIN", (*fs.BUILTIN, __name__))  # the toy plugin stored, as a kit's would be
    first = _with_margin(_build(_outer(bay=_bay_with("first")), tmp_path), tmp_path)
    assert counts["solves"]["toy.margin"] == 21  # on the temperatures, at eight places across each of its two bands, and at the four pairs of ends
    fs.reset_counts()
    second = _with_margin(_build(_outer(bay=_bay_with("second")), tmp_path), tmp_path)
    assert counts["solves"]["thermal.network"] >= 1  # its subtree's identity changed: re-solved
    assert second["temperature"].values == first["temperature"].values  # to equal temperatures
    assert counts["solves"]["toy.margin"] == 0 and counts["replays"]["toy.margin"] == 21  # so downstream replays
    assert second["margin"].values == first["margin"].values


@dataclass(frozen=True)
class UserPlugin(Margin):
    name: ClassVar[str] = "user.margin"


def test_a_user_plugin_is_never_stored_and_a_view_reads_only_what_it_declares(tmp_path):
    assert not fs.storable(UserPlugin())  # a test module's: user code
    assert not fs.storable(Margin())  # likewise, until a test makes its module aicad's own
    from aicad.kits.electrics_facets import ElectricLosses
    from aicad.analysis.fallbacks import DeclaredTemperature

    assert fs.storable(ElectricLosses()) and not fs.storable(DeclaredTemperature())
    from aicad.analysis import AnalysisError, Backbone

    backbone = Backbone({"part": [PartKey("m.a")]}, {"area": lambda: ({}, {})})
    with pytest.raises(AnalysisError) as err:
        FacetView(backbone, {}, Margin()).attribute("area")
    assert err.value.code == "undeclared-read"


# --- cables_ok reads a solved cable temperature --------------------------------------------------------------------


def _rig(only=None, root=None, ambient=None):
    from aicad.kits.wiring import Cable
    from tests.analysis.test_losses import Buck
    from tests.w3_fixtures import Load, Src

    class Rig(Assembly):
        def build(self):
            self.src = Src()
            self.buck = Buck().at(200 * mm, 0 * mm, 0 * mm)
            # heat round two: a cable's conductors carry heat from the parts its ends land on, so the buck is kept
            # cool (0.5A out: 0.67W lost) to leave the cable's own temperature under the ambients these tests compare
            self.a = Load(amps=0.5 * A, volts=12 * V).at(400 * mm, 0 * mm, 0 * mm)
            self.c1 = Cable("CF9_4X05", ends=(self.src.dc_out, self.buck.dc_in))
            self.c2 = Cable("CF9_4X05", ends=(self.buck.dc_out, self.a.dc_in))

        def checks(self):
            yield thermal.source(self.a, 0.2 * W)
            yield thermal.network(ambient=30)
            yield from cables_ok(self, **({} if ambient is None else {"ambient": ambient}))

    return build(Rig(), cache=None if root is None else BuildCache.for_root(root), only=only)


def test_cables_ok_reads_the_solved_temperature_when_the_run_solves_a_network(tmp_path):
    plain = {k: c for k, c in _lines(_rig(ambient=50)).items() if "cables_ok" in c.name}
    hot = _rig(["thermal", "cables_ok"], tmp_path, ambient=50)
    lines = _lines(hot)
    assert lines[("rig", "thermal.network")].passed, lines[("rig", "thermal.network")].message
    current = lines[("rig", "cables_ok(c2): current")]
    # the network's air is 30°C (the cable's band to 44°C: heat round two, its conductors carry heat in from the buck),
    # cables_ok's 50°C: the higher decides, never a cooler rating than a plain build's
    assert "rated at 50°C: cables_ok(ambient=50), over the " in current.message, current.message
    assert "thermal.network on rig solved for it" in current.message and "7.13A at 50°C" in current.message
    names = [i.name for i in current.inputs]
    assert "temperature" in names and "convection h" in names, names
    # the other rules read no temperature: as in a plain build
    for key, c in plain.items():
        if not key[1].endswith(": current") and key in lines:
            assert (lines[key].status, lines[key].message) == (c.status, c.message)
    assert "at 50°C" in plain[("rig", "cables_ok(c2): current")].message or \
        "solved it" not in plain[("rig", "cables_ok(c2): current")].message
    uncached = dict(hot.check_cache["uncached"])
    assert "thermal.network on rig solves in this run" in uncached["rig: cables_ok(c2): current"]


def test_a_solved_band_over_cables_ok_s_ambient_decides_and_the_rating_says_so(tmp_path):
    import re

    plain = _lines(_rig(ambient=20))[("rig", "cables_ok(c2): current")]
    hot = _lines(_rig(["thermal", "cables_ok"], tmp_path, ambient=20))[("rig", "cables_ok(c2): current")]
    assert "rated 10A at 20°C" in plain.message, plain.message
    found = re.search(r"rated at (\d+(?:\.\d)?)°C: its band's high end as thermal\.network on rig solved it "
                      r"\(([\d.]+)°C \(([\d.]+) to ([\d.]+)\)\), over cables_ok\(ambient=20\)", hot.message)
    assert found, hot.message
    used, t, lo, hi = map(float, found.groups())
    assert lo <= t <= hi and hi > 20 and used >= hi and used - hi < 0.1 + 1e-9  # its band's high end, one decimal up
    rated = re.search(r"CF9_4X05 rated ([\d.]+)A at ([\d.]+)°C", hot.message)
    assert rated and float(rated[2]) == used and float(rated[1]) < 10, hot.message  # warmer: rated lower
    [temp] = [i for i in hot.inputs if i.name == "temperature"]
    assert temp.value == f"{used:.1f}°C" and temp.provenance == "derived"


def test_aicad_cache_lists_and_clears_the_facet_store(tmp_path, capsys):
    from aicad.cli import main

    (tmp_path / "project.toml").write_text("")
    _build(_outer(), tmp_path)
    assert list((tmp_path / ".aicad" / "facets").glob("*.npz"))
    main(["cache", "--root", str(tmp_path)])
    out = capsys.readouterr().out
    assert ".aicad/facets: " in out and ".aicad/facets: 0 entries" not in out, out
    main(["cache", "--clear", "--root", str(tmp_path)])
    assert not list((tmp_path / ".aicad" / "facets").glob("*.npz"))


# --- the check pool: the parent solves, the workers replay ------------------------------------------------------------

BAY_FILE = '''from aicad import Assembly, Box, Part, W, mm
from aicad.kits import thermal


class Block(Part):
    process = "cnc"
    material = "aluminium_6061"

    def build(self):
        self.body = Box(100 * mm, 100 * mm, 10 * mm)


class Bay(Assembly):
    def build(self):
        self.bottom = Block()
        self.top = Block().at(0 * mm, 0 * mm, 10 * mm)
        self.side = Block().at(300 * mm, 0 * mm, 0 * mm)

    def checks(self):
        yield thermal.source(self.top, 5 * W)
        yield thermal.source(self.side, 2 * W)
        yield thermal.network(ambient=20)
        yield thermal.temps_ok(self.top, below=100)
        yield thermal.temps_ok(self.bottom, below=100)
        yield thermal.temps_ok(self.side, below=100)
        yield thermal.temps_ok(self, below=100)


__main_part__ = Bay
'''


def test_under_the_check_pool_workers_never_solve(tmp_path, monkeypatch):
    from aicad.kernel import check_pool
    from aicad.project import build_file

    root = tmp_path / "bay"
    (root / "parts").mkdir(parents=True)
    (root / "parts" / "bay.py").write_text(BAY_FILE)
    (root / "project.toml").write_text('[project]\nprocess = "cnc"\n')
    log = tmp_path / "solves.log"
    monkeypatch.setenv(fs.LOG_ENV, str(log))
    monkeypatch.setenv(check_pool.ENV, "3")
    monkeypatch.setenv(check_pool.MIN_ENV, "0")
    monkeypatch.setattr(check_pool, "STARTUP", 0.0)
    leave_checks_to_workers(monkeypatch)
    pools = []
    real = check_pool.Pool.collect

    def collect(self):
        done, left = real(self)
        pools.append((len(done), len(left), self.workers.failed))
        return done, left

    monkeypatch.setattr(check_pool.Pool, "collect", collect)
    result = build_file("parts/bay.py", root=root, cache=BuildCache.for_root(root), only=["thermal"], spread=True)
    assert result.passed, str(result)
    assert pools and pools[0][0] > 0 and pools[0][1:] == (0, []), pools  # the workers measured their shares
    pids = {line.split()[0] for line in log.read_text().splitlines()}
    import os

    assert pids == {str(os.getpid())}, log.read_text()  # every solve the parent's, before the spread
    assert "thermal.network" in log.read_text()
    statuses = {c.name: c.status for c in result.checks}
    assert statuses["thermal.temps_ok(top)"] == "pass" and len(statuses) == 5, statuses


def test_workers_never_solve_whatever_else_their_parent_has_loaded(tmp_path, monkeypatch):
    from aicad.kit import load

    load("rf")  # antennas: a kind of entity no thermal solve looks among
    test_under_the_check_pool_workers_never_solve(tmp_path, monkeypatch)


def test_a_solve_is_keyed_by_the_kinds_it_may_look_among():
    from aicad.analysis import AnalysisError, Backbone, CableKey

    @dataclass(frozen=True)
    class Level:
        name = "toy.level"
        version = 1
        reads = ()
        writes = ("temperature",)
        views = ()
        source = None

    few, more = {"part": [PartKey("a")], "cable": ()}, {"part": [PartKey("a")], "cable": (), "gadget": [PartKey("a")]}
    keys = [fs.plugin_key("base", Level(), {}, Backbone(e)) for e in (few, more, {**few, "part": [PartKey("b")]})]
    assert keys[0] == keys[1] != keys[2]
    view = FacetView(Backbone(more), {}, Level())
    assert view.entities("part") == (PartKey("a"),) and not view.has(CableKey("c"))
    with pytest.raises(AnalysisError) as err:
        view.entities("gadget")
    assert err.value.code == "undeclared-read"


# --- review fixes: bad bands, numbers as floats, damaged entries, views, the covering network, one cap -------------


def test_a_band_that_is_not_a_low_high_pair_is_bad_analysis():
    from aicad.analysis import AnalysisError, Backbone

    @dataclass(frozen=True)
    class Bad:
        band: object = 5.0
        source: str | None = None
        name: ClassVar[str] = "toy.bad"
        version: ClassVar[int] = 1
        reads: ClassVar[tuple] = ()
        writes: ClassVar[tuple] = ("temperature",)
        views: ClassVar[tuple] = ()

        def solve(self, view):
            k = PartKey("m.a")
            return {"temperature": FacetValue({k: 3.0}, self.name, bands={k: self.band})}

    for band in (5.0, (4.0, 2.0), (1.0, float("nan")), (1.0, 2.0, 3.0), ("a", "b")):
        backbone = Backbone({"part": [PartKey("m.a")]}, {})
        with pytest.raises(AnalysisError) as err:
            backbone.solve(("temperature",), plugins=(Bad(band),))
        assert err.value.code == "bad-analysis" and "band for m.a" in str(err.value), band
    assert Backbone({"part": [PartKey("m.a")]}, {}).solve(("temperature",), plugins=(Bad((2.0, 4.0)),))


def test_a_value_keys_alike_as_an_int_a_float_or_a_numpy_number_never_a_bool():
    import numpy as np

    k = PartKey("m.a")
    digests = {fs.value_digest(FacetValue({k: v}, "w", bands={k: (v, v)})) for v in (3, 3.0, np.float64(3.0),
                                                                                    np.int64(3), np.float32(3.0))}
    assert len(digests) == 1
    assert fs.value_digest(FacetValue({k: True}, "w")) != fs.value_digest(FacetValue({k: 1.0}, "w"))
    vec = {fs.value_digest(FacetValue({k: v}, "w")) for v in ((1, 2, 3), (1.0, 2.0, 3.0), np.array([1.0, 2, 3]))}
    assert len(vec) == 1


def _stored(tmp_path):
    """A storable toy plugin, a store holding one entry for it, and the entry's path."""
    from aicad.analysis import Backbone

    store = fs.FacetStore(tmp_path, "base")
    plugin, backbone = Margin(), Backbone({"part": [PartKey("m.a"), PartKey("m.b")]}, {})
    temps = {"temperature": FacetValue({PartKey("m.a"): 30.0, PartKey("m.b"): 40.0}, "w")}
    key = store.key(plugin, temps, backbone)
    written = {"margin": FacetValue({PartKey("m.a"): 70.0, PartKey("m.b"): 60.0}, plugin.name,
                                    bands={PartKey("m.a"): (69.0, 71.0)})}
    store.put(key, plugin, written, temps)
    return store, plugin, key, temps, written, tmp_path / f"{key}.npz"


def test_a_damaged_entry_is_a_miss_never_a_partial_replay(tmp_path, monkeypatch):
    import numpy as np

    monkeypatch.setitem(facets.FACETS, "margin", Facet("margin", ("part",), "K"))
    monkeypatch.setattr(fs, "BUILTIN", (*fs.BUILTIN, __name__))
    store, plugin, key, temps, written, path = _stored(tmp_path)
    got = store.get(key, plugin, temps)
    assert got["margin"].values == written["margin"].values and got["margin"].bands == written["margin"].bands
    with np.load(path, allow_pickle=False) as f:
        whole = dict(f)
    value = next(n for n in whole if n.endswith(".v.value"))
    band = next(n for n in whole if n.endswith(".b.value"))
    kinds = next(n for n in whole if n.endswith(".v.kind"))
    for name, damaged in [(value, whole[value][:1]),  # fewer values than keys
                          (value, np.concatenate([whole[value], [1.0]])),  # more
                          (band, whole[band].reshape(1, -1)),  # not a row of ends
                          (band, np.zeros((1, 3))),  # three ends
                          (kinds, whole[kinds][:1])]:  # fewer kinds than paths
        np.savez(path, **{**whole, name: damaged})
        assert store.get(key, plugin, temps) is None, name
    path.write_bytes(b"not an npz")
    assert store.get(key, plugin, temps) is None
    store.put(key, plugin, written, temps)  # a damaged entry is written over, never raises
    assert store.get(key, plugin, temps)["margin"].values == written["margin"].values


def test_the_store_s_own_faults_are_misses(tmp_path, monkeypatch):
    monkeypatch.setitem(facets.FACETS, "margin", Facet("margin", ("part",), "K"))
    monkeypatch.setattr(fs, "BUILTIN", (*fs.BUILTIN, __name__))
    store, plugin, key, temps, written, _ = _stored(tmp_path)

    def boom(*a, **k):
        raise RuntimeError("a store fault")

    monkeypatch.setattr(fs, "plugin_key", boom)
    assert store.key(plugin, temps, None) is None
    monkeypatch.setattr(fs, "encode", boom)
    store.put(key, plugin, written, temps)  # not stored, and no raise
    monkeypatch.setattr(fs, "decode", boom)
    assert store.get(key, plugin, temps) is None


def test_views_may_be_any_sequence_of_names_and_nothing_else():
    from aicad.analysis import AnalysisError
    from aicad.analysis.plugin import declared_views

    class Listed(Margin):
        views = ["area", "losses"]

    assert declared_views(Listed()) == ("area", "losses")  # a list is a sequence
    for bad in ("area", 5, {"area": 1}, [1, 2]):
        class Bad(Margin):
            views = bad

        with pytest.raises(AnalysisError) as err:
            declared_views(Bad())
        assert err.value.code == "bad-analysis", bad


def test_a_covering_network_with_no_temperature_for_the_part_leaves_its_check_cached():
    from types import SimpleNamespace

    from aicad.analysis.entity_keys import CableKey
    from aicad.check_run import CheckRun, running, solved_scope

    scope = SimpleNamespace(part=SimpleNamespace(path="m.bay"))
    cable = SimpleNamespace(path="m.bay.c1")

    def network(values):
        return [(scope, None, lambda: {"temperature": FacetValue(values, "thermal.network")})]

    def refuses():
        raise RuntimeError("refused")

    with running(CheckRun(solves=network({}))):
        assert solved_scope(cable, "temperature") is None  # nothing solved for it: the fallback, cached as ever
    with running(CheckRun(solves=network({CableKey("m.bay.c1"): 30.0}))):
        assert solved_scope(cable, "temperature") == "m.bay"
        assert solved_scope(SimpleNamespace(path="m.other.c1"), "temperature") is None  # outside the scope
    with running(CheckRun(solves=[(scope, None, refuses)])):
        assert solved_scope(cable, "temperature") == "m.bay"  # it refuses its readers: never kept
    assert solved_scope(cable, "temperature") is None  # outside a run


def test_the_facet_store_and_the_build_cache_share_one_cap(tmp_path, capsys):
    import os

    from aicad.cli import main

    (tmp_path / "project.toml").write_text('[cache]\nmax_size = "1KB"\n')
    cache = BuildCache.for_root(tmp_path)
    facet_dir = tmp_path / ".aicad" / "facets"
    cache.dir.mkdir(parents=True)
    facet_dir.mkdir()
    for i in range(4):  # 2.4 KB in all, oldest first alternately across the two
        (cache.dir / f"a{i}.aicb").write_bytes(b"x" * 300)
        os.utime(cache.dir / f"a{i}.aicb", (1000 + 2 * i, 1000 + 2 * i))
        (facet_dir / f"b{i}.npz").write_bytes(b"x" * 300)
        os.utime(facet_dir / f"b{i}.npz", (1001 + 2 * i, 1001 + 2 * i))
    (facet_dir / ".old.tmp").write_bytes(b"t")  # a write that died
    os.utime(facet_dir / ".old.tmp", (1, 1))
    assert main(["cache", "--root", str(tmp_path), "--gc"]) == 0
    out = capsys.readouterr().out.splitlines()
    assert out[0] == ".aicad/cache and .aicad/facets: collected 6 entries (1.8 KB)", out
    assert sorted(p.name for p in cache.dir.iterdir()) == ["a3.aicb"]
    assert sorted(p.name for p in facet_dir.iterdir()) == ["b3.npz"]  # the oldest across both, and the stale tmp
    # a run's facet store collects through the same scope: the build cache's entries count against its cap
    store = fs.FacetStore(facet_dir, "base", cap=cache.cap, shared=cache.gc_scope())
    for i in range(3):
        (cache.dir / f"c{i}.aicb").write_bytes(b"x" * 300)
    from aicad import store_gc

    sentinel = store_gc.sentinel_of(cache.dir)
    assert cache.gc_scope()[0] == sentinel  # one sentinel: the cache's own writes add to it
    seen = store_gc.read_sentinel(sentinel)
    store_gc.write_sentinel(sentinel, {**seen, "bytes": seen["bytes"] + 900})  # as the cache's tracker adds them
    store._tracker.stored(facet_dir / "b3.npz", 300)
    store.after_run()
    assert (facet_dir / "b3.npz").exists()  # never the entry stored last
    assert len(list(cache.dir.iterdir())) + len(list(facet_dir.iterdir())) <= 3


def test_fields_over_a_mesh_are_kept_and_compared_by_their_arrays(tmp_path):
    points = np.array([[0, 0, 0], [1, 0, 0], [0, 1, 0], [0, 0, 1]], float)
    mesh = FieldMesh(points, {"tet4": [[0, 1, 2, 3]]}, {"arm.b.left": [[0, 2, 3]]}, {"arm": [0]})
    fv = FacetValue({PartKey("a"): Field(mesh, np.arange(24.0).reshape(4, 6), "MPa"),
                     PartKey("b"): Field(mesh, [7.0], "MPa", on="arm.b.left")}, "solid")
    np.savez(tmp_path / "entry.npz", **fs.npz_store.arrays(fs.pack("w0", fv, FIELD)))
    got = fs.unpack(fs.npz_store.load(tmp_path / "entry.npz"), "w0", FIELD)
    assert got.values == fv.values and fs.value_digest(got) == fs.value_digest(fv)
    kept = got.values[PartKey("a")].mesh
    assert kept is got.values[PartKey("b")].mesh  # one mesh, stored once
    assert dict(kept.patches).keys() == {"arm.b.left"} and kept.bodies["arm"].tolist() == [0]
    a = FacetValue({PartKey("a"): Field(mesh, [1.0, 2.0, 3.0, 4.0], "MPa")}, "solid")
    near = FacetValue({PartKey("a"): Field(mesh, [1.0, 2.0, 3.0, 4.25], "MPa")}, "solid")
    moved = FacetValue({PartKey("a"): Field(FieldMesh(points + 1, mesh.cells), [1.0, 2.0, 3.0, 4.0], "MPa")}, "solid")
    assert fs.distance(a, near) == 0.25 and fs.distance(a, moved) == float("inf")
    assert fs.value_digest(a) != fs.value_digest(near)

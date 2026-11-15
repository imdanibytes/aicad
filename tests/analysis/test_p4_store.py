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

import pytest

from aicad import A, Assembly, Box, Part, V, W, build, cables_ok, mm, thermal
from aicad.analysis import Facet, FacetValue, PartKey, facets
from aicad.analysis import store as fs
from aicad.analysis.plugin import FacetView
from aicad.cache import BuildCache
from tests.analysis.test_p3_thermal import Block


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
    from aicad.analysis.electrics import electrics_fallbacks
    from aicad.analysis.kernel.stored import facet_store_for
    from aicad.check_cache import CheckStore, _Identities
    from aicad.check_run import CheckRun, running
    from aicad.kernel.heat_reader import analysis_backbone
    from aicad.kernel.mass import MassReader
    from aicad.kernel.thermal_reader import _plugin, scope_attributes
    from aicad.profile import using
    from aicad.thermal import NetworkAnalysis

    built, profile = result.built, result.profile
    cache = BuildCache.for_root(root)
    store = facet_store_for(cache, CheckStore(cache, profile)._base, functools.partial(_Identities, profile=profile))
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
    assert counts["solves"]["toy.margin"] == 1
    fs.reset_counts()
    second = _with_margin(_build(_outer(bay=_bay_with("second")), tmp_path), tmp_path)
    assert counts["solves"]["thermal.network"] >= 1  # its subtree's identity changed: re-solved
    assert second["temperature"].values == first["temperature"].values  # to equal temperatures
    assert counts["solves"]["toy.margin"] == 0 and counts["replays"]["toy.margin"] == 1  # so downstream replays
    assert second["margin"].values == first["margin"].values


@dataclass(frozen=True)
class UserPlugin(Margin):
    name: ClassVar[str] = "user.margin"


def test_a_user_plugin_is_never_stored_and_a_view_reads_only_what_it_declares(tmp_path):
    assert not fs.storable(UserPlugin())  # a test module's: user code
    assert not fs.storable(Margin())  # likewise, until a test makes its module aicad's own
    from aicad.analysis.electrics import ElectricLosses
    from aicad.analysis.fallbacks import DeclaredTemperature

    assert fs.storable(ElectricLosses()) and not fs.storable(DeclaredTemperature())
    from aicad.analysis import AnalysisError, Backbone

    backbone = Backbone({"part": [PartKey("m.a")]}, {"area": lambda: ({}, {})})
    with pytest.raises(AnalysisError) as err:
        FacetView(backbone, {}, Margin()).attribute("area")
    assert err.value.code == "undeclared-read"


# --- cables_ok reads a solved cable temperature --------------------------------------------------------------------


def _rig(only=None, root=None):
    from aicad.parts import Cable
    from tests.analysis.test_p2_losses import Buck
    from tests.w3_fixtures import Load, Src

    class Rig(Assembly):
        def build(self):
            self.src = Src()
            self.buck = Buck().at(200 * mm, 0 * mm, 0 * mm)
            self.a = Load(amps=2 * A, volts=12 * V).at(400 * mm, 0 * mm, 0 * mm)
            self.c1 = Cable("CF9_4X05", ends=(self.src.dc_out, self.buck.dc_in))
            self.c2 = Cable("CF9_4X05", ends=(self.buck.dc_out, self.a.dc_in))

        def checks(self):
            yield thermal.source(self.a, 3 * W)
            yield thermal.network(ambient=30)
            yield from cables_ok(self)

    return build(Rig(), cache=None if root is None else BuildCache.for_root(root), only=only)


def test_cables_ok_reads_the_solved_temperature_when_the_run_solves_a_network(tmp_path):
    plain = {k: c for k, c in _lines(_rig()).items() if "cables_ok" in c.name}
    hot = _rig(["thermal", "cables_ok"], tmp_path)
    lines = _lines(hot)
    assert lines[("rig", "thermal.network")].passed, lines[("rig", "thermal.network")].message
    current = lines[("rig", "cables_ok(c2): current")]
    assert "as thermal.network on rig solved it, not ambient=40°C" in current.message, current.message
    names = [i.name for i in current.inputs]
    assert "temperature" in names and "convection h" in names, names
    # the other rules read no temperature: as in a plain build
    for key, c in plain.items():
        if not key[1].endswith(": current") and key in lines:
            assert (lines[key].status, lines[key].message) == (c.status, c.message)
    assert "at 40°C" in plain[("rig", "cables_ok(c2): current")].message or \
        "solved it" not in plain[("rig", "cables_ok(c2): current")].message
    uncached = dict(hot.check_cache["uncached"])
    assert "thermal.network on rig solves in this run" in uncached["rig: cables_ok(c2): current"]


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

BAY_FILE = '''from aicad import Assembly, Box, Part, W, mm, thermal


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
    pools = []
    real = check_pool.Pool.collect

    def collect(self):
        done, left = real(self)
        pools.append((len(done), len(left)))
        return done, left

    monkeypatch.setattr(check_pool.Pool, "collect", collect)
    result = build_file("parts/bay.py", root=root, cache=BuildCache.for_root(root), only=["thermal"], spread=True)
    assert result.passed, str(result)
    assert pools and pools[0][0] > 0 and pools[0][1] == 0, pools  # the workers measured their shares
    pids = {line.split()[0] for line in log.read_text().splitlines()}
    import os

    assert pids == {str(os.getpid())}, log.read_text()  # every solve the parent's, before the spread
    assert "thermal.network" in log.read_text()
    statuses = {c.name: c.status for c in result.checks}
    assert statuses["thermal.temps_ok(top)"] == "pass" and len(statuses) == 5, statuses

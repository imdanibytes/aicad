"""M6c Task 3b: within one build, the parts of one cache key share their local body's shapes (one `TShape`, each
placed by its own location), and the cuts of one cut key their result; a later part of a key resolves its tags
against its own graph with no BRep read (`serialize.Entry`, `shared_local`). Nothing reads differently: the build,
its checks, a STEP, an STL, the fab pack and the renders are identical with `evaluate.SHARE_INSTANCES` off, cold
and warm, and nothing the build, the checks, a render or an export does changes a shared shape in place (nor meshes
it). Never across builds: a second build reads its bodies again."""
import hashlib
import itertools
import shutil
from pathlib import Path

import pytest
from OCP.BRep import BRep_Tool
from OCP.TopLoc import TopLoc_Location

from aicad import (Assembly, Box, Cut, Cylinder, Datum, Holes, N, Part, Sketch, Tool, build, build_file, mm,
                   no_interference)
from aicad.kits.grown import Grow
from aicad import _build as B
from aicad.cache import BuildCache
from aicad.kernel import evaluate as E
from aicad.kernel import render as R
from aicad.kernel import serialize as S
from aicad.kernel.export import export
from aicad.kernel.faces import edges_of, faces_of, vertices_of
from tests.helpers import leave_checks_to_workers

EXAMPLES = Path(__file__).resolve().parents[1] / "examples"
MACHINE = Path(__file__).resolve().parent / "fixtures" / "machine_scale"
KIT = Path(__file__).parent / "fixtures" / "f1_kit"
TARGET = "parts/machine_scale.py"


def _leaves(built):
    if built.local_body is not None and not built.children:
        yield built
    for child in built.children.values():
        yield from _leaves(child)


def _tshapes(built) -> list:
    """The distinct `TShape`s of the tree's local bodies (a shape with no location stands for its `TShape`)."""
    out = []
    for node in _leaves(built):
        bare = node.local_body.shape.Located(TopLoc_Location())
        if not any(bare.IsSame(o) for o in out):
            out.append(bare)
    return out


def _counting(monkeypatch) -> list:
    """Each entry `serialize.parse_entry` reads (the BRep read of a cache load)."""
    calls, parse = [], S.parse_entry
    monkeypatch.setattr(S, "parse_entry", lambda data: calls.append(len(data)) or parse(data))
    return calls


def _machine(cache, **kw):
    result = build_file(str(MACHINE / TARGET), root=str(MACHINE), cache=cache, **kw)
    assert result.ok, str(result)
    return result


@pytest.fixture(scope="module")
def machine():
    """`(cold, warm)` builds of the fixture through one memory cache, sharing."""
    cache = BuildCache(None)
    return _machine(cache), _machine(cache)


def test_the_fixtures_screws_share_one_tshape(machine):
    for result in machine:
        screws = [n for n in _leaves(result.built) if type(n.part).__name__ == "Screw"]
        assert len(screws) > 120
        first = screws[0].local_body.shape
        assert all(n.local_body.shape.IsPartner(first) for n in screws)  # one TShape
        placed = [n.body.shape for n in screws]
        assert not any(a.IsSame(b) for a, b in itertools.pairwise(placed))  # each placed by its own location
        assert len(_tshapes(result.built)) == 12  # one per part class, of 300 bodies
        assert len(list(_leaves(result.built))) == 300


def test_each_instance_keeps_its_own_tags(machine):
    cold, _ = machine
    screws = [n for n in _leaves(cold.built) if type(n.part).__name__ == "Screw"]
    for node in screws[:5] + screws[-5:]:
        features = {tag.feature for tags in node.local_body.table.faces.values() for tag in tags}
        assert features <= set(node.part.features), node.part.path  # its own features, not the first instance's
        assert node.local_body.table is not screws[0].local_body.table or node is screws[0]


def test_a_warm_build_reads_each_key_once(monkeypatch):
    cache = BuildCache(None)
    _machine(cache, checks=False)
    calls = _counting(monkeypatch)
    monkeypatch.setattr(E, "SHARE_INSTANCES", False)
    unshared = _machine(cache, checks=False)
    reads = len(calls)
    monkeypatch.setattr(E, "SHARE_INSTANCES", True)
    calls.clear()
    shared = _machine(cache, checks=False)
    keys = {node.own_key for node in _all(shared.built)} - {None}
    assert shared.cache == unshared.cache  # the same parts listed as hits
    assert len(calls) == len(keys) == 14 and reads == 309, (len(calls), len(keys), reads)  # 300 parts, 9 assemblies
    calls.clear()
    _machine(cache, checks=False)  # a build of its own: read again
    assert len(calls) == len(keys)


def _all(built):
    yield built
    for child in built.children.values():
        yield from _all(child)


def test_a_cold_build_reads_nothing_back(monkeypatch):
    calls = _counting(monkeypatch)
    _machine(BuildCache(None), checks=False)
    assert calls == []


def _outputs(result, out: Path) -> dict:
    """What a user reads of a build: its text, its checks, its STEP and STLs, and its renders."""
    step = export(result, "step", out_dir=out / "step")
    stl = export(result, "stl", out_dir=out / "stl", each=True)
    assert "error" not in step and "error" not in stl, (step, stl)
    files = [Path(f["path"]) for f in step["files"] + stl["files"]]
    return {
        "text": str(result),
        "checks": [(c.name, c.passed, c.message) for c in result.checks],
        "files": {p.name: hashlib.sha256(p.read_bytes()).hexdigest() for p in files},
        "png": [hashlib.sha256(v.png).hexdigest() for v in R.render(result, size=(400, 300))],
    }


@pytest.mark.slow
def test_the_fixture_reads_the_same_without_sharing(tmp_path, monkeypatch):
    seen = {}
    for share in (False, True):
        monkeypatch.setattr(E, "SHARE_INSTANCES", share)
        root = Path(shutil.copytree(MACHINE, tmp_path / f"ms{share}"))  # its own disk cache: cold, then warm
        for run in ("cold", "warm"):
            result = build_file(TARGET, root=root)
            assert result.ok, str(result)
            seen[share, run] = _outputs(result, tmp_path / f"out-{share}-{run}")
    assert seen[True, "cold"] == seen[False, "cold"]
    assert seen[True, "warm"] == seen[False, "warm"]
    assert seen[True, "cold"]["files"] == seen[True, "warm"]["files"]


def _fab(root: Path) -> dict:
    result = build_file("parts/kit.py", root=root, level="heavy")
    assert result.ok, str(result)
    reply = export(result, "fab", out_dir=root / "out")
    assert "error" not in reply, reply
    fab = root / "out" / "fab"
    return {p.relative_to(fab).as_posix(): p.read_bytes() for p in sorted(fab.rglob("*")) if p.is_file()}


def test_the_fab_pack_is_byte_identical_without_sharing(tmp_path, monkeypatch):
    packs = {}
    for share in (False, True):
        monkeypatch.setattr(E, "SHARE_INSTANCES", share)
        packs[share] = _fab(Path(shutil.copytree(KIT, tmp_path / f"kit{share}")))
    assert packs[True] == packs[False]


@pytest.mark.slow
def test_the_fixtures_fab_pack_is_byte_identical_without_sharing(tmp_path, monkeypatch):
    packs = {}
    for share in (False, True):
        monkeypatch.setattr(E, "SHARE_INSTANCES", share)
        root = Path(shutil.copytree(MACHINE, tmp_path / f"ms{share}"))
        result = build_file(TARGET, root=root, level="heavy")
        assert result.ok, str(result)
        reply = export(result, "fab", out_dir=root / "out")
        assert "error" not in reply, reply
        fab = root / "out" / "fab"
        packs[share] = {p.relative_to(fab).as_posix(): p.read_bytes() for p in sorted(fab.rglob("*")) if p.is_file()}
    assert packs[True] == packs[False]


def _own_geometry(shape) -> list:
    """What a shape's own topology reads: each vertex's point and tolerance, each edge's tolerance, range and 3D
    curve, each face's tolerance and surface, and each edge's pcurve on each of its own faces, sampled. Not the
    pcurves an edge holds on other shapes' faces (OCCT-082: a boolean's argument gains them)."""
    out = []
    for v in vertices_of(shape):
        p = BRep_Tool.Pnt_s(v)
        out.append(("v", p.X(), p.Y(), p.Z(), BRep_Tool.Tolerance_s(v)))
    for e in edges_of(shape):
        first, last = BRep_Tool.Range_s(e)
        curve = BRep_Tool.Curve_s(e, first, last) if not BRep_Tool.Degenerated_s(e) else None
        points = [] if curve is None else [tuple(round(c, 12) for c in curve.Value(first + (last - first) * t).Coord())
                                           for t in (0, 0.3, 1)]
        out.append(("e", BRep_Tool.Tolerance_s(e), first, last, points))
    for f in faces_of(shape):
        out.append(("f", BRep_Tool.Tolerance_s(f), type(BRep_Tool.Surface_s(f)).__name__))
        for e in edges_of(f):
            first, last = BRep_Tool.Range_s(e, f)
            pcurve = BRep_Tool.CurveOnSurface_s(e, f, first, last)
            out.append(("p", first, last, [tuple(round(c, 12) for c in pcurve.Value(first + (last - first) * t).Coord())
                                           for t in (0, 0.3, 1)]))
    return out


def test_nothing_changes_a_shared_shape_in_place(tmp_path, monkeypatch):
    """Each shared `TShape`'s BRep right after evaluation (every vertex, edge, face, tolerance and pcurve) is its BRep
    after the checks, a render, a section, the STEP and STL exports, and none of its faces was meshed (each mesher
    works on a copy, the STEP document holds copies). The booleans that measure run non-destructive
    (`kernel.nondestructive`, OCCT-082), so none adds a pcurve. The one flag that moves is `Free` on a body that is
    itself a compound (the screw: a check puts it in a compound, and `TopoDS_Builder::Add` marks what it adds as in
    use), which says nothing of its geometry; it is put back before the comparison."""
    snapshots: list = []
    evaluate = B.evaluate

    def snapshot(*a, **k):
        built = evaluate(*a, **k)
        snapshots[:] = [(shape, shape.Free(), _own_geometry(shape), S._write_brep(shape)) for shape in _tshapes(built)]
        return built

    monkeypatch.setattr(B, "evaluate", snapshot)
    result = _machine(BuildCache(None))
    assert len(snapshots) == 12
    R.render(result, size=(200, 150))
    R.render(result, size=(200, 150), views=("front",), section={"plane": "xz", "offset": 0.0})
    export(result, "step", out_dir=tmp_path)
    export(result, "stl", out_dir=tmp_path, each=True)
    for shape, free, geometry, brep in snapshots:
        assert _own_geometry(shape) == geometry
        assert all(BRep_Tool.Triangulation_s(f, TopLoc_Location()) is None for f in faces_of(shape))
        shape.Free(free)
        assert S._write_brep(shape) == brep


@pytest.mark.parametrize("name", ["table", "shed"])
def test_the_wood_and_framing_checks_change_no_shared_shape(name, monkeypatch):
    """Wood and timber round two: `wood.movement_ok` slices the table's buttons and holders, and `framing.checks` reads
    the contact faces and skew nails of the shed's like members, all non-destructive (OCCT-082)."""
    snapshots: list = []
    evaluate = B.evaluate

    def snapshot(*a, **k):
        built = evaluate(*a, **k)
        snapshots[:] = [(shape, shape.Free(), S._write_brep(shape)) for shape in _tshapes(built)]
        return built

    monkeypatch.setattr(B, "evaluate", snapshot)
    root = EXAMPLES / name
    result = build_file(str(root / "parts" / f"{name}.py"), root=str(root), cache=BuildCache(None))
    assert result.ok and result.checks and all(c.passed for c in result.checks), str(result)
    assert snapshots
    for shape, free, brep in snapshots:
        shape.Free(free)
        assert S._write_brep(shape) == brep


# --- cuts and small trees --------------------------------------------------------------------------------------------


class Plate(Part):
    def build(self):
        self.body = Box(30 * mm, 20 * mm, 6 * mm)
        self.holes = Holes(3 * mm, at=[(-8 * mm, 0 * mm), (8 * mm, 0 * mm)]).through(self.body.top)


class Notcher(Tool):
    def build(self):
        self.body = Box(12 * mm, 12 * mm, 30 * mm)


class Cell(Assembly):
    """A plate notched at one corner by its own Cut: every Cell's cut has one key."""

    def build(self):
        self.plate = Plate()
        self.notch = Notcher().at(15 * mm, 10 * mm, -10 * mm)
        self.c = Cut(self.plate, by=self.notch)


class Bench(Assembly):
    def build(self):
        self.cells = Cell().at_each([(x * 40 * mm, 0 * mm, 0 * mm) for x in range(4)])
        self.plates = Plate().at_each([(x * 40 * mm, 40 * mm, 0 * mm) for x in range(3)])
        self.n1 = Notcher().at(55 * mm, 50 * mm, -10 * mm)
        self.c1 = Cut(self.plates[1], by=self.n1)


def test_alike_cuts_share_their_result_and_the_rest_stay_their_own():
    result = build(Bench(), cache=BuildCache(None))
    assert result.ok, str(result)
    nodes = [result.built.children[f"cells[{i}]"] for i in range(4)]
    cells = [n.children["plate"] for n in nodes]
    assert all(c.local_body.shape.IsPartner(cells[0].local_body.shape) for c in cells)  # one cut key: one result
    regions = [c.tools[(n.part.c, None)][0].solid for c, n in zip(cells, nodes)]  # the removed region, shared too
    assert all(r.IsPartner(regions[0]) for r in regions)
    plates = [result.built.children[f"plates[{i}]"] for i in range(3)]
    assert plates[0].local_body.shape.IsPartner(plates[2].local_body.shape)
    assert not plates[1].local_body.shape.IsPartner(plates[0].local_body.shape)  # cut: its own shape
    assert not cells[0].local_body.shape.IsPartner(plates[0].local_body.shape)
    vol = [S._write_brep(p.local_body.shape) for p in plates]
    assert vol[0] == vol[2] != vol[1]


def test_a_cut_on_a_shared_instance_leaves_its_siblings_whole():
    from aicad.kernel.faces import volume

    result = build(Bench(), cache=BuildCache(None))
    plates = [result.built.children[f"plates[{i}]"] for i in range(3)]
    whole = volume(plates[0].local_body.shape)
    assert volume(plates[2].local_body.shape) == pytest.approx(whole, rel=1e-12)
    assert volume(plates[1].local_body.shape) < whole - 100


class Counterbore(Tool):
    def build(self):
        self.body = Cylinder(3 * mm, 4 * mm)


class Bored(Assembly):
    """Three plates of one key, sharing one `TShape`; plates[1] and plates[2] counterbored over a hole by two
    instances of one Tool (sharing one `TShape` too), each flush with the plate's top: the hole's top edge lies on
    the tool's top face, where a destructive boolean stores that edge's pcurve on the tool's face."""

    def build(self):
        self.plates = Plate().at_each([(x * 40 * mm, 0 * mm, 0 * mm) for x in range(3)])
        self.bores = Counterbore().at_each([(x * 40 * mm - 8 * mm, 0 * mm, 2 * mm) for x in (1, 2)])  # flush
        self.c1 = Cut(self.plates[1], by=self.bores[0])
        self.c2 = Cut(self.plates[2], by=self.bores[1])


def _bare_brep(node) -> str:
    return S._write_brep(node.local_body.shape.Located(TopLoc_Location()))


def test_a_cut_changes_no_shared_shape_in_place():
    """M6c final review: an assembly Cut (`boolean.apply_cut`, `ops._cut`) ran destructive on its target and tools,
    so a counterbore on plates[1] added pcurves to the `TShape` plates[0] shares (7,239 bytes of BRep to 7,406), and
    to the tool's. It cuts copies now: the uncut instance and each tool read as a fresh build's, byte for byte."""
    result = build(Bored(), cache=BuildCache(None))
    assert result.ok, str(result)
    plates = [result.built.children[f"plates[{i}]"] for i in range(3)]
    bores = [result.built.children[f"bores[{i}]"] for i in range(2)]
    assert bores[0].local_body.shape.IsPartner(bores[1].local_body.shape)  # the tools share one TShape
    plate = _bare_brep(build(Plate(), cache=BuildCache(None)).built)
    tool = _bare_brep(build(Counterbore(), cache=BuildCache(None)).built)
    assert _bare_brep(plates[0]) == plate
    assert all(_bare_brep(b) == tool for b in bores)
    assert _bare_brep(plates[1]) == _bare_brep(plates[2]) != plate  # cut alike: one result


# --- grown bodies ----------------------------------------------------------------------------------------------------


class GrownTab(Part):
    """A minimal flat grown cantilever with a hole through one keep, quick to solve and mesh."""

    process = "cnc"
    material = "aluminium_6061"
    pull_direction = (0, 0, 1)

    def build(self):
        self.plane = Datum.frame(at=(0 * mm, 0 * mm, 0 * mm), normal="+z")
        self.body = Grow(
            self.plane, thickness=10 * mm,
            space=Sketch.rect(60 * mm, 24 * mm),
            keep=[Grow.boss((-24 * mm, 0 * mm), Sketch.rect(12 * mm, 24 * mm)),
                  Grow.boss((24 * mm, 0 * mm), Sketch.rect(12 * mm, 24 * mm))],
            loads=[Grow.force((24 * mm, 0 * mm), (0 * N, -400 * N))],
            supports=[Grow.fixed((-24 * mm, -8 * mm)), Grow.fixed((-24 * mm, 8 * mm))],
            form="soft", min_member=4 * mm, margin=3, section="flat")
        self.hole = Holes(4 * mm, at=[(24 * mm, 0 * mm)]).through(self.body.end)


class GrownPair(Assembly):
    def build(self):
        self.tabs = GrownTab().at_each([(0 * mm, 0 * mm, 0 * mm), (0 * mm, 40 * mm, 0 * mm)])

    def checks(self):
        yield no_interference(self.tabs[0], self.tabs[1])


_GROWN_PAIR_SRC = """
from aicad import Assembly, Datum, Holes, N, Part, Sketch, mm, no_interference
from aicad.kits.grown import Grow


class GrownTab(Part):
    process = "cnc"
    material = "aluminium_6061"
    pull_direction = (0, 0, 1)

    def build(self):
        self.plane = Datum.frame(at=(0 * mm, 0 * mm, 0 * mm), normal="+z")
        self.body = Grow(
            self.plane, thickness=10 * mm,
            space=Sketch.rect(60 * mm, 24 * mm),
            keep=[Grow.boss((-24 * mm, 0 * mm), Sketch.rect(12 * mm, 24 * mm)),
                  Grow.boss((24 * mm, 0 * mm), Sketch.rect(12 * mm, 24 * mm))],
            loads=[Grow.force((24 * mm, 0 * mm), (0 * N, -400 * N))],
            supports=[Grow.fixed((-24 * mm, -8 * mm)), Grow.fixed((-24 * mm, 8 * mm))],
            form="soft", min_member=4 * mm, margin=3, section="flat")
        self.hole = Holes(4 * mm, at=[(24 * mm, 0 * mm)]).through(self.body.end)


class GrownPair(Assembly):
    def build(self):
        self.tabs = GrownTab().at_each([(0 * mm, 0 * mm, 0 * mm), (0 * mm, 40 * mm, 0 * mm)])

    def checks(self):
        yield no_interference(self.tabs[0], self.tabs[1])


__main_part__ = GrownPair
"""


def test_grown_checks_change_no_shared_shape_in_place(monkeypatch):
    """Two instances of a `Grow` part share one `TShape`: `grown_ok` and `no_interference` leave it byte-identical
    and unmeshed (OCCT-082)."""
    snapshots: list = []
    evaluate = B.evaluate

    def snapshot(*a, **k):
        built = evaluate(*a, **k)
        snapshots[:] = [(shape, shape.Free(), _own_geometry(shape), S._write_brep(shape)) for shape in _tshapes(built)]
        return built

    monkeypatch.setattr(B, "evaluate", snapshot)
    result = build(GrownPair(), cache=BuildCache(None))
    assert result.ok, str(result)
    tabs = [result.built.children[f"tabs[{i}]"] for i in range(2)]
    assert tabs[0].local_body.shape.IsPartner(tabs[1].local_body.shape)
    grown_checks = [c for c in result.checks if c.name.startswith("grown_ok")]
    assert len(grown_checks) == 2 and all(c.status == "pass" for c in grown_checks)
    assert len(snapshots) == 1
    for shape, free, geometry, brep in snapshots:
        assert _own_geometry(shape) == geometry
        assert all(BRep_Tool.Triangulation_s(f, TopLoc_Location()) is None for f in faces_of(shape))
        shape.Free(free)
        assert S._write_brep(shape) == brep


def test_grown_checks_match_across_serial_and_parallel_workers(tmp_path, monkeypatch):
    """A `Grow` assembly's checks return identical results serially and across spawned check workers."""
    from aicad.kernel import check_pool

    parts = tmp_path / "parts"
    parts.mkdir()
    (parts / "pair.py").write_text(_GROWN_PAIR_SRC, encoding="utf-8")

    monkeypatch.setenv(check_pool.ENV, "1")
    serial = build_file("parts/pair.py", root=tmp_path, cache=BuildCache(None), spread=True)
    assert serial.ok, str(serial)

    pools = []
    real_collect = check_pool.Pool.collect

    def collect(self):
        done, left = real_collect(self)
        pools.append((len(done), len(left)))
        return done, left

    monkeypatch.setenv(check_pool.ENV, "2")
    monkeypatch.setenv(check_pool.MIN_ENV, "0")
    monkeypatch.setattr(check_pool, "STARTUP", 0.0)
    monkeypatch.setattr(check_pool.Pool, "collect", collect)
    leave_checks_to_workers(monkeypatch)
    parallel = build_file("parts/pair.py", root=tmp_path, cache=BuildCache(tmp_path / "cache"), spread=True)
    assert parallel.ok, str(parallel)
    assert pools and sum(done for done, _ in pools) > 0

    key = lambda r: [(c.path, c.name, c.status, c.measured, c.message) for c in r.checks]  # noqa: E731
    assert key(parallel) == key(serial)


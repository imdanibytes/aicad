"""M6c Task 3 (spec §3, Principle 3): the render meshes each distinct local body once and draws every instance by
placing that mesh, and the pictures are byte-identical to the ones made with a mesh per body
(`render_scene.SHARE_MESHES = False`): on the 300-part fixture, the bookshelf and a few small examples, with highlights,
labels, a section and an explode; a pattern cut differently instance by instance, and two cables of one
declaration on different routes. The fixture is meshed 12 times (one per part class), not 300. OCCT-080 is why a
body is meshed in its own frame either way."""
from pathlib import Path

import numpy as np
import pytest
from OCP.Bnd import Bnd_Box
from OCP.BRepBndLib import BRepBndLib

from aicad import (
    Assembly,
    Box,
    Cut,
    Cylinder,
    Extrude,
    Part,
    Pose,
    Sketch,
    build,
    build_file,
    build_order,
    deg,
    mm,
)
from aicad.cache import BuildCache
from aicad.kernel.op_guards import _box
from aicad.kernel import render as R
from aicad.kernel import render_scene
from aicad.kernel import render_scene as S  # the scene meshes the bodies
from aicad.kits.wiring import Cable
from tests.reach.test_cables_reach import Post

EXAMPLES = Path(__file__).resolve().parents[2] / "examples"
SIZE = (400, 300)


def _pngs(result, **kw) -> list[bytes]:
    return [v.png for v in R.render(result, size=SIZE, **kw)]


def _both(result, monkeypatch, **kw) -> tuple[list[bytes], list[bytes]]:
    """`(shared, one mesh per body)` PNGs of the same render."""
    monkeypatch.setattr(S, "SHARE_MESHES", True)
    shared = _pngs(result, **kw)
    monkeypatch.setattr(S, "SHARE_MESHES", False)
    return shared, _pngs(result, **kw)


def _counting(monkeypatch) -> list:
    """Each `_mesh` call's shape, as the scene meshes it."""
    calls, mesh = [], S._mesh
    monkeypatch.setattr(S, "_mesh", lambda shape, *a, **k: calls.append(shape) or mesh(shape, *a, **k))
    return calls


def _example(name: str, target: str):
    root = EXAMPLES / name
    result = build_file(str(root / target), root=str(root), cache=BuildCache(None))  # a cold cache: a miss, then hits
    assert result.ok, str(result)
    return result


@pytest.fixture(scope="module")
def machine():
    root = Path(__file__).resolve().parents[1] / "fixtures" / "machine_scale"
    result = build_file(str(root / "parts/machine_scale.py"), root=str(root), cache=BuildCache(None))
    assert result.ok, str(result)
    return result


@pytest.fixture(scope="module")
def bookshelf():
    return _example("bookshelf", "parts/bookshelf.py")


def test_the_fixture_renders_byte_identical_with_shared_meshes(machine, monkeypatch):
    shared, own = _both(machine, monkeypatch)
    assert shared == own


def test_the_fixture_is_meshed_once_per_part_class(machine, monkeypatch):
    calls = _counting(monkeypatch)
    _pngs(machine, views=("iso",))
    bodies = len(machine.built.bodies())
    assert bodies == 300
    assert len(calls) == 12, len(calls)  # the fixture's 12 part classes
    monkeypatch.setattr(S, "SHARE_MESHES", False)
    calls.clear()
    _pngs(machine, views=("iso",))
    assert len(calls) == bodies


def test_the_fixture_with_highlights_and_labels(machine, monkeypatch):
    """A highlight on some instances of a pattern and not others, and every instance's faces labelled."""
    for kw in ({"highlight": ["machine_scale.base_screws[3]", "machine_scale.carriages[1].block"]},
               {"highlight": "machine_scale.carriages[2].screws[0]", "labels": True, "views": ("iso",)}):
        shared, own = _both(machine, monkeypatch, **kw)
        assert shared == own, kw


def test_the_fixture_section_cuts_each_body_crossing_it_where_it_stands(machine, monkeypatch):
    cuts, mesh = [], S._mesh
    monkeypatch.setattr(S, "_mesh", lambda shape, d, half=None, path="": (cuts.append(path) if half is not None
                                                                          else None) or mesh(shape, d, half, path))
    shared, own = _both(machine, monkeypatch, section={"plane": "xz", "offset": 0.0}, views=("front",))
    assert shared == own
    # a section cut is made per body that crosses the plane, shared or not (W2: one wholly on a side is not cut)
    plus = R._removed_plus(1, "front", False)
    crossing = [n.part.path for n, b in machine.built.bodies() if S._side_of(_box(b.shape), 1, 0.0, plus) == "cut"]
    assert 0 < len(crossing) < 300 and sorted(cuts) == sorted(crossing * 2)


@pytest.mark.parametrize("kw", [{}, {"highlight": "bookshelf.shelves[1]", "labels": True},
                                {"section": {"plane": "yz", "offset": 0.0}, "views": ("left",)}],
                         ids=["plain", "highlight-labels", "section"])
def test_the_bookshelf_renders_byte_identical(bookshelf, monkeypatch, kw):
    shared, own = _both(bookshelf, monkeypatch, **kw)
    assert shared == own


@pytest.mark.parametrize("name,target", [("knob", "parts/knob.py"), ("enclosure", "parts/enclosure.py"),
                                         ("stage", "parts/stage.py")])
def test_small_examples_render_byte_identical(monkeypatch, name, target):
    shared, own = _both(_example(name, target), monkeypatch)
    assert shared == own


class Peg(Part):
    def build(self):
        self.body = Cylinder(4 * mm, 12 * mm)


class Board(Part):
    def build(self):
        self.plate = Box(80 * mm, 40 * mm, 5 * mm).at(0 * mm, 0 * mm, -5 * mm)


class PegBoard(Assembly):
    """A board and a row of pegs standing on it, turned alike, each its own step off."""

    def build(self):
        self.board = Board()
        self.pegs = Peg().at_each([Pose(x * mm, 0 * mm, 0 * mm, turn=30 * deg) for x in (-30, -10, 10, 30)])

    def checks(self):
        yield build_order(self)


def test_an_exploded_pattern_shares_its_mesh(monkeypatch):
    result = build(PegBoard(), level="heavy", cache=BuildCache(None))
    assert result.ok, str(result)
    calls = _counting(monkeypatch)
    shared, own = _both(result, monkeypatch, explode=1.0, views=("iso", "front"))
    assert shared == own
    assert len(calls) == 2 + 5  # shared: the board and one peg; then one per body
    assert shared != _pngs(result, views=("iso", "front"))  # it did move something


def _exact(shape) -> np.ndarray:
    box = Bnd_Box()
    BRepBndLib.AddOptimal_s(shape, box, False, False)
    lo, hi = box.CornerMin(), box.CornerMax()
    return np.array([lo.X(), lo.Y(), lo.Z(), hi.X(), hi.Y(), hi.Z()])


def _scenes(result, monkeypatch, highlighted=frozenset(), labels=True):
    """`(shared, one mesh per body)` scenes of the result's bodies, and the number of meshes the shared one made."""
    bodies = result.built.bodies()
    calls = _counting(monkeypatch)
    monkeypatch.setattr(S, "SHARE_MESHES", True)
    shared = render_scene._scene(bodies, set(highlighted), None, labels)
    made = len(calls)
    monkeypatch.setattr(S, "SHARE_MESHES", False)
    return shared, render_scene._scene(bodies, set(highlighted), None, labels), made


def _same_scene(a, b) -> None:
    assert np.array_equal(a.vertices, b.vertices) and np.array_equal(a.triangles, b.triangles)
    assert np.array_equal(a.tri_face, b.tri_face) and np.array_equal(a.segments, b.segments)
    assert [(f.body, f.source, f.colour, f.flat, f.label) for f in a.faces] == \
           [(f.body, f.source, f.colour, f.flat, f.label) for f in b.faces]


def _placed_boxes(scene, bodies) -> dict:
    """`{path: (the box of the body's placed mesh nodes, its exact box)}`."""
    out = {}
    for b, (node, body) in enumerate(bodies):
        faces = [i for i, f in enumerate(scene.faces) if f.body == b]
        pts = scene.vertices[np.unique(scene.triangles[np.isin(scene.tri_face, faces)])]
        out[node.part.path] = (np.concatenate([pts.min(0), pts.max(0)]), _exact(body.shape))
    return out


class Holed(Part):
    """A plate with an off-centre hole: a half turn keeps its outer box, not its geometry."""

    def build(self):
        self.block = Box(40 * mm, 40 * mm, 6 * mm)
        self.bore = Extrude(Sketch.circle(3 * mm).on(self.block.top, offset=(12 * mm, 0 * mm)), cut=True)


class Cutter(Part):
    def build(self):
        self.base = Box(8 * mm, 8 * mm, 20 * mm)


class CutRig(Assembly):
    """Five turned instances: [1], [2] and [4] cut (by three cutters of one class), [0] and [3] uncut."""

    def build(self):
        self.plates = Holed().at_each([Pose(x * mm, 0 * mm, 0 * mm, turn=t * deg)
                                       for x, t in ((-100, 0), (-50, 180), (0, 90), (50, 37.5), (100, 180))])
        self.k1 = Cutter().at(-50 * mm + 16 * mm, 16 * mm, -10 * mm)
        self.k4 = Cutter().at(100 * mm - 16 * mm, -16 * mm, -10 * mm)
        self.k2 = Cutter().at(16 * mm, 16 * mm, -10 * mm)
        self.c1 = Cut(self.plates[1], by=self.k1)
        self.c4 = Cut(self.plates[4], by=self.k4)
        self.c2 = Cut(self.plates[2], by=self.k2)


def test_instances_cut_differently_share_only_what_is_alike(monkeypatch):
    result = build(CutRig(), cache=BuildCache(None), checks=False)
    assert result.ok, str(result)
    bodies = result.built.bodies()
    keys = {n.part.path: n.key for n, _ in bodies}
    assert keys["cut_rig.plates[0]"] == keys["cut_rig.plates[3]"]  # uncut: the prototype's key
    assert len({keys[f"cut_rig.plates[{i}]"] for i in (0, 1, 2, 4)}) == 4  # each cut its own key
    lit = {(b, 0) for b, (n, _) in enumerate(bodies) if n.part.path in ("cut_rig.plates[4]", "cut_rig.plates[3]")}
    for highlighted in (frozenset(), frozenset(lit)):
        shared, own, made = _scenes(result, monkeypatch, highlighted)
        _same_scene(shared, own)
        assert made == len(set(keys.values())) == 5  # the uncut plates once, each cut plate, the cutter
    for path, (mesh, exact) in _placed_boxes(shared, bodies).items():
        assert np.abs(mesh - exact).max() < 1e-6, (path, mesh, exact)
    a, b = _both(result, monkeypatch, highlight="cut_rig.plates[4]", labels=True, views=("top", "iso"))
    assert a == b


class Wires(Assembly):
    """Two cables of one declaration on different routes: one key, two bodies."""

    def build(self):
        self.a = Post()
        self.b = type("PostB", (Post,), {"x": 40.0})()
        self.c = type("PostC", (Post,), {"y": 40.0})()
        self.d = type("PostD", (Post,), {"x": 40.0, "y": 60.0, "z": 25.0})()
        self.one = Cable("CF9_4X05", ends=(self.a.p, self.b.p))
        self.two = Cable("CF9_4X05", ends=(self.c.p, self.d.p))


def test_two_cables_of_one_declaration_are_meshed_apart(monkeypatch):
    result = build(Wires(), cache=BuildCache(None), checks=False)
    assert result.ok, str(result)
    bodies = result.built.bodies()
    cables = {n.part.path: n for n, _ in bodies if n.part.path in ("wires.one", "wires.two")}
    assert len(cables) == 2
    shared, own, made = _scenes(result, monkeypatch)
    _same_scene(shared, own)
    assert cables["wires.one"].key == cables["wires.two"].key  # one declaration, one key ...
    assert made == len(bodies) == 6  # ... yet each cable is meshed (four post classes, two cables)
    for path, (mesh, exact) in _placed_boxes(shared, bodies).items():
        if path not in cables:  # a post: its extremes are vertices; a cable's curved run is within its deflection
            assert np.abs(mesh - exact).max() < 1e-6, (path, mesh, exact)
    a, b = _both(result, monkeypatch, highlight="wires.two", labels=True, views=("iso",))
    assert a == b

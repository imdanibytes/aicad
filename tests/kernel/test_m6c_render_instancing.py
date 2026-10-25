"""M6c Task 3 (spec §3, Principle 3): the render meshes each distinct local body once and draws every instance by
placing that mesh, and the pictures are byte-identical to the ones made with a mesh per body
(`render.SHARE_MESHES = False`): on the 300-part fixture, the bookshelf and a few small examples, with highlights,
labels, a section and an explode. The fixture is meshed 12 times (one per part class), not 300. OCCT-080 is why a
body is meshed in its own frame either way."""
from pathlib import Path

import pytest

from aicad import (
    Assembly,
    Box,
    Cylinder,
    Part,
    Pose,
    build,
    build_file,
    build_order,
    deg,
    mm,
)
from aicad.cache import BuildCache
from aicad.kernel import render as R

EXAMPLES = Path(__file__).resolve().parents[2] / "examples"
SIZE = (400, 300)


def _pngs(result, **kw) -> list[bytes]:
    return [v.png for v in R.render(result, size=SIZE, **kw)]


def _both(result, monkeypatch, **kw) -> tuple[list[bytes], list[bytes]]:
    """`(shared, one mesh per body)` PNGs of the same render."""
    monkeypatch.setattr(R, "SHARE_MESHES", True)
    shared = _pngs(result, **kw)
    monkeypatch.setattr(R, "SHARE_MESHES", False)
    return shared, _pngs(result, **kw)


def _counting(monkeypatch) -> list:
    """Each `_mesh` call's shape, as the scene meshes it."""
    calls, mesh = [], R._mesh
    monkeypatch.setattr(R, "_mesh", lambda shape, *a, **k: calls.append(shape) or mesh(shape, *a, **k))
    return calls


def _example(name: str, target: str):
    root = EXAMPLES / name
    result = build_file(str(root / target), root=str(root), cache=BuildCache(None))  # a cold cache: a miss, then hits
    assert result.ok, str(result)
    return result


@pytest.fixture(scope="module")
def machine():
    return _example("machine_scale", "parts/machine_scale.py")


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
    monkeypatch.setattr(R, "SHARE_MESHES", False)
    calls.clear()
    _pngs(machine, views=("iso",))
    assert len(calls) == bodies


def test_the_fixture_with_highlights_and_labels(machine, monkeypatch):
    """A highlight on some instances of a pattern and not others, and every instance's faces labelled."""
    for kw in ({"highlight": ["machine_scale.base_screws[3]", "machine_scale.carriages[1].block"]},
               {"highlight": "machine_scale.carriages[2].screws[0]", "labels": True, "views": ("iso",)}):
        shared, own = _both(machine, monkeypatch, **kw)
        assert shared == own, kw


def test_the_fixture_section_meshes_each_body_where_it_stands(machine, monkeypatch):
    calls = _counting(monkeypatch)
    shared, own = _both(machine, monkeypatch, section={"plane": "xz", "offset": 0.0}, views=("front",))
    assert shared == own
    assert len(calls) == 2 * 300  # a section cut is made per body, shared or not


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
    result = build(PegBoard(), deferred=True, cache=BuildCache(None))
    assert result.ok, str(result)
    calls = _counting(monkeypatch)
    shared, own = _both(result, monkeypatch, explode=1.0, views=("iso", "front"))
    assert shared == own
    assert len(calls) == 2 + 5  # shared: the board and one peg; then one per body
    assert shared != _pngs(result, views=("iso", "front"))  # it did move something

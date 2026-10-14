"""R2 and the check cache: a reach with a verified `without=` state reads only the units below its checking node (their
connection graph, their sweeps, the desk under its own feet) and its declaration, so it is keyed on that subtree like any
reach. On disk: a bench (the lid screwed over the bracket, a shelf at a height) inside a room beside a box. Moving the
shelf over the lid's screws re-runs the reach and fails it; moving the box beside the bench replays it; every cached
result equals an uncached build's."""
import pytest

from aicad.cache import BuildCache
from aicad.project import build_file

ROOM = """\
from aicad import Assembly, Box, Part, mm, reach
from tests.reach.test_r2_states import Bench


class Shelf(Part):
    def build(self):
        self.plate = Box(90 * mm, 40 * mm, 3 * mm).at({shelf_x} * mm, 0 * mm, 40 * mm)


class Crate(Part):
    def build(self):
        self.body = Box(20 * mm, 20 * mm, 20 * mm).at({crate_x} * mm, 200 * mm, 0 * mm)


class Lidded(Bench):
    def build(self):
        super().build()
        self.over = Shelf()

    def checks(self):
        yield reach(self.bracket.screw, without=[self.lid])


class Room(Assembly):
    def build(self):
        self.bench = Lidded()
        self.crate = Crate()


__main_part__ = Room
"""

START = {"shelf_x": 200, "crate_x": 0}


def _write(root, state):
    (root / "parts").mkdir(parents=True, exist_ok=True)
    (root / "parts" / "room.py").write_text(ROOM.format(**state))
    (root / "project.toml").write_text('[project]\nprocess = "none"\n')


def _results(result):
    return [[c.name, c.status, c.code, c.message] for c in result.checks]


@pytest.fixture
def room(tmp_path, monkeypatch):
    import sys
    from pathlib import Path

    monkeypatch.syspath_prepend(str(Path(__file__).parents[2]))  # the room's file imports the bench from the tests
    root, cache = tmp_path / "room", BuildCache(None)
    _write(root, START)
    first = build_file("parts/room.py", root=root, cache=cache)
    [c] = first.checks
    assert c.passed, c.message
    state = dict(START)

    def edit(**changes):
        state.update(changes)
        _write(root, state)
        for name in [m for m in sys.modules if m.startswith("parts")]:
            del sys.modules[name]
        cached, fresh = build_file("parts/room.py", root=root, cache=cache), build_file("parts/room.py", root=root)
        assert _results(cached) == _results(fresh)
        return cached

    return edit


def test_the_state_is_keyed_and_reruns_when_its_subtree_changes(room):
    result = room(shelf_x=0)  # the shelf over the lid's screws: the lid can no longer come off
    stats = result.check_cache
    assert stats["uncached"] == [] and any("reach(bracket.screw) without lid" in m for m in stats["misses"]), stats
    [c] = result.checks
    assert not c.passed and c.code == "tool-blocked" and "is blocked by over" in c.message, c.message


def test_an_edit_outside_its_subtree_replays_it(room):
    result = room(crate_x=100)
    stats = result.check_cache
    assert any("reach(bracket.screw) without lid" in h for h in stats["hits"]), stats

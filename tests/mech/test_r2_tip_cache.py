"""R2 fix D (Task 6 review, focus 4; fix-B2-rereview m3): `tip_ok` and the check cache. The router's Z stage with its
cutter, built, edited and built again with one cache: a `screw_fits(torque=)` beside it (the joints' preload,
`TipOk.depends_on`) and the cut's runout (the cutter's peak factor, a field of the declaration) each re-run
`tip_ok`, and an unchanged rebuild replays it; every cached result equals an uncached build's."""
import shutil
from pathlib import Path

import pytest

from aicad import build_file
from aicad.cache import BuildCache

ROUTER = Path(__file__).parents[2] / "examples" / "router"
IGNORE = shutil.ignore_patterns("out", ".aicad", "__pycache__")

CACHED = '''
from aicad import *
from aicad.kits import cnc, mech
from aicad.kits.cnc import C3D_201, EndMillSpec, cutting_force
from parts.router import ZStage


class Z(ZStage):
    end_mill: EndMillSpec = C3D_201

    def extra_checks(self):
        yield screw_fits(M5, 35 * mm, through=self.cap_a.screws, into=self.plate.cap_taps_a, torque={torque} * N * m)
        cut = cutting_force("hardwood", C3D_201, fz=0.04 * mm, ap=2.5 * mm, ae=6.35 * mm, runout={runout} * mm)
        yield cnc.tip_ok(self.cutter.tip, self.bed, load=30 * N, cut=cut, within=0.1 * mm, by=[self.slide],
                          name="tipc")


__main_part__ = Z
'''


def _write(root, state):
    (root / "parts" / "cached.py").write_text(CACHED.format(**state))


def _build(root, cache=None):
    """One call site: a part's recorded source is where the build was called from, so every build is called here."""
    return build_file("parts/cached.py", root=root, cache=cache, only=["tipc"])


def _tip(result):
    [c] = [c for c in result.checks if c.name == "tipc"]
    return c


def _record(c):
    return [c.status, c.message, c.warns, [[i.name, repr(i.value), i.provenance] for i in c.inputs]]


@pytest.fixture(scope="module")
def run(tmp_path_factory):
    base = tmp_path_factory.mktemp("c")
    root = Path(shutil.copytree(ROUTER, base / "router", ignore=IGNORE))
    cache = BuildCache(base / "cache")  # on disk: the memory store's least recently used entries leave first
    state = {"torque": 0.5, "runout": 0.03}
    _write(root, state)
    first = _build(root, cache)
    assert any("tipc" in m for m in first.check_cache["misses"]), first.check_cache

    def build(**changes):
        state.update(changes)
        _write(root, state)
        cached, fresh = _build(root, cache), _build(root)
        assert _record(_tip(cached)) == _record(_tip(fresh))
        return cached

    return first, build


def test_an_unchanged_rebuild_replays_tip_ok(run):
    first, build = run
    again = build()
    assert any("tipc" in h for h in again.check_cache["hits"]), again.check_cache
    assert not any("tipc" in m for m in again.check_cache["misses"])
    assert _record(_tip(again)) == _record(_tip(first))


def test_a_torque_change_re_runs_tip_ok(run):
    _, build = run
    torqued = build(torque=0.8)
    assert any("tipc" in m for m in torqued.check_cache["misses"]), torqued.check_cache


def test_a_runout_change_re_runs_tip_ok_with_the_cutters_new_factor(run):
    """The research's 30µm puts the #201 on one tooth (81.9N, x3.05 across the tool with the radial share); with none
    stated its three flutes peak at 27.3N (30.5N, x1.02)."""
    _, build = run
    sharp = build(runout=0)
    assert any("tipc" in m for m in sharp.check_cache["misses"]), sharp.check_cache
    message = _tip(sharp).message
    assert "x1.02 (3 flutes" in message and "x3.05" not in message, message

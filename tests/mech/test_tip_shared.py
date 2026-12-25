"""R2 fix D2 (fix-D-rereview m7, the controller's decision): the `tip_ok` checks of one run that read the same loop
share its geometry (`kernel.tip._shape`: the members sliced, the frame reduced, the springs placed), keyed on exactly
what it reads (`_reads`: the checking node, the profile, the tip, the work, the slides and the poses), never across
checking nodes or what they name; each check binds its own bands (`_bind`: the joints at its torques, the cutter at its
cut's peak, the drive at its force). On the router's Z stage with its cutter: two checks at different loads, cuts,
torques and targets build one geometry, a third at other poses its own, and each reads exactly what it reads built
alone; with the check cache, a check that replays leaves the other to build its own and read the same."""
import shutil
from pathlib import Path
from types import SimpleNamespace

import pytest

from aicad import build_file
from aicad.cache import BuildCache
from aicad.kits.structure.kernel import stiffness_measured as tip
from aicad.kits.structure.kernel import stiffness_loops
from aicad.kits.structure.kernel import stiffness_loops as tip_loops  # where the loop's shapes are read

ROUTER = Path(__file__).parents[2] / "examples" / "router"
IGNORE = shutil.ignore_patterns("out", ".aicad", "__pycache__")

SHARED = '''
from aicad import *
from aicad.kits import cnc, mech
from aicad.kits.cnc import C3D_201, EndMillSpec, cutting_force
from parts.router import ZStage


class Z(ZStage):
    end_mill: EndMillSpec = C3D_201

    def extra_checks(self):
        yield screw_fits(M5, 35 * mm, through=self.cap_a.screws, into=self.plate.cap_taps_a, torque=0.5 * N * m)
        wood = cutting_force("hardwood", C3D_201, fz=0.04 * mm, ap=2.5 * mm, ae=6.35 * mm)
        metal = cutting_force("aluminium_6061", C3D_201, fz=0.02 * mm, ap=0.5 * mm, ae=3 * mm)
        yield cnc.tip_ok(self.cutter.tip, self.bed, load=30 * N, cut=wood, within={within} * mm, by=[self.slide],
                          name="tip_a")
        yield cnc.tip_ok(self.cutter.tip, self.bed, load=15 * N, cut=metal, within=0.025 * mm, by=[self.slide],
                          torque=0.8 * N * m, name="tip_b")
        yield cnc.tip_ok(self.cutter.tip, self.bed, load=30 * N, cut=wood, within=0.1 * mm,
                          at=[self.slide.to(self.slide.lo * mm), self.slide.to(self.slide.hi * mm)], name="tip_c")


__main_part__ = Z
'''
NAMES = ("tip_a", "tip_b", "tip_c")


def _record(c):
    return [c.status, c.message, c.warns, c.code, [[i.name, repr(i.value), i.provenance] for i in c.inputs]]


def _checks(result) -> dict:
    return {c.name: c for c in result.checks if c.name in NAMES}


def _build(root, only, cache=None):
    """One call site: a part's recorded source is where the build was called from, so every build is called here."""
    return build_file("parts/shared.py", root=root, cache=cache, only=list(only))


@pytest.fixture(scope="module")
def root(tmp_path_factory):
    out = Path(shutil.copytree(ROUTER, tmp_path_factory.mktemp("s") / "router", ignore=IGNORE))
    (out / "parts" / "shared.py").write_text(SHARED.format(within=0.1))
    return out


@pytest.fixture(scope="module")
def together(root):
    """The three checks in one run, each geometry built counted, and each check's loop as it was solved."""
    shapes, loops = [], {}
    real_shape, real_solve = tip_loops._shape, tip.solve_loop
    with pytest.MonkeyPatch.context() as patch:
        patch.setattr(tip_loops, "_shape", lambda node, decl, profile: shapes.append(decl.name) or
                      real_shape(node, decl, profile))
        patch.setattr(tip, "solve_loop", lambda node, loop, decl: loops.setdefault(decl.name, loop) and
                      real_solve(node, loop, decl))
        result = _build(root, NAMES)
    return _checks(result), shapes, loops


def test_two_checks_of_one_loop_build_its_geometry_once_and_other_poses_their_own(together):
    checks, shapes, loops = together
    assert sorted(checks) == list(NAMES), checks
    assert shapes == ["tip_a", "tip_c"], shapes  # tip_b reads tip_a's geometry; tip_c's poses are its own
    a, b, c = (loops[n] for n in NAMES)
    assert a.frame is b.frame and a.linear is b.linear and a.reduced is b.reduced
    assert c.frame is not a.frame
    # each its own bands: the cutter at its cut's peak, the drive at its force, the joints at their torques
    assert a.terms is not b.terms and a.terms.keys() == b.terms.keys()
    spring = {n: {s.term: s for s in loops[n].springs[0]} for n in ("tip_a", "tip_b")}
    cutter = loops["tip_a"].tip_unit
    assert spring["tip_a"][cutter].band.at("centre") != spring["tip_b"][cutter].band.at("centre")
    drive = next(k for k in spring["tip_a"] if k.endswith("'s drive"))
    assert spring["tip_a"][drive].band.at("soft") != spring["tip_b"][drive].band.at("soft")
    # fab gaps 2026-11-08: the nose read from its shaft at the check's own force (its balls stiffen with load: it was
    # read once with the geometry, at the first check's)
    nose = next(k for k in spring["tip_a"] if k.endswith("'s nose"))
    assert spring["tip_a"][nose].band.at("stiff") > spring["tip_b"][nose].band.at("stiff")
    # the joints at their torques: the router's face-to-face joints (`test_tip_report`'s four checks of one loop)


def test_each_check_reads_what_it_reads_built_alone(root, together):
    checks, _, _ = together
    for name in NAMES:
        [alone] = _checks(_build(root, [name])).values()
        assert _record(checks[name]) == _record(alone), name


def test_a_check_that_replays_leaves_the_other_its_own_loop_reading_the_same(tmp_path):
    """With the check cache: everything stored, then tip_a's target changed: tip_a re-runs, building its own geometry
    (tip_b replays, building none), and reads what an uncached build reads; tip_b's replay reads the same too."""
    root = Path(shutil.copytree(ROUTER, tmp_path / "router", ignore=IGNORE))
    cache = BuildCache(tmp_path / "cache")
    (root / "parts" / "shared.py").write_text(SHARED.format(within=0.1))
    first = _build(root, ("tip_a", "tip_b"), cache)
    assert all(any(n in m for m in first.check_cache["misses"]) for n in ("tip_a", "tip_b")), first.check_cache
    (root / "parts" / "shared.py").write_text(SHARED.format(within=0.2))
    again = _build(root, ("tip_a", "tip_b"), cache)  # no spy here: a test's own code running inside a check is user
    # code, which the cache never stores
    assert any("tip_b" in h for h in again.check_cache["hits"]), again.check_cache
    assert any("tip_a" in m for m in again.check_cache["misses"]), again.check_cache
    fresh = _checks(_build(root, ("tip_a", "tip_b")))
    got = _checks(again)
    for name in ("tip_a", "tip_b"):
        assert _record(got[name]) == _record(fresh[name]), name


TOOL_END = "aicad.kits.cnc.kernel.tip_tool:ToolEnd"  # E6: `TipOk.end`, which a loop's key reads too


def test_the_key_is_exactly_what_the_geometry_reads():
    """Same node, profile, tip, work, slides and poses: one key, whatever the load, its cut, the torque or the target;
    any of those six different (another checking node: another model): another key."""
    node, other, profile, port, work, s1, s2 = (object() for _ in range(7))

    def decl(**kw):
        base = dict(point=port, ground=work, slides=(s1,), poses=(), loads=(("x", (1, 0, 0), 30.0),), peak=(1.0, 3.0),
                    torque=None, within=0.1, end=TOOL_END)
        return SimpleNamespace(**{**base, **kw})

    key = stiffness_loops._reads(node, decl(), profile)[0]
    for same in (dict(loads=(("x", (1, 0, 0), 15.0),)), dict(peak=()), dict(torque=0.5), dict(within=0.025)):
        assert stiffness_loops._reads(node, decl(**same), profile)[0] == key, same
    assert stiffness_loops._reads(other, decl(), profile)[0] != key
    assert stiffness_loops._reads(node, decl(), object())[0] != key
    # E6: a stiffness_ok on the same point reads another loop (no tool at its point): another key
    for differs in (dict(point=object()), dict(ground=object()), dict(slides=(s1, s2)), dict(slides=(), poses=(
            ("a", ((s1, 10.0),)),)), dict(end="aicad.kits.structure.kernel.stiffness_loops:PointEnd")):
        assert stiffness_loops._reads(node, decl(**differs), profile)[0] != key, differs
    assert stiffness_loops._reads(node, decl(slides=(), poses=(("a", ((s1, 10.0),)),)), profile)[0] != \
        stiffness_loops._reads(node, decl(slides=(), poses=(("a", ((s1, 20.0),)),)), profile)[0]

"""Crossings T3 review fixes: a span whose ends move together is read at the poses of its motions where it moves
relative to a cable it lies over (it crosses only there); a span whose box over those poses can't reach that cable
is not read (no solve); a crossing over a clip's straight at a moved pose fails there; the solves of a cable lain over
are shared by stable pose keys.

The rig: a sled sliding along y over a floor, a (9mm) along x between two terminals on the sled, lying over b (7mm),
which runs along y on the floor from y=100 to y=250 at x = `bx`: as built (the sled at y=0) a crosses nothing; past
about y=95 it crosses b."""
import pytest

from aicad import Assembly, Box, Datum, Length, Part, build, mm
from aicad.core.xyz import xyz
from aicad.kits.wiring.kernel.measured import facts
from aicad.kits import mech
from aicad.kits.wiring import FERRULE_05, FERRULE_15, Cable, Clip, cables_ok


class Floor(Part):
    process = "cnc"
    material = "aluminium_6061"
    bx = 0.0
    b_from, b_to = 100.0, 250.0

    def build(self):
        self.body = Box(600 * mm, 700 * mm, 12 * mm).at(0 * mm, 100 * mm, -12 * mm)
        for name, y, n in (("s", self.b_from, "+y"), ("n", self.b_to, "-y")):
            setattr(self, f"{name}_frame", Datum.frame(at=(self.bx * mm, y * mm, 3.5 * mm), normal=n))
            self.port(name, getattr(self, f"{name}_frame"), hardware=FERRULE_05)


class Sled(Part):
    process = "cnc"
    material = "aluminium_6061"

    def build(self):
        self.body = Box(40 * mm, 40 * mm, 20 * mm).at(0 * mm, -60 * mm, 40 * mm)
        for name, x, n in (("w", -150, "+x"), ("e", 150, "-x")):
            setattr(self, f"{name}_frame", Datum.frame(at=(x * mm, 0 * mm, 4.5 * mm), normal=n))
            self.port(name, getattr(self, f"{name}_frame"), hardware=FERRULE_15)


class Rig(Assembly):
    pos: Length = 0 * mm
    bx = 0.0
    b_from, b_to = 100.0, 250.0
    stroke = (0.0, 150.0)
    clip_at = None  # y of a clip on b's run, or None

    def build(self):
        self.floor = type("F", (Floor,), {"bx": self.bx, "b_from": self.b_from, "b_to": self.b_to})()
        self.sled = Sled().at(0 * mm, self.pos, 0 * mm)
        self.slide = mech.Slide(self.sled, along="+y", range=tuple(v * mm for v in self.stroke), at=self.pos)
        via = []
        if self.clip_at is not None:
            self.clip = Clip("HT_MB4A", on=self.floor, face="+z", at=xyz(x=self.bx * mm, y=self.clip_at * mm),
                             along="y", fix="screw")
            via = [self.clip]
        self.b = Cable("CF10_4X05C", ends=(self.floor.s, self.floor.n), via=via)
        self.a = Cable("CF10_4G15C", ends=(self.sled.w, self.sled.e), over=[self.b])

    def checks(self):
        yield from cables_ok(self, by=[self.slide])


def _build(**attrs):
    result = build(type("R", (Rig,), attrs)())
    assert not [d.message for d in result.diagnostics if d.level == "error"]
    return result


def _rule(result):
    return next(c for c in result.checks if c.name == "cables_ok(a): crossing")


def test_a_span_moving_with_its_ends_is_read_where_it_moves_past_the_cable_it_lies_over():
    result = _build()
    rule = _rule(result)
    assert rule.passed and not rule.warns, rule.message  # no false cable-over-unused
    assert "span 0, which moves relative to a cable it lies over, also at" in rule.message, rule.message
    node, root = result.built, result.built.part
    f = facts(node, root.a, (root.slide,))
    [fr] = f.solved.free
    assert fr.extra == 0.0 and not f.solved.crossings  # as built it crosses nothing
    reads = f.crossings
    assert reads.spans == (0,) and any(reads.found) and not all(reads.found)
    most = reads.most(0, 0.0)
    assert most > 0 and f.free == pytest.approx(fr.length + most)


def test_a_crossing_with_no_room_at_a_moved_pose_fails_there():
    rule = _rule(_build(bx=140.0))
    assert not rule.passed and "no room" in rule.message and "at -o pos=" in rule.message, rule.message
    assert "(it moves relative to it: read at the poses its motions give)" in rule.message


def test_a_span_that_can_never_reach_the_cable_is_not_read():
    result = _build(b_from=450.0, b_to=600.0)
    rule = _rule(result)
    root = result.built.part
    reads = facts(result.built, root.a, (root.slide,)).crossings
    assert reads.spans == () and reads.pruned == (0,) and reads.found == ()  # boxes apart: no solve
    assert rule.passed and rule.warns == "cable-over-unused", rule.message
    assert "never within reach of a cable it lies over" in rule.message, rule.message


def test_lying_over_a_clip_at_a_moved_pose_fails():
    rule = _rule(_build(clip_at=175.0, stroke=(0.0, 200.0)))
    assert not rule.passed and "lies over a clip/chain" in rule.message and "at -o pos=" in rule.message, \
        rule.message


def test_the_solves_lain_over_are_shared_by_pose():
    """Two reads of b at the same poses (fresh `UnitMoves`, the same cables, motions and positions) hit one solve."""
    from aicad.kits.wiring.kernel.crossings import _involved, _Mover, _solve_over

    result = _build()
    node, root = result.built, result.built.part
    mover = _Mover(node, _involved(root.a), (root.slide,), (0,), [0.0])
    first = _solve_over(node, root.a, root.a, root.b, [mover.at((10.0,)), mover.at((20.0,))], None)
    again = _solve_over(node, root.a, root.a, root.b, [mover.at((10.0,)), mover.at((20.0,))], None)
    assert again is first


def test_the_solves_kept_are_bounded_by_poses(monkeypatch):
    from aicad.kits.wiring.kernel import crossings

    result = _build()
    node, root = result.built, result.built.part
    monkeypatch.setattr(crossings, "POSES_KEPT", 5)
    mover = crossings._Mover(node, crossings._involved(root.a), (root.slide,), (0,), [0.0])
    for start in (0.0, 10.0, 20.0):
        crossings._solve_over(node, root.a, root.a, root.b, [mover.at((start + k,)) for k in range(3)], None)
    store = node.__dict__["_crossing_solves"]
    assert sum(len(v[1]) for v in store.values()) <= 5 and len(store) >= 1

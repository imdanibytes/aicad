"""The M2a success criterion "a 20-offset `.at_each` of a feature and of a
part builds each body once (one cache miss per class)" (spec §3.5, §5.3,
§10), and the §8.8 patterns row for parts: an instance keeps its index
across a sweep of the pose pitch, and appending a pose adds only the last
index."""
import random

import pytest

from aicad import Assembly, Box, Length, Part, build, mm
from aicad.cache import BuildCache
from aicad.kernel.faces import bounds

TOL = 1e-6


def _poses(pitch: float, n: int = 20):
    return [((i % 5) * pitch * mm, (i // 5) * pitch * mm) for i in range(n)]


class Studs(Part):
    """One part with a 20-instance feature pattern."""

    def build(self):
        self.base = Box(200 * mm, 200 * mm, 4 * mm)
        self.studs = Box(4 * mm, 4 * mm, 6 * mm).on(self.base.top).at_each(
            [(u - 40 * mm, v - 30 * mm) for u, v in _poses(20)])


class Peg(Part):
    d: Length = 6 * mm

    def build(self):
        self.shank = Box(self.d, self.d, 20 * mm)


class Asm(Assembly):
    pitch: Length = 30 * mm
    N = 20

    def build(self):
        self.pegs = Peg().at_each(_poses(self.pitch.value, self.N))


class Asm21(Asm):
    N = 21


def test_a_twenty_instance_feature_pattern_is_one_miss():
    cache = BuildCache(None)
    result = build(Studs(), cache=cache)
    assert result.ok, str(result)
    assert result.cache == {"hits": [], "misses": ["studs"]}
    studs = result.built.part.studs
    assert studs.count == 20 and len(studs[:]) == 20
    tops = [result.built.faces(i.top) for i in studs]
    assert all(len(t) == 1 for t in tops)


def test_a_twenty_instance_part_pattern_builds_the_body_once():
    cache = BuildCache(None)
    first = build(Asm(), cache=cache)
    assert first.ok, str(first)
    assert first.cache["misses"] == ["asm", "asm.pegs[0]"]
    assert first.cache["hits"] == [f"asm.pegs[{i}]" for i in range(1, 20)]
    second = build(Asm(), cache=cache)
    assert second.cache["misses"] == []
    assert second.cache["hits"] == ["asm"] + [f"asm.pegs[{i}]" for i in range(20)]


def test_an_instance_body_is_offset_by_its_pose():
    built = build(Asm(), cache=BuildCache(None)).built
    first, seventh = bounds(built.children["pegs[0]"].body.shape), bounds(built.children["pegs[7]"].body.shape)
    du, dv = (7 % 5) * 30, (7 // 5) * 30
    assert seventh == pytest.approx((first[0] + du, first[1] + dv, first[2], first[3] + du, first[4] + dv, first[5]),
                                    abs=TOL)
    # every instance as modelled is the same local body
    assert bounds(built.children["pegs[7]"].local_body.shape) == pytest.approx(first, abs=TOL)


def _count_bodies(monkeypatch) -> list[str]:
    from aicad.kernel import evaluate as ev

    ran, own_body = [], ev._own_body
    monkeypatch.setattr(ev, "_own_body", lambda part, *rest: ran.append(part.path) or own_body(part, *rest))
    return ran


def test_with_a_cache_the_peg_body_is_evaluated_once(monkeypatch):
    ran = _count_bodies(monkeypatch)
    result = build(Asm(), cache=BuildCache(None))
    assert result.ok, str(result)
    assert ran == ["asm", "asm.pegs[0]"]
    assert len(result.built.children) == 20


def test_without_a_cache_every_instance_is_evaluated(monkeypatch):
    ran = _count_bodies(monkeypatch)
    result = build(Asm())
    assert result.ok and result.cache is None
    assert ran == ["asm"] + [f"asm.pegs[{i}]" for i in range(20)]


def test_instances_keep_their_index_across_a_pitch_sweep():
    rng = random.Random("m2a-part-patterns")
    for _ in range(20):
        pitch = rng.uniform(10.0, 60.0)
        built = build(Asm(pitch=pitch * mm)).built
        origin = bounds(built.children["pegs[0]"].body.shape)
        for i in range(20):
            got = bounds(built.children[f"pegs[{i}]"].body.shape)
            assert got[0] - origin[0] == pytest.approx((i % 5) * pitch, abs=TOL)
            assert got[1] - origin[1] == pytest.approx((i // 5) * pitch, abs=TOL)


def test_appending_a_pose_adds_only_the_last_index():
    before = build(Asm()).built
    after = build(Asm21()).built
    assert list(after.children) == list(before.children) + ["pegs[20]"]
    for name in before.children:
        assert bounds(after.children[name].body.shape) == pytest.approx(bounds(before.children[name].body.shape),
                                                                         abs=TOL)

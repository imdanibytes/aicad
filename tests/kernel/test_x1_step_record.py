"""X1 Task 1 (spec §1): a build order's step carries the way it came off as a unit vector in the checking assembly's
own axes (`Step.direction`, the reverse of its `way` words) and how far it was swept clear (`Step.travel`), from the
`_Off` it was verified with; `_plain_plan` writes them, `orders_of` reads them back (a replayed plan too), and a step's
record from before X1 (10 fields) reads with no direction and no travel. The check's words do not change."""

import math
from types import SimpleNamespace

from aicad import Assembly, build, build_order, mm
from aicad.kernel.access import _turn
from aicad.kernel.build_order import _Off, _off_way, orders_of
from tests.test_f1_build_order import Bench, _order

AXES = {"+x": (1.0, 0.0, 0.0), "-x": (-1.0, 0.0, 0.0), "+y": (0.0, 1.0, 0.0), "-y": (0.0, -1.0, 0.0),
        "+z": (0.0, 0.0, 1.0), "-z": (0.0, 0.0, -1.0)}


def _close(a, b, tol=1e-9):
    return all(abs(x - y) <= tol for x, y in zip(a, b, strict=True))


def _matches_its_words(step):
    """A unit vector, the reverse of the way it goes on (`way`: an axis word on these fixtures), and a travel."""
    assert math.isclose(math.sqrt(sum(c * c for c in step.direction)), 1.0, abs_tol=1e-9), step
    assert _close(step.direction, tuple(-c for c in AXES[step.way])), step
    assert step.travel > 0, step


class Outer(Assembly):
    """The bench laid on its side (its own +z along the world's +x): its own plan still reads in its own axes."""

    def build(self):
        self.bench = Bench().at(0 * mm, 0 * mm, 0 * mm, axis="+x")

    def checks(self):
        yield build_order(self)


def test_each_step_carries_its_way_off_and_travel():
    r, c = _order(Bench)
    [plan] = orders_of(r)
    assert [s.part for s in plan.steps] == ["base", "bracket", "lid"]
    for s in plan.steps:
        _matches_its_words(s)
    lid = plan.steps[2]
    assert lid.direction == (0.0, 0.0, 1.0) and lid.companions == ("top",), lid  # off up, the knob with it
    assert "along -z" in c.message and "(0.0, 0.0, 1.0)" not in c.message  # the words are as before


def test_a_turned_sub_assemblys_steps_are_in_its_own_axes():
    r = build(Outer(), deferred=True)
    plans = {p.node: p for p in orders_of(r)}
    inner = plans["outer.bench"]
    for s in inner.steps:
        _matches_its_words(s)
    place = r.built.children["bench"].placement
    assert _close(_turn(inner.steps[2].direction, place), (1.0, 0.0, 0.0), 1e-6)  # the lid leaves along world +x


def test_no_body_or_already_off_has_no_direction():
    assert _off_way(None, None) == (None, 0.0)
    assert _off_way(None, _Off((), None, 0.0, "", None)) == (None, 0.0)  # try_off's "already off" record


def test_the_record_round_trips_and_an_old_one_reads_with_defaults():
    r, c = _order(Bench)
    [plan] = orders_of(r)
    assert all(len(s) == 12 for s in c.measured[6])
    old = SimpleNamespace(passed=True, seconds=c.seconds, measured=(*c.measured[:6], tuple(s[:10] for s in
                                                                                            c.measured[6])))
    [back] = orders_of([old])
    assert [s.direction for s in back.steps] == [None] * 3 and [s.travel for s in back.steps] == [0.0] * 3
    assert [s.way for s in back.steps] == [s.way for s in plan.steps]
    assert [s.screws_at for s in back.steps] == [s.screws_at for s in plan.steps]


def test_a_replayed_plan_carries_them(tmp_path):
    from aicad.cache import BuildCache
    cache = BuildCache(tmp_path)
    a, b = [build(Bench(), only=["build_order"], cache=cache) for _ in range(2)]  # one line: the same key
    assert b.check_cache["hits"] == ["bench: build_order"], b.check_cache
    [pa], [pb] = orders_of(a), orders_of(b)
    assert [(s.direction, s.travel) for s in pa.steps] == [(s.direction, s.travel) for s in pb.steps]
    assert all(s.direction is not None for s in pb.steps)


def test_a_numpy_way_is_stored_as_plain_floats(monkeypatch):
    """The unscrewed lid's way comes from a sweep in numpy's floats (its node has no placement to turn it): the record
    holds plain floats, which the check cache stores (an unstorable one would leave the check uncached)."""
    from tests.test_f1_build_order import Keyed, Unscrewed
    monkeypatch.setattr(Unscrewed, "screwed", False)
    r = build(Keyed(), only=["build_order"])
    [plan] = orders_of(r)
    assert all(type(c) is float for s in plan.steps for c in s.direction), plan.steps
    assert all(type(s.travel) is float for s in plan.steps)

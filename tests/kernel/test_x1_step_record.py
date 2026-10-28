"""X1 Task 1 (spec §1): a build order's step carries the way it came off as a unit vector in the checking assembly's
own axes (`Step.direction`, the reverse of its `way` words) and how far it was swept clear (`Step.travel`), from the
`_Off` it was verified with; `_plain_plan` writes them, `orders_of` reads them back (a replayed plan too), and a step's
record from before X1 (10 fields) reads with no direction and no travel. The fix batch: a step's `supports` (the
earlier steps anything joins it to) and `extent` (its size along its way off); a 12-field record reads without
them. Review fixes: `supports` counts a contact only when the part rests on it along its way off (not plates
abutting edge to edge), reads None from an older record, and `passes` records the earlier parts its sweep passes."""

import math
from types import SimpleNamespace

import pytest

from aicad import Assembly, Box, Part, build, build_order, mm, xyz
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


def test_supports_are_the_earlier_steps_it_is_joined_to_and_extent_its_size_its_way():
    """bracket and lid are each on the base (screwed into it, standing on it), not on each other; the knob is the
    lid's companion. Extents: the base 30mm tall (plate and posts), the bracket 5, the lid and knob 3 + 8."""
    _, c = _order(Bench)
    [plan] = orders_of([c])
    by = {s.part: s for s in plan.steps}
    assert by["base"].supports == () and by["bracket"].supports == ("base",) and by["lid"].supports == ("base",)
    assert [round(by[k].extent, 3) for k in ("base", "bracket", "lid")] == [30.0, 5.0, 11.0]
    assert all(type(v) is str for s in c.measured[6] for v in s[12]) and all(type(s[13]) is float
                                                                              for s in c.measured[6])
    # the bracket sits between the base's posts: its sweep up meets the base's box, but its outline covers little of
    # the base's, so it passes nothing (it is not over the base as a cover is over a board)
    assert by["bracket"].passes == () and by["lid"].passes == ()


class Slab(Part):
    """A 120 x 40 x 10 base, its top at z 0."""

    def build(self):
        self.body = Box(120 * mm, 40 * mm, 10 * mm).at(0 * mm, 0 * mm, -10 * mm)


class Tile(Part):
    """40 x 40 x 5 on the slab at x = `x` (centre)."""
    x = -20.0

    def build(self):
        self.body = Box(40 * mm, 40 * mm, 5 * mm).at(self.x * mm, 0 * mm, 0 * mm)


class Abutting(Assembly):
    """Two tiles edge to edge on the slab (x -40..0 and 0..40, meeting at x 0)."""

    def build(self):
        self.slab = Slab()
        self.a = Tile()
        self.b = type("B", (Tile,), {"x": 20.0})()

    def checks(self):
        yield build_order(self, order=[self.slab, self.a, self.b])


def test_an_edge_to_edge_neighbour_is_no_support():
    """Both tiles lift off +z; the one fitted second touches the first only on its side: it rests on the slab alone
    (else an exploded view would stack it on the first, a staircase)."""
    [plan] = orders_of(build(Abutting(), deferred=True))
    by = {s.part: s for s in plan.steps}
    assert [s.part for s in plan.steps] == ["slab", "a", "b"]
    assert by["a"].direction == by["b"].direction == (0.0, 0.0, 1.0)
    assert by["a"].supports == ("slab",) and by["b"].supports == ("slab",), plan.steps
    assert by["b"].passes == ()  # nor does its sweep up pass the other tile


class Board(Part):
    """A 30 x 20 x 15 block on the slab: a board with its parts."""

    def build(self):
        self.body = Box(30 * mm, 20 * mm, 15 * mm)


class Cover(Part):
    """A lid 60 x 40 x 3 at z 20 on two 3mm walls standing on the slab (x ±28.5): round the board, not touching it."""

    def build(self):
        self.top = Box(60 * mm, 40 * mm, 3 * mm).at(0 * mm, 0 * mm, 20 * mm)
        self.walls = Box(3 * mm, 40 * mm, 20 * mm).at_each([xyz(x=-28.5 * mm, y=0 * mm), xyz(x=28.5 * mm, y=0 * mm)])


class Covered(Assembly):
    def build(self):
        self.slab = Slab()
        self.board = Board()
        self.cover = Cover()

    def checks(self):  # the board could slide out along y under the cover: the order a builder keeps, declared
        yield build_order(self, order=[self.slab, self.board, self.cover])


def test_a_cover_passes_the_board_it_covers():
    """The cover rests on the slab and passes the board (its box round the board's): the distance that clears the
    board's box is the board's top over the cover's bottom, 15mm."""
    [plan] = orders_of(build(Covered(), deferred=True))
    by = {s.part: s for s in plan.steps}
    assert [s.part for s in plan.steps] == ["slab", "board", "cover"], plan.steps
    # on the slab, and in the board's way up (it came off first): it stays ahead of the board
    assert by["cover"].supports == ("slab", "board") and by["cover"].direction == (0.0, 0.0, 1.0)
    assert [n for n, _ in by["cover"].passes] == ["board"]
    assert by["cover"].passes[0][1] == pytest.approx(15.0, abs=0.01)
    _, c = _order(Covered)
    assert [type(x) for s in c.measured[6] for p in s[14] for x in p] == [str, float]  # plain, for the check cache


def test_a_guided_parts_travel_is_its_slide_off_the_rails_end():
    """The Slide's carriage (MGN12H, 45.4 long, at x 100 on a 200mm rail) leaves along its rail, swept until clear of
    the rail's end: 100 to the end, half its own length, and the sweep's clearance past it."""
    from tests.test_f1_states import Slide

    class S2(Slide):
        uprights = False

        def checks(self):
            yield build_order(self)

    [plan] = orders_of(build(S2(), deferred=True))
    car = next(s for s in plan.steps if s.part == "car")
    assert abs(car.direction[0]) == 1.0 and car.direction[1:] == (0.0, 0.0)
    assert car.travel == pytest.approx(127.7, abs=0.01) and car.extent == pytest.approx(45.4, abs=0.01)
    assert car.supports == ("rail",) and car.passes == ()  # the rail it slides along is not passed


class Mid(Assembly):
    def build(self):
        self.bench = Bench().at(0 * mm, 0 * mm, 0 * mm, axis="+x")

    def checks(self):
        yield build_order(self)


class Top(Assembly):
    def build(self):
        self.mid = Mid().at(0 * mm, 0 * mm, 0 * mm, axis="+y")

    def checks(self):
        yield build_order(self)


def test_two_levels_of_turns_compose():
    """The bench's +z along Mid's +x, Mid's +z along the world's +y: the bench's own plan still reads in its own axes,
    and its world placement (both turns) carries its lid's way off to Mid's +x in the world."""
    r = build(Top(), deferred=True)
    plans = {p.node: p for p in orders_of(r)}
    assert set(plans) == {"top", "top.mid", "top.mid.bench"}
    for p in plans.values():
        for s in p.steps:
            _matches_its_words(s)
    mid = r.built.children["mid"]
    bench = mid.children["bench"]
    assert _close(_turn((0.0, 0.0, 1.0), mid.placement), (0.0, 1.0, 0.0), 1e-6)
    mid_x = _turn((1.0, 0.0, 0.0), mid.placement)
    assert _close(_turn((0.0, 0.0, 1.0), bench.placement), mid_x, 1e-6)  # both turns: the bench's +z is Mid's +x
    lid = plans["top.mid.bench"].steps[2]
    assert _close(_turn(lid.direction, bench.placement), mid_x, 1e-6)


def test_no_body_or_already_off_has_no_direction():
    assert _off_way(None, None) == (None, 0.0)
    assert _off_way(None, _Off((), None, 0.0, "", None)) == (None, 0.0)  # try_off's "already off" record


def test_the_record_round_trips_and_an_old_one_reads_with_defaults():
    r, c = _order(Bench)
    [plan] = orders_of(r)
    assert all(len(s) == 16 for s in c.measured[6])

    def cut(n):
        return SimpleNamespace(passed=True, seconds=c.seconds,
                               measured=(*c.measured[:6], tuple(s[:n] for s in c.measured[6])))

    [back] = orders_of([cut(10)])
    assert [s.direction for s in back.steps] == [None] * 3 and [s.travel for s in back.steps] == [0.0] * 3
    assert [s.way for s in back.steps] == [s.way for s in plan.steps]
    assert [s.screws_at for s in back.steps] == [s.screws_at for s in plan.steps]
    [twelve] = orders_of([cut(12)])
    assert [s.direction for s in twelve.steps] == [s.direction for s in plan.steps]
    assert [(s.supports, s.extent, s.passes) for s in twelve.steps] == [(None, None, None)] * 3  # unknown, not ()
    [fourteen] = orders_of([cut(14)])
    assert [s.supports for s in fourteen.steps] == [s.supports for s in plan.steps]
    assert [s.passes for s in fourteen.steps] == [None] * 3
    assert plan.steps[0].supports == ()  # recorded: rests on nothing
    [fifteen] = orders_of([cut(15)])
    assert [s.passes for s in fifteen.steps] == [s.passes for s in plan.steps]
    assert [s.how for s in fifteen.steps] == [""] * 3  # plan rev 2 item 2: how it goes on, "" when older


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

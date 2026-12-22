"""Datums evaluated (M2a Task 2; spec §3.3, §5.2 and the datums row of
§8.8): defaults, face-based datums, frozen frames, a parameter sweep, the
cache round trip, and placed frames through `Built.frame_of`."""
import math
import random

import pytest

from aicad import Box, Chamfer, Cylinder, Datum, Fillet, Holes, Length, Part, Shell, SignedLength, build, deg, mate, mm
from aicad.cache import BuildCache
from aicad.core.graph import ModelError
from aicad.kernel.evaluate import Built, evaluate
from aicad.kernel.frames import WORLD, Frame, frame_from_normal
from aicad.kernel.serialize import _unpack, dump_tagged, graph_paths, load_local, load_tagged
from aicad.kernel.tagged import KernelOpError, LocalBody


def approx_frame(frame: Frame, origin, u, v, n, tol=1e-9):
    got = (frame.origin, frame.u, frame.v, frame.n)
    for g, want in zip(got, (origin, u, v, n)):
        assert g == pytest.approx(want, abs=tol), (frame, origin, u, v, n)


def same_frame(a: Frame, b: Frame, tol=1e-9) -> bool:
    return all(
        math.dist(x, y) < tol for x, y in zip((a.origin, a.u, a.v, a.n), (b.origin, b.u, b.v, b.n))
    )


X, Y, Z = (1, 0, 0), (0, 1, 0), (0, 0, 1)
NX, NY, NZ = (-1, 0, 0), (0, -1, 0), (0, 0, -1)


# --- frames -------------------------------------------------------------------------------------


def test_moved_along_and_turned():
    f = Frame((1.0, 2.0, 3.0), (1.0, 0.0, 0.0), (0.0, 1.0, 0.0), (0.0, 0.0, 1.0))
    approx_frame(f.moved_along(-4), (1, 2, -1), X, Y, Z)
    approx_frame(f.turned(90), (1, 2, 3), Y, NX, Z)  # counterclockwise seen from +n
    approx_frame(f.turned(180), (1, 2, 3), NX, NY, Z)
    approx_frame(f.turned(-90).turned(90), (1, 2, 3), X, Y, Z)


def test_frame_from_normal_follows_the_face_frame_rule():
    approx_frame(frame_from_normal((0, 0, 0), (0, 0, 1)), (0, 0, 0), X, Y, Z)
    approx_frame(frame_from_normal((0, 0, 0), (0, 0, -1)), (0, 0, 0), NX, Y, NZ)
    approx_frame(frame_from_normal((0, 0, 0), (0, 1, 0)), (0, 0, 0), NX, Z, Y)
    approx_frame(frame_from_normal((0, 0, 0), (0, -1, 0)), (0, 0, 0), X, Z, NY)
    approx_frame(frame_from_normal((0, 0, 0), (1, 0, 0)), (0, 0, 0), Y, Z, X)
    approx_frame(frame_from_normal((0, 0, 0), (-1, 0, 0)), (0, 0, 0), NY, Z, NX)
    approx_frame(frame_from_normal((5, 0, 0), (0, 0, 1), 90), (5, 0, 0), Y, NX, Z)


# --- defaults (spec §5.2 table) -------------------------------------------------------------------


class Defaults(Part):
    def build(self):
        self.level = Datum.offset(self.origin, 7 * mm)
        self.back = Datum.frame(at=(0 * mm, 20 * mm, 0 * mm), normal="+y")
        self.turned = Datum.frame(normal="+z", turn=90 * deg)
        self.above = Datum.frame(ref=self.level, at=(1 * mm, 2 * mm, 3 * mm))
        self.levels = Datum.offsets(self.origin, [100 * mm, 200 * mm, 300 * mm])
        self.over = Datum.offset(self.levels[1], 5 * mm)
        self.under = Datum.offset(self.back, -2 * mm)


def test_origin_is_world():
    part = Defaults()
    built = evaluate(part)
    assert built.frame_of(part.origin) == WORLD
    assert built.body is None  # datums only: no body


def test_default_frames():
    part = Defaults()
    built = evaluate(part)
    approx_frame(built.frame_of(part.level), (0, 0, 7), X, Y, Z)
    approx_frame(built.frame_of(part.back), (0, 20, 0), NX, Z, Y)
    approx_frame(built.frame_of(part.turned), (0, 0, 0), Y, NX, Z)
    approx_frame(built.frame_of(part.above), (1, 2, 10), X, Y, Z)
    for i, h in enumerate((100, 200, 300)):
        approx_frame(built.frame_of(part.levels[i]), (0, 0, h), X, Y, Z)
    approx_frame(built.frame_of(part.over), (0, 0, 205), X, Y, Z)
    approx_frame(built.frame_of(part.under), (0, 18, 0), NX, Z, Y)


def test_built_datums_are_keyed_by_datum_and_index():
    part = Defaults()
    built = evaluate(part)
    keys = {(d.path, i) for d, i in built.datums}
    assert keys == {("defaults.level", None), ("defaults.back", None), ("defaults.turned", None),
                    ("defaults.above", None), ("defaults.levels", 0), ("defaults.levels", 1),
                    ("defaults.levels", 2), ("defaults.over", None), ("defaults.under", None)}


def test_a_pattern_needs_an_index_in_frame_of():
    part = Defaults()
    built = evaluate(part)
    with pytest.raises(Exception) as info:
        built.frame_of(part.levels)
    assert getattr(info.value, "code", None) == "bad-feature-args"


def test_a_general_normal_and_a_turn():
    class Tilted(Part):
        def build(self):
            self.t = Datum.frame(at=(1 * mm, 0 * mm, 0 * mm), normal=(0, 3, 4), turn=30 * deg)

    part = Tilted()
    f = evaluate(part).frame_of(part.t)
    base = frame_from_normal((1, 0, 0), (0, 0.6, 0.8))
    approx_frame(f, (1, 0, 0), base.turned(30).u, base.turned(30).v, (0, 0.6, 0.8))


# --- face-based ---------------------------------------------------------------------------------


class OnTop(Part):
    def build(self):
        self.base = Box(30 * mm, 20 * mm, 10 * mm)
        self.above = Datum.offset(self.base.top, 3 * mm)
        self.front = Datum.offset(self.base.front, 2 * mm)
        self.flush = Datum.offset(self.base.top, 0 * mm)


def test_a_datum_on_a_face_uses_its_nominal_frame():
    part = OnTop()
    built = evaluate(part)
    approx_frame(built.frame_of(part.above), (0, 0, 13), X, Y, Z)
    approx_frame(built.frame_of(part.front), (0, -12, 5), X, Z, NY)
    assert built.frame_of(part.flush) == built.frame_of(part.base.top)


def test_a_datum_on_a_curved_face_is_not_planar():
    class Round(Part):
        def build(self):
            self.post = Cylinder(5 * mm, 10 * mm)
            self.d = Datum.offset(self.post.side, 1 * mm)

    with pytest.raises(KernelOpError) as info:
        evaluate(Round())
    assert info.value.code == "not-planar"


class Unchanged(Part):
    def build(self):
        self.base = Box(30 * mm, 20 * mm, 10 * mm)
        self.above = Datum.offset(self.base.top, 3 * mm)
        self.slanted = Datum.frame(ref=self.base.top, at=(2 * mm, 1 * mm, 0 * mm), normal="+x", turn=15 * deg)


class Edited(Part):
    """The same datums, then every later edit of their face: holes through
    it, a boss on it, a fillet of its edges and a shell open at the bottom."""

    def build(self):
        self.base = Box(30 * mm, 20 * mm, 10 * mm)
        self.above = Datum.offset(self.base.top, 3 * mm)
        self.slanted = Datum.frame(ref=self.base.top, at=(2 * mm, 1 * mm, 0 * mm), normal="+x", turn=15 * deg)
        self.holes = Holes(3 * mm, at=[(-8 * mm, 4 * mm), (9 * mm, -5 * mm)]).through(self.base.top)
        self.boss = Box(6 * mm, 4 * mm, 5 * mm).on(self.base.top, offset=(5 * mm, 3 * mm))
        self.round = Fillet(1 * mm, edges_of=self.base.top)
        self.hollow = Shell(self.base.bottom, 0.5 * mm)


def test_a_face_based_datum_is_frozen_through_later_features():
    before, after = Unchanged(), Edited()
    b0, b1 = evaluate(before), evaluate(after)
    for name in ("above", "slanted"):
        assert same_frame(b1.frame_of(getattr(after, name)), b0.frame_of(getattr(before, name))), name


class Bevelled(Part):
    """A datum on a derived face (a chamfer: centroid frame), then a hole
    through that face that moves its centroid: the datum keeps the frame the
    face had when the datum was evaluated."""

    drill: bool = True

    def build(self):
        self.base = Box(30 * mm, 20 * mm, 10 * mm)
        self.bevel = Chamfer(4 * mm, edges_between=(self.base.top, self.base.front))
        self.d = Datum.offset(self.bevel.faces, 0 * mm)
        if self.drill:
            self.hole = Holes(2 * mm, at=[(8 * mm, 0 * mm)]).through(self.bevel.faces)


class BevelledUndrilled(Bevelled):
    drill = False


def test_a_datum_on_a_derived_face_is_frozen_at_its_point_in_the_timeline():
    drilled, plain = Bevelled(), BevelledUndrilled()
    b1, b0 = evaluate(drilled), evaluate(plain)
    assert same_frame(b1.frame_of(drilled.d), b0.frame_of(plain.d))
    # the face's own (centroid) frame did move: the datum did not follow it
    assert not same_frame(b1.frame_of(drilled.bevel.faces), b0.frame_of(plain.bevel.faces), tol=1e-3)


# --- a parameter sweep --------------------------------------------------------------------------


class Swept(Part):
    h: SignedLength = 5 * mm
    width: Length = 30 * mm
    depth: Length = 20 * mm
    height: Length = 10 * mm

    def build(self):
        self.base = Box(self.width, self.depth, self.height)
        self.level = Datum.offset(self.origin, self.h)
        self.above = Datum.offset(self.base.top, 3 * mm)
        self.boss = Box(4 * mm, 4 * mm, 3 * mm).on(self.base.top, offset=(self.width / 4, 0 * mm))
        self.hole = Holes(2 * mm, at=[(-self.width / 4, 0 * mm)]).through(self.base.top)
        self.round = Fillet(0.5 * mm, edges_between=(self.base.top, self.base.front))


def test_a_datum_moves_only_with_its_params():
    rng = random.Random("m2a-datums")
    previous = None
    for _ in range(20):
        params = {
            "h": rng.choice([-4, 0, 5, 12]) * mm,
            "width": rng.choice([24, 30, 41.5]) * mm,
            "depth": rng.uniform(12, 40) * mm,
            "height": rng.choice([6, 10, 17.25]) * mm,
        }
        part = Swept(**params)
        built = evaluate(part)
        level, above = built.frame_of(part.level), built.frame_of(part.above)
        approx_frame(level, (0, 0, params["h"].value), X, Y, Z)
        top = built.frame_of(part.base.top)
        assert same_frame(above, top.moved_along(3))  # follows only its face's nominal frame
        approx_frame(above, (0, 0, params["height"].value + 3), X, Y, Z)
        if previous is not None:
            p_params, p_level, p_above = previous
            assert same_frame(level, p_level) == (params["h"] == p_params["h"])
            assert same_frame(above, p_above) == (params["height"] == p_params["height"])
        previous = (params, level, above)


# --- the cache ----------------------------------------------------------------------------------


class Cached(Part):
    h: Length = 7 * mm

    def build(self):
        self.base = Box(30 * mm, 20 * mm, 10 * mm)
        self.level = Datum.offset(self.origin, self.h)
        self.above = Datum.offset(self.base.top, 3 * mm)
        self.levels = Datum.offsets(self.base.top, [1 * mm, 2 * mm])
        self.hole = Holes(3 * mm).through(self.base.top)


def _by_path(built: Built) -> dict:
    return {(d.path, i): f for (d, i), f in built.datums.items()}


def test_datums_round_trip_through_the_cache():
    cache = BuildCache(None)
    first = build(Cached(), cache=cache)
    second = build(Cached(), cache=cache)
    assert first.ok and second.ok
    assert second.cache["hits"] == ["cached"]
    assert _by_path(second.built) == _by_path(first.built) == _by_path(evaluate(Cached()))
    assert len(_by_path(second.built)) == 4


def test_a_datum_only_change_misses():
    cache = BuildCache(None)
    build(Cached(), cache=cache)
    moved = build(Cached(h=9 * mm), cache=cache)
    assert moved.cache["misses"] == ["cached"]
    approx_frame(moved.built.frame_of(moved.built.part.level), (0, 0, 9), X, Y, Z)


def test_serialized_datums():
    part = Cached()
    built = evaluate(part)
    path_of, node_of = graph_paths(part)
    data = dump_tagged(built.local_body, path_of, built.datums)
    header, _ = _unpack(data)
    rows = sorted(header["datums"], key=lambda r: (r[0], -1 if r[1] is None else r[1]))
    assert [r[:2] for r in rows] == [["above", None], ["level", None], ["levels", 0], ["levels", 1]]
    assert rows[1][2:] == [[0.0, 0.0, 7.0], [1.0, 0.0, 0.0], [0.0, 1.0, 0.0], [0.0, 0.0, 1.0]]
    loaded = load_local(data, node_of)
    assert isinstance(loaded, LocalBody)
    assert loaded.datums == built.datums
    assert loaded.body.table.all_tags() == built.local_body.table.all_tags()
    # the body-only reader still gives the body
    assert load_tagged(data, node_of).table.all_tags() == built.local_body.table.all_tags()


def test_a_part_with_datums_and_no_body_round_trips():
    part = Defaults()
    built = evaluate(part)
    path_of, node_of = graph_paths(part)
    loaded = load_local(dump_tagged(None, path_of, built.datums), node_of)
    assert loaded.body is None and loaded.datums == built.datums


# --- placed frames ------------------------------------------------------------------------------


class Plate(Part):
    def build(self):
        self.base = Box(20 * mm, 10 * mm, 2 * mm)
        self.level = Datum.offset(self.base.top, 5 * mm)
        self.side = Datum.frame(at=(1 * mm, 2 * mm, 3 * mm), normal="+x")
        self.port("bottom", self.base.bottom)


class Stand(Part):
    def build(self):
        self.floor = Box(60 * mm, 40 * mm, 8 * mm)
        seat = self.port("seat", self.floor.back)
        self.plate = Plate()
        mate(seat, self.plate.bottom)


def test_frame_of_is_placed():
    stand = Stand()
    built = evaluate(stand)
    child = built.children["plate"]
    plate = stand.plate
    assert child.placement is not None
    for datum in (plate.level, plate.side):
        local = evaluate(Plate()).datums
        want = next(f for (d, i), f in local.items() if d.name == datum.name).transformed(child.placement)
        assert same_frame(built.frame_of(datum), want)
        assert same_frame(child.datums[(datum, None)], want)
    assert same_frame(built.frame_of(plate.origin), WORLD.transformed(child.placement))
    assert built.frame_of(stand.origin) == WORLD
    # a face ref: its placed nominal frame
    assert same_frame(built.frame_of(plate.base.top), child.body.frames[plate.base.top.tag])
    # the plate's top faces away from the floor's back face: +y in the stand
    assert built.frame_of(plate.level).n == pytest.approx((0, 1, 0), abs=1e-12)


def test_frame_of_a_foreign_datum_is_an_error():
    built = evaluate(Stand())
    with pytest.raises(Exception) as info:
        built.frame_of(Plate().level)
    assert getattr(info.value, "code", None) == "foreign-reference"


@pytest.mark.parametrize("pitch", [22, 24, 26, 28])
def test_up_holds_a_tilted_frame_where_the_rule_turns_it(pitch):
    """#258: with no `up`, u and v turn by 180deg as the normal crosses |n_z| = 0.9 (25.8deg off z)."""
    a = math.radians(pitch)

    class Blade(Part):
        def build(self):
            self.held = Datum.frame(normal=(0, math.sin(a), math.cos(a)), up="+y")
            self.free = Datum.frame(normal=(0, math.sin(a), math.cos(a)))

    part = Blade()
    built = evaluate(part)
    held, free = built.frame_of(part.held), built.frame_of(part.free)
    assert held.u == pytest.approx((1, 0, 0)) and held.v == pytest.approx((0, math.cos(a), -math.sin(a)))
    assert free.u == pytest.approx((1 if math.cos(a) > 0.9 else -1, 0, 0))


def test_up_along_the_normal_is_refused():
    with pytest.raises(ModelError, match="runs along the normal"):
        Datum.frame(normal="+z", up=(0, 0, -2))

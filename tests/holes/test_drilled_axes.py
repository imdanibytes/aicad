"""The hole checks, `screw_fits` and a hole-pattern port read each hole where the cut drilled it (M6a frames fix):
the drilled face's frame recorded when the holes were cut, per pattern instance, never re-derived from the
finished body. A derived face (a pocket's side) has no nominal frame and anchors at its centroid, which the holes
themselves move once cut: read after the cut, holes off-centre on it shifted (0.58mm at v=25mm on a holder's back
wall) and `under seat` read 0mm, "breaks through into empty space"."""
import pytest

from aicad import (M4_FLAT, M4_HEATSET, Assembly, Box, Extrude, Holes, Part, Sketch, build, deg, hole, mm,
                   screw_fits)
from aicad.cache import BuildCache
from aicad.kernel.evaluate import evaluate, port_frame
from aicad.hole.kernel.hole_checks import hole_axes

COUNTERSINK = hole.clearance(M4_FLAT, seat="countersink")


def holder(at, back_and_front=False):
    """An 80 x 50 x 90mm holder with a 72 x 42mm pocket down from its top, 2mm above the bed: its back wall's inner
    face (`pocket.side["+v"]`) lies at y=21, z 2 to 90 (centre z=46; v along +z). The countersunk holes go through
    it at `at`, and with `back_and_front` through the front wall's inner face too (a pattern of two)."""

    class Holder(Part):
        process = "fdm"

        def build(self):
            self.body = Extrude(Sketch.rect(80 * mm, 50 * mm), 90 * mm)
            self.pocket = Extrude(Sketch.rect(72 * mm, 42 * mm).on(self.body.end), 88 * mm, cut=True)
            faces = [self.pocket.side["+v"], self.pocket.side["-v"]] if back_and_front else [self.pocket.side["+v"]]
            self.screws = Holes(COUNTERSINK, at=at).through(faces if back_and_front else faces[0])
            if not back_and_front:
                self.mount = self.port("mount", self.screws)

    return Holder()


def under_seat(result):
    [c] = [c for c in result.checks if c.name == "screws: under seat"]
    return c


def points(built, holes):
    return [tuple(round(c, 6) + 0.0 for c in a.point) for a in hole_axes(built, holes)]


def test_a_hole_off_centre_on_a_pocket_side_is_checked_where_it_was_drilled():
    part = holder([(0 * mm, 10 * mm)])
    c = under_seat(build(part))
    assert c.passed, c.message
    assert c.measured.value == pytest.approx(4 - 2.43, abs=0.02)
    built = evaluate(holder([(0 * mm, 10 * mm)]))
    assert points(built, built.part.screws) == [(0.0, 21.0, 56.0)]


def test_the_guide_holders_screws_at_v_25mm_pass():
    part = holder([(-20 * mm, 25 * mm), (20 * mm, 25 * mm)])
    c = under_seat(build(part))
    assert c.passed, c.message
    built = evaluate(holder([(-20 * mm, 25 * mm), (20 * mm, 25 * mm)]))
    assert points(built, built.part.screws) == [(-20.0, 21.0, 71.0), (20.0, 21.0, 71.0)]


def test_a_cached_build_reads_the_same_drilled_axes():
    cache = BuildCache(None)
    at = [(-20 * mm, 25 * mm), (20 * mm, 25 * mm)]
    stats: dict = {"hits": [], "misses": []}
    first = evaluate(holder(at), cache, stats=stats)
    again = evaluate(holder(at), cache, stats=stats)
    assert stats["misses"] == ["holder"] and stats["hits"] == ["holder"]
    assert points(again, again.part.screws) == points(first, first.part.screws) == [(-20.0, 21.0, 71.0),
                                                                                    (20.0, 21.0, 71.0)]
    result = build(holder(at), cache=cache)
    assert under_seat(result).passed


def test_a_pattern_through_two_pocket_sides_reads_each_instance_where_it_was_drilled():
    part = holder([(-20 * mm, 25 * mm), (20 * mm, 25 * mm)], back_and_front=True)
    c = under_seat(build(part))
    assert c.passed, c.message
    built = evaluate(holder([(-20 * mm, 25 * mm), (20 * mm, 25 * mm)], back_and_front=True))
    axes = hole_axes(built, built.part.screws)
    assert [(a.index, a.number) for a in axes] == [(0, 0), (0, 1), (1, 0), (1, 1)]
    got = {(round(a.point[0], 6) + 0.0, round(a.point[1], 6) + 0.0, round(a.point[2], 6) + 0.0) for a in axes}
    assert got == {(-20.0, 21.0, 71.0), (20.0, 21.0, 71.0), (-20.0, -21.0, 71.0), (20.0, -21.0, 71.0)}
    assert [a.direction[1] for a in axes] == pytest.approx([1, 1, -1, -1])


def test_a_hole_pattern_port_on_a_pocket_side_centres_on_the_drilled_holes():
    built = evaluate(holder([(-20 * mm, 25 * mm), (20 * mm, 25 * mm)]))
    port = port_frame(built, built.part.mount)
    assert port.frame.origin == pytest.approx((0, 21, 71), abs=1e-9)
    assert sorted(port.points) == pytest.approx([(-20, 0), (20, 0)], abs=1e-9)


class Wall(Part):
    """The wall the holder screws to: a block whose front face (y=25 placed, centre z=45, v along +z) has two M4
    inserts at z=71, behind the holder's countersinks."""

    process = "fdm"

    def build(self):
        self.block = Box(80 * mm, 20 * mm, 90 * mm)
        self.inserts = Holes(hole.insert(M4_HEATSET), at=[(-20 * mm, 26 * mm), (20 * mm, 26 * mm)]).through(
            self.block.front)


class Mount(Assembly):
    def build(self):
        self.holder = holder([(-20 * mm, 25 * mm), (20 * mm, 25 * mm)])
        self.wall = Wall().at(0 * mm, 35 * mm, 0 * mm)

    def checks(self):
        yield screw_fits(M4_FLAT, 12 * mm, through=self.holder.screws, into=self.wall.inserts)


def test_screw_fits_pairs_holes_off_centre_on_a_pocket_side_where_they_were_drilled():
    result = build(Mount())
    [c] = [c for c in result.checks if c.name.startswith("screw_fits")]
    assert c.passed, c.message
    assert c.message.endswith("coaxial within 0.00mm")


class Placed(Assembly):
    """The holder placed and turned in an assembly: its holes on a derived face (the pocket's back wall)."""

    def build(self):
        self.holder = holder([(-20 * mm, 25 * mm), (20 * mm, 25 * mm)]).at(10 * mm, 5 * mm, 3 * mm, turn=90 * deg)
        self.mount = self.port("mount", self.holder.mount)


def test_a_placed_and_turned_holder_reads_its_holes_where_they_were_drilled_uncached_missed_and_hit():
    """Triaged frames-fix minor: a holder placed `.at(10, 5, 3mm, turn=90deg)` reads its holes in its own frame
    where the cut drilled them, and in the world turned with it, uncached, on a cache miss and on a hit."""
    local = [(-20.0, 21.0, 71.0), (20.0, 21.0, 71.0)]
    world = [(-11.0, -15.0, 74.0), (-11.0, 25.0, 74.0)]  # (x, y, z) -> (-y, x, z) + (10, 5, 3)

    def read(built):
        child = built.children["holder"]
        axes = hole_axes(child, child.part.screws)
        got = [tuple(round(c, 6) + 0.0 for c in a.point) for a in axes]
        placed = [tuple(round(c, 6) + 0.0 for c in child.to_world(a.point)) for a in axes]
        return got, placed

    plain = evaluate(Placed())
    cache = BuildCache(None)
    stats: dict = {"hits": [], "misses": []}
    first = evaluate(Placed(), cache, stats=stats)
    again = evaluate(Placed(), cache, stats=stats)
    assert "placed.holder" in stats["misses"] and "placed.holder" in stats["hits"]
    for built in (plain, first, again):
        got, placed = read(built)
        assert got == local and sorted(placed) == world
    result = build(Placed(), cache=cache)
    assert under_seat(result).passed

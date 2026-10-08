"""A spec hole with no depth stops where it first comes out (M6a final fix P1): it goes through the material it
starts in, the connected piece of the body round its axis that touches the drilled face, and no further: a panel
hole in a shelled box's front wall leaves the back wall whole. A diameter hole with no depth still goes through
everything."""
import pytest

from aicad import (M3, PANEL_M8, Box, Cylinder, Holes, Part, Shell, build, hole, mm)
from aicad.cache import BuildCache
from aicad.kernel.evaluate import evaluate
from aicad.kernel.faces import bounds


def case(spec, faces=("front",), process="fdm"):
    """A 60 x 40 x 30mm box hollowed 2mm, open at its top: its front wall from y=-20 to -18, its back wall from 18
    to 20, its left wall from x=-30 to -28. `spec` is drilled through `faces` (one face, or a pattern of several)."""

    class Case(Part):
        def build(self):
            self.body = Box(60 * mm, 40 * mm, 30 * mm)
            self.cavity = Shell(self.body.top, 2 * mm)
            targets = [getattr(self.body, f) for f in faces]
            self.h = Holes(spec).through(targets if len(targets) > 1 else targets[0])

    Case.process = process
    return Case()


def wall_bounds(built, ref) -> tuple:
    """The bounding box of every face `ref` names."""
    boxes = [bounds(key.face) for key in built.faces(ref)]
    assert boxes, ref
    return (min(b[0] for b in boxes), min(b[1] for b in boxes), min(b[2] for b in boxes),
            max(b[3] for b in boxes), max(b[4] for b in boxes), max(b[5] for b in boxes))


def test_a_panel_hole_in_a_shelled_box_cuts_one_wall():
    p = case(hole.panel(PANEL_M8))
    result = build(p)
    assert result.ok, str(result)
    _, y0, _, _, y1, _ = wall_bounds(result.built, p.h.wall)
    assert y0 == pytest.approx(-20) and y1 == pytest.approx(-18)  # the front wall only, not the back
    [panel] = [c for c in result.checks if c.name == "h: panel"]
    assert panel.passed, panel.message


def test_a_diameter_hole_still_goes_through_every_wall():
    p = case(3.4 * mm)
    _, y0, _, _, y1, _ = wall_bounds(evaluate(p), p.h.wall)
    assert y0 == pytest.approx(-20) and y1 == pytest.approx(20)


def test_a_lid_clearance_hole_over_a_boss_goes_through_the_boss():
    class Lid(Part):
        process = "fdm"

        def build(self):
            self.plate = Box(40 * mm, 40 * mm, 3 * mm)
            self.boss = Cylinder(8 * mm, 6 * mm).on(self.plate.bottom)
            self.h = Holes(hole.clearance(M3)).through(self.plate.top)

    p = Lid()
    built = evaluate(p)
    _, _, z0, _, _, z1 = wall_bounds(built, p.h.wall)
    assert z0 == pytest.approx(-6) and z1 == pytest.approx(3)  # the plate and the boss under it


def test_a_lid_clearance_hole_stops_at_its_plate_above_a_gap():
    class Stack(Part):
        process = "none"

        def build(self):
            self.plate = Box(40 * mm, 40 * mm, 3 * mm)
            self.post = Box(4 * mm, 4 * mm, 10 * mm).on(self.plate.top, offset=(15 * mm, 15 * mm))
            self.shelf = Box(40 * mm, 10 * mm, 2 * mm).on(self.post.top)  # x -5 to 35 at y=15, z 13 to 15
            # drilled down from the shelf's top beside the post: through the shelf, not on into the plate below
            self.h = Holes(hole.clearance(M3), at=[(-12 * mm, 0 * mm)]).through(self.shelf.top)

    p = Stack()
    built = evaluate(p)
    _, _, z0, _, _, z1 = wall_bounds(built, p.h.wall)
    assert z0 == pytest.approx(13) and z1 == pytest.approx(15)


def test_a_pattern_of_spec_holes_on_several_faces_each_cuts_its_own_wall():
    p = case(hole.clearance(M3), faces=("front", "left"))
    built = evaluate(p)
    _, y0, _, _, y1, _ = wall_bounds(built, p.h[0].wall)
    x0, _, _, x1, _, _ = wall_bounds(built, p.h[1].wall)
    assert (y0, y1) == pytest.approx((-20, -18)) and (x0, x1) == pytest.approx((-30, -28))


def test_cached_and_uncached_builds_cut_the_same_hole():
    cache = BuildCache(None)
    stats: dict = {"hits": [], "misses": []}
    first = evaluate(case(hole.panel(PANEL_M8)), cache, stats=stats)
    again = evaluate(case(hole.panel(PANEL_M8)), cache, stats=stats)
    plain = evaluate(case(hole.panel(PANEL_M8)))
    assert stats["misses"] == ["case"] and stats["hits"] == ["case"]
    p = again.part
    assert wall_bounds(again, p.h.wall) == pytest.approx(wall_bounds(first, first.part.h.wall))
    assert wall_bounds(plain, plain.part.h.wall) == pytest.approx(wall_bounds(first, first.part.h.wall))
    assert bounds(again.body.shape) == pytest.approx(bounds(plain.body.shape))

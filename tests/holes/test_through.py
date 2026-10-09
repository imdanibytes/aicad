"""A spec hole with no depth stops where it first comes out (M6a final fix P1): it goes through the material it
starts in, the connected piece of the body round its axis that touches the drilled face, and no further: a panel
hole in a shelled box's front wall leaves the back wall whole. A diameter hole with no depth still goes through
everything."""
import pytest

from aicad import (M3, PANEL_M8, Box, Cylinder, Extrude, Holes, Part, Shell, Sketch, build, hole, mm, xyz)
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


# --- round 2: a hole that stops short of more material says so (re-review P1-I, minor 6) -------------------------


class Fork(Part):
    """Two 4mm arms 22mm apart (y -15 to -11 and 11 to 15) on a base: a pin's bore drilled into the near arm's
    front stops at that arm, and says the far arm lies on its axis."""

    process = "fdm"
    depth = None

    def build(self):
        self.base = Box(40 * mm, 30 * mm, 4 * mm)
        self.a = Box(40 * mm, 4 * mm, 20 * mm).on(self.base.top, offset=(0 * mm, -13 * mm))
        self.b = Box(40 * mm, 4 * mm, 20 * mm).on(self.base.top, offset=(0 * mm, 13 * mm))
        self.pin = Holes(hole.bore(8 * mm, fit="slide"), self.depth).through(self.a.front)


def notes(result, code):
    return [d for d in result.diagnostics if d.code == code]


def test_a_spec_hole_stopping_short_of_more_material_on_its_axis_says_so():
    result = build(Fork())
    assert result.ok, str(result)
    [note] = notes(result, "hole-stops-at-wall")
    assert note.level == "info" and note.path == "fork.pin"
    assert "stops where it first comes out, 4mm in" in note.message
    assert "more material 22mm further on its axis" in note.message
    assert "give depth= the full span (≥ 30mm) to go through it all, or drill each wall from its own face" \
        in note.message
    assert note.source is not None and note.source.startswith(__file__)
    _, y0, _, _, y1, _ = wall_bounds(result.built, result.built.part.pin.wall)
    assert (y0, y1) == pytest.approx((-15, -11))


def test_depth_the_full_span_goes_through_both_arms_with_no_note():
    class Through(Fork):
        depth = 30.5 * mm

    result = build(Through())
    assert result.ok, str(result)
    assert not notes(result, "hole-stops-at-wall")
    _, y0, _, _, y1, _ = wall_bounds(result.built, result.built.part.pin.wall)
    assert (y0, y1) == pytest.approx((-15, 15))


def test_a_spec_hole_through_a_single_wall_has_no_note():
    class Plate(Part):
        process = "fdm"

        def build(self):
            self.body = Box(30 * mm, 30 * mm, 5 * mm)
            self.h = Holes(hole.clearance(M3)).through(self.body.top)

    result = build(Plate())
    assert result.ok and not notes(result, "hole-stops-at-wall") and not notes(result, "hole-through-everything")


def test_a_panel_hole_in_a_box_wall_has_no_note():
    """A panel part mounts in one wall: the box's far wall is no surprise."""
    assert not notes(build(case(hole.panel(PANEL_M8))), "hole-stops-at-wall")


def test_a_cached_build_reports_the_note_too():
    cache = BuildCache(None)
    build(Fork(), cache=cache)
    again = build(Fork(), cache=cache)
    assert [d.message for d in notes(again, "hole-stops-at-wall")] == \
        [d.message for d in notes(build(Fork()), "hole-stops-at-wall")]


def test_a_hole_whose_material_cannot_be_measured_goes_through_everything_and_says_so(monkeypatch):
    import OCP.BRepAlgoAPI

    def failing(*args):
        raise RuntimeError("no common")

    monkeypatch.setattr(OCP.BRepAlgoAPI, "BRepAlgoAPI_Common", failing)
    result = build(Fork())
    [note] = notes(result, "hole-through-everything")
    assert note.level == "info" and "goes through everything on its axis" in note.message
    assert "depth=" in note.message


# --- G2a final fixes P1: the run of material along the axis, not the connected piece (the after-probe's housing) --


class Housing(Part):
    """A hollow box (walls 4mm, x -30 to 30, y -25 to 25, a 3mm floor, open at its top) and a 22mm bore drilled
    into its +y wall at x = 16mm, z = 15mm: the bore's radius reaches 1mm into the +x wall (x 26 to 30), which runs
    the length of the axis to the far wall, so inside the tool's cylinder the wall drilled, the +x wall and the far
    wall are one connected piece; a pier stands on the axis in the cavity (y -8 to -2). The after-probe's motor
    plate, its pillar and its far wall (stuck point 5)."""

    process = "fdm"

    def build(self):
        self.body = Extrude(Sketch.rect(60 * mm, 50 * mm), 30 * mm)
        self.cavity = Extrude(Sketch.rect(52 * mm, 42 * mm).at(0 * mm, 0 * mm, 30 * mm), 27 * mm, cut=True)
        self.pier = Extrude(Sketch.rect(10 * mm, 6 * mm).at(16 * mm, -5 * mm, 3 * mm), 20 * mm)
        self.pilot = Holes(hole.bore(22 * mm), at=[xyz(x=16 * mm, z=15 * mm)]).through(self.body.side["+v"])


def test_a_spec_hole_stops_at_its_wall_though_a_side_wall_joins_it_to_the_far_wall():
    result = build(Housing())
    _, y0, _, _, y1, _ = wall_bounds(result.built, result.built.part.pilot.wall)
    assert y1 == pytest.approx(25) and y0 == pytest.approx(20.5, abs=0.01), (y0, y1)  # the wall and its margin
    [note] = notes(result, "hole-stops-at-wall")
    assert "stops where it first comes out, 4mm in" in note.message, note.message
    assert "more material 23mm further on its axis" in note.message, note.message  # the pier, at y = -2
    assert "housing.pier" in note.message and "housing.cavity" in note.message, note.message  # what lies beyond
    assert "(≥ 50mm)" in note.message, note.message  # the span: to the far wall's outside

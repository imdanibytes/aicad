"""Measures take what you name (L1 spec §4): a feature or pattern instance measures as the union of its faces, a
face split by later cuts as its pieces (in gap() too), a D-bore's diameter as its arc with the flat noted, `.axis`
and `.bbox_center` are new, `.center` stays the centroid of the face as cut; the split-face error names the uses
that take pieces."""
import math

import pytest

from aicad import (D_SHAFT_6, Assembly, Box, Cylinder, Datum, Extrude, Holes, Part, Sketch, build, gap, hole, mm)
from aicad.kernel.measure_expr import measure
from aicad.refs.faceset import ReferenceCardinalityError


class Plate(Part):
    """40 x 20 x 4mm; a 4mm slot 2mm deep across its underside (it splits base.bottom in two); a hole at x=12 (so
    base.top's centroid shifts to -x); two posts; a datum 10mm up."""

    def build(self):
        self.base = Box(40 * mm, 20 * mm, 4 * mm)
        self.slot = Extrude(Sketch.rect(4 * mm, 30 * mm).on(self.base.bottom), 2 * mm, cut=True)
        self.hole = Holes(3 * mm, at=[(12 * mm, 0 * mm)]).through(self.base.top)
        self.posts = Box(2 * mm, 2 * mm, 5 * mm).on(self.base.top).at_each([(-12 * mm, 6 * mm), (12 * mm, 6 * mm)])
        self.level = Datum.offset(self.origin, 10 * mm)
        self.port("under", self.base.bottom)
        self.port("lvl", self.level)


class Block(Part):
    def build(self):
        self.body = Box(10 * mm, 10 * mm, 5 * mm)
        self.port("top", self.body.top)


class Kit(Assembly):
    def build(self):
        self.p = Plate()
        self.b = Block().at(0 * mm, 0 * mm, -20 * mm)

    def checks(self):
        yield gap(self.p.under, self.b.top, at_least=14 * mm, at_most=16 * mm)  # a split face's port


@pytest.fixture(scope="module")
def kit():
    result = build(Kit())
    assert result.ok, str(result)
    return result


def value(result, expr):
    out = measure(result, expr)
    assert "error" not in out, out
    return out


def test_a_feature_measures_as_its_faces(kit):
    out = value(kit, "kit.p.slot.area")
    assert out["value"]["value"] == pytest.approx(4 * 20 + 2 * (20 * 2)) and out["note"] == "as its 3 faces"
    bare = value(kit, "kit.p.slot")
    assert set(bare["value"]) >= {"area", "center"} and "count" not in bare["value"]
    assert bare["note"] == "as its 3 faces"


def test_a_feature_in_distance_says_what_it_reduced_to_and_where_the_nearest_points_are(kit):
    out = value(kit, "distance(kit.p.slot, kit.p.base.top)")
    assert out["value"]["value"] == pytest.approx(2.0)
    note = out["note"]
    # the roof and the sides' top edges are all 2mm from the top: whichever OCCT names first
    assert note.startswith("kit.p.slot as its 3 faces; nearest points on kit.p.slot.") and "kit.p.base.top" in note


def test_an_instance_and_a_datum_measure(kit):
    centre = value(kit, "kit.p.posts[1].center")["value"]
    assert centre[0]["value"] == pytest.approx(12.0, abs=0.5) and centre[1]["value"] == pytest.approx(6.0, abs=0.5)
    assert value(kit, "distance(kit.p.lvl, kit.p.base.top)")["value"]["value"] == pytest.approx(6.0)


def test_count_of_a_feature_is_still_refused(kit):
    err = measure(kit, "kit.p.slot.count")["error"]
    assert err["code"] == "not-measurable" and "is a feature" in err["message"]


def test_a_split_face_measures_as_its_pieces_and_its_port_works_in_gap(kit):
    out = value(kit, "kit.p.under")
    # the slot takes 4 x 20 and the through hole at x=12 a 3mm disc
    area = 40 * 20 - 4 * 20 - math.pi * 1.5**2
    assert out["value"]["count"] == 2 and out["value"]["area"]["value"] == pytest.approx(area)
    [c] = kit.checks
    assert c.passed and c.measured.value == pytest.approx(15.0)


def test_center_is_the_centroid_as_cut_and_bbox_center_the_boxes(kit):
    centre = value(kit, "kit.p.base.top.center")["value"]
    assert centre[0]["value"] < -0.01  # the hole at x=12 pulls it to -x
    assert [c["value"] for c in value(kit, "kit.p.base.top.bbox_center")["value"]] == pytest.approx([0, 0, 4])


class Knob(Part):
    process = "none"

    def build(self):
        self.body = Cylinder(8 * mm, 10 * mm)
        self.bore = Holes(hole.bore(D_SHAFT_6), depth=8 * mm).through(self.body.bottom)
        self.axis = Datum.axial("+z")  # a feature named like the new property


@pytest.fixture(scope="module")
def knob():
    result = build(Knob())
    assert result.ok, str(result)
    return result


def test_a_d_bores_diameter_is_its_arcs_with_the_flat_noted(knob):
    out = value(knob, "knob.bore.wall.diameter")
    assert out["value"]["value"] == pytest.approx(6.0) and out["note"] == "and 1 flat face"
    assert value(knob, "knob.bore.wall.radius")["value"]["value"] == pytest.approx(3.0)
    assert value(knob, "knob.bore.wall")["note"] == "and 1 flat face"  # once, though diameter and radius both read it


def test_a_datum_named_axis_is_a_path_in_a_function_too(knob):
    out = value(knob, "distance(knob.axis, knob.body.top)")
    assert out["value"]["value"] == pytest.approx(0.0)
    assert out["note"].startswith("nearest points on the plane of knob.axis")


def test_axis_is_the_cylinders_point_and_direction(knob):
    out = value(knob, "knob.bore.wall.axis")["value"]
    assert [abs(c) for c in out["direction"]] == pytest.approx([0, 0, 1])
    assert [p["value"] for p in out["point"]][:2] == pytest.approx([0, 0], abs=1e-6)
    assert out["point"][2]["value"] == pytest.approx(4.0, abs=0.5)


def test_a_feature_named_axis_is_still_its_path(knob):
    out = value(knob, "knob.axis")
    assert set(out["value"]) == {"center", "normal"}


def test_the_text_form_shows_the_note(knob):
    from aicad.replies import measure_text

    [line] = measure_text(measure(knob, "knob.bore.wall.diameter"))
    assert line.startswith("knob.bore.wall.diameter = 6mm") and line.endswith("(and 1 flat face)")


def test_the_split_face_error_names_the_uses_that_take_pieces():
    class Ribbed(Part):
        def build(self):
            self.body = Box(30 * mm, 20 * mm, 10 * mm)
            self.rib = Box(30 * mm, 4 * mm, 5 * mm).on(self.body.top)
            self.cap = Box(5 * mm, 5 * mm, 2 * mm).on(self.body.top)

    [e] = [d for d in build(Ribbed()).diagnostics if d.level == "error"]
    assert e.code == "reference-cardinality"
    assert e.message.endswith("; gap(), distance() and aicad measure take its 2 pieces as they are")


def test_a_cards_bound_path_ending_in_axis_stays_a_path():
    from aicad.kernel.cards import _bound
    from aicad.measure_parse import PathExpr, Prop, parse

    assert isinstance(parse("mech.bearing.axis"), Prop)  # measure tries it as a path first (SOFT_PROPERTIES)
    assert _bound("mech.bearing.axis") == PathExpr("mech.bearing.axis", 1)

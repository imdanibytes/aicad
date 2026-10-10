"""Measures take what you name (L1 spec §4): a feature or pattern instance measures as the union of its faces, a
face split by later cuts as its pieces (in gap() too), a D-bore's diameter as its arc with the flat noted, `.axis`
and `.bbox_center` are new, `.center` stays the centroid of the face as cut; the split-face error names the uses
that take pieces."""
import math

import pytest

from aicad import (D_SHAFT_6, M3_FLAT, Assembly, Box, Cut, Cylinder, Datum, Draft, Extrude, Holes, Part, Sketch, Split,
                   build, deg, gap, hole, meeting, mm)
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
    # the roof and the sides' top edges are all 2mm from the top: whichever point OCCT gives, its faces are named
    assert note.startswith("kit.p.slot as its 3 faces; nearest points on ") and "kit.p.slot." in note
    assert "kit.p.base.top" in note


def test_a_nearest_point_on_an_edge_or_a_corner_names_every_face_there(kit):
    # posts[0] (x -13..-11, y 5..7, from z 4) and b's box (x, y -5..5, z -25..-15) are nearest at (-11, 5, 4), on
    # the edge of the post's front and right, and (-5, 5, -15), b's corner of top, left and back
    note = value(kit, "distance(kit.p.posts[0], kit.b)")["note"]
    assert note.startswith("kit.p.posts[0] as its 5 faces; nearest points on the edge between kit.p.posts[0].")
    assert ", and on the corner of kit.b.body." in note and note.count("kit.b.body.") == 3


def test_an_instance_and_a_datum_measure(kit):
    centre = value(kit, "kit.p.posts[1].center")["value"]
    # its top and four sides (its bottom fused into base.top): centred on (12, 6) exactly
    assert [c["value"] for c in centre][:2] == pytest.approx([12.0, 6.0], abs=1e-6)
    assert value(kit, "distance(kit.p.lvl, kit.p.base.top)")["value"]["value"] == pytest.approx(6.0)


def test_count_of_a_feature_is_still_refused(kit):
    err = measure(kit, "kit.p.slot.count")["error"]
    assert err["code"] == "not-measurable" and "is a feature" in err["message"]


def test_bbox_center_of_a_feature_is_its_faces_box(kit):
    # the slot's roof (z 2) and sides (x +-2, z 0..2) across the plate's 20mm
    out = value(kit, "kit.p.slot.bbox_center")
    assert [c["value"] for c in out["value"]] == pytest.approx([0, 0, 1], abs=1e-6) and out["note"] == "as its 3 faces"


class Board(Part):
    def build(self):
        self.body = Box(40 * mm, 10 * mm, 10 * mm)


class Joint(Assembly):
    def build(self):
        self.a = Board()
        self.b = Board().at(30 * mm, 0 * mm, 0 * mm)  # 10mm of overlap at x 10..20
        self.m = meeting(self.a, self.b)
        self.c = Cut(self.a, by=self.b)


@pytest.fixture(scope="module")
def joint():
    result = build(Joint())
    assert result.built is not None, str(result)
    return result


@pytest.mark.parametrize("expr, message", [
    ("kit.p.level.count", "kit.p.level is a datum (a frame): measure its center or normal, as in kit.p.level.center"),
    ("joint.m.count", "joint.m is a meeting (overlap): measure its volume, area, center, bbox, as in joint.m.volume"),
    ("joint.c.count", "joint.c is a cut; measure its faces (joint.c.faces), the volume it removed (joint.c.removed) "
                      "or the box of that region (bbox(joint.c))"),
])
def test_count_of_a_datum_a_meeting_or_a_cut_keeps_its_own_refusal(kit, joint, expr, message):
    err = measure(kit if expr.startswith("kit.") else joint, expr)["error"]
    assert (err["code"], err["message"]) == ("not-measurable", message)


class Post(Part):
    """The M2b post, shorter: its +u and +v sides split at the knee and drafted below it."""

    def build(self):
        self.stock = Extrude(Sketch.rect(40 * mm, 40 * mm), 160 * mm)
        self.knee = Datum.offset(self.origin, 15 * mm)
        self.split = Split([self.stock.side["+u"], self.stock.side["+v"]], at=self.knee)
        self.draft = Draft(self.split.below, 2 * deg, neutral=self.knee)


@pytest.fixture(scope="module")
def post():
    result = build(Post())
    assert result.ok, str(result)
    return result


@pytest.mark.parametrize("expr", [
    "post.split.area", "post.split", "post.draft.area", "distance(post.draft, post.stock.top)",
])
def test_a_feature_that_shares_its_faces_says_so_without_the_box(post, expr):
    err = measure(post, expr)["error"]
    feature = "post.draft" if "draft" in expr else "post.split"
    assert err["code"] == "not-measurable" and "box" not in err["message"], err
    assert err["message"].startswith(f"{feature}: a {feature[5:]} adds or removes no solid of its own")
    assert "measure one of its faces: " + f"{feature}." in err["message"]


def test_count_of_a_datum_named_axis_is_the_datums_refusal(knob):
    err = measure(knob, "knob.axis.count")["error"]
    assert err["message"] == "knob.axis is a datum (a frame): measure its center or normal, as in knob.axis.center"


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
    assert out["value"]["value"] == pytest.approx(6.0) and out["note"] == "diameter of its arc; 1 flat face not counted"
    assert out["location"] == pytest.approx([0, 0, 4], abs=1e-6)  # on the bore's axis, at the arc's mid-height
    radius = value(knob, "knob.bore.wall.radius")
    assert radius["value"]["value"] == pytest.approx(3.0)
    assert radius["note"] == "radius of its arc; 1 flat face not counted"
    bare = value(knob, "knob.bore.wall")  # area and count take the flat; diameter and radius do not
    assert bare["value"]["count"] == 2 and bare["note"] == "diameter and radius of its arc; 1 flat face not counted"


class Dpair(Part):
    process = "none"

    def build(self):
        self.body = Box(40 * mm, 20 * mm, 10 * mm)
        self.bores = Holes(hole.bore(D_SHAFT_6), at=[(-10 * mm, 0 * mm), (10 * mm, 0 * mm)], depth=8 * mm).through(
            self.body.bottom)
        self.csk = Holes(hole.clearance(M3_FLAT, seat="countersink"), at=[(0 * mm, 5 * mm)]).through(self.body.top)


@pytest.fixture(scope="module")
def dpair():
    result = build(Dpair())
    assert result.ok, str(result)
    return result


def test_a_pattern_of_d_bores_reads_one_diameter_and_notes_its_axes(dpair):
    out = value(dpair, "dpair.bores.wall.diameter")
    assert out["value"]["value"] == pytest.approx(6.0)
    assert out["note"] == "diameter of its arcs on 2 axes; 2 flat faces not counted"


def test_axis_across_two_axes_is_ambiguous(dpair):
    err = measure(dpair, "dpair.bores.wall.axis")["error"]
    assert err["code"] == "ambiguous-measure" and "cylinders on different axes" in err["message"]


def test_a_cylinder_beside_a_cone_notes_the_other_face(dpair):
    out = value(dpair, "dpair.csk.diameter")  # its wall and its countersink's cone
    assert out["value"]["value"] == pytest.approx(3.4, abs=0.3)
    assert out["note"] == "as its 2 faces; diameter of its cylinder; 1 other face not counted"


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
    assert line.startswith("knob.bore.wall.diameter = 6mm")
    assert line.endswith("(diameter of its arc; 1 flat face not counted)")


def test_the_split_face_error_names_the_uses_that_take_pieces():
    class Ribbed(Part):
        def build(self):
            self.body = Box(30 * mm, 20 * mm, 10 * mm)
            self.rib = Box(30 * mm, 4 * mm, 5 * mm).on(self.body.top)
            self.cap = Box(5 * mm, 5 * mm, 2 * mm).on(self.body.top)

    [e] = [d for d in build(Ribbed()).diagnostics if d.level == "error"]
    assert e.code == "reference-cardinality"
    assert e.message.endswith("; gap(), distance() and aicad measure take its 2 pieces as they are"
                              " (aicad help addressing)")


def test_a_cards_bound_path_ending_in_axis_stays_a_path():
    from aicad.kernel.cards import _bound
    from aicad.measure_parse import PathExpr, Prop, parse

    assert isinstance(parse("mech.bearing.axis"), Prop)  # measure tries it as a path first (SOFT_PROPERTIES)
    assert _bound("mech.bearing.axis") == PathExpr("mech.bearing.axis", 1)

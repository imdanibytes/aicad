"""`measure(result, expr)` (plan 1d Task 3): expression-based measurement
the AI uses to check dimensions. The parser (`aicad.measure_parse`) is pure
and hand-written; the evaluation (`aicad.kernel.measure_expr`) runs on the
evaluated bodies. User mistakes come back as `{expr, error}`, never raised."""
import math
import random

import pytest

from aicad import Box, Cylinder, Datum, Extrude, Holes, Part, Sketch, build, deg, mate, mm
from aicad import Length as aicad_Length
from aicad.core.features import Fillet
from aicad.core.units import Quantity
from aicad.kernel.faces import faces_of
from aicad.kernel.measure_expr import AmbiguousMeasure, NotMeasurable, _cylinders, _planes, measure
from aicad.measure_parse import Call, ParseError, PathExpr, Prop, parse
from aicad.profile import Profile, load_profile

# --- the fixture -------------------------------------------------------------------------------------------
#
# rig
#   plate: a 40 x 20 x 10 box (x -20..20, y -10..10, z 0..10) with two 4mm
#          holes at x = +-12, a 12 x 12 x 2 pad on top (z 10..12), a r2 h5
#          pillar at x = -17 (z 10..15) and a r2 fillet on the front-left
#          vertical edge. Port `deck` is the pad's top.
#   post:  a r5 h20 cylinder, its `foot` mated onto the deck (z 12..32).

PLATE_VOLUME = 40 * 20 * 10 - 2 * math.pi * 2**2 * 10 + 12 * 12 * 2 + math.pi * 2**2 * 5 - (2**2 - math.pi * 2**2 / 4) * 10
POST_VOLUME = math.pi * 5**2 * 20
TOP_AREA = 40 * 20 - 2 * math.pi * 2**2 - 12 * 12 - math.pi * 2**2 - (2**2 - math.pi * 2**2 / 4)


class Plate(Part):
    def build(self):
        self.base = Box(40 * mm, 20 * mm, 10 * mm)
        self.holes = Holes(4 * mm, at=[(-12 * mm, 0 * mm), (12 * mm, 0 * mm)]).through(self.base.top)
        self.pad = Box(12 * mm, 12 * mm, 2 * mm).on(self.base.top)
        self.pillar = Cylinder(2 * mm, 5 * mm).on(self.base.top, offset=(-17 * mm, 0 * mm))
        self.edge = Fillet(2 * mm, edges_between=(self.base.front, self.base.left))
        self.port("deck", self.pad.top)


class Post(Part):
    def build(self):
        self.rod = Cylinder(5 * mm, 20 * mm)
        self.port("foot", self.rod.bottom)


class Rig(Part):
    def build(self):
        self.plate = Plate()
        self.post = Post()
        mate(self.plate.deck, self.post.foot)


@pytest.fixture(scope="module")
def result():
    out = build(Rig())
    assert out.ok, str(out)
    return out


def value(result, expr):
    out = measure(result, expr)
    assert "error" not in out, out
    assert out["expr"] == expr
    return out["value"]


def q(v, unit):
    """The expected quantity dict (`approx`, as OCCT's numbers are floats)."""
    return {"value": pytest.approx(v, abs=1e-6), "unit": unit}


def error(result, expr):
    out = measure(result, expr)
    assert "value" not in out, out
    assert out["expr"] == expr
    return out["error"]


# --- the parser (pure) -------------------------------------------------------------------------------------


def test_parse_a_path_a_property_and_a_call():
    assert parse("rig.plate") == PathExpr("rig.plate", 1)
    assert parse("rig.plate.base.top.area") == Prop(PathExpr("rig.plate.base.top", 1), "area", 20)
    call = parse("distance(rig.plate, rig.post.rod.top)")
    assert call == Call("distance", (PathExpr("rig.plate", 10), PathExpr("rig.post.rod.top", 21)), 1)


def test_parse_keeps_commas_inside_brackets_in_the_path():
    expr = "distance(rig.plate.edge.face[rig.plate.base.front, rig.plate.base.left], rig.plate.base.right)"
    call = parse(expr)
    assert [a.text for a in call.args] == [
        "rig.plate.edge.face[rig.plate.base.front, rig.plate.base.left]", "rig.plate.base.right",
    ]
    prop = parse("rig.plate.edge.face[rig.plate.base.front,rig.plate.base.left].radius")
    assert prop == Prop(PathExpr("rig.plate.edge.face[rig.plate.base.front, rig.plate.base.left]", 1), "radius", 63)


def test_parse_allows_spaces_between_tokens():
    assert parse("  volume( rig.post )  ") == Call("volume", (PathExpr("rig.post", 11),), 3)


@pytest.mark.parametrize("expr, column, fragment", [
    ("", 1, "empty"),
    ("   ", 4, "empty"),
    ("rig..plate", 5, "expected a name"),
    ("rig.plate.", 11, "expected a name"),
    ("rig.plate $", 11, "unexpected character '$'"),
    ("rig.plate 3", 11, "unexpected character '3'"),
    ("rig.plate rig", 11, "unexpected 'rig'"),
    ("distance(rig.plate", 19, "expected ',' or ')'"),
    ("distance(rig.plate,", 20, "expected a path"),
    ("distance(rig.plate rig.post)", 20, "expected ',' or ')'"),
    ("volume()", 8, "expected a path"),
    ("volume(rig))", 12, "unexpected ')'"),
    ("bogus(rig)", 1, "unknown function bogus()"),
    ("volum(rig)", 1, "did you mean volume()"),
    ("distance(rig.plate)", 1, "distance() takes 2 arguments"),
    ("volume(rig, rig)", 1, "volume() takes 1 argument"),
    ("rig.plate(rig)", 10, "unexpected '('"),
    ("rig.edge.face[rig.a.top", 24, "expected ',' or ']'"),
    ("rig.edge.face[rig.a.top].side", 26, "unknown property 'side'"),
    ("rig.edge.face[]", 15, "expected a name"),
    ("__import__('os')", 12, "unexpected character"),
    ("__import__(os)", 1, "unknown function __import__()"),
    ("volume(rig).area", 12, "unexpected '.'"),
])
def test_parse_errors_carry_a_1_based_column(expr, column, fragment):
    with pytest.raises(ParseError) as exc:
        parse(expr)
    assert exc.value.code == "bad-expression"
    assert exc.value.column == column, exc.value.message
    assert fragment in exc.value.message


def test_parse_never_evaluates(monkeypatch):
    import builtins

    def forbidden(*_):
        raise AssertionError("eval/exec called")

    monkeypatch.setattr(builtins, "eval", forbidden)
    monkeypatch.setattr(builtins, "exec", forbidden)
    for expr in ("__import__('os').system('true')", "distance(rig.a, rig.b)", "rig.a.area", "1+1"):
        try:
            parse(expr)
        except ParseError:
            pass


# --- ref properties ------------------------------------------------------------------------------------------


def test_area_of_a_face(result):
    assert value(result, "rig.plate.base.top.area") == q(TOP_AREA, "mm2")
    assert value(result, "rig.post.rod.side.area") == q(2 * math.pi * 5 * 20, "mm2")


def test_area_of_a_set_of_faces_sums_them(result):
    assert value(result, "rig.plate.holes.wall.area") == q(2 * (2 * math.pi * 2 * 10), "mm2")


def test_count(result):
    assert value(result, "rig.plate.holes.wall.count") == 2
    assert value(result, "rig.plate.base.top.count") == 1


def test_normal_of_a_planar_face(result):
    assert value(result, "rig.plate.base.top.normal") == pytest.approx([0.0, 0.0, 1.0])
    assert value(result, "rig.plate.base.front.normal") == pytest.approx([0.0, -1.0, 0.0])


def test_center_of_a_face_in_world_coordinates(result):
    out = measure(result, "rig.post.rod.top.center")
    assert out["value"] == [q(0, "mm"), q(0, "mm"), q(32, "mm")]
    assert out["location"] == pytest.approx([0, 0, 32], abs=1e-6)


def test_diameter_and_radius_of_one_cylinder(result):
    assert value(result, "rig.post.rod.side.diameter") == q(10, "mm")
    assert value(result, "rig.post.rod.side.radius") == q(5, "mm")


def test_diameter_of_a_set_of_equal_cylinders(result):
    assert value(result, "rig.plate.holes.wall.diameter") == q(4, "mm")


def test_a_derived_ref_with_a_comma_in_its_brackets(result):
    ref = "rig.plate.edge.face[rig.plate.base.front, rig.plate.base.left]"
    assert value(result, ref + ".radius") == q(2, "mm")
    assert value(result, f"distance({ref}, rig.plate.base.right)") == q(38, "mm")


def test_a_port_measures_its_face(result):
    assert value(result, "rig.plate.deck.area") == q(144, "mm2")
    assert value(result, "rig.post.foot.center") == [q(0, "mm"), q(0, "mm"), q(12, "mm")]


def test_a_bare_ref_gives_every_property_it_has(result):
    assert value(result, "rig.post.rod.side") == {
        "count": 1, "area": q(200 * math.pi, "mm2"), "center": [q(0, "mm"), q(0, "mm"), q(22, "mm")],
        "diameter": q(10, "mm"), "radius": q(5, "mm"),
    }
    top = value(result, "rig.post.rod.top")
    assert top["normal"] == pytest.approx([0, 0, 1])
    assert top["diameter"] == q(10, "mm")  # a flat disc measures its outline circle (M2c)


# --- part properties -------------------------------------------------------------------------------------------


def test_volume_of_a_part_covers_its_subtree(result):
    assert value(result, "rig.post.volume") == q(POST_VOLUME, "mm3")
    assert value(result, "rig.plate.volume") == q(PLATE_VOLUME, "mm3")
    assert value(result, "rig.volume") == q(PLATE_VOLUME + POST_VOLUME, "mm3")


def test_mass_uses_the_default_pla_density(result):
    assert Profile().density == Quantity(1.24, "density")
    assert value(result, "rig.mass") == q((PLATE_VOLUME + POST_VOLUME) / 1000 * 1.24, "g")


def test_bbox_of_a_part_covers_its_placed_subtree(result):
    assert value(result, "rig.bbox") == {
        "min": [q(-20, "mm"), q(-10, "mm"), q(0, "mm")],
        "max": [q(20, "mm"), q(10, "mm"), q(32, "mm")],
        "size": [q(40, "mm"), q(20, "mm"), q(32, "mm")],
    }
    out = measure(result, "rig.post.bbox")
    assert out["value"]["min"] == [q(-5, "mm"), q(-5, "mm"), q(12, "mm")]
    assert out["location"] == pytest.approx([0, 0, 22], abs=1e-6)


def test_a_bare_part_gives_volume_mass_and_bbox(result):
    got = value(result, "rig.post")
    assert set(got) == {"volume", "mass", "bbox", "process", "material"}
    assert got["volume"] == q(POST_VOLUME, "mm3")
    assert (got["process"], got["material"]) == ("none", "default")


# --- functions -------------------------------------------------------------------------------------------------


def test_volume_area_bbox_and_mass_functions(result):
    assert value(result, "volume(rig.post)") == q(POST_VOLUME, "mm3")
    assert value(result, "area(rig.post)") == q(250 * math.pi, "mm2")
    assert value(result, "area(rig.plate.holes.wall)") == q(80 * math.pi, "mm2")
    assert value(result, "mass(rig.post)") == q(POST_VOLUME / 1000 * 1.24, "g")
    assert value(result, "bbox(rig.post)")["max"] == [q(5, "mm"), q(5, "mm"), q(32, "mm")]
    assert value(result, "bbox(rig.post.rod.top)")["size"] == [q(10, "mm"), q(10, "mm"), q(0, "mm")]


def test_distance_between_faces_with_closest_points(result):
    out = measure(result, "distance(rig.plate.base.bottom, rig.post.rod.top)")
    assert out["value"] == q(32, "mm")
    p, r = out["location"]
    assert p[2] == pytest.approx(0, abs=1e-6) and r[2] == pytest.approx(32, abs=1e-6)


def test_distance_between_cylinder_sides(result):
    out = measure(result, "distance(rig.plate.pillar.side, rig.post.rod.side)")
    assert out["value"] == q(10, "mm")
    p, r = out["location"]
    assert p[0] == pytest.approx(-15, abs=1e-6) and r[0] == pytest.approx(-5, abs=1e-6)
    assert math.dist(p, r) == pytest.approx(10, abs=1e-6)


def test_distance_between_touching_parts_is_zero(result):
    assert value(result, "distance(rig.plate, rig.post)") == q(0, "mm")


def test_angle_between_planar_faces(result):
    assert value(result, "angle(rig.plate.base.top, rig.plate.base.front)") == q(90, "deg")
    assert value(result, "angle(rig.plate.base.top, rig.post.rod.top)") == q(0, "deg")
    assert value(result, "angle(rig.plate.base.top, rig.plate.base.bottom)") == q(180, "deg")


def test_angle_between_cylinder_axes(result):
    assert value(result, "angle(rig.plate.pillar.side, rig.post.rod.side)") == q(0, "deg")


def test_paths_may_leave_out_the_root_name(result):
    assert value(result, "post.rod.side.diameter") == q(10, "mm")
    assert value(result, "distance(plate.base.bottom, post.rod.top)") == q(32, "mm")


# --- errors ----------------------------------------------------------------------------------------------------


def test_a_parse_error_is_a_reply_with_a_column(result):
    assert error(result, "distance(rig.plate") == {
        "code": "bad-expression", "message": "expected ',' or ')' at column 19, got the end", "column": 19,
    }


def test_unknown_path_with_suggestions_and_its_column(result):
    err = error(result, "distance(rig.plate.base.top, rig.post.rodd.top)")
    assert err["code"] == "unknown-path"
    assert err["column"] == 30
    assert "rig.post.rod.top" in err["message"]
    assert error(result, "rig.plate.bse.top.area")["column"] == 1


def test_unknown_property_like_name_suggests_the_property(result):
    err = error(result, "rig.post.rod.side.diamter")
    assert err["code"] == "unknown-path"
    assert ".diameter" in err["message"]


@pytest.mark.parametrize("expr, fragment", [
    ("rig.plate.base.top.diameter", "rig.plate.base.top is planar and its outline is not a circle"),
    ("rig.post.rod.side.normal", "rig.post.rod.side is not planar"),
    ("rig.plate.base.top.volume", "volume is a property of parts"),
    ("rig.diameter", "diameter is a property of faces"),
    ("mass(rig.plate.base.top)", "mass() measures a part"),
    ("volume(rig.plate.base.top)", "volume() measures a part"),
    ("angle(rig.plate.base.top, rig.post.rod.side)", "angle() needs two planar faces or two cylinders"),
    ("angle(rig.plate, rig.post)", "angle() needs two planar faces or two cylinders"),
    ("rig.plate.holes.wall.normal", "is not planar"),
])
def test_not_measurable(result, expr, fragment):
    err = error(result, expr)
    assert err["code"] == "not-measurable", err
    assert fragment in err["message"]


def test_ambiguous_diameter_lists_the_radii(result):
    faces = faces_of(result.built.children["post"].body.shape) + faces_of(result.built.children["plate"].body.shape)
    with pytest.raises(NotMeasurable):
        _cylinders(faces, "rig.mixed")  # planar faces too
    cylinders = [f for f in faces if _is_cylinder(f)]  # r5 (the post), r2 (holes, pillar, fillet)
    with pytest.raises(AmbiguousMeasure) as exc:
        _cylinders(cylinders, "rig.mixed")
    assert exc.value.code == "ambiguous-measure"
    assert "2mm" in exc.value.message and "5mm" in exc.value.message


def test_ambiguous_normal_lists_the_normals(result):
    box = [f for f in faces_of(result.built.children["plate"].body.shape) if not _is_cylinder(f)]
    with pytest.raises(AmbiguousMeasure) as exc:
        _planes(box, "rig.boxes")
    assert "normals" in exc.value.message


def _is_cylinder(face) -> bool:
    from OCP.BRepAdaptor import BRepAdaptor_Surface
    from OCP.GeomAbs import GeomAbs_Cylinder

    return BRepAdaptor_Surface(face).GetType() == GeomAbs_Cylinder


def test_a_failed_build_is_not_measurable():
    class Broken(Part):
        def build(self):
            raise RuntimeError("boom")

    out = measure(build(Broken()), "broken.volume")
    assert out["error"]["code"] == "not-measurable"
    assert "build failed" in out["error"]["message"]


def test_a_function_call_as_an_argument_is_a_bad_expression_at_its_column(result):
    err = error(result, "distance(bbox(rig.plate), rig.post)")
    assert err["code"] == "bad-expression"
    assert err["column"] == 10
    assert "got a function call at column 10" in err["message"]


def test_a_bracketed_path_that_fails_says_its_inner_paths_are_full(result):
    # the sources in brackets left out the root's name
    err = error(result, "rig.plate.edge.face[plate.base.front, plate.base.left].area")
    assert err["code"] == "unknown-path"
    assert err["message"].endswith("; paths inside [...] must be full paths from the root"), err["message"]
    # a path with no brackets gets no such hint
    assert "[...]" not in error(result, "rig.plate.bse.top.area")["message"]


@pytest.mark.parametrize("name", ["area", "volume", "mass", "bbox", "count", "center", "normal", "diameter",
                                  "radius"])
def test_measure_property_names_are_reserved_for_parts_features_and_ports(name):
    class AsFeature(Part):
        def build(self):
            setattr(self, name, Box(5 * mm, 5 * mm, 5 * mm))

    class AsPart(Part):
        def build(self):
            self.base = Box(5 * mm, 5 * mm, 5 * mm)
            setattr(self, name, Post())

    class AsPort(Part):
        def build(self):
            self.base = Box(5 * mm, 5 * mm, 5 * mm)
            self.port(name, self.base.top)

    for cls in (AsFeature, AsPart, AsPort):
        out = build(cls())
        [d] = [d for d in out.diagnostics if d.level == "error"]
        assert d.code == "reserved-name", (cls, d)
        assert d.message.startswith(f"'{name}' is reserved by aicad (measure reads it as a property"), d.message


def test_a_param_or_plain_attribute_may_take_a_measure_property_name():
    class Knob(Part):
        radius: aicad_Length = 5 * mm

        def build(self):
            self.count = 3
            self.rod = Cylinder(self.radius, 10 * mm)

    assert build(Knob()).ok


def test_a_non_string_expression_is_a_bad_expression(result):
    out = measure(result, 42)
    assert out["error"]["code"] == "bad-expression"


def test_measure_never_raises_for_garbage(result):
    rng = random.Random("aicad-measure-garbage")
    alphabet = "rigplatebsoum.,()[] $'\"1_"
    for _ in range(300):
        expr = "".join(rng.choice(alphabet) for _ in range(rng.randint(0, 30)))
        out = measure(result, expr)
        assert out["expr"] == expr and ("value" in out) != ("error" in out), out


# --- mass from a project.toml density ------------------------------------------------------------------------


def test_mass_uses_the_density_from_project_toml(tmp_path):
    (tmp_path / "project.toml").write_text('[material]\ndensity = "2.7g/cm3"\n')
    profile = load_profile(tmp_path / "project.toml")
    assert profile.density == Quantity(2.7, "density")
    out = build(Rig(), profile)
    assert measure(out, "mass(rig.post)")["value"] == q(POST_VOLUME / 1000 * 2.7, "g")
    # an explicit profile wins over the build's
    assert measure(out, "mass(rig.post)", profile=Profile())["value"] == q(POST_VOLUME / 1000 * 1.24, "g")


# --- exact volumes on freeform bodies (M2b Task 2 follow-up) ------------------------------------------------
#
# OCCT's default-accuracy volume integration is exact on planes, cylinders,
# cones, spheres and tori, but not on a BSpline face: there it can be off by
# 1e-8 (this D shape) to 8e-4 (the ops fuzz's filleted chamfer) of the body.
# A user-facing volume, mass or centre of mass is measured to 1e-10 relative
# on a body with a freeform face; an all-analytic body keeps the fast path.


class FilletedD(Part):
    """A 6deg-widening D-shaft prism with every side edge filleted: its
    fillets on the drafted faces are BSplines."""

    def build(self):
        self.body = Extrude(Sketch.d_shape(60 * mm, 40 * mm), 30 * mm, taper=-6 * deg)
        self.round = Fillet(3 * mm, edges_of=self.body.side)


class RoundedBox(Part):
    """A 30 x 20 x 10 box with every edge rounded r3 (cylinders and
    spheres: all analytic)."""

    def build(self):
        self.base = Box(30 * mm, 20 * mm, 10 * mm)
        self.round = Fillet(3 * mm, edges_of=self.base.side)


class RoundedCorners(Part):
    """A 30 x 20 x 10 box with its four vertical edges rounded r3."""

    def build(self):
        self.base = Box(30 * mm, 20 * mm, 10 * mm)
        for i, (a, b) in enumerate([(self.base.front, self.base.left), (self.base.front, self.base.right),
                                    (self.base.back, self.base.left), (self.base.back, self.base.right)]):
            setattr(self, f"round{i}", Fillet(3 * mm, edges_between=(a, b)))


def _occt_props(shape, eps=None):
    """`(volume, centre)` from OCCT at relative accuracy `eps` (None: its default)."""
    from OCP.BRepGProp import BRepGProp
    from OCP.GProp import GProp_GProps

    props = GProp_GProps()
    if eps is None:
        BRepGProp.VolumeProperties_s(shape, props)
    else:
        BRepGProp.VolumeProperties_s(shape, props, eps)
    c = props.CentreOfMass()
    return props.Mass(), (c.X(), c.Y(), c.Z())


@pytest.fixture(scope="module")
def filleted_d():
    out = build(FilletedD())
    assert out.ok, str(out)
    return out


def _reference(shape):
    """The volume and centre at 1e-14 requested accuracy, checked to have
    converged (it agrees with 1e-13 to 1e-13 of the body)."""
    v14, c14 = _occt_props(shape, 1e-14)
    v13, _ = _occt_props(shape, 1e-13)
    assert abs(v13 - v14) <= 1e-13 * v14
    return v14, c14


# How near two exact sums of `FilletedD` put its centre (mm). Its fillets stand up to 4.5e-7mm off their neighbours, so
# its skin is not quite closed, and the centre depends on the way the sum is taken over it: OCCT's and aicad's are
# 9.2e-9 apart, and aicad's does not move from 10 to 40 points a piece. Neither is the truer one; on closed bodies
# (`test_filleted_boxes_match_their_closed_form`) aicad's is held to the closed form at 1e-9.
CENTRE = 2e-8


def test_a_freeform_part_volume_mass_and_centre_are_exact(filleted_d):
    from OCP.BRepAdaptor import BRepAdaptor_Surface
    from OCP.GeomAbs import GeomAbs_BSplineSurface

    shape = filleted_d.built.body.shape
    assert any(BRepAdaptor_Surface(f).GetType() == GeomAbs_BSplineSurface for f in faces_of(shape))
    exact, centre = _reference(shape)
    default, _ = _occt_props(shape)
    assert abs(default - exact) > 1e-8 * exact  # what `measure` read before: 1.2e-3mm3 off

    for expr in ("filleted_d.volume", "volume(filleted_d)"):
        out = measure(filleted_d, expr)
        assert out["value"]["value"] == pytest.approx(exact, rel=1e-10, abs=0), expr
        assert out["location"] == pytest.approx(list(centre), abs=CENTRE), expr
    for expr in ("filleted_d.mass", "mass(filleted_d)"):
        out = measure(filleted_d, expr)
        assert out["value"]["value"] == pytest.approx(exact / 1000 * 1.24, rel=1e-10, abs=1e-9), expr  # 1e-9: rounding
        assert out["location"] == pytest.approx(list(centre), abs=CENTRE), expr
    assert value(filleted_d, "filleted_d")["volume"]["value"] == pytest.approx(exact, rel=1e-10, abs=0)


def test_the_overlap_of_freeform_bodies_is_exact(filleted_d):
    """`no_interference` and `fits` report overlaps from `unit_common`: on a
    freeform overlap it is exact too."""
    from aicad.kernel.measure import unit_common

    shape = filleted_d.built.body.shape
    exact, centre = _reference(shape)
    overlap, at = unit_common(shape, shape)
    assert overlap == pytest.approx(exact, rel=1e-10, abs=0)
    assert at == pytest.approx(centre, abs=CENTRE)


@pytest.mark.parametrize("part, closed", [
    (RoundedBox, (30 - 6) * (20 - 6) * (10 - 6) + 6 * ((30 - 6) * (20 - 6) + (20 - 6) * (10 - 6) + (30 - 6) * (10 - 6))
     + math.pi * 9 * ((30 - 6) + (20 - 6) + (10 - 6)) + 4 / 3 * math.pi * 27),
    (RoundedCorners, 30 * 20 * 10 - 4 * (9 - math.pi * 9 / 4) * 10),
])
def test_filleted_boxes_match_their_closed_form(part, closed):
    out = build(part())
    assert out.ok, str(out)
    name = out.built.part.path
    assert value(out, f"{name}.volume")["value"] == pytest.approx(closed, rel=1e-12, abs=0)
    assert value(out, f"{name}.mass")["value"] == pytest.approx(closed / 1000 * 1.24, abs=1e-9)  # grams to 1e-9
    assert measure(out, f"{name}.volume")["location"] == pytest.approx([0, 0, 5], abs=1e-9)


class PipeTee(Part):
    """Two crossing pipes of near-equal radius (r20 and r19.5) with two
    cross bores: every face is analytic, but the pipes meet on BSpline
    intersection edges, and OCCT's default volume is off by 1.3e-5 of the
    body there (2.5mm3)."""

    def build(self):
        self.run = Cylinder(20 * mm, 100 * mm).at(0 * mm, 0 * mm, -50 * mm)
        self.branch_at = Datum.frame(at=(-50 * mm, 0 * mm, 0 * mm), normal="+x")
        self.branch = Cylinder(19.5 * mm, 100 * mm).on(self.branch_at)
        self.bore_at = Datum.frame(at=(0 * mm, 50 * mm, 10 * mm), normal="+y")
        self.bore = Extrude(Sketch.circle(7 * mm).on(self.bore_at), 100 * mm, cut=True)
        self.cross_at = Datum.frame(at=(50 * mm, 0 * mm, -3 * mm), normal="+x")
        self.cross = Extrude(Sketch.circle(5 * mm).on(self.cross_at), 100 * mm, cut=True)


def test_an_analytic_body_trimmed_by_bspline_edges_is_exact():
    """Classifying by faces alone put the tee on the default path."""
    from aicad.kernel.faces import is_analytic

    out = build(PipeTee())
    assert out.ok, str(out)
    shape = out.built.body.shape
    exact, centre = _reference(shape)
    default, _ = _occt_props(shape)
    assert abs(default - exact) > 1e-6 * exact  # what `measure` read before: 2.5mm3 off
    for expr in ("pipe_tee.volume", "volume(pipe_tee)"):
        got = measure(out, expr)
        assert got["value"]["value"] == pytest.approx(exact, rel=1e-10, abs=0), expr
        assert got["location"] == pytest.approx(list(centre), abs=1e-9), expr
    for expr in ("pipe_tee.mass", "mass(pipe_tee)"):
        got = measure(out, expr)
        assert got["value"]["value"] == pytest.approx(exact / 1000 * 1.24, rel=1e-10, abs=1e-9), expr
        assert got["location"] == pytest.approx(list(centre), abs=1e-9), expr
    area, _ = _occt_surface(shape, 1e-14)  # off by 1.6e-5 at default accuracy too
    assert value(out, "area(pipe_tee)")["value"] == pytest.approx(area, rel=1e-10, abs=0)
    assert not is_analytic(shape)


@pytest.mark.parametrize("part", [RoundedBox, RoundedCorners, Plate])
def test_analytic_bodies_keep_the_fast_path(part):
    """Analytic faces bounded by lines, circles and ellipses (and the
    degenerate edges at a sphere's poles, which have no curve) are
    integrated exactly at default accuracy: they keep the fast path."""
    from aicad.kernel.faces import is_analytic

    out = build(part())
    assert out.ok, str(out)
    assert is_analytic(out.built.body.shape)


def _occt_surface(shape, eps):
    from OCP.BRepGProp import BRepGProp
    from OCP.GProp import GProp_GProps

    props = GProp_GProps()
    BRepGProp.SurfaceProperties_s(shape, props, eps)
    c = props.CentreOfMass()
    return props.Mass(), [c.X(), c.Y(), c.Z()]


def test_freeform_areas_and_face_centres_are_exact(filleted_d):
    """Areas are off like volumes on a freeform face (by 1e-8 here), and
    are measured to 1e-10 too, as are face centres."""
    from aicad.kernel.measure_expr import _compound

    body = filleted_d.built.body
    whole, _ = _occt_surface(body.shape, 1e-14)
    assert value(filleted_d, "area(filleted_d)")["value"] == pytest.approx(whole, rel=1e-10, abs=0)
    fillets = [k.face for k, tags in body.table.faces.items() if "filleted_d.round.faces" in map(str, tags)]
    area, centre = _occt_surface(_compound(fillets), 1e-14)
    got = value(filleted_d, "filleted_d.round.faces")
    assert got["count"] == len(fillets)
    assert got["area"]["value"] == pytest.approx(area, rel=1e-10, abs=0)
    assert [c["value"] for c in got["center"]] == pytest.approx(centre, abs=1e-9)
    from aicad.kernel.query import query

    listed = query(filleted_d, "filleted_d.round.faces")["faces"]
    assert sum(f["area"]["value"] for f in listed) == pytest.approx(area, rel=1e-10, abs=0)
    exact = [_occt_surface(f, 1e-14) for f in fillets]
    for entry in listed:
        got = (entry["area"]["value"], [c["value"] for c in entry["center"]])
        assert any(got == (pytest.approx(a, abs=1e-9), pytest.approx(c, abs=1e-9)) for a, c in exact), got


@pytest.mark.parametrize("drift", [0.6e-6, 0.9e-6, 1.1e-6])
def test_two_axes_a_hair_apart_are_one_axis(drift):
    """#188: each axis took its sign from its first part over a tolerance, so two axes 1e-6rad apart on either side of
    it read as opposite, and as two axes."""
    from OCP.BRepPrimAPI import BRepPrimAPI_MakeCylinder
    from OCP.gp import gp_Ax2, gp_Dir, gp_Pnt

    from aicad.kernel.measure_expr import _axis

    rods = [BRepPrimAPI_MakeCylinder(gp_Ax2(gp_Pnt(0, 0, 0), gp_Dir(x, y, 0.0)), 5.0, 10.0).Shape()
            for x, y in ((1.5e-6, -1.0), (drift, -1.0), (-drift, 1.0))]
    axis = _axis([f for rod in rods for f in faces_of(rod) if _is_cylinder(f)], "rods")
    assert (axis[0], abs(axis[1]), axis[2]) == pytest.approx((0.0, 1.0, 0.0), abs=1e-5)

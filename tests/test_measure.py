"""`measure(result, expr)` (plan 1d Task 3): expression-based measurement
the AI uses to check dimensions. The parser (`aicad.measure_parse`) is pure
and hand-written; the evaluation (`aicad.kernel.measure_expr`) runs on the
evaluated bodies. User mistakes come back as `{expr, error}`, never raised."""
import math
import random

import pytest

from aicad import Box, Cylinder, Holes, Part, build, mate, mm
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
    assert "diameter" not in top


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
    ("rig.plate.base.top.diameter", "rig.plate.base.top is not cylindrical"),
    ("rig.post.rod.side.normal", "rig.post.rod.side is not planar"),
    ("rig.plate.base.area", "rig.plate.base is a feature; measure one of its faces"),
    ("rig.plate.base.top.volume", "volume is a property of parts"),
    ("rig.diameter", "diameter is a property of faces"),
    ("mass(rig.plate.base.top)", "mass() measures a part"),
    ("volume(rig.plate.base.top)", "volume() measures a part"),
    ("angle(rig.plate.base.top, rig.post.rod.side)", "angle() needs two planar faces or two cylinders"),
    ("angle(rig.plate, rig.post)", "angle() needs two planar faces or two cylinders"),
    ("rig.plate.holes.wall.normal", "is not planar"),
    ("rig.plate.base", "rig.plate.base is a feature"),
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

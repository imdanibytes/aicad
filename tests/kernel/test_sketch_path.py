"""`Sketch.path` swept by `Extrude` (M2b Task 2b; spec §3.4, §5.2): a
rail-like and a wheel-like profile, keyed sides (`side[key]`, fillets,
mirror copies) under turns, on datums and in patterns, cuts and tapers.

Every expected value is computed here, never from `aicad.core.sketch_path`,
`sweeps`, `frames` or `evaluate` helpers (the M2a review, finding 6):
areas by the shoelace formula plus circular segments (`r^2/2 (t - sin t)`)
and line-line fillet corners (`r^2 (tan(a/2) - a/2)`), normals and arc
centres by vector arithmetic written in the test."""
import math

import pytest
from OCP.BRepAdaptor import BRepAdaptor_Surface
from OCP.GeomAbs import GeomAbs_Cylinder

from aicad import Box, Datum, Extrude, Part, Sketch, deg, grid, mm, polar
from aicad.kernel import evaluate as evaluate_module
from aicad.kernel.evaluate import evaluate
from aicad.kernel.faces import area, faces_of, is_planar, is_valid, plane_normal, volume
from aicad.kernel.tagged import KernelOpError
from tests.kernel.invariants import assert_all_faces_tagged


def P(u, v):
    return (u * mm, v * mm)


# --- independent oracles --------------------------------------------------------------------------


def shoelace(points):
    return sum(a[0] * b[1] - b[0] * a[1] for a, b in zip(points, points[1:] + points[:1])) / 2


def circular_segment(r, sweep):
    """The area between an arc of radius r turning `sweep` radians and its chord."""
    return r * r / 2 * (sweep - math.sin(sweep))


def minor_sweep(chord, r):
    return 2 * math.asin(chord / (2 * r))


def fillet_corner(r, turn):
    """The area between two lines meeting at a corner that turns `turn`
    radians and a fillet of radius r tangent to both."""
    return r * r * (math.tan(turn / 2) - turn / 2)


def turn_between(d1, d2):
    return math.acos((d1[0] * d2[0] + d1[1] * d2[1]) / (math.hypot(*d1) * math.hypot(*d2)))


def outward(a, b):
    """The outward normal of a counterclockwise outline's edge a -> b."""
    dx, dy = b[0] - a[0], b[1] - a[1]
    n = math.hypot(dx, dy)
    return (dy / n, -dx / n)


def close(a, b, tol=1e-6):
    assert a == pytest.approx(b, abs=tol), (a, b)


def one(built, ref):
    return built.faces(ref).one().face


def cylinder(face):
    """(radius, axis point (x, y, z), axis direction) of a cylindrical face."""
    s = BRepAdaptor_Surface(face)
    assert s.GetType() == GeomAbs_Cylinder
    c = s.Cylinder()
    loc, d = c.Location(), c.Axis().Direction()
    return c.Radius(), (loc.X(), loc.Y(), loc.Z()), (d.X(), d.Y(), d.Z())


def axis_passes_through(face, point, direction, tol=1e-6):
    """The cylinder's axis is the line through `point` along `direction`."""
    _, loc, d = cylinder(face)
    assert abs(abs(sum(x * y for x, y in zip(d, direction))) - 1) < tol
    rel = [loc[i] - point[i] for i in range(3)]
    along = sum(x * y for x, y in zip(rel, direction))
    off = [rel[i] - along * direction[i] for i in range(3)]
    assert math.hypot(*off) < tol, (loc, point)


# --- a rail-like profile: a half mirrored across the v axis ---------------------------------------


def rail_sketch():
    return (Sketch.path(start=P(0, 0))
            .line_to(P(20, 0), key="foot")
            .line_to(P(20, 2))
            .arc_to(P(12, 8), radius=13 * mm, ccw=False, key="web_fillet")
            .line_to(P(5, 12))
            .fillet(1 * mm)
            .line_to(P(5, 30), key="web")
            .tangent_arc_to(P(9, 34), key="head_fillet")
            .line_to(P(12, 34), key="head_underside")
            .line_to(P(12, 40), key="head_side")
            .arc_to(P(0, 44), radius=20 * mm, key="crown")
            .mirror("v"))


RAIL_DEPTH = 50.0


def rail_area():
    """Twice the half: its corners by the shoelace formula (closed along
    the axis), less the concave web fillet arc (r 13 on a 10mm chord) and
    head fillet (a quarter turn of r 4 about (9, 30)), plus the convex
    crown (r 20 on a sqrt(160) chord), plus the concave 1mm fillet at
    (5, 12), which fills its corner."""
    half = shoelace([(0, 0), (20, 0), (20, 2), (12, 8), (5, 12), (5, 30), (9, 34), (12, 34), (12, 40), (0, 44)])
    half -= circular_segment(13, minor_sweep(10, 13))
    half -= circular_segment(4, math.pi / 2)
    half += circular_segment(20, minor_sweep(math.sqrt(160), 20))
    half += fillet_corner(1, turn_between((-7, 4), (0, 18)))
    return 2 * half


class Rail(Part):
    def build(self):
        self.rail = Extrude(rail_sketch(), RAIL_DEPTH * mm)


def test_a_rail_profile_extrudes_to_the_oracle_volume():
    p = Rail()
    built = evaluate(p)
    assert is_valid(built.body.shape)
    assert volume(built.body.shape) == pytest.approx(rail_area() * RAIL_DEPTH, rel=1e-9)
    assert_all_faces_tagged(built.body)
    # 10 half segments (one a fillet), mirrored: 20, less the foot and crown merged with their images
    # (square to the mirror line, centred on it), and the two ends
    assert len(faces_of(built.body.shape)) == 20
    assert "mirror[foot]" not in p.rail.sketch.keys and "mirror[crown]" not in p.rail.sketch.keys


def test_the_rails_web_fillet_is_one_cylindrical_face_of_its_radius():
    p = Rail()
    built = evaluate(p)
    for key, centre in (("web_fillet", (23.2, 14.6)), ("mirror[web_fillet]", (-23.2, 14.6))):
        face = one(built, p.rail.side[key])
        radius, _, _ = cylinder(face)
        assert radius == pytest.approx(13.0, abs=1e-9)
        # the centre: the chord's midpoint (16, 5) moved 12mm to the right of travel (-8, 6)/10, (0.6, 0.8)
        axis_passes_through(face, (*centre, 0.0), (0, 0, 1))


def test_every_rail_key_names_its_own_face():
    p = Rail()
    built = evaluate(p)
    close(plane_normal(one(built, p.rail.side["foot"])), (0, -1, 0))
    half = [(1, (20, 0), (20, 2)), ("web", (5, 12), (5, 30)),
            ("head_underside", (9, 34), (12, 34)), ("head_side", (12, 34), (12, 40))]
    for key, a, b in half:
        close(plane_normal(one(built, p.rail.side[key])), (*outward(a, b), 0.0))
        # its mirror image runs from b' to a' (reflected), still counterclockwise
        ma, mb = (-b[0], b[1]), (-a[0], a[1])
        close(plane_normal(one(built, p.rail.side[f"mirror[{key}]"])), (*outward(ma, mb), 0.0))
    axis_passes_through(one(built, p.rail.side["crown"]), (0, 24, 0), (0, 0, 1))
    for key, r, centre in (("head_fillet", 4, (9, 30)), ("fillet[0]", 1, None)):
        for k, c in ((key, centre), (f"mirror[{key}]", None if centre is None else (-centre[0], centre[1]))):
            face = one(built, p.rail.side[k])
            assert cylinder(face)[0] == pytest.approx(r, abs=1e-9)
            if c is not None:
                axis_passes_through(face, (*c, 0.0), (0, 0, 1))
    # the unnamed segments by index: 1 is the foot's edge, 3 the foot's top
    assert is_planar(one(built, p.rail.side[3]))
    close(plane_normal(one(built, p.rail.side[3])), (*outward((12, 8), (5, 12)), 0.0))


CROWN_SWEEP = 2 * (math.pi / 2 - math.atan2(16, 12))  # (12, 40) and (-12, 40) about (0, 24), through (0, 44)


class LuggedRail(Part):
    """The rail with a lug fused onto its end: the fuse runs the kernel's
    face merging (`ShapeUpgrade_UnifySameDomain`) over the whole body."""

    def build(self):
        self.rail = Extrude(rail_sketch(), RAIL_DEPTH * mm)
        self.lug = Extrude(Sketch.rect(4 * mm, 4 * mm).at(0 * mm, 20 * mm, RAIL_DEPTH * mm), 5 * mm)


@pytest.mark.parametrize("case", [Rail, LuggedRail], ids=["alone", "after-a-fuse"])
def test_the_rails_foot_and_crown_are_each_one_face_across_the_mirror_line(case):
    p = case()
    built = evaluate(p)
    foot = built.faces(p.rail.side["foot"])
    assert len(foot) == 1
    assert area(foot.one().face) == pytest.approx(40 * RAIL_DEPTH, rel=1e-9)  # the full width, -20 to 20
    crown = built.faces(p.rail.side["crown"])
    assert len(crown) == 1
    assert cylinder(crown.one().face)[0] == pytest.approx(20)
    assert area(crown.one().face) == pytest.approx(20 * CROWN_SWEEP * RAIL_DEPTH, rel=1e-9)
    # every other key still names one face of its own
    for key in p.rail.sketch.keys:
        assert len(built.faces(p.rail.side[key])) == 1, key


def test_the_rails_ends_are_the_profile():
    p = Rail()
    built = evaluate(p)
    close(plane_normal(one(built, p.rail.end)), (0, 0, 1))
    close(plane_normal(one(built, p.rail.start)), (0, 0, -1))


# --- a wheel-like half profile: tread, flange, back; revolved in Task 3, extruded here -------------------


def wheel_sketch():
    """u across the wheel (back face at u = 0), v the radius: a bore, the
    front face, a coned tread (1 in 20), a root fillet, the flange face and
    its rounded tip, then down the back face to the start."""
    return (Sketch.path(start=P(0, 10))
            .line_to(P(14, 10), key="bore")
            .line_to(P(14, 52), key="front")
            .line_to(P(4, 52.5), key="tread")
            .fillet(1.5 * mm, key="root")
            .line_to(P(2.5, 56), key="flange_face")
            .arc_to(P(0, 55.5), radius=1.5 * mm, key="flange_tip")
            .line_to(P(0, 10), key="back")
            .close())


def wheel_area():
    pts = [(0, 10), (14, 10), (14, 52), (4, 52.5), (2.5, 56), (0, 55.5)]
    tip_chord = math.hypot(2.5, 0.5)
    return (shoelace(pts) + circular_segment(1.5, minor_sweep(tip_chord, 1.5))
            + fillet_corner(1.5, turn_between((-10, 0.5), (-1.5, 3.5))))


def test_a_wheel_half_profile_extrudes_to_the_oracle_volume():
    class Wheel(Part):
        def build(self):
            self.wheel = Extrude(wheel_sketch(), 10 * mm)

    p = Wheel()
    built = evaluate(p)
    assert volume(built.body.shape) == pytest.approx(wheel_area() * 10, rel=1e-9)
    assert_all_faces_tagged(built.body)
    assert p.wheel.sketch.keys == ("bore", "front", "tread", "root", "flange_face", "flange_tip", "back")
    assert cylinder(one(built, p.wheel.side["root"]))[0] == pytest.approx(1.5)
    assert cylinder(one(built, p.wheel.side["flange_tip"]))[0] == pytest.approx(1.5)
    close(plane_normal(one(built, p.wheel.side["tread"])), (*outward((14, 52), (4, 52.5)), 0.0))


# --- keyed sides under turns and on datums ---------------------------------------------------------


def wedge():
    """A right triangle with a convex arc hypotenuse: keys foot, riser, arc."""
    return (Sketch.path().line_to(P(20, 0), key="foot").line_to(P(20, 10), key="riser")
            .arc_to(P(0, 0), radius=15 * mm, key="arc"))


def wedge_arc_centre():
    """The ccw arc from (20, 10) to (0, 0) of radius 15: the centre left of
    travel (-20, -10), i.e. toward (10, -20)/|.|, from the chord's middle."""
    chord = math.hypot(20, 10)
    h = math.sqrt(15 ** 2 - (chord / 2) ** 2)
    left = (10 / chord, -20 / chord)
    return (10 + h * left[0], 5 + h * left[1])


def wedge_area():
    chord = math.hypot(20, 10)
    return shoelace([(0, 0), (20, 0), (20, 10)]) + circular_segment(15, minor_sweep(chord, 15))


def test_keyed_path_sides_turn_with_their_placement():
    class Turned(Part):
        def build(self):
            self.w = Extrude(wedge().close().at(5 * mm, 3 * mm, turn=30 * deg), 4 * mm)

    p = Turned()
    built = evaluate(p)
    c, s = math.cos(math.radians(30)), math.sin(math.radians(30))

    def rot(v):
        return (c * v[0] - s * v[1], s * v[0] + c * v[1])

    close(plane_normal(one(built, p.w.side["foot"])), (*rot((0, -1)), 0.0))
    close(plane_normal(one(built, p.w.side["riser"])), (*rot((1, 0)), 0.0))
    centre = rot(wedge_arc_centre())
    axis_passes_through(one(built, p.w.side["arc"]), (5 + centre[0], 3 + centre[1], 0), (0, 0, 1))
    assert volume(built.body.shape) == pytest.approx(wedge_area() * 4, rel=1e-9)


def test_keyed_path_sides_on_a_tilted_datum():
    """On `Datum.frame(normal="+x")`: n = +x, v = +z, u = v x n = +y, so a
    sketch point (a, b) lands at (0, a, b) and an in-plane normal (p, q) at
    (0, p, q)."""
    class Tilted(Part):
        def build(self):
            self.f = Datum.frame(normal="+x")
            self.w = Extrude(wedge().close().on(self.f), 4 * mm)

    p = Tilted()
    built = evaluate(p)
    close(plane_normal(one(built, p.w.side["foot"])), (0, 0, -1))
    close(plane_normal(one(built, p.w.side["riser"])), (0, 1, 0))
    cu, cv = wedge_arc_centre()
    axis_passes_through(one(built, p.w.side["arc"]), (0, cu, cv), (1, 0, 0))
    close(plane_normal(one(built, p.w.end)), (1, 0, 0))
    assert volume(built.body.shape) == pytest.approx(wedge_area() * 4, rel=1e-9)


# --- patterns --------------------------------------------------------------------------------------


class Ribs(Part):
    def build(self):
        self.base = Box(120 * mm, 120 * mm, 5 * mm)
        self.ribs = Extrude(wedge().close().on(self.base.top).at_each(polar(3, 30 * mm)), 4 * mm)


@pytest.mark.parametrize("batch", [True, False], ids=["batched", "single"])
def test_a_polar_pattern_of_a_path_turns_each_instances_keys(batch, monkeypatch):
    monkeypatch.setattr(evaluate_module, "BATCH_PATTERNS", batch)
    p = Ribs()
    built = evaluate(p)
    assert volume(built.body.shape) == pytest.approx(120 * 120 * 5 + 3 * wedge_area() * 4, rel=1e-9)
    assert_all_faces_tagged(built.body)
    for i in range(3):
        a = math.radians(120 * i)
        c, s = math.cos(a), math.sin(a)
        # instance i sits 30mm out along 120deg * i, turned by it; its foot's outward normal is -v turned
        close(plane_normal(one(built, p.ribs[i].side["foot"])), (s, -c, 0.0))
        cu, cv = wedge_arc_centre()
        centre = (30 * c + c * cu - s * cv, 30 * s + s * cu + c * cv)
        axis_passes_through(one(built, p.ribs[i].side["arc"]), (*centre, 5.0), (0, 0, 1))


def test_a_grid_pattern_of_path_pockets_keys_each_wall():
    class Pockets(Part):
        def build(self):
            self.base = Box(120 * mm, 60 * mm, 10 * mm)
            sketch = wedge().close().on(self.base.top, offset=(-10 * mm, -5 * mm))
            self.pockets = Extrude(sketch.at_each(grid(3, 1, 35 * mm, 0 * mm)), 3 * mm, cut=True)

    p = Pockets()
    built = evaluate(p)
    assert volume(built.body.shape) == pytest.approx(120 * 60 * 10 - 3 * wedge_area() * 3, rel=1e-9)
    for i in range(3):
        # a pocket's wall faces into the pocket: the outline's inward normal
        close(plane_normal(one(built, p.pockets[i].side["foot"])), (0, 1, 0))
        close(plane_normal(one(built, p.pockets[i].side["riser"])), (-1, 0, 0))
        assert cylinder(one(built, p.pockets[i].side["arc"]))[0] == pytest.approx(15)


# --- tapers: the mitred-offset closing rule ----------------------------------------------------------


def rounded_rect(du, dv, r):
    """A du x dv rectangle from (0, 0), every corner filleted r."""
    return (Sketch.path().line_to(P(du, 0)).fillet(r * mm).line_to(P(du, dv)).fillet(r * mm)
            .line_to(P(0, dv)).fillet(r * mm).line_to(P(0, 0)).fillet(r * mm).close())


def test_a_tapered_rounded_path_has_the_steiner_volume():
    """Each side moves in z tan(taper); while that is under the fillet
    radius the section is a rounded rectangle of area A - P d + pi d^2."""
    class Post(Part):
        def build(self):
            self.post = Extrude(rounded_rect(20, 10, 2), 10 * mm, taper=5 * deg)

    built = evaluate(Post())
    t, h = math.tan(math.radians(5)), 10
    a0 = 20 * 10 - (4 - math.pi) * 2 * 2
    p0 = 2 * (20 - 4) + 2 * (10 - 4) + 2 * math.pi * 2
    expected = a0 * h - p0 * t * h ** 2 / 2 + math.pi * t * t * h ** 3 / 3
    assert volume(built.body.shape) == pytest.approx(expected, rel=1e-7)
    assert_all_faces_tagged(built.body)


def test_a_tapered_path_closes_where_its_fillets_vanish():
    """The mitred offset's first event: the 2mm fillets shrink to points
    2mm in, so a 20deg taper closes the section 2/tan(20deg) from its start."""
    class Post(Part):
        def build(self):
            self.post = Extrude(rounded_rect(20, 10, 2), 10 * mm, taper=20 * deg)

    with pytest.raises(KernelOpError) as exc:
        evaluate(Post())
    assert exc.value.code == "feature-failed"
    closes = 2 / math.tan(math.radians(20))
    assert exc.value.cause == f"taper 20deg: the 2mm fillet at fillet[0] closes at {closes:.4g}mm from its start; " \
                              "depth is 10mm"


def test_a_tapered_path_names_its_smallest_fillet_by_key():
    class Post(Part):
        def build(self):
            self.post = Extrude(
                Sketch.path().line_to(P(30, 0)).fillet(3 * mm, key="toe").line_to(P(30, 20)).fillet(5 * mm)
                .line_to(P(0, 20)).close(), 100 * mm, taper=2 * deg)

    with pytest.raises(KernelOpError) as exc:
        evaluate(Post())
    closes = 3 / math.tan(math.radians(2))
    assert exc.value.cause == f"taper 2deg: the 3mm fillet at toe closes at {closes:.4g}mm from its start; " \
                              "depth is 100mm"


def test_a_tapered_path_names_a_convex_arc_that_closes_it():
    class Post(Part):
        def build(self):
            self.post = Extrude(
                Sketch.path().line_to(P(27, 0)).arc_to(P(30, 3), radius=3 * mm, key="bump")
                .line_to(P(30, 20)).line_to(P(0, 20)).close(), 100 * mm, taper=2 * deg)

    with pytest.raises(KernelOpError) as exc:
        evaluate(Post())
    closes = 3 / math.tan(math.radians(2))
    assert exc.value.cause == f"taper 2deg: the 3mm arc bump closes at {closes:.4g}mm from its start; " \
                              "depth is 100mm"


def test_a_tapered_sharp_path_closes_at_its_inradius():
    """A 20 x 10 rectangle drawn as a path, no fillets: the offset vanishes at 5mm."""
    class Post(Part):
        def build(self):
            self.post = Extrude(Sketch.path().line_to(P(20, 0)).line_to(P(20, 10)).line_to(P(0, 10)).close(),
                                20 * mm, taper=20 * deg)

    with pytest.raises(KernelOpError) as exc:
        evaluate(Post())
    closes = 5 / math.tan(math.radians(20))
    assert exc.value.cause.startswith(f"taper 20deg closes a 10mm section {closes:.4g}mm from its start")


def test_a_tapered_path_pocket_keys_its_walls():
    class Block(Part):
        def build(self):
            self.base = Box(80 * mm, 80 * mm, 20 * mm)
            self.pocket = Extrude(rounded_rect(30, 20, 3).on(self.base.top, offset=(-15 * mm, -10 * mm)), 5 * mm,
                                  taper=5 * deg, cut=True)

    p = Block()
    built = evaluate(p)
    t, h = math.tan(math.radians(5)), 5
    a0 = 30 * 20 - (4 - math.pi) * 9
    p0 = 2 * (30 - 6) + 2 * (20 - 6) + 2 * math.pi * 3
    pocket = a0 * h - p0 * t * h ** 2 / 2 + math.pi * t * t * h ** 3 / 3
    assert volume(built.body.shape) == pytest.approx(80 * 80 * 20 - pocket, rel=1e-7)
    s5, c5 = math.sin(math.radians(5)), math.cos(math.radians(5))
    # the wall of segment 0 (the -v side) faces into the pocket (+v), leaning up toward the opening
    close(plane_normal(one(built, p.pocket.side[0])), (0, c5, s5))
    assert len(built.faces(p.pocket.side["fillet[2]"])) == 1


def test_a_rails_keyed_tags_survive_the_cache_round_trip():
    from aicad.kernel.serialize import dump_tagged, graph_paths, load_tagged

    p = Rail()
    body = evaluate(p).body
    path_of, node_of = graph_paths(p)
    loaded = load_tagged(dump_tagged(body, path_of), node_of)
    assert loaded.table.all_tags() == body.table.all_tags()
    keys = {t.key for t in body.table.all_tags() if t.role == "side"}
    assert {"mirror[web_fillet]", "fillet[0]", "mirror[fillet[0]]", 1, "mirror[1]"} <= keys


def test_rail_keys_on_a_tilted_and_turned_datum():
    """On `Datum.frame(at=(5, -3, 2), normal=(1, 1, 1), turn=20deg)`: n the
    unit (1, 1, 1); v the part's +z projected onto the plane, u = v x n;
    both turned 20deg about n. A sketch point (a, b) lands at at + a u' + b v'."""
    class Tilted(Part):
        def build(self):
            self.f = Datum.frame(at=(5 * mm, -3 * mm, 2 * mm), normal=(1, 1, 1), turn=20 * deg)
            self.rail = Extrude(rail_sketch().on(self.f), RAIL_DEPTH * mm)

    def unit(v):
        size = math.sqrt(sum(x * x for x in v))
        return tuple(x / size for x in v)

    n = unit((1, 1, 1))
    zn = sum(a * b for a, b in zip((0, 0, 1), n))
    v = unit(tuple(z - zn * k for z, k in zip((0, 0, 1), n)))
    u = (v[1] * n[2] - v[2] * n[1], v[2] * n[0] - v[0] * n[2], v[0] * n[1] - v[1] * n[0])
    c, s = math.cos(math.radians(20)), math.sin(math.radians(20))
    u2 = tuple(c * a + s * b for a, b in zip(u, v))
    v2 = tuple(-s * a + c * b for a, b in zip(u, v))

    def point(p):
        return tuple(o + p[0] * a + p[1] * b for o, a, b in zip((5, -3, 2), u2, v2))

    def normal(q):
        return tuple(q[0] * a + q[1] * b for a, b in zip(u2, v2))

    p = Tilted()
    built = evaluate(p)
    assert volume(built.body.shape) == pytest.approx(rail_area() * RAIL_DEPTH, rel=1e-9)
    close(plane_normal(one(built, p.rail.end)), n)
    close(plane_normal(one(built, p.rail.side["foot"])), normal((0, -1)))
    for key, a, b in [(1, (20, 0), (20, 2)), ("web", (5, 12), (5, 30)), ("head_underside", (9, 34), (12, 34)),
                      ("head_side", (12, 34), (12, 40))]:
        close(plane_normal(one(built, p.rail.side[key])), normal(outward(a, b)))
        close(plane_normal(one(built, p.rail.side[f"mirror[{key}]"])),
              normal(outward((-b[0], b[1]), (-a[0], a[1]))))
    for key, radius, centre in [("web_fillet", 13, (23.2, 14.6)), ("mirror[web_fillet]", 13, (-23.2, 14.6)),
                                ("head_fillet", 4, (9, 30)), ("mirror[head_fillet]", 4, (-9, 30)),
                                ("crown", 20, (0, 24))]:
        face = one(built, p.rail.side[key])
        assert cylinder(face)[0] == pytest.approx(radius, abs=1e-9)
        axis_passes_through(face, point(centre), n)


def test_a_segment_the_kernel_cannot_make_is_named_by_its_model_path(monkeypatch):
    from aicad.kernel import sketch as kernel_sketch

    class NotDone:
        def __init__(self, *points):
            pass

        def IsDone(self):
            return False

    monkeypatch.setattr(kernel_sketch, "GC_MakeArcOfCircle", NotDone)

    class Wedge(Part):
        def build(self):
            self.w = Extrude(wedge().close(), 4 * mm)

    with pytest.raises(KernelOpError) as exc:
        evaluate(Wedge())
    assert exc.value.code == "feature-failed"
    assert exc.value.path == "wedge.w"
    assert exc.value.message == "wedge.w.side[arc]: the kernel could not make this path segment's arc edge"

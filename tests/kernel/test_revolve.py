"""`Revolve` through the DSL (M2b Task 3, spec §3.4, the §8.8 row): the
Task 1 numbers, rings and knobs from an axis line moved with `offset=`,
partial revolves and their cap frames, turns and tilted frames, cuts,
patterns whose instances each turn about their own axis, selectors, the
wheel half profile, the M0 scenarios and a dimension sweep.

Every expected value is computed here, never from `sweeps`, `frames`,
`evaluate` or `faceops` helpers (the M2a review, finding 6): volumes by
Pappus from the profile's own area and centroid (Green's theorem, written
here), axes, normals and cap frames by vector arithmetic (Rodrigues'
rotation) written in the test."""
import dataclasses
import math
import random

import pytest
from OCP.BRepAdaptor import BRepAdaptor_Surface
from OCP.GeomAbs import GeomAbs_Cone, GeomAbs_Cylinder, GeomAbs_Plane, GeomAbs_Torus

from aicad import Box, Datum, Extrude, Part, Pose, Revolve, Sketch, deg, mm
from aicad.kernel import evaluate as evaluate_module
from aicad.kernel.evaluate import evaluate
from aicad.kernel.faces import bounds, centroid, is_valid, plane_normal, solids_of, vertices_of, volume
from aicad.kernel.fingerprint import describe
from aicad.kernel.tagged import KernelOpError
from aicad.refs.faceset import SelectorError, UnknownReferenceError
from aicad.kernel.tagged import TaggedShape
from aicad.refs.tags import Tag, TagTable
from tests.kernel.invariants import assert_all_faces_tagged

X, Y, Z = (1.0, 0.0, 0.0), (0.0, 1.0, 0.0), (0.0, 0.0, 1.0)


# --- vector arithmetic and oracles, written here ----------------------------------------------------


def add(*vs):
    return tuple(sum(c) for c in zip(*vs))


def sub(a, b):
    return tuple(x - y for x, y in zip(a, b))


def scale(k, a):
    return tuple(k * c for c in a)


def dot(a, b):
    return sum(x * y for x, y in zip(a, b))


def cross(a, b):
    return (a[1] * b[2] - a[2] * b[1], a[2] * b[0] - a[0] * b[2], a[0] * b[1] - a[1] * b[0])


def neg(a):
    return tuple(-c for c in a)


def unit(a):
    n = math.sqrt(dot(a, a))
    return tuple(c / n for c in a)


def rodrigues(p, axis_point, axis_dir, deg_):
    """`p` turned `deg_` degrees right-handed about the line through
    `axis_point` along the unit `axis_dir`."""
    a = math.radians(deg_)
    r = sub(p, axis_point)
    k = axis_dir
    turned = add(scale(math.cos(a), r), scale(math.sin(a), cross(k, r)), scale(dot(k, r) * (1 - math.cos(a)), k))
    return add(axis_point, turned)


def pappus(points, angle, axis="v", offset=0.0):
    """The volume a polygon (u, v) sweeps turning `angle` degrees about the
    line along `axis` at `offset` across: area times the centroid's
    distance from the line times the angle (the shoelace, written here)."""
    a = m = 0.0
    k = 0 if axis == "v" else 1  # the coordinate measured across the line
    for p, q in zip(points, points[1:] + points[:1]):
        c = p[0] * q[1] - q[0] * p[1]
        a += c / 2
        m += (p[k] + q[k]) * c / 6
    return abs(m / a - offset) * abs(a) * math.radians(angle)


def close(a, b, tol=1e-6):
    assert a == pytest.approx(b, abs=tol), (a, b)


def one(built, ref):
    return built.faces(ref).one().face


def kind(face) -> str:
    return {GeomAbs_Plane: "plane", GeomAbs_Cylinder: "cylinder", GeomAbs_Cone: "cone", GeomAbs_Torus: "torus"}.get(
        BRepAdaptor_Surface(face).GetType(), "other")


def cylinder(face):
    """(radius, axis point, axis direction) of a cylindrical face."""
    s = BRepAdaptor_Surface(face)
    assert s.GetType() == GeomAbs_Cylinder
    c = s.Cylinder()
    loc, d = c.Location(), c.Axis().Direction()
    return c.Radius(), (loc.X(), loc.Y(), loc.Z()), (d.X(), d.Y(), d.Z())


def on_line(point, line_point, direction, tol=1e-6):
    rel = sub(point, line_point)
    off = sub(rel, scale(dot(rel, direction), direction))
    return math.sqrt(dot(off, off)) < tol


def assert_cylinder(face, radius, axis_point, axis_dir):
    r, loc, d = cylinder(face)
    assert r == pytest.approx(radius, abs=1e-7)
    assert abs(abs(dot(d, axis_dir)) - 1) < 1e-9
    assert on_line(loc, axis_point, axis_dir)


def assert_plane(face, normal, point):
    close(plane_normal(face), normal, 1e-9)
    assert dot(sub(centroid(face), point), normal) == pytest.approx(0, abs=1e-6)


def assert_frame(frame, origin, u, v, n):
    close(frame.origin, origin)
    close(frame.u, u, 1e-9)
    close(frame.v, v, 1e-9)
    close(frame.n, n, 1e-9)


def P(u, v):
    return (u * mm, v * mm)


SQUARE = [(0, 0), (10, 0), (10, 20), (0, 20)]  # a 10 x 20 rect on the v axis


def part(make):
    """A part whose `body` is `make(self)`, with the datum frame `axial`
    (n -y, u +x, v +z) recorded first."""

    class Axial(Part):
        def build(self):
            self.axial = Datum.frame(normal="-y")
            self.body = make(self)

    return Axial()


def square_on(p, **kwargs):
    return Sketch.polygon(points=[P(*q) for q in SQUARE]).on(p.axial, **kwargs)


# --- the Task 1 numbers through the DSL ------------------------------------------------------------


def test_a_full_revolve_of_a_rect_on_its_axis_is_a_cylinder():
    p = part(lambda s: Revolve(square_on(s)))
    built = evaluate(p)
    body = built.body
    assert is_valid(body.shape)
    assert_all_faces_tagged(body)
    assert volume(body.shape) == pytest.approx(math.pi * 10 ** 2 * 20, rel=1e-9)
    assert volume(body.shape) == pytest.approx(6283.185, abs=1e-3)
    assert_plane(one(built, p.body.side[0]), neg(Z), (0, 0, 0))
    assert_plane(one(built, p.body.side[2]), Z, (0, 0, 20))
    assert_cylinder(one(built, p.body.side[1]), 10, (0, 0, 0), Z)
    assert len(built.faces(p.body.side[3])) == 0
    assert built.why_no_face(p.body.side[3]) == "never produced (edge 3 lies on the revolve axis, so it makes no face)"
    assert len(built.faces(p.body.side)) == 3


def test_the_revolve_node_in_the_tree_lists_its_roles():
    from aicad.tree import part_tree

    p = part(lambda s: Revolve(square_on(s)))
    node = next(n for n in part_tree(p.record())["features"] if n["name"] == "body")
    assert node["type"] == "Revolve" and node["roles"] == ["side[0]", "side[1]", "side[2]", "side[3]"]


# --- a ring from an off-axis rect ------------------------------------------------------------------


def test_an_off_axis_rect_revolves_into_a_ring():
    p = part(lambda s: Revolve(Sketch.rect(6 * mm, 10 * mm).on(s.axial), axis="v", offset=-12 * mm))
    built = evaluate(p)
    body = built.body
    assert is_valid(body.shape) and len(solids_of(body.shape)) == 1
    assert_all_faces_tagged(body)
    r_in, r_out, h = 12 - 3, 12 + 3, 10
    assert volume(body.shape) == pytest.approx(math.pi * (r_out ** 2 - r_in ** 2) * h, rel=1e-9)
    assert volume(body.shape) == pytest.approx(4523.893, abs=1e-3)
    close(bounds(body.shape), (-27, -15, -5, 3, 15, 5), 1e-6)
    axis_point = (-12, 0, 0)  # the origin shifted -12 along u (+x)
    assert_cylinder(one(built, p.body.side["+u"]), r_out, axis_point, Z)
    assert_cylinder(one(built, p.body.side["-u"]), r_in, axis_point, Z)
    assert_plane(one(built, p.body.side["+v"]), Z, (0, 0, 5))
    assert_plane(one(built, p.body.side["-v"]), neg(Z), (0, 0, -5))


def test_a_ring_about_u_moved_across_by_offset():
    """axis "u", offset 12: the line along u (+x) through v = 12 (z = 12);
    the 6 x 4 rect's v runs -2..2, so 10..14 from the line."""
    p = part(lambda s: Revolve(Sketch.rect(6 * mm, 4 * mm).on(s.axial), axis="u", offset=12 * mm))
    built = evaluate(p)
    assert volume(built.body.shape) == pytest.approx(pappus([(-3, -2), (3, -2), (3, 2), (-3, 2)], 360, "u", 12),
                                                     rel=1e-9)
    assert_cylinder(one(built, p.body.side["-v"]), 14, (0, 0, 12), X)
    assert_cylinder(one(built, p.body.side["+v"]), 10, (0, 0, 12), X)


# --- a knob from a placed rect ---------------------------------------------------------------------


def test_a_knob_from_a_placed_rect_and_an_offset_axis():
    p = part(lambda s: Revolve(Sketch.rect(15 * mm, 16 * mm).on(s.axial, offset=(7.5 * mm, 8 * mm)),
                               offset=-7.5 * mm))
    built = evaluate(p)
    body = built.body
    assert volume(body.shape) == pytest.approx(math.pi * 15 ** 2 * 16, rel=1e-9)
    assert volume(body.shape) == pytest.approx(11309.734, abs=1e-3)
    close(bounds(body.shape), (-15, -15, 0, 15, 15, 16), 1e-6)
    assert_cylinder(one(built, p.body.side["+u"]), 15, (0, 0, 0), Z)
    assert len(built.faces(p.body.side["-u"])) == 0
    assert built.why_no_face(p.body.side["-u"]) == (
        "never produced (edge -u lies on the revolve axis, so it makes no face)")
    assert_plane(one(built, p.body.side["+v"]), Z, (0, 0, 16))
    assert built.selected(p.body.face("+z")).tag == p.body.side["+v"].tag


# --- partial revolves ------------------------------------------------------------------------------


def test_a_quarter_revolve_has_start_and_end_by_the_cap_frame_rule():
    p = part(lambda s: Revolve(square_on(s), angle=90 * deg))
    built = evaluate(p)
    body = built.body
    assert volume(body.shape) == pytest.approx(math.pi * 100 * 20 / 4, rel=1e-9)
    assert volume(body.shape) == pytest.approx(1570.796, abs=1e-3)
    assert_all_faces_tagged(body)
    # the sweep carries +x toward +y (right-handed about +z), so the solid lies at y > 0: the start (the sketch
    # plane y = 0, n -y) has the solid on its -n side and keeps the sketch frame
    start = built.frame_of(p.body.start)
    assert_frame(start, (0, 0, 0), X, Z, neg(Y))
    # the end's section is the sketch frame turned 90deg about +z: n -y -> +x, u +x -> +y; the solid lies on
    # its +n side (x > 0), so its frame is that one flipped: n -x, u -y, v +z
    turned_n = rodrigues(neg(Y), (0, 0, 0), Z, 90)
    turned_u = rodrigues(X, (0, 0, 0), Z, 90)
    assert_frame(built.frame_of(p.body.end), (0, 0, 0), neg(turned_u), Z, neg(turned_n))
    assert_frame(built.frame_of(p.body.end), (0, 0, 0), neg(Y), Z, neg(X))
    assert_plane(one(built, p.body.start), neg(Y), (0, 0, 0))
    assert_plane(one(built, p.body.end), neg(X), (0, 0, 0))
    assert p.body.role_names() == ["start", "end", "side[0]", "side[1]", "side[2]", "side[3]"]


@pytest.mark.parametrize("angle", [30, 90, 135, 180, 270, 359])
@pytest.mark.parametrize("side", ["+u", "-u"])
def test_partial_revolves_on_either_side_of_the_axis(angle, side):
    """A 4 x 6 rect 5..9 from the axis on the +u side (offset -7) or the
    -u side (offset 7): Pappus, and each cap's frame by the rule, its side
    of the solid from the profile's own centroid turned a little (the
    solid lies where the section sweeps next)."""
    offset = -7.0 if side == "+u" else 7.0
    p = part(lambda s: Revolve(Sketch.rect(4 * mm, 6 * mm).on(s.axial), angle=angle * deg, offset=offset * mm))
    built = evaluate(p)
    rect = [(-2, -3), (2, -3), (2, 3), (-2, 3)]
    assert volume(built.body.shape) == pytest.approx(pappus(rect, angle, "v", offset), rel=1e-9)
    assert_all_faces_tagged(built.body)
    axis_point = (offset, 0, 0)
    c = (0.0, 0.0, 0.0)  # the rect's centroid, at the sketch origin
    for role, turn in (("start", 0), ("end", angle)):
        section_n = rodrigues(neg(Y), (0, 0, 0), Z, turn)
        section_u = rodrigues(X, (0, 0, 0), Z, turn)
        origin = rodrigues((0, 0, 0), axis_point, Z, turn)
        # a point of the solid next to this cap: the centroid turned a degree into the sweep
        inside = rodrigues(c, axis_point, Z, turn + (1 if role == "start" else -1) * min(1, angle / 2))
        solid_on_plus = dot(sub(inside, origin), section_n) > 0
        n, u = (neg(section_n), neg(section_u)) if solid_on_plus else (section_n, section_u)
        frame = built.frame_of(getattr(p.body, role))
        assert_frame(frame, origin, u, Z, n)
        # and the cap faces away from the solid: its outward normal is the frame's n
        close(plane_normal(one(built, getattr(p.body, role))), n, 1e-9)


# --- under a turn and on tilted frames -------------------------------------------------------------


def test_a_turned_placement_turns_the_axis():
    """turn 90deg about n (-y): u -> +z, v -> -x; the axis is -x through
    the origin, the profile 0..10 along +z (radius) and 0..20 along -x."""
    p = part(lambda s: Revolve(square_on(s, turn=90 * deg)))
    built = evaluate(p)
    close(bounds(built.body.shape), (-20, -10, -10, 0, 10, 10), 1e-6)
    assert volume(built.body.shape) == pytest.approx(math.pi * 100 * 20, rel=1e-9)
    assert_cylinder(one(built, p.body.side[1]), 10, (0, 0, 0), X)
    assert_plane(one(built, p.body.side[2]), neg(X), (-20, 0, 0))


def test_a_turned_partial_revolves_caps_turn_with_it():
    """turn 30deg: the axis (v) is -sin30 u + cos30 v; the end is the sketch
    frame turned 90deg about it (Rodrigues, written here)."""
    p = part(lambda s: Revolve(square_on(s, turn=30 * deg), angle=90 * deg))
    built = evaluate(p)
    a = math.radians(30)
    u = add(scale(math.cos(a), X), scale(math.sin(a), Z))
    v = add(scale(-math.sin(a), X), scale(math.cos(a), Z))
    n = neg(Y)
    assert volume(built.body.shape) == pytest.approx(math.pi * 100 * 20 / 4, rel=1e-9)
    # turning about v carries +u toward v x u = -n: the solid lies on the start's -n side
    assert_frame(built.frame_of(p.body.start), (0, 0, 0), u, v, n)
    end_n, end_u = rodrigues(n, (0, 0, 0), v, 90), rodrigues(u, (0, 0, 0), v, 90)
    assert_frame(built.frame_of(p.body.end), (0, 0, 0), neg(end_u), v, neg(end_n))
    assert_cylinder(one(built, p.body.side[1]), 10, (0, 0, 0), v)


def test_on_a_plus_z_frame_about_v_is_a_cylinder_along_y():
    class Flat(Part):
        def build(self):
            self.f = Datum.frame(normal="+z")
            self.body = Revolve(Sketch.polygon(points=[P(*q) for q in SQUARE]).on(self.f))

    p = Flat()
    built = evaluate(p)
    close(bounds(built.body.shape), (-10, 0, -10, 10, 20, 10), 1e-6)
    assert_cylinder(one(built, p.body.side[1]), 10, (0, 0, 0), Y)
    assert_plane(one(built, p.body.side[2]), Y, (0, 20, 0))


def test_on_a_tilted_turned_datum_frame():
    """A datum at (5, -3, 2) with n (1, 1, 1), turned 20deg: its u and v by
    the face-frame rule, computed here; a quarter revolve of a ring section
    about its v line moved 4 across: every vertex of the result lies within
    the swept band, the cylinder's axis is the line, volume by Pappus."""
    origin, raw_n = (5.0, -3.0, 2.0), (1.0, 1.0, 1.0)

    class Tilted(Part):
        def build(self):
            self.f = Datum.frame(at=(5 * mm, -3 * mm, 2 * mm), normal=raw_n, turn=20 * deg)
            self.body = Revolve(Sketch.rect(3 * mm, 5 * mm).on(self.f), angle=120 * deg, offset=-4 * mm)

    p = Tilted()
    built = evaluate(p)
    n = unit(raw_n)
    u0 = unit(cross(Z, n))
    v0 = cross(n, u0)
    t = math.radians(20)
    u = add(scale(math.cos(t), u0), scale(math.sin(t), v0))
    v = add(scale(-math.sin(t), u0), scale(math.cos(t), v0))
    axis_point = add(origin, scale(-4, u))
    rect = [(-1.5, -2.5), (1.5, -2.5), (1.5, 2.5), (-1.5, 2.5)]
    assert volume(built.body.shape) == pytest.approx(pappus(rect, 120, "v", -4), rel=1e-9)
    assert_cylinder(one(built, p.body.side["+u"]), 5.5, axis_point, v)
    assert_cylinder(one(built, p.body.side["-u"]), 2.5, axis_point, v)
    # the section is on the +u side of the line: turning about v carries +u toward -n, so the solid lies on
    # the start's -n side (the sketch frame kept) and on the end section's +n side (flipped)
    zero = (0.0, 0.0, 0.0)
    assert_frame(built.frame_of(p.body.start), origin, u, v, n)
    end_n, end_u = rodrigues(n, zero, v, 120), rodrigues(u, zero, v, 120)
    assert_frame(built.frame_of(p.body.end), rodrigues(origin, axis_point, v, 120), neg(end_u), v, neg(end_n))
    close(plane_normal(one(built, p.body.end)), neg(end_n), 1e-9)


# --- cut -------------------------------------------------------------------------------------------


GROOVE = [(8, 4), (10, 4), (10, 6), (8, 6)]


def grooved(groove=GROOVE, angle=360):
    def make(s):
        s.blank = Revolve(square_on(s))
        return Revolve(Sketch.polygon(points=[P(*q) for q in groove]).on(s.axial), angle=angle * deg, cut=True)

    return part(make)


def test_a_revolved_groove_cut_into_a_cylinder():
    p = grooved()
    built = evaluate(p)
    body = built.body
    assert is_valid(body.shape) and len(solids_of(body.shape)) == 1
    assert_all_faces_tagged(body)
    assert volume(body.shape) == pytest.approx(math.pi * 100 * 20 - math.pi * (10 ** 2 - 8 ** 2) * 2, rel=1e-9)
    # the groove's floor and ceiling (annuli at z = 4 and 6, facing into the groove) and its bottom (r = 8)
    assert_plane(one(built, p.body.side[0]), Z, (0, 0, 4))
    assert_plane(one(built, p.body.side[2]), neg(Z), (0, 0, 6))
    assert_cylinder(one(built, p.body.side[3]), 8, (0, 0, 0), Z)
    # the tool's outer cylinder lay on the blank's: the opening, no face
    assert len(built.faces(p.body.side[1])) == 0
    assert len(built.faces(p.blank.side[1])) == 2  # split by the groove
    # a cut's faces are derived: no nominal frame, anchored at the centroid
    assert Tag(p.body, "side", key=0) not in body.frames
    assert built.frame_of(p.body.side[0]).n == pytest.approx(Z)


def test_a_partial_groove_leaves_its_caps_as_derived_faces():
    p = grooved(angle=90)
    built = evaluate(p)
    removed = pappus(GROOVE, 90)
    assert volume(built.body.shape) == pytest.approx(math.pi * 100 * 20 - removed, rel=1e-9)
    # the caps lie inside the blank's material: the groove's ends, facing into it
    assert_plane(one(built, p.body.start), Y, (0, 0, 0))
    assert_plane(one(built, p.body.end), X, (0, 0, 0))
    assert Tag(p.body, "start") not in built.body.frames


def test_a_groove_cap_on_the_surface_is_the_opening():
    """A 90deg cut of a section on the -u side of the axis (x in -10..-8)
    turns it into y < 0: into a box whose back face is the plane y = 0.
    Its start lies on that face: the opening, never produced. Its end (the
    section turned 90deg, in the plane x = 0) lies inside the box: a
    derived face."""

    class Slotted(Part):
        def build(self):
            self.axial = Datum.frame(normal="-y")
            self.blank = Box(40 * mm, 20 * mm, 20 * mm).at(0 * mm, -10 * mm, 0 * mm)
            self.body = Revolve(Sketch.polygon(points=[P(*q) for q in LEFT_GROOVE]).on(self.axial),
                                angle=90 * deg, cut=True)

    p = Slotted()
    built = evaluate(p)
    assert volume(built.body.shape) == pytest.approx(40 * 20 * 20 - pappus(LEFT_GROOVE, 90), rel=1e-9)
    with pytest.raises(UnknownReferenceError):  # dropped from the history: never produced
        built.faces(p.body.start)
    assert built.why_no_face(p.body.start) == "never produced (the cap is the groove's opening, which has no face)"
    # the end: the section (x -10..-8 at y = 0) turned 90deg about +z lies at x = 0, y -10..-8; the groove
    # is on its -x side (where the sweep came from), the box's material on its +x side: it faces -x
    end = one(built, p.body.end)
    assert_plane(end, neg(X), (0, -9, 5))
    close(centroid(end), (0, -9, 5))


LEFT_GROOVE = [(-10, 4), (-8, 4), (-8, 6), (-10, 6)]


def test_a_groove_that_misses_the_body_is_no_effect():
    p = grooved(groove=[(18, 4), (20, 4), (20, 6), (18, 6)])
    with pytest.raises(KernelOpError) as err:
        evaluate(p)
    assert err.value.code == "no-effect"
    assert err.value.cause


def test_a_cut_with_no_body_needs_one():
    p = part(lambda s: Revolve(square_on(s), cut=True))
    with pytest.raises(Exception) as err:
        evaluate(p)
    assert err.value.code == "needs-body"


# --- patterns --------------------------------------------------------------------------------------

POSES = [Pose(-10 * mm, 0 * mm), Pose(10 * mm, 0 * mm, turn=90 * deg)]
SMALL = [(0, 0), (3, 0), (3, 5), (0, 5)]


def _barred(make):
    """A part whose instances are joined by a 30 x 1 x 1 bar along x
    through the origin (two apart solids are an invalid body), then `body`."""

    class Barred(Part):
        def build(self):
            self.axial = Datum.frame(normal="-y")
            self.bar = Box(30 * mm, 1 * mm, 1 * mm).at(0 * mm, 0 * mm, -0.5 * mm)
            self.body = make(self)

    return Barred()


def posts():
    return _barred(lambda s: Revolve(Sketch.polygon(points=[P(*q) for q in SMALL]).on(s.axial).at_each(POSES)))


def posts_offset():
    return _barred(lambda s: Revolve(Sketch.rect(3 * mm, 5 * mm).on(s.axial).at_each(POSES), offset=-1.5 * mm))


def _instance_bounds(built, p, i):
    """The bounds of instance `i`'s side faces together."""
    boxes = [bounds(k.face) for k in built.faces(p.body[i].side)]
    return tuple(min(b[k] for b in boxes) for k in range(3)) + tuple(max(b[k] for b in boxes) for k in range(3, 6))


@pytest.mark.parametrize("batch", [True, False], ids=["batched", "single"])
def test_each_pattern_instance_turns_about_its_own_axis(batch, monkeypatch):
    monkeypatch.setattr(evaluate_module, "BATCH_PATTERNS", batch)
    p = posts()
    built = evaluate(p)
    assert len(solids_of(built.body.shape)) == 1
    assert_all_faces_tagged(built.body)
    close(_instance_bounds(built, p, 0), (-13, -3, 0, -7, 3, 5), 1e-6)
    # instance 1, turned 90deg about n (-y): u -> +z, v -> -x, so its axis is -x through (10, 0, 0)
    close(_instance_bounds(built, p, 1), (5, -3, -3, 10, 3, 3), 1e-6)
    assert_cylinder(one(built, p.body[0].side[1]), 3, (-10, 0, 0), Z)
    assert_cylinder(one(built, p.body[1].side[1]), 3, (10, 0, 0), X)


@pytest.mark.parametrize("batch", [True, False], ids=["batched", "single"])
def test_each_instances_offset_moves_along_its_own_u(batch, monkeypatch):
    monkeypatch.setattr(evaluate_module, "BATCH_PATTERNS", batch)
    p = posts_offset()
    built = evaluate(p)
    close(_instance_bounds(built, p, 0), (-14.5, -3, -2.5, -8.5, 3, 2.5), 1e-6)
    # instance 1's axis line: its own v (-x) through (10, 0, 0) shifted -1.5 along its own u (+z)
    close(_instance_bounds(built, p, 1), (7.5, -3, -4.5, 12.5, 3, 1.5), 1e-6)
    assert_cylinder(one(built, p.body[1].side["+u"]), 3, (10, 0, -1.5), X)
    assert len(built.faces(p.body[1].side["-u"])) == 0
    assert built.why_no_face(p.body[1].side["-u"]) == (
        "never produced (edge -u lies on the revolve axis, so it makes no face)")


@pytest.mark.parametrize("make", [posts, posts_offset])
def test_a_revolve_pattern_batched_matches_one_at_a_time(make, monkeypatch):
    batched = evaluate(make())
    monkeypatch.setattr(evaluate_module, "BATCH_PATTERNS", False)
    single = evaluate(make())
    assert describe(batched) == describe(single)


class Grooves(Part):
    """Two partial grooves in a 60 x 20 x 20 block, on the block's front
    (y = -10) turned about each instance's own axis; the second is far off."""

    def build(self):
        self.axial = Datum.frame(at=(0 * mm, 0 * mm, 10 * mm), normal="-y")
        self.blank = Box(60 * mm, 20 * mm, 20 * mm)
        self.cuts = Revolve(Sketch.rect(4 * mm, 4 * mm).on(self.axial).at_each(
            [Pose(-15 * mm, 0 * mm), Pose(15 * mm, 0 * mm, turn=90 * deg), Pose(100 * mm, 0 * mm)]),
            angle=90 * deg, offset=-4 * mm, cut=True)


@pytest.mark.parametrize("batch", [True, False], ids=["batched", "single"])
def test_a_cut_instance_that_misses_is_named_on_both_routes(batch, monkeypatch):
    monkeypatch.setattr(evaluate_module, "BATCH_PATTERNS", batch)
    with pytest.raises(KernelOpError) as err:
        evaluate(Grooves())
    assert err.value.code == "no-effect"
    assert err.value.path == "grooves.cuts[2]"
    assert "does not reach the body" in err.value.cause


def test_a_revolve_cut_pattern_batched_matches_one_at_a_time(monkeypatch):
    class TwoGrooves(Grooves):
        def build(self):
            self.axial = Datum.frame(at=(0 * mm, 0 * mm, 10 * mm), normal="-y")
            self.blank = Box(60 * mm, 20 * mm, 20 * mm)
            self.cuts = Revolve(Sketch.rect(4 * mm, 4 * mm).on(self.axial).at_each(
                [Pose(-15 * mm, 0 * mm), Pose(15 * mm, 0 * mm, turn=90 * deg)]), angle=90 * deg, offset=-4 * mm,
                cut=True)

    batched = evaluate(TwoGrooves())
    monkeypatch.setattr(evaluate_module, "BATCH_PATTERNS", False)
    single = evaluate(TwoGrooves())
    assert describe(batched) == describe(single)
    rect = [(-2, -2), (2, -2), (2, 2), (-2, 2)]
    assert volume(batched.body.shape) == pytest.approx(60 * 20 * 20 - 2 * pappus(rect, 90, "v", -4), rel=1e-9)


# --- selectors -------------------------------------------------------------------------------------


def test_selectors_choose_from_the_planar_roles_only():
    p = part(lambda s: Revolve(square_on(s)))
    built = evaluate(p)
    assert built.selected(p.body.face("+z")).tag == p.body.side[2].tag
    assert built.selected(p.body.face("-z")).tag == p.body.side[0].tag
    with pytest.raises(SelectorError) as err:
        built.selected(p.body.face("+x"))
    assert err.value.code == "reference-cardinality"
    assert "side[1]: curved" in str(err.value)


# --- the wheel: a Sketch.path tread-and-flange half profile about its axle -----------------------------


def wheel_sketch():
    """u across the wheel (back face at u = 0), v the radius: a bore, the
    front face, a coned tread (1 in 20), a root fillet, the flange face and
    its rounded tip, then down the back face to the start (the Task 2b
    profile); revolved about u, the axle."""
    return (Sketch.path(start=P(0, 10))
            .line_to(P(14, 10), key="bore")
            .line_to(P(14, 52), key="front")
            .line_to(P(4, 52.5), key="tread")
            .fillet(1.5 * mm, key="root")
            .line_to(P(2.5, 56), key="flange_face")
            .arc_to(P(0, 55.5), radius=1.5 * mm, key="flange_tip")
            .line_to(P(0, 10), key="back")
            .close())


def _arc_points(a, b, centre, ccw, n):
    r = math.dist(a, centre)
    t0 = math.atan2(a[1] - centre[1], a[0] - centre[0])
    t1 = math.atan2(b[1] - centre[1], b[0] - centre[0])
    if ccw:
        while t1 <= t0:
            t1 += 2 * math.pi
    else:
        while t1 >= t0:
            t1 -= 2 * math.pi
    return [(centre[0] + r * math.cos(t0 + (t1 - t0) * i / n), centre[1] + r * math.sin(t0 + (t1 - t0) * i / n))
            for i in range(n + 1)]


def _green(outline):
    """(area, first moment about v = 0, i.e. ∫∫ v dA) of a closed outline
    given as a list of pieces, each a line (a, b) or an arc (a, b, centre,
    ccw), by Green's theorem: A = ∮ u dv, M = ∮ u v dv. Lines exactly;
    arcs by Simpson on the angle."""
    area = moment = 0.0
    for piece in outline:
        if len(piece) == 2:
            (u0, v0), (u1, v1) = piece
            dv = v1 - v0
            area += (u0 + u1) / 2 * dv
            # ∫ u v dv along the line, u and v linear in t
            moment += dv * (u0 * v0 / 3 + (u0 * v1 + u1 * v0) / 6 + u1 * v1 / 3)
            continue
        a, b, c, ccw = piece
        r = math.dist(a, c)
        t0 = math.atan2(a[1] - c[1], a[0] - c[0])
        t1 = math.atan2(b[1] - c[1], b[0] - c[0])
        if ccw:
            while t1 <= t0:
                t1 += 2 * math.pi
        else:
            while t1 >= t0:
                t1 -= 2 * math.pi
        n = 2000
        h = (t1 - t0) / n

        def f(t, m):
            u, v = c[0] + r * math.cos(t), c[1] + r * math.sin(t)
            dv = r * math.cos(t)
            return u * dv if m == 0 else u * v * dv

        for m in (0, 1):
            s = f(t0, m) + f(t1, m) + sum((4 if i % 2 else 2) * f(t0 + i * h, m) for i in range(1, n))
            if m == 0:
                area += s * h / 3
            else:
                moment += s * h / 3
    return area, moment


def wheel_outline():
    """The wheel's outline, worked out here: the root fillet's tangent
    points and centre from the two lines it joins (it turns clockwise, a
    concave corner, so its centre lies right of travel), the tip arc's
    centre left of its chord (a counterclockwise minor arc)."""
    corner, before, after = (4, 52.5), (14, 52), (2.5, 56)
    d1 = unit((corner[0] - before[0], corner[1] - before[1], 0))[:2]
    d2 = unit((after[0] - corner[0], after[1] - corner[1], 0))[:2]
    turn = math.acos(d1[0] * d2[0] + d1[1] * d2[1])
    t = 1.5 * math.tan(turn / 2)
    t1 = (corner[0] - t * d1[0], corner[1] - t * d1[1])
    t2 = (corner[0] + t * d2[0], corner[1] + t * d2[1])
    right = (d1[1], -d1[0])
    root_centre = (t1[0] + 1.5 * right[0], t1[1] + 1.5 * right[1])
    a, b = (2.5, 56), (0, 55.5)
    chord = math.dist(a, b)
    h = math.sqrt(1.5 ** 2 - (chord / 2) ** 2)
    left = (-(b[1] - a[1]) / chord, (b[0] - a[0]) / chord)
    tip_centre = ((a[0] + b[0]) / 2 + h * left[0], (a[1] + b[1]) / 2 + h * left[1])
    outline = [((0, 10), (14, 10)), ((14, 10), (14, 52)), ((14, 52), t1), (t1, t2, root_centre, False),
               (t2, (2.5, 56)), ((2.5, 56), (0, 55.5), tip_centre, True), ((0, 55.5), (0, 10))]
    return outline, root_centre, tip_centre


class Wheel(Part):
    def build(self):
        self.wheel = Revolve(wheel_sketch(), axis="u")


def test_the_wheel_half_profile_revolves_to_its_pappus_volume():
    p = Wheel()
    built = evaluate(p)
    body = built.body
    assert is_valid(body.shape) and len(solids_of(body.shape)) == 1
    assert_all_faces_tagged(body)
    outline, root_centre, tip_centre = wheel_outline()
    area, moment = _green(outline)
    assert area > 0
    centroid_v = moment / area
    assert volume(body.shape) == pytest.approx(2 * math.pi * centroid_v * area, rel=1e-9)
    assert p.wheel.sketch.keys == ("bore", "front", "tread", "root", "flange_face", "flange_tip", "back")
    # the axle is +x (the sketch's u) through the origin; each key's face is the surface its edge sweeps
    assert_cylinder(one(built, p.wheel.side["bore"]), 10, (0, 0, 0), X)
    assert_plane(one(built, p.wheel.side["front"]), X, (14, 0, 0))
    assert_plane(one(built, p.wheel.side["back"]), neg(X), (0, 0, 0))
    assert kind(one(built, p.wheel.side["tread"])) == "cone"
    assert kind(one(built, p.wheel.side["flange_face"])) == "cone"
    for key, centre in (("root", root_centre), ("flange_tip", tip_centre)):
        torus = BRepAdaptor_Surface(one(built, p.wheel.side[key]))
        assert torus.GetType() == GeomAbs_Torus
        assert torus.Torus().MinorRadius() == pytest.approx(1.5, abs=1e-9)
        assert torus.Torus().MajorRadius() == pytest.approx(centre[1], abs=1e-9)
        assert torus.Torus().Location().X() == pytest.approx(centre[0], abs=1e-9)
    # the tread's cone: every vertex at radius v of the line (14, 52) -> (4, 52.5) at its x
    for vertex in vertices_of(one(built, p.wheel.side["tread"])):
        from OCP.BRep import BRep_Tool

        q = BRep_Tool.Pnt_s(vertex)
        radius = math.hypot(q.Y(), q.Z())
        assert radius == pytest.approx(52 + (14 - q.X()) / 20, abs=1e-6)


def test_the_wheel_renders(tmp_path):
    from aicad.kernel.render import render

    (view,) = render(evaluate(Wheel()), views=("iso",), size=(480, 360))
    path = tmp_path / "wheel.png"
    path.write_bytes(view.png)
    assert path.stat().st_size > 1000


# --- the M0 scenarios on the revolve's faces, built through the DSL ----------------------------------


def _relabelled(built, feature, name):
    """The body with every tag of `feature` renamed to the plain `name`, as
    the scenario runners (`tests/kernel/scenarios_m2b.py`) name their
    bodies' features."""
    def rename(tag):
        return dataclasses.replace(tag, feature=name) if tag.feature is feature else tag

    body = built.body
    table = TagTable({k: frozenset(map(rename, tags)) for k, tags in body.table.faces.items()},
                     {rename(t): f for t, f in body.table.last_change.items()},
                     {rename(t): h for t, h in body.table.history.items()})
    return TaggedShape(body.shape, table, {rename(t): f for t, f in body.frames.items()})


def dsl_tube_revolve(feature, d, z0=0.0):
    """`scenarios_m2b.tube_revolve` through the DSL: a 90deg `Revolve` of the
    rect a..b x z0..z0+h on a -y datum frame about its v (+z)."""
    from tests.kernel.scenarios_m2b import _radii

    a, b = _radii(d)
    pts = [(a, z0), (b, z0), (b, z0 + d.h), (a, z0 + d.h)]
    p = part(lambda s: Revolve(Sketch.polygon(points=[P(*q) for q in pts]).on(s.axial), angle=90 * deg))
    return _relabelled(evaluate(p), p.body, feature)


@pytest.mark.parametrize("scenario", ["survive_cut", "split", "delete", "merge", "fillet", "shell"])
@pytest.mark.parametrize("case", ["revolve.start", "revolve.side[0]", "revolve.side[1]"])
def test_the_revolve_scenarios_through_the_dsl(case, scenario, monkeypatch):
    from tests.kernel import scenarios_m2b
    from tests.kernel.test_scenarios import DEFAULT

    monkeypatch.setattr(scenarios_m2b, "tube_revolve", dsl_tube_revolve)
    if case in scenarios_m2b.CURVED:
        scenarios_m2b.CURVED[case][scenario](DEFAULT)
    else:
        planar = dataclasses.replace(scenarios_m2b.CASES[case], make=dsl_tube_revolve)
        scenarios_m2b.SCENARIOS[scenario](planar, DEFAULT)


# --- a sweep over stepped profiles: each side keeps its surface -----------------------------------------


_rng = random.Random("m2b-revolve")
PROFILES = []
for _ in range(20):
    r_in = _rng.choice([0.0, _rng.uniform(1, 4)])
    r_mid = r_in + _rng.uniform(2, 6)
    r_out = r_mid + _rng.uniform(2, 6)
    h1 = _rng.uniform(2, 6)
    h2 = h1 + _rng.uniform(2, 8)
    PROFILES.append((r_in, r_mid, r_out, h1, h2))


@pytest.mark.parametrize("i", range(20))
def test_a_stepped_revolve_keeps_each_sides_surface_through_a_later_cut(i):
    """A flanged hub (bore r_in, hub r_mid, flange r_out; flange 0..h1, hub
    to h2) revolved about +z, then a pocket cut down through the flange
    beside the hub: every side[k] still resolves to faces of its own
    surface (its plane, or its cylinder's radius about +z), none to
    another's."""
    r_in, r_mid, r_out, h1, h2 = PROFILES[i]
    pts = [(r_in, 0), (r_out, 0), (r_out, h1), (r_mid, h1), (r_mid, h2), (r_in, h2)]

    class Hub(Part):
        def build(self):
            self.axial = Datum.frame(normal="-y")
            self.hub = Revolve(Sketch.polygon(points=[P(*q) for q in pts]).on(self.axial))
            w = (r_out - r_mid) / 2
            self.pocket = Extrude(Sketch.rect(w * mm, w * mm).at((r_mid + r_out) / 2 * mm, 0 * mm, h1 * mm),
                                  h1 / 2 * mm, cut=True)

    p = Hub()
    built = evaluate(p)
    assert_all_faces_tagged(built.body)
    expected = {0: ("plane", neg(Z), 0.0), 1: ("cylinder", r_out), 2: ("plane", Z, h1), 3: ("cylinder", r_mid),
                4: ("plane", Z, h2), 5: ("cylinder", r_in)}
    for k, want in expected.items():
        faces = built.faces(p.hub.side[k])
        if k == 5 and r_in == 0:
            assert len(faces) == 0 and "lies on the revolve axis" in built.why_no_face(p.hub.side[k])
            continue
        assert len(faces) >= 1
        for key in faces:
            assert kind(key.face) == want[0], (k, want)
            if want[0] == "plane":
                assert_plane(key.face, want[1], (0, 0, want[2]))
            else:
                assert_cylinder(key.face, want[1], (0, 0, 0), Z)


# --- paths and inspect -----------------------------------------------------------------------------


def test_paths_name_a_revolves_keyed_sides_and_refuse_a_full_ones_caps():
    from aicad.errors import AicadError
    from aicad.paths import resolve, valid_paths

    p = part(lambda s: Revolve(square_on(s))).record()
    ref = resolve(p, "axial.body.side[3]")
    assert ref.tag == p.body.side[3].tag
    assert "axial.body.side[3]" in valid_paths(p)
    assert "axial.body.start" not in valid_paths(p)
    with pytest.raises(AicadError) as err:
        resolve(p, "axial.body.start")
    assert err.value.code == "unknown-path"
    assert "a full (360deg) Revolve has no start or end" in str(err.value)
    q = part(lambda s: Revolve(square_on(s), angle=90 * deg)).record()
    assert resolve(q, "axial.body.end").tag == q.body.end.tag


def test_inspect_lists_each_side_and_says_why_one_has_no_face():
    from aicad.kernel.query import feature_faces

    p = part(lambda s: Revolve(square_on(s)))
    built = evaluate(p)
    rows = {row["role"]: row for row in feature_faces(built, p.body)}
    assert list(rows) == ["side[0]", "side[1]", "side[2]", "side[3]"]
    assert rows["side[2]"]["faces"] == 1 and rows["side[1]"]["faces"] == 1
    assert rows["side[3]"]["faces"] == 0
    assert "lies on the revolve axis" in rows["side[3]"]["note"]


# --- per-instance diagnostics and the 40-instance guard ---------------------------------------------


class Buried(Part):
    """Three posts on a plate's top; instance 1 lies wholly inside a block
    standing on the plate, so it adds nothing."""

    def build(self):
        self.axial = Datum.frame(normal="-y")
        self.plate = Box(60 * mm, 10 * mm, 2 * mm).at(0 * mm, 0 * mm, -2 * mm)
        self.block = Box(10 * mm, 10 * mm, 10 * mm)
        self.posts = Revolve(Sketch.polygon(points=[P(*q) for q in SMALL]).on(self.axial).at_each(
            [Pose(-20 * mm, 0 * mm), Pose(0 * mm, 1 * mm), Pose(20 * mm, 0 * mm)]))


@pytest.mark.parametrize("batch", [True, False], ids=["batched", "single"])
def test_an_add_instance_with_no_effect_is_named_on_both_routes(batch, monkeypatch):
    monkeypatch.setattr(evaluate_module, "BATCH_PATTERNS", batch)
    with pytest.raises(KernelOpError) as err:
        evaluate(Buried())
    assert err.value.code == "no-effect"
    assert err.value.path == "buried.posts[1]"


@pytest.mark.parametrize("batch", [True, False], ids=["batched", "single"])
def test_a_tool_that_fails_to_build_names_its_instance(batch, monkeypatch):
    from aicad.kernel import sweeps

    real = sweeps.revolve

    def failing(feature, sf, axis, angle, *, offset=0.0, index=None):
        if index == 1:
            raise KernelOpError(feature, "revolve angle=360deg failed")
        return real(feature, sf, axis, angle, offset=offset, index=index)

    monkeypatch.setattr(evaluate_module, "BATCH_PATTERNS", batch)
    monkeypatch.setattr(sweeps, "revolve", failing)
    with pytest.raises(KernelOpError) as err:
        evaluate(posts())
    assert err.value.path == "barred.body[1]"


def _row(n, cut):
    class Row(Part):
        def build(self):
            # an add stands on the base's top (z = 0); a cut turns into its middle (z = 4 of 0..8)
            self.axial = Datum.frame(normal="-y", at=(0 * mm, 0 * mm, 4 * mm) if cut else (0 * mm, 0 * mm, 0 * mm))
            self.base = Box(5 * n * mm + 10 * mm, 10 * mm, 8 * mm).at(0 * mm, 0 * mm, 0 * mm if cut else -8 * mm)
            poses = [Pose((5 * i - 5 * (n - 1) / 2) * mm, 0 * mm, turn=(90 * i) * deg if cut else 0 * deg)
                     for i in range(n)]
            if cut:  # a quarter groove about each instance's own (turned) axis, into the base's back face
                self.row = Revolve(Sketch.rect(1 * mm, 1 * mm).on(self.axial).at_each(poses), angle=90 * deg,
                                   offset=-1 * mm, cut=True)
            else:
                self.row = Revolve(Sketch.polygon(points=[P(0, 0), P(1.5, 0), P(1.5, 3), P(0, 3)]).on(self.axial)
                                   .at_each(poses))

    return Row()


@pytest.mark.parametrize("cut", [False, True], ids=["add", "cut"])
def test_a_40_instance_revolve_pattern_is_fast(cut):
    import time

    start = time.perf_counter()
    built = evaluate(_row(40, cut))
    elapsed = time.perf_counter() - start
    assert is_valid(built.body.shape)
    assert_all_faces_tagged(built.body)
    assert elapsed < 10, elapsed
    base = (5 * 40 + 10) * 10 * 8
    if cut:
        each = pappus([(-0.5, -0.5), (0.5, -0.5), (0.5, 0.5), (-0.5, 0.5)], 90, "v", -1)
        assert volume(built.body.shape) == pytest.approx(base - 40 * each, rel=1e-9)
    else:
        assert volume(built.body.shape) == pytest.approx(base + 40 * math.pi * 1.5 ** 2 * 3, rel=1e-9)


@pytest.mark.parametrize("angle", [360, 90])
def test_a_profile_touching_its_axis_at_one_vertex_names_the_rebuilt_cone(angle):
    """A triangle touching the u line at one vertex: MakeRevol rebuilds the
    cone whose apex is that vertex (its degenerate edge), so the sweep's
    own face is not the solid's; the side is its image in the solid."""
    pts = [(0.0, 1.0), (-1.0, 0.0), (0.5, -0.8660254037844386)]
    p = part(lambda s: Revolve(Sketch.polygon(points=[P(*q) for q in pts]).on(s.axial), axis="u",
                               offset=-0.8660254037844386 * mm, angle=angle * deg))
    built = evaluate(p)
    assert_all_faces_tagged(built.body)
    assert volume(built.body.shape) == pytest.approx(pappus(pts, angle, "u", -0.8660254037844386), rel=1e-9)
    for k in range(3):
        assert kind(one(built, p.body.side[k])) == "cone"


# --- kernel limits: refused, never built wrong (M2b Task 3's fuzz) -----------------------------------


def _limit(pts, axis="v", offset=0.0, angle=360.0):
    p = part(lambda s: Revolve(Sketch.polygon(points=[P(*q) for q in pts]).on(s.axial), axis=axis,
                               offset=offset * mm, angle=angle * deg))
    with pytest.raises(KernelOpError) as err:
        evaluate(p)
    assert err.value.code == "feature-failed"
    return err.value


def test_an_angle_a_hair_short_of_a_whole_turn_is_refused():
    err = _limit(SQUARE, angle=359.99999999999994)
    assert "within 1e-09 rad of a whole turn" in err.cause and "use 360deg" in err.cause


def test_an_angle_just_clear_of_a_whole_turn_builds():
    p = part(lambda s: Revolve(square_on(s), angle=359.9999 * deg))
    assert volume(evaluate(p).body.shape) == pytest.approx(pappus(SQUARE, 359.9999), rel=1e-9)


@pytest.mark.parametrize("d", [2e-4, 1e-4, 1e-5])
def test_an_edge_nearly_parallel_to_the_axis_is_refused_not_made_a_cylinder(d):
    """OCCT sweeps the edge (1, 1+d) -> (0, 1) about u as a cylinder, not
    the cone it is, for these d (measured, M2b Task 3): the volume would be
    wrong, so it is refused."""
    err = _limit([(0, 0), (1, 0), (1, 1 + d), (0, 1)], axis="u")
    assert "sketch edge 2 is" in err.cause and "off parallel to the revolve axis" in err.cause


def test_an_edge_parallel_enough_is_a_cylinder_and_one_tilted_enough_a_cone():
    for d, want in ((5e-8, "cylinder"), (1e-3, "cone")):
        pts = [(0, 0), (1, 0), (1, 1 + d), (0, 1)]
        p = part(lambda s: Revolve(Sketch.polygon(points=[P(*q) for q in pts]).on(s.axial), axis="u"))
        built = evaluate(p)
        assert kind(one(built, p.body.side[2])) == want
        assert volume(built.body.shape) == pytest.approx(pappus(pts, 360, "u"), rel=1e-7)


def test_an_edge_a_hair_off_the_axis_is_refused():
    """Edge 0 runs from 1e-4mm below the u line to a point on it; OCCT
    sweeps no face from it, and a cylinder from the next (the fuzz's second
    find, seed 2)."""
    pts = [(0.39806276613144453, 0.3025657518949937), (-0.679806287816076, 0.3026692597888281),
           (0.5000000000000001, -0.8660254037844386)]
    err = _limit(pts, axis="u", offset=0.3026692597888281)
    assert "sketch edge 0 lies within 0.0001mm of the revolve axis without being on it" in err.cause


@pytest.mark.parametrize(("pts", "off"), [
    ([(1e-7, 0), (10, 0), (10, 20), (1e-7, 20)], 1e-7),  # edge 3 along the axis, 1e-7mm off it
    ([(0, 0), (10, 0), (10, 20), (1e-6, 20)], 1e-6),  # edge 3 from on the axis to 1e-6mm off
    ([(0, 0), (10, 0), (10, 20), (3e-6, 20)], 3e-6),
    ([(0, 0), (10, 0), (10, 20), (1e-5, 20)], 1e-5),
    ([(0, 0), (10, 0), (10, 20), (3e-5, 20)], 3e-5),
])
def test_an_edge_a_hair_off_the_axis_that_fails_the_sweep_says_so(pts, off):
    """OCCT's MakeRevol itself fails (or raises) for these (the M2b Task 3
    review): the refusal still names the edge, not a bare failure."""
    err = _limit(pts)
    assert err.cause == (f"sketch edge 3 lies within {off:.2g}mm of the revolve axis without being on it, and the "
                         "kernel sweeps no face from it; put it on the axis, or move it clear")


def test_a_near_whole_turn_names_the_angle_it_was_given():
    err = _limit(SQUARE, angle=359.99999999999994)
    assert str(err).startswith("axial.body: revolve angle=359.99999999999994deg failed: ")
    assert "angle=360deg" not in str(err)


@pytest.mark.parametrize("ratio", [40, 200])
@pytest.mark.parametrize("length", [1, 20, 100])
@pytest.mark.parametrize("mode", ["off parallel", "off square"])
def test_a_one_in_40_or_200_taper_is_a_cone(ratio, length, mode):
    """An edge tapered 1:40 or 1:200 from parallel (square) to the axis
    sweeps its cone, with Pappus's volume: well clear of where OCCT rounds
    it to a cylinder (plane), so the fuzz's leeway is 1e-3 rad."""
    if mode == "off parallel":
        pts, key = [(0, 0), (5, 0), (5 + length / ratio, length), (0, length)], 1
    else:
        pts, key = [(0, 0), (length, length / ratio), (length, 5), (0, 5)], 0
    p = part(lambda s: Revolve(Sketch.polygon(points=[P(*q) for q in pts]).on(s.axial)))
    built = evaluate(p)
    assert kind(one(built, p.body.side[key])) == "cone"
    assert volume(built.body.shape) == pytest.approx(pappus(pts, 360), rel=1e-9)


def test_a_revolves_tags_survive_the_cache_round_trip():
    """Every tag, the on-axis side known with no face, the cap frames and
    each role's recorded normal come back from the cache as they went in."""
    from aicad.kernel.serialize import dump_tagged, graph_paths, load_tagged

    p = part(lambda s: Revolve(square_on(s, turn=30 * deg), angle=90 * deg))
    body = evaluate(p).body
    path_of, node_of = graph_paths(p)
    loaded = load_tagged(dump_tagged(body, path_of), node_of)
    assert loaded.table.all_tags() == body.table.all_tags()
    on_axis = Tag(p.body, "side", key=3)
    assert loaded.table.is_known(on_axis) and loaded.table.count(on_axis) == 0
    assert loaded.table.last_change[on_axis] is p.body
    for role in ("start", "end"):
        a, b = body.frames[Tag(p.body, role)], loaded.frames[Tag(p.body, role)]
        for x, y in zip((a.origin, a.u, a.v, a.n), (b.origin, b.u, b.v, b.n)):
            close(x, y, 1e-12)



@pytest.mark.parametrize("batch", [True, False], ids=["batched", "single"])
def test_a_revolve_on_a_patterns_faces_turns_on_each_face(batch, monkeypatch):
    """Two pads, the second turned 90deg; a half-disc bump revolved on each
    pad's front about that face's own v: each bump's sphere is centred on
    its own pad's front (n -y; the turned pad's, n +x)."""
    monkeypatch.setattr(evaluate_module, "BATCH_PATTERNS", batch)

    class Pads(Part):
        def build(self):
            self.plate = Box(60 * mm, 60 * mm, 2 * mm)
            self.pads = Box(10 * mm, 10 * mm, 10 * mm).on(self.plate.top).at_each(
                [Pose(-15 * mm, 0 * mm), Pose(15 * mm, 0 * mm, turn=90 * deg)])
            half = Sketch.path(start=P(0, -3)).arc_to(P(0, 3), through=P(3, 0)).close()
            self.bumps = Revolve(half.on(self.pads.front))

    p = Pads()
    built = evaluate(p)
    assert_all_faces_tagged(built.body)
    for i, centre in enumerate(((-15, -5, 7), (20, 0, 7))):
        sphere = BRepAdaptor_Surface(one(built, p.bumps[i].side[0]))
        assert sphere.GetType().name == "GeomAbs_Sphere"
        c = sphere.Sphere().Location()
        close((c.X(), c.Y(), c.Z()), centre)
        assert sphere.Sphere().Radius() == pytest.approx(3)
    assert volume(built.body.shape) == pytest.approx(60 * 60 * 2 + 2 * 1000 + 2 * 4 / 3 * math.pi * 27 / 2, rel=1e-9)

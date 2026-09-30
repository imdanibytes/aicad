"""`Loft` through the DSL (M2b Task 4, spec §3.4, the §8.8 row): rect →
rect with its nominal frames, keys under a turn, rect → circle, a ruled
three-section loft, tilted sections, the section checks and the crossing
check, a cut, a part pattern, selectors, planar sides that later features
can use (placement, draft, shell), and a dimension sweep.

Every expected value is computed here, never from `sweeps`, `frames`,
`evaluate`, `explain` or `faceops` helpers (the M2a review, finding 6):
volumes by the prismatoid formula, h/6 (A0 + 4 Am + A1), whose middle
section Am is the polygon of the rulings' midpoints (exact for a ruled
loft between parallel sections, whose section area is quadratic along
it); normals and frames by vector arithmetic written here."""
import math
import random

import pytest
from OCP.BRepAdaptor import BRepAdaptor_Surface
from OCP.BRepBuilderAPI import BRepBuilderAPI_MakeVertex
from OCP.BRepClass import BRepClass_FaceClassifier
from OCP.BRepExtrema import BRepExtrema_DistShapeShape
from OCP.GeomAbs import GeomAbs_Cone, GeomAbs_Plane
from OCP.gp import gp_Pnt
from OCP.TopAbs import TopAbs_IN, TopAbs_ON

from aicad import Assembly, Box, Datum, Loft, Part, Pose, Shell, Sketch, build, deg, mm
from aicad.cache import BuildCache
from aicad.errors import UnknownRoleError
from aicad.kernel.evaluate import evaluate
from aicad.kernel.faces import (
    area, bounds, centroid, exact_volume, faces_of, is_valid, plane_normal, solids_of, volume,
)
from aicad.kernel.tagged import KernelOpError
from aicad.refs.faceset import UnknownReferenceError
from aicad.refs.tags import Tag
from tests.kernel.invariants import assert_all_faces_tagged

X, Y, Z = (1.0, 0.0, 0.0), (0.0, 1.0, 0.0), (0.0, 0.0, 1.0)


# --- vector arithmetic and oracles, written here ----------------------------------------------------


def sub(a, b):
    return tuple(x - y for x, y in zip(a, b))


def dot(a, b):
    return sum(x * y for x, y in zip(a, b))


def cross(a, b):
    return (a[1] * b[2] - a[2] * b[1], a[2] * b[0] - a[0] * b[2], a[0] * b[1] - a[1] * b[0])


def neg(a):
    return tuple(-c for c in a)


def unit(a):
    n = math.sqrt(dot(a, a))
    return tuple(c / n for c in a)


def close(a, b, tol=1e-6):
    assert a == pytest.approx(b, abs=tol), (a, b)


def rect_corners(du, dv, turn=0.0):
    """A du x dv rect's corners (u, v), counterclockwise, turned `turn` deg."""
    c, s = math.cos(math.radians(turn)), math.sin(math.radians(turn))
    pts = [(-du / 2, -dv / 2), (du / 2, -dv / 2), (du / 2, dv / 2), (-du / 2, dv / 2)]
    return [(c * x - s * y, s * x + c * y) for x, y in pts]


def shoelace(pts):
    return sum(p[0] * q[1] - q[0] * p[1] for p, q in zip(pts, pts[1:] + pts[:1])) / 2


def prismatoid(bottom, top, h):
    """The volume of a ruled loft between the polygons `bottom` and `top`
    (corresponding corners joined), `h` apart in parallel planes."""
    mid = [((a[0] + b[0]) / 2, (a[1] + b[1]) / 2) for a, b in zip(bottom, top)]
    return h / 6 * (shoelace(bottom) + 4 * shoelace(mid) + shoelace(top))


def one(built, ref):
    return built.faces(ref).one().face


def kind(face):
    return BRepAdaptor_Surface(face).GetType()


def assert_frame(frame, origin, u, v, n):
    close(frame.origin, origin)
    close(frame.u, u, 1e-9)
    close(frame.v, v, 1e-9)
    close(frame.n, n, 1e-9)


def on_face(face, point, tol=1e-6) -> bool:
    """`point` lies on `face`: within `tol` of it, and classified in or on it."""
    dist = BRepExtrema_DistShapeShape(BRepBuilderAPI_MakeVertex(gp_Pnt(*point)).Vertex(), face)
    return dist.Value() <= tol and BRepClass_FaceClassifier(face, gp_Pnt(*point), tol).State() in (TopAbs_IN, TopAbs_ON)


def part(make):
    class Tray(Part):
        def build(self):
            self.transition = make(self)

    return Tray()


def rect_to_rect(**top):
    return part(lambda s: Loft([Sketch.rect(40 * mm, 40 * mm),
                                Sketch.rect(20 * mm, 20 * mm).at(0 * mm, 0 * mm, 30 * mm, **top)]))


# --- rect → rect -----------------------------------------------------------------------------------


def test_rect_to_rect_volume_planes_and_nominal_frames():
    p = rect_to_rect()
    built = evaluate(p)
    body = built.body
    assert is_valid(body.shape) and len(solids_of(body.shape)) == 1
    assert_all_faces_tagged(body)
    assert volume(body.shape) == pytest.approx(prismatoid(rect_corners(40, 40), rect_corners(20, 20), 30), rel=1e-12)
    assert volume(body.shape) == pytest.approx(28000, rel=1e-12)
    # side[+u] runs from x = 20 at z = 0 to x = 10 at z = 30: its normal is square to (-10, 0, 30) and to +y
    n = unit(cross((0, 1, 0), (-10, 0, 30)))
    close(n, (0.94868, 0, 0.31623), 1e-5)
    side = one(built, p.transition.side["+u"])
    assert kind(side) == GeomAbs_Plane
    close(plane_normal(side), n, 1e-12)
    close(built.frame_of(p.transition.side["+u"]).n, n, 1e-12)
    assert Tag(p.transition, "side", key="+u") in body.frames  # a nominal frame, not the centroid fallback
    assert_frame(built.frame_of(p.transition.start), (0, 0, 0), neg(X), Y, neg(Z))
    assert_frame(built.frame_of(p.transition.end), (0, 0, 30), X, Y, Z)
    assert all(kind(f) == GeomAbs_Plane for f in faces_of(body.shape))


def test_a_turned_end_section_keeps_its_keys_and_its_frame():
    p = rect_to_rect(turn=30 * deg)
    built = evaluate(p)
    assert_all_faces_tagged(built.body)
    side = one(built, p.transition.side["+u"])
    c, s = math.cos(math.radians(30)), math.sin(math.radians(30))
    assert on_face(side, (20, 0, 0))  # the first section's +u edge's midpoint
    assert on_face(side, (10 * c, 10 * s, 30))  # the turned second section's +u edge's midpoint
    assert not on_face(side, (-10 * s, 10 * c, 30))  # its +v edge's midpoint is not on it
    # twisted: the sides are not planar, so the volume is the prismatoid of the corners (exact integration)
    assert exact_volume(built.body.shape) == pytest.approx(
        prismatoid(rect_corners(40, 40), rect_corners(20, 20, 30), 30), rel=1e-9)
    # the end cap's frame turns with its section
    assert_frame(built.frame_of(p.transition.end), (0, 0, 30), (c, s, 0), (-s, c, 0), Z)


def test_rect_to_circle_sides_are_only_side():
    p = part(lambda s: Loft([Sketch.rect(40 * mm, 40 * mm), Sketch.circle(10 * mm).at(0 * mm, 0 * mm, 30 * mm)]))
    built = evaluate(p)
    body = built.body
    assert is_valid(body.shape)
    assert_all_faces_tagged(body)
    sides = built.faces(p.transition.side)
    assert len(sides) == len(faces_of(body.shape)) - 2
    covered = {k for k in sides} | {k for k in built.faces(p.transition.start)} | {k for k in built.faces(p.transition.end)}
    assert len(covered) == len(faces_of(body.shape))
    with pytest.raises(UnknownRoleError):
        p.transition.side["+u"]
    close(plane_normal(one(built, p.transition.end)), Z, 1e-12)


def test_three_ruled_sections_give_one_face_per_segment():
    p = part(lambda s: Loft([Sketch.rect(40 * mm, 40 * mm), Sketch.rect(30 * mm, 30 * mm).at(0 * mm, 0 * mm, 20 * mm),
                             Sketch.rect(40 * mm, 40 * mm).at(0 * mm, 0 * mm, 40 * mm)], ruled=True))
    built = evaluate(p)
    assert_all_faces_tagged(built.body)
    faces = built.faces(p.transition.side["+u"])
    assert len(faces) == 2
    expected = (prismatoid(rect_corners(40, 40), rect_corners(30, 30), 20)
                + prismatoid(rect_corners(30, 30), rect_corners(40, 40), 20))
    assert volume(built.body.shape) == pytest.approx(expected, rel=1e-12)
    normals = sorted(plane_normal(k.face) for k in faces)
    close(normals[0], unit((20, 0, -5)), 1e-12)  # x from 20 in to 15 over 20 below: leaning down
    close(normals[1], unit((20, 0, 5)), 1e-12)  # x from 15 back to 20 over 20 above: leaning up
    # a tag of two faces has no one nominal frame
    assert Tag(p.transition, "side", key="+u") not in built.body.frames


def test_circle_to_a_turned_circle_is_still_a_cone():
    """A circle's seam turns with its section; the loft lines the seams up
    (a circle has no key to pair), so the side is the frustum's cone."""
    p = part(lambda s: Loft([Sketch.circle(20 * mm), Sketch.circle(10 * mm).at(0 * mm, 0 * mm, 30 * mm, turn=90 * deg)]))
    built = evaluate(p)
    side = one(built, p.transition.side)
    assert kind(side) == GeomAbs_Cone
    assert volume(built.body.shape) == pytest.approx(math.pi * 30 / 3 * (400 + 200 + 100), rel=1e-9)
    assert_frame(built.frame_of(p.transition.end), (0, 0, 30), Y, neg(X), Z)


def test_tilted_sections_on_a_plus_x_datum():
    class Tilted(Part):
        def build(self):
            self.f = Datum.frame(normal="+x")
            self.transition = Loft([Sketch.rect(40 * mm, 20 * mm).on(self.f),
                                    Sketch.rect(20 * mm, 10 * mm).on(self.f, lift=30 * mm)])

    p = Tilted()
    built = evaluate(p)
    assert_all_faces_tagged(built.body)
    end = one(built, p.transition.end)
    close(plane_normal(end), X, 1e-12)
    close(centroid(end)[0], 30)
    assert built.frame_of(p.transition.end).n == pytest.approx(X)
    assert built.frame_of(p.transition.start).n == pytest.approx(neg(X))
    assert volume(built.body.shape) == pytest.approx(prismatoid(rect_corners(40, 20), rect_corners(20, 10), 30),
                                                     rel=1e-12)
    # the frame's u (by the face-frame rule for n +x: +y) carries the 40mm side
    x0, y0, z0, x1, y1, z1 = bounds(built.body.shape)
    close((x0, y0, z0, x1, y1, z1), (0, -20, -10, 30, 20, 10), 1e-6)


def quad_path(start_key):
    """The 20 x 10 rect as a path keyed "a" (the -v edge), "b", "c", "d"
    counterclockwise, drawn from the start of edge `start_key`."""
    corners = {"a": (-10, -5), "b": (10, -5), "c": (10, 5), "d": (-5 - 5, 5)}
    order = "abcd"
    i = order.index(start_key)
    keys = order[i:] + order[:i]
    path = Sketch.path(start=tuple(c * mm for c in corners[keys[0]]))
    for k, nxt in zip(keys[:-1], keys[1:]):
        path = path.line_to(tuple(c * mm for c in corners[nxt]), key=k)
    return path.close(key=keys[-1])


def test_paths_drawn_from_different_starts_pair_by_key():
    """Section 1 is drawn from edge c: its wire starts there, but the loft
    pairs a with a (the builder is given each wire from the same key)."""
    p = part(lambda s: Loft([quad_path("a"), quad_path("c").at(0 * mm, 0 * mm, 30 * mm, turn=10 * deg)]))
    built = evaluate(p)
    assert_all_faces_tagged(built.body)
    c, s = math.cos(math.radians(10)), math.sin(math.radians(10))
    a_face = one(built, p.transition.side["a"])
    assert on_face(a_face, (0, -5, 0))  # edge a's midpoint on the first section
    assert on_face(a_face, (5 * s, -5 * c, 30))  # and on the second, turned 10deg
    assert exact_volume(built.body.shape) == pytest.approx(
        prismatoid(rect_corners(20, 10), rect_corners(20, 10, 10), 30), rel=1e-9)


def test_a_circle_facing_the_other_way_still_makes_a_cone():
    """A circle on a frame facing -z, 30mm up: the loft runs its wire the
    same way round as the first's, so the side is the frustum's cone."""
    class Down(Part):
        def build(self):
            self.down = Datum.frame(at=(0 * mm, 0 * mm, 30 * mm), normal="-z")
            self.transition = Loft([Sketch.circle(20 * mm), Sketch.circle(10 * mm).on(self.down)])

    p = Down()
    built = evaluate(p)
    assert kind(one(built, p.transition.side)) == GeomAbs_Cone
    assert volume(built.body.shape) == pytest.approx(math.pi * 30 / 3 * (400 + 200 + 100), rel=1e-9)
    # the end's section (n -z, u -x by the face-frame rule, v +y) has the solid on its +n side, below it:
    # flipped, so n points out of the solid
    assert_frame(built.frame_of(p.transition.end), (0, 0, 30), X, Y, Z)
    close(plane_normal(one(built, p.transition.end)), Z, 1e-12)


def test_a_keyed_section_facing_the_other_way_is_refused():
    """A rect on a frame facing -z: its +u edge is at -x, its keys run
    clockwise seen from above; pairing them by key would cross the loft
    over, so it is refused, saying why."""
    class Down(Part):
        def build(self):
            self.down = Datum.frame(at=(0 * mm, 0 * mm, 30 * mm), normal="-z")
            self.transition = Loft([Sketch.rect(40 * mm, 40 * mm), Sketch.rect(20 * mm, 20 * mm).on(self.down)])

    with pytest.raises(KernelOpError) as exc:
        evaluate(Down())
    assert exc.value.code == "feature-failed"
    assert exc.value.cause.startswith("loft section 1 faces the other way to section 0 along the loft")


# --- refusals --------------------------------------------------------------------------------------


def _refused(p) -> KernelOpError:
    with pytest.raises(KernelOpError) as exc:
        evaluate(p)
    assert exc.value.code == "feature-failed"
    return exc.value


def test_two_sections_in_one_plane_are_refused():
    err = _refused(part(lambda s: Loft([Sketch.rect(40 * mm, 40 * mm), Sketch.rect(20 * mm, 20 * mm).at(5 * mm, 0 * mm)])))
    assert err.cause == "loft sections 0 and 1 share a plane"
    assert str(err) == "tray.transition: loft failed: loft sections 0 and 1 share a plane"


def test_crossing_sections_are_refused():
    class Crossing(Part):
        def build(self):
            self.f = Datum.frame(at=(0 * mm, 0 * mm, 5 * mm), normal="+x")
            self.transition = Loft([Sketch.rect(40 * mm, 40 * mm), Sketch.rect(20 * mm, 20 * mm).on(self.f)])

    err = _refused(Crossing())
    assert err.cause == "loft sections 0 and 1 cross"


def test_a_later_pair_is_named():
    err = _refused(part(lambda s: Loft([Sketch.rect(40 * mm, 40 * mm), Sketch.rect(30 * mm, 30 * mm).at(0 * mm, 0 * mm, 20 * mm),
                                        Sketch.rect(20 * mm, 20 * mm).at(0 * mm, 0 * mm, 20 * mm)])))
    assert err.cause == "loft sections 1 and 2 share a plane"
    # two non-neighbours in one plane that overlap are refused as crossing
    err = _refused(part(lambda s: Loft([Sketch.rect(40 * mm, 40 * mm), Sketch.rect(30 * mm, 30 * mm).at(0 * mm, 0 * mm, 20 * mm),
                                        Sketch.rect(20 * mm, 20 * mm).at(0 * mm, 0 * mm, 0 * mm)])))
    assert err.cause == "loft sections 0 and 2 cross"


def test_a_keyed_loft_whose_sides_cross_is_refused():
    """40 x 20 into 20 x 40 turned 150deg, keyed: the section halfway has
    negative area by the corners (it turns inside out), so the sides
    cross."""
    bottom, top = rect_corners(40, 20), rect_corners(20, 40, 150)
    assert shoelace([((a[0] + b[0]) / 2, (a[1] + b[1]) / 2) for a, b in zip(bottom, top)]) < 0
    err = _refused(part(lambda s: Loft([Sketch.rect(40 * mm, 20 * mm),
                                        Sketch.rect(20 * mm, 40 * mm).at(0 * mm, 0 * mm, 30 * mm, turn=150 * deg)])))
    assert err.cause == ("loft sides cross each other between sections 0 and 1 (a keyed loft pairs each key's edges: "
                         "turn the sections less, or use sketches with different keys)")


def test_a_square_turned_150deg_is_twisted_but_does_not_cross():
    """A square into a smaller square turned 150deg: every section along it
    is a square (a similarity of the first), so the sides never cross; the
    keyed loft is the twisted solid the keys ask for (the M2b spike)."""
    bottom, top = rect_corners(40, 40), rect_corners(20, 20, 150)
    p = part(lambda s: Loft([Sketch.rect(40 * mm, 40 * mm),
                             Sketch.rect(20 * mm, 20 * mm).at(0 * mm, 0 * mm, 30 * mm, turn=150 * deg)]))
    built = evaluate(p)
    assert is_valid(built.body.shape)
    assert exact_volume(built.body.shape) == pytest.approx(prismatoid(bottom, top, 30), rel=1e-9)
    assert exact_volume(built.body.shape) == pytest.approx(13071.797, abs=1e-3)


def test_a_later_segment_that_crosses_is_named():
    err = _refused(part(lambda s: Loft([
        Sketch.rect(40 * mm, 40 * mm), Sketch.rect(40 * mm, 20 * mm).at(0 * mm, 0 * mm, 20 * mm),
        Sketch.rect(20 * mm, 40 * mm).at(0 * mm, 0 * mm, 50 * mm, turn=150 * deg)], ruled=True)))
    assert err.cause.startswith("loft sides cross each other between sections 1 and 2")


# --- fix round 1: non-adjacent coplanar sections, mixed-kind seams, the key-order hint ----------------


class Arch(Part):
    """Three circles: up from z = 0, over at (50, 0, 40) facing +x, and down
    to (100, 0, 0) facing -z: sections 0 and 2 lie in one plane, 100mm
    apart, which is fine (only neighbours may not share a plane)."""
    ruled = False

    def build(self):
        self.over = Datum.frame(at=(50 * mm, 0 * mm, 40 * mm), normal="+x")
        self.down = Datum.frame(at=(100 * mm, 0 * mm, 0 * mm), normal="-z")
        self.arch = Loft([Sketch.circle(10 * mm), Sketch.circle(10 * mm).on(self.over),
                          Sketch.circle(10 * mm).on(self.down)], ruled=self.ruled)


class RuledArch(Arch):
    ruled = True


def tight_bounds(shape):
    from OCP.Bnd import Bnd_Box
    from OCP.BRepBndLib import BRepBndLib

    box = Bnd_Box()
    BRepBndLib.AddOptimal_s(shape, box, False, False)
    lo, hi = box.CornerMin(), box.CornerMax()
    return (lo.X(), lo.Y(), lo.Z(), hi.X(), hi.Y(), hi.Z())


def ruled_volume(a, b, n=400, m=20):
    """The volume a ruled band from the closed curve `a(t)` to `b(t)`
    (points joined at equal t) contributes by the divergence theorem,
    1/3 of the integral of S . (S_t x S_s), by the midpoint rule; its caps
    are left to the caller."""
    total, h = 0.0, 1e-7
    for i in range(n):
        t = (i + 0.5) * 2 * math.pi / n
        pa, pb, qa, qb = a(t), b(t), a(t + h), b(t + h)
        for j in range(m):
            s = (j + 0.5) / m
            p = tuple((1 - s) * x + s * y for x, y in zip(pa, pb))
            q = tuple((1 - s) * x + s * y for x, y in zip(qa, qb))
            total += dot(p, cross(sub(q, p), sub(pb, pa))) / h
    return total * (2 * math.pi / n) / m / 3


def test_a_ruled_arch_whose_end_sections_share_a_plane_builds():
    """Each circle's seam is carried round the bend, so corresponding points
    join: the first circle (u +x, v +y), the middle one at (50, 0, 40)
    facing +x with its seam turned to -z (v +y), the last at (100, 0, 0)
    facing -z (u -x, v +y). The caps between the two bands cancel, and the
    end caps lie in z = 0, through the origin, adding nothing."""
    p = RuledArch()
    built = evaluate(p)
    body = built.body
    assert is_valid(body.shape) and len(solids_of(body.shape)) == 1
    assert_all_faces_tagged(body)

    def first(t):
        return (10 * math.cos(t), 10 * math.sin(t), 0.0)

    def middle(t):
        return (50.0, 10 * math.sin(t), 40 - 10 * math.cos(t))

    def last(t):
        return (100 - 10 * math.cos(t), 10 * math.sin(t), 0.0)

    expected = abs(ruled_volume(first, middle) + ruled_volume(middle, last))
    assert exact_volume(body.shape) == pytest.approx(expected, rel=1e-6)
    close(tight_bounds(body.shape), (-10, -10, 0, 110, 10, 50), 1e-3)


def test_a_smooth_arch_whose_end_sections_share_a_plane_builds():
    p = Arch()
    built = evaluate(p)
    body = built.body
    assert is_valid(body.shape) and len(solids_of(body.shape)) == 1
    assert_all_faces_tagged(body)
    x0, y0, z0, x1, y1, z1 = tight_bounds(body.shape)
    close((x0, z0, x1), (-10, 0, 110), 0.5)  # its curved sides may bulge a little past the circles
    assert 10 - 1e-3 <= y1 < 11 and -11 < y0 <= -10 + 1e-3 and 50 - 1e-3 <= z1 < 60
    for role in ("start", "end"):
        face = one(built, getattr(p.arch, role))
        close(plane_normal(face), neg(Z), 1e-12)  # both caps face down, out of the arch
        assert built.frame_of(getattr(p.arch, role)).n == pytest.approx(neg(Z))
    close(centroid(one(built, p.arch.end)), (100, 0, 0))


def test_neighbours_in_one_plane_are_still_refused():
    class Flat(Part):
        def build(self):
            self.far = Datum.frame(at=(100 * mm, 0 * mm, 0 * mm), normal="-z")
            self.arch = Loft([Sketch.circle(10 * mm), Sketch.circle(10 * mm).on(self.far)])

    assert _refused(Flat()).cause == "loft sections 0 and 1 share a plane"


HEXAGON = dict(n=6, across_corners=40 * mm)


@pytest.mark.parametrize(("kind", "sides"), [("rect", 4), ("hexagon", 6)])
def test_a_mixed_loft_does_not_depend_on_the_circles_turn(kind, sides):
    """The circle's seam is lined up with the other section's first
    vertex, so turning the circle (which moves only its seam) changes
    nothing: the same volume, and one plain side per edge of the polygon."""
    def make(turn):
        base = Sketch.rect(40 * mm, 30 * mm) if kind == "rect" else Sketch.polygon(**HEXAGON)
        return part(lambda s: Loft([base, Sketch.circle(10 * mm).at(0 * mm, 0 * mm, 30 * mm, turn=turn * deg)]))

    volumes = []
    for turn in (0, 10, 45, 90, 137):
        p = make(turn)
        built = evaluate(p)
        assert is_valid(built.body.shape)
        assert_all_faces_tagged(built.body)
        assert len(built.faces(p.transition.side)) == sides
        volumes.append(exact_volume(built.body.shape))
    assert max(volumes) - min(volumes) <= 1e-9 * volumes[0]


def test_a_circle_first_is_lined_up_with_the_polygon_after_it():
    def volume_at(turn):
        p = part(lambda s: Loft([Sketch.circle(10 * mm).at(0 * mm, 0 * mm, 0 * mm, turn=turn * deg),
                                 Sketch.rect(40 * mm, 30 * mm).at(0 * mm, 0 * mm, 30 * mm)]))
        built = evaluate(p)
        assert len(built.faces(p.transition.side)) == 4
        return exact_volume(built.body.shape)

    a, b = volume_at(0), volume_at(137)
    assert a == pytest.approx(b, rel=1e-9)


def test_keys_placed_differently_without_a_turn_say_so():
    """Section 1 is the same rect, not turned, but keyed so that its a is
    the +v edge (section 0's a is -v): pairing by key twists it half a
    turn, and the cause says it is the keys' places, not a turn."""
    corners = [(-10, -5), (10, -5), (10, 5), (-10, 5)]

    def quad(keys):
        path = Sketch.path(start=tuple(c * mm for c in corners[0]))
        for k, nxt in zip(keys[:3], corners[1:]):
            path = path.line_to(tuple(c * mm for c in nxt), key=k)
        return path.close(key=keys[3])

    err = _refused(part(lambda s: Loft([quad("abcd"), quad("cdab").at(0 * mm, 0 * mm, 30 * mm)])))
    assert err.cause == (
        "loft sides cross each other between sections 0 and 1 (section 1's keyed edges sit at other places round "
        "it than section 0's, though it is not turned: pairing them by key twists the loft; key the edges alike "
        "round each section)")


# --- cut -------------------------------------------------------------------------------------------


class Funnelled(Part):
    def build(self):
        self.block = Box(40 * mm, 40 * mm, 20 * mm)
        self.pocket = Loft([Sketch.rect(20 * mm, 20 * mm).on(self.block.top),
                            Sketch.rect(10 * mm, 10 * mm).on(self.block.top, lift=-10 * mm)], cut=True)


def test_a_lofted_pocket():
    p = Funnelled()
    built = evaluate(p)
    body = built.body
    assert is_valid(body.shape) and len(solids_of(body.shape)) == 1
    assert_all_faces_tagged(body)
    assert volume(body.shape) == pytest.approx(32000 - 10 / 6 * (400 + 4 * 225 + 100), rel=1e-12)
    walls = {"+u": X, "-u": neg(X), "+v": Y, "-v": neg(Y)}
    for key, out in walls.items():
        wall = one(built, p.pocket.side[key])
        # a wall faces into the pocket: against the key's direction, and up (the pocket narrows downward,
        # its +u wall from x = 10 at z = 20 to x = 5 at z = 10)
        close(plane_normal(wall), unit(tuple(-10 * c + 5 * z for c, z in zip(out, Z))), 1e-12)
        assert Tag(p.pocket, "side", key=key) not in body.frames  # derived: no nominal frame
    floor = one(built, p.pocket.end)
    close(plane_normal(floor), Z, 1e-12)
    close(centroid(floor), (0, 0, 10))
    assert area(floor) == pytest.approx(100, rel=1e-12)
    with pytest.raises(UnknownReferenceError):
        built.faces(p.pocket.start)
    assert built.why_no_face(p.pocket.start) == "never produced (the cap is the pocket's opening, which has no face)"


def test_a_cut_loft_needs_a_body():
    p = part(lambda s: Loft([Sketch.rect(40 * mm, 40 * mm), Sketch.rect(20 * mm, 20 * mm).at(0 * mm, 0 * mm, 30 * mm)],
                            cut=True))
    with pytest.raises(Exception) as err:
        evaluate(p)
    assert err.value.code == "needs-body"


# --- a part pattern of a lofted part ---------------------------------------------------------------


class Funnel(Part):
    def build(self):
        self.body = Loft([Sketch.rect(30 * mm, 30 * mm), Sketch.circle(5 * mm).at(0 * mm, 0 * mm, 25 * mm)])


class Funnels(Assembly):
    def build(self):
        self.funnels = Funnel().at_each([Pose(0 * mm, 0 * mm), Pose(50 * mm, 0 * mm)])


def test_a_lofted_part_patterned_builds_its_body_once():
    result = build(Funnels(), cache=BuildCache(None))
    assert result.ok, str(result)
    assert result.built.part.funnels.count == 2
    assert result.cache["misses"] == ["funnels", "funnels.funnels[0]"]
    assert result.cache["hits"] == ["funnels.funnels[1]"]
    a = bounds(result.built.children["funnels[0]"].body.shape)
    b = bounds(result.built.children["funnels[1]"].body.shape)
    close(b, (a[0] + 50, a[1], a[2], a[3] + 50, a[4], a[5]), 1e-6)


# --- selectors -------------------------------------------------------------------------------------


def test_selectors_choose_the_caps_and_the_leaning_sides():
    p = rect_to_rect()
    built = evaluate(p)
    assert built.selected(p.transition.face("-z")).tag == p.transition.start.tag
    assert built.selected(p.transition.face("+z")).tag == p.transition.end.tag
    assert built.selected(p.transition.face("+x")).tag == p.transition.side["+u"].tag
    assert built.selected(p.transition.face("-y")).tag == p.transition.side["-v"].tag


# --- planar sides that later features use (M2b Task 4, controller decision) --------------------------


def test_a_box_placed_on_a_loft_side():
    class Boss(Part):
        def build(self):
            self.transition = Loft([Sketch.rect(40 * mm, 40 * mm),
                                    Sketch.rect(20 * mm, 20 * mm).at(0 * mm, 0 * mm, 30 * mm)])
            self.boss = Box(4 * mm, 4 * mm, 2 * mm).on(self.transition.side["+u"])

    p = Boss()
    built = evaluate(p)
    assert is_valid(built.body.shape)
    assert volume(built.body.shape) == pytest.approx(28000 + 32, rel=1e-12)
    n = unit(cross((0, 1, 0), (-10, 0, 30)))
    top = one(built, p.boss.top)
    close(plane_normal(top), n, 1e-9)
    # the side's centroid (the trapezoid's: its parallel sides 40 and 20 apart 30 along z) lifted 2mm along n
    zc = 30 * (40 + 2 * 20) / (3 * (40 + 20))
    base = (20 - 10 * zc / 30, 0, zc)
    close(centroid(top), tuple(b + 2 * c for b, c in zip(base, n)), 1e-9)


def test_a_draft_tilts_a_loft_side():
    from aicad.kernel import faceops
    from aicad.kernel.frames import WORLD

    p = rect_to_rect()
    body = evaluate(p).body
    faces = body.ref(p.transition, "side", key="+u")
    drafted = faceops.draft(body, [("side[+u]", faces)], 3, WORLD, "draft")
    assert is_valid(drafted.shape)
    face = drafted.ref(p.transition, "side", key="+u").one().face
    assert kind(face) == GeomAbs_Plane
    # the kernel's draft sets the face's angle from the pull direction (+z, the neutral plane's n): 3deg,
    # where it was atan(10 / 30) = 18.43deg; it still faces +x
    n = plane_normal(face)
    assert math.degrees(math.asin(abs(n[2]))) == pytest.approx(3, abs=1e-9)
    close(unit((n[0], n[1], 0.0)), X, 1e-12)


def test_a_shell_opens_a_loft_side():
    class Hollow(Part):
        def build(self):
            self.transition = Loft([Sketch.rect(40 * mm, 40 * mm),
                                    Sketch.rect(20 * mm, 20 * mm).at(0 * mm, 0 * mm, 30 * mm)])
            self.hollow = Shell(self.transition.side["+u"], 2 * mm)

    p = Hollow()
    built = evaluate(p)
    assert is_valid(built.body.shape)
    assert volume(built.body.shape) < 28000 / 2
    assert len(built.faces(p.transition.side["+u"])) == 0
    assert built.faces(p.hollow.rim)
    inner = built.faces(p.hollow.inner(p.transition.side["-u"])).one().face
    assert kind(inner) == GeomAbs_Plane


# --- the sweep: each keyed side faces its key's direction --------------------------------------------


_rng = random.Random("m2b-loft")
SIZES = []
for _ in range(20):
    du0, dv0 = _rng.uniform(10, 60), _rng.uniform(10, 60)
    s = _rng.uniform(0.2, 1.5)
    SIZES.append((du0, dv0, du0 * s, dv0 * _rng.uniform(0.2, 1.5), _rng.uniform(5, 50), _rng.uniform(-180, 180)))


@pytest.mark.parametrize("i", range(20))
def test_each_keyed_side_faces_its_keys_direction(i):
    du0, dv0, du1, dv1, h, turn = SIZES[i]
    p = part(lambda s: Loft([Sketch.rect(du0 * mm, dv0 * mm).at(0 * mm, 0 * mm, 0 * mm, turn=turn * deg),
                             Sketch.rect(du1 * mm, dv1 * mm).at(0 * mm, 0 * mm, h * mm, turn=turn * deg)]))
    built = evaluate(p)
    assert_all_faces_tagged(built.body)
    c, s = math.cos(math.radians(turn)), math.sin(math.radians(turn))
    u, v = (c, s, 0.0), (-s, c, 0.0)
    for key, direction in (("+u", u), ("-u", neg(u)), ("+v", v), ("-v", neg(v))):
        face = one(built, p.transition.side[key])
        assert kind(face) == GeomAbs_Plane
        n = plane_normal(face)
        horizontal = unit((n[0], n[1], 0.0))
        close(horizontal, direction, 1e-9)
        close(built.frame_of(p.transition.side[key]).n, n, 1e-12)
    assert volume(built.body.shape) == pytest.approx(
        prismatoid(rect_corners(du0, dv0), rect_corners(du1, dv1), h), rel=1e-9)


# --- paths, inspect, the tree and the cache ---------------------------------------------------------


def test_paths_name_a_keyed_lofts_sides_and_refuse_an_unkeyed_ones():
    from aicad.errors import AicadError
    from aicad.paths import resolve, valid_paths

    p = rect_to_rect().record()
    assert resolve(p, "tray.transition.side[+u]").tag == p.transition.side["+u"].tag
    assert "tray.transition.side[-v]" in valid_paths(p)
    q = part(lambda s: Loft([Sketch.rect(40 * mm, 40 * mm), Sketch.circle(10 * mm).at(0 * mm, 0 * mm, 30 * mm)])).record()
    assert "tray.transition.side" in valid_paths(q)
    assert not any("side[" in path for path in valid_paths(q))
    with pytest.raises(AicadError) as err:
        resolve(q, "tray.transition.side[+u]")
    assert err.value.code == "unknown-path"
    assert "its sections have different keys, so its sides are only side" in str(err.value)


def test_inspect_and_the_tree_list_a_lofts_roles():
    from aicad.kernel.query import feature_faces
    from aicad.tree import part_tree

    p = rect_to_rect()
    built = evaluate(p)
    rows = {row["role"]: row for row in feature_faces(built, p.transition)}
    assert list(rows) == ["start", "end", "side[+u]", "side[-u]", "side[+v]", "side[-v]"]
    assert all(row["faces"] == 1 for row in rows.values())
    node = next(n for n in part_tree(p.record())["features"] if n["name"] == "transition")
    assert node["type"] == "Loft" and node["roles"] == ["start", "end", "side[+u]", "side[-u]", "side[+v]", "side[-v]"]


def test_a_lofts_tags_and_frames_survive_the_cache_round_trip():
    from aicad.kernel.serialize import dump_tagged, graph_paths, load_tagged

    p = rect_to_rect(turn=0 * deg)
    body = evaluate(p).body
    path_of, node_of = graph_paths(p)
    loaded = load_tagged(dump_tagged(body, path_of), node_of)
    assert loaded.table.all_tags() == body.table.all_tags()
    assert set(loaded.frames) == set(body.frames)
    for tag, a in body.frames.items():
        b = loaded.frames[tag]
        for x, y in zip((a.origin, a.u, a.v, a.n), (b.origin, b.u, b.v, b.n)):
            close(x, y, 1e-12)
    assert all(kind(f) == GeomAbs_Plane for f in faces_of(loaded.shape))


def test_the_specs_tapered_through_pocket_recipe():
    """Spec §3.4: both sections on the top, the far one pushed through with
    lift, a through pocket whose floor would be the block's bottom: no
    floor, the prismatoid removed."""
    class Through(Part):
        def build(self):
            self.block = Box(40 * mm, 40 * mm, 20 * mm)
            self.pocket = Loft([Sketch.rect(20 * mm, 20 * mm).on(self.block.top),
                                Sketch.rect(10 * mm, 10 * mm).on(self.block.top, lift=-20 * mm)], cut=True)

    p = Through()
    built = evaluate(p)
    assert is_valid(built.body.shape)
    assert volume(built.body.shape) == pytest.approx(
        32000 - prismatoid(rect_corners(20, 20), rect_corners(10, 10), 20), rel=1e-12)
    assert len(built.faces(p.pocket.side["+u"])) == 1

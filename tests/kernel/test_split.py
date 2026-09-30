"""`Split` through the DSL (M2b Task 5, spec §3.4, the §8.8 "Split
pieces" row): pieces on their side of the plane under a sweep of datum
heights, the source resolving to every piece, the volume unchanged; misses
named per face; tilted and turned planes; curved, holed and non-convex
faces; a pattern's instances; later fuses, cuts, selectors and shells;
the M0 scenarios on a piece; a 40-face guard.

Every expected value is computed here, never from `faceops`, `explain`,
`frames`, `sweeps` or `evaluate._*` helpers (the M2a review, finding 6):
a piece's side of the plane comes from its vertices (or, for a curved
band, points sampled on it) against the plane written in the test, while
the kernel classifies by centroid; areas and volumes from closed forms."""
import math
import random
import time

import pytest
from OCP.BRep import BRep_Tool
from OCP.BRepAdaptor import BRepAdaptor_Surface
from OCP.BRepTools import BRepTools
from OCP.GeomAbs import GeomAbs_C0, GeomAbs_Cylinder, GeomAbs_Plane

from aicad import Assembly, Box, Cylinder, Datum, Extrude, Fillet, Length, Part, Shell, Sketch, Split, deg, mm
from aicad.cache import BuildCache
from aicad.kernel import evaluate as evaluate_module
from aicad.kernel.evaluate import evaluate
from aicad.kernel.faces import area, edges_of, faces_of, is_planar, is_valid, plane_normal, solids_of, vertices_of, volume
from aicad.kernel.tagged import KernelOpError
from aicad.refs.faceset import ReferenceCardinalityError, ReferenceDiagnostic, UnknownReferenceError
from aicad.refs.tags import Tag
from tests.kernel.invariants import assert_all_faces_tagged

X, Y, Z = (1.0, 0.0, 0.0), (0.0, 1.0, 0.0), (0.0, 0.0, 1.0)
EPS = 1e-9


# --- arithmetic and oracles, written here ----------------------------------------------------------


def dot(a, b):
    return sum(x * y for x, y in zip(a, b))


def sub(a, b):
    return tuple(x - y for x, y in zip(a, b))


def unit(a):
    n = math.sqrt(dot(a, a))
    return tuple(c / n for c in a)


def points(face):
    """The face's vertices."""
    out = []
    for v in vertices_of(face):
        p = BRep_Tool.Pnt_s(v)
        out.append((p.X(), p.Y(), p.Z()))
    return out


def samples(face, n=9):
    """Points on `face`'s surface over its UV bounds (a curved band's
    vertices lie only on its seam), plus its vertices."""
    surface = BRepAdaptor_Surface(face)
    u0, u1, v0, v1 = BRepTools.UVBounds_s(face)
    out = points(face)
    for i in range(n):
        for j in range(n):
            p = surface.Value(u0 + (u1 - u0) * i / (n - 1), v0 + (v1 - v0) * j / (n - 1))
            out.append((p.X(), p.Y(), p.Z()))
    return out


def signed(p, origin, n):
    return dot(sub(p, origin), n)


def assert_side(keys, origin, n, side, pts=points, tol=EPS):
    """Every point of every face in `keys` lies on `side` of the plane
    through `origin` with unit normal `n`, within `tol`."""
    assert len(keys) > 0
    for key in keys:
        for p in pts(key.face):
            d = signed(p, origin, n)
            assert (d >= -tol) if side == "above" else (d <= tol), (side, p, d)


def total_area(keys):
    return sum(area(k.face) for k in keys)


def faces_set(built, ref):
    return {k for k in built.faces(ref)}


def error_of(part) -> KernelOpError:
    with pytest.raises(KernelOpError) as info:
        evaluate(part)
    return info.value


# --- one face ----------------------------------------------------------------------------------------


class Block(Part):
    """A 30 x 20 x 10 rect extrude, its side[+u] (x = 15) split at z = h."""

    h: Length = 4 * mm

    def build(self):
        self.body = Extrude(Sketch.rect(30 * mm, 20 * mm), 10 * mm)
        self.cut_at = Datum.offset(self.origin, self.h)
        self.split = Split(self.body.side["+u"], at=self.cut_at)


def test_one_face_splits_into_a_below_and_an_above_piece():
    p = Block()
    built = evaluate(p)
    body = built.body
    assert is_valid(body.shape) and len(solids_of(body.shape)) == 1
    assert_all_faces_tagged(body)
    side = p.body.side["+u"]
    assert len(built.faces(side)) == 2
    below = built.faces(p.split.below(side))
    above = built.faces(p.split.above(side))
    assert len(below) == 1 and len(above) == 1
    assert area(below.one().face) == pytest.approx(80, rel=1e-12)
    assert area(above.one().face) == pytest.approx(120, rel=1e-12)
    assert_side(below, (0, 0, 4), Z, "below")
    assert_side(above, (0, 0, 4), Z, "above")
    assert faces_set(built, side) == set(below) | set(above)
    assert faces_set(built, p.split.below) == set(below)
    assert faces_set(built, p.split.above) == set(above)
    assert volume(body.shape) == pytest.approx(6000, rel=1e-9)
    frame = body.frames[Tag(p.body, "side", key="+u")]  # the source keeps its nominal frame, now over 2 faces
    assert frame.n == pytest.approx(X, abs=1e-12)
    assert frame.origin == pytest.approx((15, 0, 5), abs=1e-9)
    # the pieces are derived faces: no nominal frame of their own
    assert Tag(p.split, "below") not in body.frames
    assert Tag(p.split, "below", source=side.tag) not in body.frames


def test_the_edge_between_the_pieces_is_a_crease():
    """The new edge between the two pieces of one face is C0, so a later
    draft of one piece does not spread to its sibling (the spike)."""
    p = Block()
    built = evaluate(p)
    below = built.faces(p.split.below(p.body.side["+u"])).one().face
    above = built.faces(p.split.above(p.body.side["+u"])).one().face
    shared = [e for e in edges_of(below) if any(e.IsSame(x) for x in edges_of(above))]
    assert len(shared) == 1
    assert BRep_Tool.Continuity_s(shared[0], below, above) == GeomAbs_C0


HEIGHTS = sorted(random.Random("m2b-split").uniform(0.1, 9.9) for _ in range(20))


@pytest.mark.parametrize("h", HEIGHTS)
def test_a_sweep_of_datum_heights_keeps_the_pieces_on_their_sides(h):
    p = Block(h=h * mm)
    built = evaluate(p)
    side = p.body.side["+u"]
    below, above = built.faces(p.split.below(side)), built.faces(p.split.above(side))
    assert_side(below, (0, 0, h), Z, "below")
    assert_side(above, (0, 0, h), Z, "above")
    assert total_area(below) == pytest.approx(20 * h, rel=1e-9)
    assert total_area(above) == pytest.approx(20 * (10 - h), rel=1e-9)
    assert faces_set(built, side) == set(below) | set(above)
    assert volume(built.body.shape) == pytest.approx(6000, rel=1e-9)
    assert_all_faces_tagged(built.body)


# --- the post ------------------------------------------------------------------------------------------


class Post(Part):
    def build(self):
        self.stock = Extrude(Sketch.rect(40 * mm, 40 * mm), 1600 * mm)
        self.knee = Datum.offset(self.origin, 150 * mm)
        self.split = Split([self.stock.side["+u"], self.stock.side["+v"]], at=self.knee)


def test_the_posts_two_inner_faces_split_at_the_knee():
    p = Post()
    built = evaluate(p)
    assert len(built.faces(p.split.below)) == 2
    assert len(built.faces(p.split.above)) == 2
    below = built.faces(p.split.below(p.stock.side))  # a set ref as the source: every side's pieces
    assert len(below) == 2
    assert set(below) == set(built.faces(p.split.below))
    assert_side(below, (0, 0, 150), Z, "below")
    assert total_area(below) == pytest.approx(2 * 40 * 150, rel=1e-9)
    assert volume(built.body.shape) == pytest.approx(40 * 40 * 1600, rel=1e-9)


def test_pieces_of_a_face_never_split_are_never_produced():
    p = Post()
    built = evaluate(p)
    ref = p.split.below(p.stock.side["-u"])
    with pytest.raises(UnknownReferenceError):
        built.faces(ref)
    assert built.why_no_face(ref) == ("never produced (post.split splits post.stock.side[+u] and post.stock.side[+v]; "
                                      "post.stock.side[-u] is not among them)")


# --- no effect, per face -------------------------------------------------------------------------------


def test_a_face_the_plane_misses_is_named_alone():
    class Miss(Part):
        def build(self):
            self.body = Extrude(Sketch.rect(30 * mm, 20 * mm), 10 * mm)
            self.cut_at = Datum.offset(self.origin, 4 * mm)
            self.split = Split([self.body.side["+u"], self.body.end], at=self.cut_at)

    err = error_of(Miss())
    assert err.code == "no-effect"
    assert err.path == "miss.split"
    assert err.message == "miss.cut_at misses miss.body.end (the face lies 6mm above the plane)"


def test_every_missed_face_is_named():
    class Misses(Part):
        def build(self):
            self.body = Extrude(Sketch.rect(30 * mm, 20 * mm), 10 * mm)
            self.cut_at = Datum.offset(self.origin, 4 * mm)
            self.split = Split([self.body.end, self.body.side["+u"], self.body.start], at=self.cut_at)

    err = error_of(Misses())
    assert err.code == "no-effect"
    assert err.message == ("misses.cut_at misses misses.body.end (the face lies 6mm above the plane); "
                           "misses.cut_at misses misses.body.start (the face lies 4mm below the plane)")


def test_a_face_in_the_plane_is_no_effect():
    class InPlane(Part):
        def build(self):
            self.body = Extrude(Sketch.rect(30 * mm, 20 * mm), 10 * mm)
            self.cut_at = Datum.offset(self.origin, 10 * mm)
            self.split = Split(self.body.end, at=self.cut_at)

    err = error_of(InPlane())
    assert err.code == "no-effect"
    assert err.message == "in_plane.cut_at misses in_plane.body.end (the face lies in the plane)"


def test_a_face_that_only_touches_the_plane_is_no_effect():
    class Touch(Part):
        def build(self):
            self.body = Extrude(Sketch.rect(30 * mm, 20 * mm), 10 * mm)
            self.split = Split(self.body.side["+u"], at=self.origin)

    err = error_of(Touch())
    assert err.code == "no-effect"
    assert err.message == "touch.origin misses touch.body.side[+u] (the face lies above the plane, touching it)"


def test_a_set_ref_names_each_missed_face_by_its_key():
    class Sides(Part):
        def build(self):
            self.body = Extrude(Sketch.rect(30 * mm, 20 * mm), 10 * mm)
            self.cut_at = Datum.frame(normal="+x", at=(0 * mm, 0 * mm, 0 * mm))
            self.split = Split(self.body.side, at=self.cut_at)

    err = error_of(Sides())
    assert err.code == "no-effect"
    assert err.message == ("sides.cut_at misses sides.body.side[+u] (the face lies 15mm above the plane); "
                           "sides.cut_at misses sides.body.side[-u] (the face lies 15mm below the plane)")


def test_a_curved_plane_is_not_planar():
    class Curved(Part):
        def build(self):
            self.body = Extrude(Sketch.rect(30 * mm, 20 * mm), 10 * mm)
            self.peg = Cylinder(2 * mm, 5 * mm).on(self.body.end)
            self.split = Split(self.body.side["+u"], at=self.peg.side)

    err = error_of(Curved())
    assert err.code == "not-planar"


# --- tilted and turned planes ------------------------------------------------------------------------


def test_a_tilted_plane_classifies_by_its_own_normal():
    class Tilted(Part):
        def build(self):
            self.body = Extrude(Sketch.rect(30 * mm, 20 * mm), 10 * mm)
            self.cut_at = Datum.frame(at=(0 * mm, 0 * mm, 5 * mm), normal=(1, 0, 1))
            self.split = Split(self.body.side["-v"], at=self.cut_at)

    p = Tilted()
    built = evaluate(p)
    n = unit((1, 0, 1))
    side = p.body.side["-v"]
    below, above = built.faces(p.split.below(side)), built.faces(p.split.above(side))
    assert_side(below, (0, 0, 5), n, "below")
    assert_side(above, (0, 0, 5), n, "above")
    # the face y = -10, x in [-15, 15], z in [0, 10]; below is x + z < 5: the integral of (20 - z) dz over [0, 10]
    assert total_area(below) == pytest.approx(150, rel=1e-9)
    assert total_area(above) == pytest.approx(150, rel=1e-9)
    # the corner (15, -10, 10) is above, (-15, -10, 0) below: never swapped
    assert any(p_ == pytest.approx((15, -10, 10)) for k in above for p_ in points(k.face))
    assert any(p_ == pytest.approx((-15, -10, 0)) for k in below for p_ in points(k.face))
    assert volume(built.body.shape) == pytest.approx(6000, rel=1e-9)


class TiltedChild(Part):
    def build(self):
        self.body = Extrude(Sketch.rect(30 * mm, 20 * mm), 10 * mm)
        self.cut_at = Datum.frame(at=(0 * mm, 0 * mm, 5 * mm), normal=(1, 0, 1))
        self.split = Split(self.body.side["-v"], at=self.cut_at)


def test_a_turned_part_keeps_its_pieces_relative_to_the_part():
    """The tilted split in a child placed turned 30deg about z: the placed
    pieces are the unturned ones turned 30deg (the plane's normal turned
    here, by hand), and the child's own body is unchanged."""
    class Kit(Assembly):
        def build(self):
            self.child = TiltedChild().at(0 * mm, 0 * mm, turn=30 * deg)

    kit = Kit()
    built = evaluate(kit)
    child = built.children["child"]
    part = kit.child
    c, s = math.cos(math.radians(30)), math.sin(math.radians(30))
    n = unit((c, s, 1))  # (1, 0, 1) turned 30deg about z
    side = part.body.side["-v"]
    below, above = child.faces(part.split.below(side)), child.faces(part.split.above(side))
    assert_side(below, (0, 0, 5), n, "below", tol=1e-7)
    assert_side(above, (0, 0, 5), n, "above", tol=1e-7)
    assert total_area(below) == pytest.approx(150, rel=1e-9)
    # as modelled, the child's pieces are the unturned ones
    local = child.local_body
    from aicad.refs.faceset import resolve
    lb = resolve(local.table, part.split.below(side).tag)
    assert_side(lb, (0, 0, 5), unit((1, 0, 1)), "below")


def test_a_plane_from_a_turned_boxs_face_turns_with_it():
    """A box turned 30deg in its part; the plane is its side[+u] moved 5mm
    in. The pieces of its side[-v] are classified by the turned normal
    (cos 30, sin 30, 0), computed here, never by the world's +x."""
    class Turned(Part):
        def build(self):
            self.body = Box(30 * mm, 20 * mm, 10 * mm).at(0 * mm, 0 * mm, turn=30 * deg)
            self.cut_at = Datum.offset(self.body.side["+u"], -5 * mm)
            self.split = Split(self.body.side["-v"], at=self.cut_at)

    p = Turned()
    built = evaluate(p)
    c, s = math.cos(math.radians(30)), math.sin(math.radians(30))
    n = (c, s, 0.0)
    origin = (10 * c, 10 * s, 5)  # side[+u]'s centre (15 along the turned u) moved 5 back along n
    side = p.body.side["-v"]
    below, above = built.faces(p.split.below(side)), built.faces(p.split.above(side))
    assert_side(below, origin, n, "below", tol=1e-7)
    assert_side(above, origin, n, "above", tol=1e-7)
    assert total_area(above) == pytest.approx(5 * 10, rel=1e-9)
    assert total_area(below) == pytest.approx(25 * 10, rel=1e-9)


# --- curved, holed and non-convex faces -------------------------------------------------------------


def test_a_cylinders_side_splits_into_two_bands():
    class Can(Part):
        def build(self):
            self.can = Cylinder(10 * mm, 20 * mm)
            self.mid = Datum.offset(self.origin, 10 * mm)
            self.split = Split(self.can.side, at=self.mid)

    p = Can()
    built = evaluate(p)
    below, above = built.faces(p.split.below(p.can.side)), built.faces(p.split.above(p.can.side))
    assert len(below) == 1 and len(above) == 1
    for keys in (below, above):
        assert BRepAdaptor_Surface(keys.one().face).GetType() == GeomAbs_Cylinder
        assert area(keys.one().face) == pytest.approx(math.pi * 10 * 20, rel=1e-9)
    assert_side(below, (0, 0, 10), Z, "below", pts=samples, tol=1e-7)
    assert_side(above, (0, 0, 10), Z, "above", pts=samples, tol=1e-7)
    assert volume(built.body.shape) == pytest.approx(math.pi * 100 * 20, rel=1e-9)


def test_a_plane_through_a_cylinders_axis_gives_three_pieces():
    """The seam (at the sketch frame's +u, x > 0) splits the above piece:
    `above(ref)` is a set of 2 faces, `below(ref)` of 1."""
    class Can(Part):
        def build(self):
            self.can = Cylinder(10 * mm, 20 * mm)
            self.cut_at = Datum.frame(normal="+x")
            self.split = Split(self.can.side, at=self.cut_at)

    p = Can()
    built = evaluate(p)
    below, above = built.faces(p.split.below(p.can.side)), built.faces(p.split.above(p.can.side))
    assert len(above) == 2 and len(below) == 1
    assert total_area(above) == pytest.approx(math.pi * 10 * 20, rel=1e-9)
    assert total_area(below) == pytest.approx(math.pi * 10 * 20, rel=1e-9)
    assert_side(above, (0, 0, 0), X, "above", pts=samples, tol=1e-7)
    assert_side(below, (0, 0, 0), X, "below", pts=samples, tol=1e-7)


def test_a_face_with_a_hole_splits_through_the_hole():
    class Holed(Part):
        def build(self):
            self.body = Extrude(Sketch.rect(30 * mm, 20 * mm), 10 * mm)
            self.bore = Extrude(Sketch.circle(3 * mm).on(self.body.end), cut=True)
            self.cut_at = Datum.frame(normal="+y")
            self.split = Split(self.body.end, at=self.cut_at)

    p = Holed()
    built = evaluate(p)
    below, above = built.faces(p.split.below(p.body.end)), built.faces(p.split.above(p.body.end))
    assert len(below) == 1 and len(above) == 1
    half = (30 * 20 - math.pi * 9) / 2
    assert area(below.one().face) == pytest.approx(half, rel=1e-9)
    assert area(above.one().face) == pytest.approx(half, rel=1e-9)
    assert_side(below, (0, 0, 0), Y, "below")
    assert_side(above, (0, 0, 0), Y, "above")


def test_a_non_convex_face_gives_two_pieces_on_one_side():
    """An L (arms 30 x 10 and 10 x 30) split by x + y = 22: the corner
    square lies below, so each arm's tip is its own above piece."""
    class Ell(Part):
        def build(self):
            pts = [(0 * mm, 0 * mm), (30 * mm, 0 * mm), (30 * mm, 10 * mm), (10 * mm, 10 * mm), (10 * mm, 30 * mm),
                   (0 * mm, 30 * mm)]
            self.body = Extrude(Sketch.polygon(points=pts), 5 * mm)
            self.cut_at = Datum.frame(at=(11 * mm, 11 * mm, 0 * mm), normal=(1, 1, 0))
            self.split = Split(self.body.end, at=self.cut_at)

    p = Ell()
    built = evaluate(p)
    n = unit((1, 1, 0))
    above, below = built.faces(p.split.above(p.body.end)), built.faces(p.split.below(p.body.end))
    assert len(above) == 2 and len(below) == 1
    # each tip: the integral of (8 + t) dt over [0, 10] = 130
    assert sorted(area(k.face) for k in above) == pytest.approx([130, 130], rel=1e-9)
    assert area(below.one().face) == pytest.approx(500 - 260, rel=1e-9)
    assert_side(above, (11, 11, 0), n, "above")
    assert_side(below, (11, 11, 0), n, "below")
    with pytest.raises(ReferenceCardinalityError):
        above.one()


# --- a pattern's instances ---------------------------------------------------------------------------


class Standoffs(Part):
    c_height: Length = 10 * mm

    def build(self):
        self.plate = Box(60 * mm, 20 * mm, 5 * mm)
        self.a = Box(10 * mm, 10 * mm, 10 * mm).on(self.plate.top, offset=(-22.5 * mm, 0 * mm))
        self.b = Box(10 * mm, 10 * mm, 10 * mm).on(self.plate.top, offset=(-7.5 * mm, 0 * mm))
        self.c = Box(10 * mm, 10 * mm, self.c_height).on(self.plate.top, offset=(7.5 * mm, 0 * mm))
        self.d = Box(10 * mm, 10 * mm, 10 * mm).on(self.plate.top, offset=(22.5 * mm, 0 * mm))
        self.standoffs = Cylinder(2 * mm, 6 * mm).on([self.a.top, self.b.top, self.c.top, self.d.top])
        self.cut_at = Datum.offset(self.origin, 18 * mm)
        self.split = Split(self.standoffs.side, at=self.cut_at)


def test_a_patterns_set_role_splits_every_instance():
    p = Standoffs()
    built = evaluate(p)
    below = built.faces(p.split.below(p.standoffs.side))  # a source query over the instances
    assert len(below) == 4
    assert_side(below, (0, 0, 18), Z, "below", pts=samples, tol=1e-7)
    two = built.faces(p.split.below(p.standoffs[2].side))
    assert len(two) == 1
    xs = [pt[0] for pt in samples(two.one().face)]
    assert min(xs) == pytest.approx(7.5 - 2, abs=1e-6) and max(xs) == pytest.approx(7.5 + 2, abs=1e-6)
    assert area(two.one().face) == pytest.approx(2 * math.pi * 2 * 3, rel=1e-9)


@pytest.mark.parametrize("batch", [True, False])
def test_a_missed_instance_is_named_alone(batch, monkeypatch):
    monkeypatch.setattr(evaluate_module, "BATCH_PATTERNS", batch)
    err = error_of(Standoffs(c_height=20 * mm))
    assert err.code == "no-effect"
    assert err.message == "standoffs.cut_at misses standoffs.standoffs[2].side (the face lies 7mm above the plane)"


# --- later features ----------------------------------------------------------------------------------


def test_a_later_fuse_keeps_the_pieces():
    class Capped(Block):
        def build(self):
            super().build()
            self.cap = Box(10 * mm, 10 * mm, 5 * mm).on(self.body.end)

    p = Capped()
    built = evaluate(p)
    side = p.body.side["+u"]
    assert len(built.faces(side)) == 2
    assert area(built.faces(p.split.below(side)).one().face) == pytest.approx(80, rel=1e-9)
    assert area(built.faces(p.split.above(side)).one().face) == pytest.approx(120, rel=1e-9)
    assert volume(built.body.shape) == pytest.approx(6000 + 500, rel=1e-9)


def test_a_coplanar_neighbour_never_merges_the_pieces_away():
    """A box beside the block, its +x face in side[+u]'s plane and sharing
    an edge with it: the coplanar merge keeps the crease, so each piece
    still lies on its side of the plane (by its vertices) and the source
    still names both."""
    class Beside(Block):
        def build(self):
            super().build()
            self.wing = Box(10 * mm, 10 * mm, 10 * mm).at(10 * mm, 15 * mm)

    p = Beside()
    built = evaluate(p)
    assert is_valid(built.body.shape)
    assert_all_faces_tagged(built.body)
    side = p.body.side["+u"]
    below, above = built.faces(p.split.below(side)), built.faces(p.split.above(side))
    assert_side(below, (0, 0, 4), Z, "below")
    assert_side(above, (0, 0, 4), Z, "above")
    assert set(built.faces(side)) >= set(below) | set(above)


def test_a_consumed_piece_names_its_cause_and_never_retargets():
    class Pocketed(Block):
        def build(self):
            super().build()
            # the start face's frame: n -z, u -x, v +y; a 10 x 30 rect centred at x = 15, 4mm up
            self.pocket = Extrude(Sketch.rect(10 * mm, 30 * mm).on(self.body.start, offset=(-15 * mm, 0 * mm)),
                                  4 * mm, cut=True)

    p = Pocketed()
    built = evaluate(p)
    side = p.body.side["+u"]
    below = built.faces(p.split.below(side))
    assert len(below) == 0
    assert built.why_no_face(p.split.below(side)) == "it was consumed by a later feature, pocketed.pocket"
    above = built.faces(p.split.above(side))
    assert len(above) == 1 and area(above.one().face) == pytest.approx(120, rel=1e-9)
    assert_side(above, (0, 0, 4), Z, "above")
    assert len(built.faces(p.split.below)) == 0
    assert set(built.faces(side)) == set(above)


def test_selectors_on_the_split_and_its_sources():
    p = Block()
    built = evaluate(p)
    with pytest.raises(ReferenceDiagnostic) as info:
        built.faces(p.split.face("+x"))
    assert info.value.code == "reference-cardinality"
    assert "two roles point equally close to +x: below (+x), above (+x)" in info.value.message
    piece = built.faces(p.split.below(p.body.face("+x"))).one()
    assert piece == built.faces(p.split.below(p.body.side["+u"])).one()


def test_the_post_split_has_several_normals_per_side():
    p = Post()
    built = evaluate(p)
    with pytest.raises(ReferenceDiagnostic) as info:
        built.faces(p.split.face("+x"))
    assert info.value.code == "reference-cardinality"
    assert "below: several normals" in info.value.message


def test_placing_on_a_split_face_is_reference_cardinality_never_one_piece():
    class OnSplit(Block):
        def build(self):
            super().build()
            self.boss = Box(2 * mm, 2 * mm, 2 * mm).on(self.body.face("+x"))

    with pytest.raises(ReferenceDiagnostic) as info:
        evaluate(OnSplit())
    assert info.value.code == "reference-cardinality"
    assert "got 2" in info.value.message


def test_placing_on_a_piece_uses_its_centroid():
    class OnPiece(Block):
        def build(self):
            super().build()
            self.boss = Box(2 * mm, 2 * mm, 2 * mm).on(self.split.above(self.body.side["+u"]))

    built = evaluate(OnPiece())
    frame = built.frame_of(built.part.split.above(built.part.body.side["+u"]))
    assert frame.origin == pytest.approx((15, 0, 7), abs=1e-9)
    assert frame.n == pytest.approx(X, abs=1e-12)


def test_shell_cannot_open_one_piece_alone():
    class Hollow(Part):
        def build(self):
            self.body = Extrude(Sketch.rect(30 * mm, 20 * mm), 10 * mm)
            self.cut_at = Datum.frame(normal="+x")
            self.split = Split(self.body.end, at=self.cut_at)
            self.shell = Shell(self.split.below(self.body.end), 1 * mm)

    err = error_of(Hollow())
    assert err.code == "feature-failed"
    assert err.message == ("shell cannot open hollow.split.below[hollow.body.end] alone: it is a piece of "
                           "hollow.body.end, split by hollow.split, and a shell opens whole faces only: open "
                           "hollow.body.end (every piece), or split after the shell")


def test_shell_opens_every_piece_of_a_face():
    class Hollow(Part):
        def build(self):
            self.body = Extrude(Sketch.rect(30 * mm, 20 * mm), 10 * mm)
            self.cut_at = Datum.frame(normal="+x")
            self.split = Split(self.body.end, at=self.cut_at)
            self.shell = Shell(self.body.end, 1 * mm)

    built = evaluate(Hollow())
    assert is_valid(built.body.shape)
    assert volume(built.body.shape) == pytest.approx(6000 - 28 * 18 * 9, rel=1e-9)


# --- the M0 scenarios on a piece (the spike's split.below(end) case, through the DSL) ---------------


class Halves(Part):
    """The 30 x 20 x 10 block's end split at x = 0: below is the x < 0 half."""

    def build(self):
        self.body = Extrude(Sketch.rect(30 * mm, 20 * mm), 10 * mm)
        self.cut_at = Datum.frame(normal="+x")
        self.split = Split(self.body.end, at=self.cut_at)
        self.more()

    def more(self):
        pass


def _piece(p):
    return p.split.below(p.body.end)


def _assert_on_end(face):
    assert is_planar(face) and plane_normal(face) == pytest.approx(Z, abs=1e-12)
    assert all(pt[2] == pytest.approx(10, abs=1e-9) for pt in points(face))


def test_scenario_a_piece_survives_a_cut():
    class Cut(Halves):
        def more(self):
            self.hole = Extrude(Sketch.circle(2 * mm).on(self.split.below(self.body.end)), cut=True)

    p = Cut()
    built = evaluate(p)
    face = built.faces(_piece(p)).one().face
    _assert_on_end(face)
    assert area(face) == pytest.approx(300 - math.pi * 4, rel=1e-9)


def test_scenario_a_slot_splits_a_piece():
    class Slot(Halves):
        def more(self):
            # the piece's centroid frame (u +x, v +y): a slot across it, along y
            self.slot = Extrude(Sketch.rect(2 * mm, 40 * mm).on(self.split.below(self.body.end)), 3 * mm, cut=True)

    p = Slot()
    built = evaluate(p)
    faces = built.faces(_piece(p))
    assert len(faces) == 2
    for k in faces:
        _assert_on_end(k.face)
    with pytest.raises(ReferenceCardinalityError, match=r"split by 'slot.slot'"):
        faces.one()


def test_scenario_a_piece_cut_away_is_consumed():
    class Slab(Halves):
        def more(self):
            # exactly the piece, x in [-15, 0], from its centroid frame
            self.slab = Extrude(Sketch.rect(15 * mm, 30 * mm).on(self.split.below(self.body.end)), 3 * mm, cut=True)

    p = Slab()
    built = evaluate(p)
    assert len(built.faces(_piece(p))) == 0
    assert built.why_no_face(_piece(p)) == "it was consumed by a later feature, slab.slab"
    assert len(built.faces(p.split.above(p.body.end))) == 1


def test_scenario_a_plate_flush_with_the_pieces_keeps_them():
    """A plate whose top lies in the end's plane and covers it: the split's
    crease is kept, so each piece stays its own face (it no longer merges
    into the plate's top, as it did before `fuse` kept split edges)."""
    class Plate(Halves):
        def more(self):
            self.plate = Box(120 * mm, 120 * mm, 5 * mm).at(0 * mm, 0 * mm, 5 * mm)

    p = Plate()
    built = evaluate(p)
    assert is_valid(built.body.shape)
    face = built.faces(_piece(p)).one().face
    _assert_on_end(face)
    assert area(face) == pytest.approx(300, rel=1e-9)
    assert len(built.faces(p.body.end)) == 2


def test_scenario_a_fillet_on_a_pieces_outer_edge():
    class Round(Halves):
        def more(self):
            self.round = Fillet(1 * mm, edges_between=(self.split.below(self.body.end), self.body.side["-u"]))

    p = Round()
    built = evaluate(p)
    face = built.faces(_piece(p)).one().face
    _assert_on_end(face)
    assert area(face) == pytest.approx(300 - 1 * 20, rel=1e-9)


# --- cache, paths, inspect ----------------------------------------------------------------------------


def test_the_pieces_survive_the_cache_round_trip():
    from aicad.kernel.serialize import dump_tagged, graph_paths, load_tagged

    p = Block()
    body = evaluate(p).body
    path_of, node_of = graph_paths(p)
    loaded = load_tagged(dump_tagged(body, path_of), node_of)
    assert loaded.table.all_tags() == body.table.all_tags()
    assert set(loaded.frames) == set(body.frames)
    below = [k.face for k in loaded.table.faces_with(Tag(p.split, "below", source=Tag(p.body, "side", key="+u")))]
    above = [k.face for k in loaded.table.faces_with(Tag(p.split, "above", source=Tag(p.body, "side", key="+u")))]
    assert len(below) == 1 and len(above) == 1
    shared = [e for e in edges_of(below[0]) if any(e.IsSame(x) for x in edges_of(above[0]))]
    assert BRep_Tool.Continuity_s(shared[0], below[0], above[0]) == GeomAbs_C0


def test_a_cached_build_resolves_the_pieces():
    from aicad import build

    cache = BuildCache(None)
    first = build(Block(), cache=cache)
    second = build(Block(), cache=cache)
    assert first.ok and second.ok, (str(first), str(second))
    assert second.cache["hits"] == ["block"]
    p = second.built.part
    assert area(second.built.faces(p.split.below(p.body.side["+u"])).one().face) == pytest.approx(80, rel=1e-9)


def test_inspect_lists_the_pieces():
    from aicad.kernel.query import feature_faces

    p = Post()
    built = evaluate(p)
    rows = {row["path"]: row for row in feature_faces(built, p.split)}
    assert rows["post.split.below"]["faces"] == 2
    assert rows["post.split.above"]["faces"] == 2
    assert rows["post.split.below[post.stock.side[+u]]"]["faces"] == 1
    assert rows["post.split.above[post.stock.side[+v]]"]["faces"] == 1


# --- the guard -----------------------------------------------------------------------------------------


def test_forty_sides_split_and_fused_in_time():
    class Gon(Part):
        def build(self):
            self.prism = Extrude(Sketch.polygon(40, across_flats=50 * mm), 30 * mm)
            self.mid = Datum.offset(self.origin, 15 * mm)
            self.split = Split(self.prism.side, at=self.mid)
            self.cap = Box(10 * mm, 10 * mm, 5 * mm).on(self.prism.end)

    p = Gon()
    start = time.perf_counter()
    built = evaluate(p)
    elapsed = time.perf_counter() - start
    assert elapsed < 5, elapsed
    assert len(built.faces(p.split.below)) == 40
    assert len(built.faces(p.split.above)) == 40
    assert len(built.faces(p.prism.side)) == 80
    assert_all_faces_tagged(built.body)


def test_a_set_ref_source_names_a_shells_inner_faces_of_every_side():
    """The same source matching as a split's (`Tag.matches`, M2b Task 5):
    `shell.inner(box.side)` names the inner wall of every side."""
    class Tray(Part):
        def build(self):
            self.box = Box(30 * mm, 20 * mm, 10 * mm)
            self.shell = Shell(self.box.top, 1 * mm)

    p = Tray()
    built = evaluate(p)
    assert len(built.faces(p.shell.inner(p.box.side))) == 4
    assert len(built.faces(p.shell.inner(p.box.side["+u"]))) == 1

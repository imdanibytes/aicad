"""Evaluating DSL parts: placement, holes, fillets, shells, mates."""
import math

import pytest

from aicad.core.features import Box, Cylinder, Fillet, Holes, Shell
from aicad.core.part import Part
from aicad.core.part_joints import mate
from aicad.core.units import Length, mm
from aicad.kernel.evaluate import evaluate
from aicad.kernel.faces import area, bounds, centroid, is_planar, is_valid, plane_normal, volume
from aicad.kernel.tagged import KernelOpError
from aicad.refs.faceset import ReferenceCardinalityError
from tests.kernel.invariants import assert_all_faces_tagged


def one(built, ref):
    return built.faces(ref).one().face


class Bracket(Part):
    width: Length = 40 * mm
    wall: Length = 3 * mm

    def build(self):
        self.base = Box(self.width, 20 * mm, self.wall)
        self.upright = Box(self.width, self.wall, 30 * mm).on(self.base.top, offset=(0 * mm, 10 * mm - self.wall / 2))
        self.mount = Holes(4 * mm, at=[(-12 * mm, -3 * mm), (12 * mm, -3 * mm)]).through(self.base.top)
        self.round = Fillet(2 * mm, edges_between=(self.upright.front, self.base.top))
        self.port("floor", self.base.bottom)  # not "mount": that is the holes feature
        self.port("shelf", self.upright.front)


def test_box_defaults_to_world_origin_centred_in_xy():
    class Block(Part):
        def build(self):
            self.body = Box(10 * mm, 20 * mm, 5 * mm)

    built = evaluate(Block())
    assert bounds(built.body.shape) == pytest.approx((-5, -10, 0, 5, 10, 5), abs=1e-6)


def test_bracket_builds_valid_and_fully_tagged():
    built = evaluate(Bracket())
    assert is_valid(built.body.shape)
    assert_all_faces_tagged(built.body)


def test_on_places_box_on_face_with_offset():
    b = Bracket().record()
    built = evaluate(b)
    top = one(built, b.upright.top)
    assert plane_normal(top) == pytest.approx((0, 0, 1))
    assert centroid(top)[2] == pytest.approx(3 + 30)
    back = one(built, b.upright.back)
    assert plane_normal(back) == pytest.approx((0, 1, 0))
    assert centroid(back)[1] == pytest.approx(10)  # flush with the base's back face


def test_base_top_survives_upright_holes_and_fillet():
    b = Bracket().record()
    built = evaluate(b)
    top = one(built, b.base.top)
    assert plane_normal(top) == pytest.approx((0, 0, 1))
    assert centroid(top)[2] == pytest.approx(3)


def test_holes_have_walls_at_offsets():
    b = Bracket().record()
    built = evaluate(b)
    walls = built.faces(b.mount.wall)
    assert len(walls) == 2
    xs = sorted(round(centroid(k.face)[0], 6) for k in walls)
    assert xs == [-12, 12]
    assert all(not is_planar(k.face) for k in walls)


def test_fillet_between_named_faces():
    b = Bracket().record()
    built = evaluate(b)
    face = one(built, b.round.between(b.base.top, b.upright.front))
    assert not is_planar(face)
    assert len(built.faces(b.round.faces)) == 1


def test_fillet_on_faces_that_share_no_edge_is_no_effect():
    class Apart(Part):
        def build(self):
            self.body = Box(10 * mm, 10 * mm, 10 * mm)
            self.round = Fillet(1 * mm, edges_between=(self.body.top, self.body.bottom))

    with pytest.raises(KernelOpError) as exc:
        evaluate(Apart())
    assert exc.value.code == "no-effect"


def test_cylinder_on_side_face_points_along_normal():
    class Peg(Part):
        def build(self):
            self.body = Box(20 * mm, 20 * mm, 20 * mm)
            self.peg = Cylinder(3 * mm, 5 * mm).on(self.body.right)

    p = Peg().record()
    built = evaluate(p)
    end = one(built, p.peg.top)
    assert plane_normal(end) == pytest.approx((1, 0, 0))
    assert centroid(end) == pytest.approx((15, 0, 10))


def test_shell_inner_faces_by_source():
    class Cup(Part):
        wall: Length = 2 * mm

        def build(self):
            self.body = Box(30 * mm, 20 * mm, 15 * mm)
            self.hollow = Shell(self.body.top, self.wall)

    c = Cup().record()
    built = evaluate(c)
    floor = one(built, c.hollow.inner(c.body.bottom))
    assert plane_normal(floor) == pytest.approx((0, 0, 1))
    assert centroid(floor)[2] == pytest.approx(2)
    assert str(c.hollow.inner(c.body.bottom)) == "cup.hollow.inner[cup.body.bottom]"


def test_split_reference_error_names_paths():
    class Ribbed(Part):
        def build(self):
            self.body = Box(30 * mm, 20 * mm, 10 * mm)
            self.rib = Box(30 * mm, 4 * mm, 5 * mm).on(self.body.top)  # splits body.top in two
            self.cap = Box(5 * mm, 5 * mm, 2 * mm).on(self.body.top)

    with pytest.raises(ReferenceCardinalityError) as exc:
        evaluate(Ribbed())
    assert str(exc.value) == ("ribbed.cap: ribbed.body.top: expected 1 face, got 2 (split by 'ribbed.rib'): the "
                              "pieces' centres are (0, -6, 10); (0, 6, 10), and its frame's origin lies on none of "
                              "them; anchor it on a datum instead (self.seat = Datum.offset(...), and port or place "
                              "on that); gap(), distance() and aicad measure take its 2 pieces as they are"
                              " (aicad help addressing)")


class Plate(Part):
    def build(self):
        self.base = Box(40 * mm, 20 * mm, 3 * mm)
        self.port("bottom", self.base.bottom)
        self.port("top", self.base.top)


class Stack(Part):
    def build(self):
        self.lower = Plate()
        self.upper = Plate()
        mate(self.lower.top, self.upper.bottom)


def test_mate_puts_faces_together():
    s = Stack().record()
    built = evaluate(s)
    lower_top = one(built, s.lower.top.ref)
    upper_bottom = one(built, s.upper.bottom.ref)
    assert centroid(upper_bottom) == pytest.approx(centroid(lower_top))
    assert plane_normal(upper_bottom) == pytest.approx(tuple(-n for n in plane_normal(lower_top)))
    assert bounds(built.shape)[5] == pytest.approx(6, abs=1e-6)


def test_assembly_keeps_children_as_separate_solids():
    built = evaluate(Stack())
    assert len(built.solids()) == 2
    assert sum(volume(s.shape) for s in built.solids()) == pytest.approx(2 * 40 * 20 * 3)


@pytest.mark.parametrize("width", [30, 40, 55, 80])
@pytest.mark.parametrize("wall", [2, 3, 5])
def test_bracket_references_stable_across_params(width, wall):
    b = Bracket(width=width * mm, wall=wall * mm).record()
    built = evaluate(b)
    assert_all_faces_tagged(built.body)
    assert centroid(one(built, b.base.top))[2] == pytest.approx(wall)
    assert centroid(one(built, b.upright.top))[2] == pytest.approx(wall + 30)
    assert len(built.faces(b.mount.wall)) == 2
    assert not is_planar(one(built, b.round.between(b.base.top, b.upright.front)))


class Rod(Part):
    def build(self):
        self.body = Cylinder(5 * mm, 20 * mm)
        self.port("side", self.body.side)
        self.port("end", self.body.top)


def test_on_curved_face_is_not_planar_error():
    class Peg(Part):
        def build(self):
            self.body = Cylinder(5 * mm, 20 * mm)
            self.knob = Box(2 * mm, 2 * mm, 2 * mm).on(self.body.side)

    with pytest.raises(KernelOpError) as exc:
        evaluate(Peg())
    assert exc.value.code == "not-planar"
    assert str(exc.value) == "peg.knob: peg.body.side is curved; this needs a flat face"


def test_holes_through_curved_face_is_not_planar_error():
    class Drilled(Part):
        def build(self):
            self.body = Cylinder(5 * mm, 20 * mm)
            self.hole = Holes(2 * mm).through(self.body.side)

    with pytest.raises(KernelOpError) as exc:
        evaluate(Drilled())
    assert exc.value.code == "not-planar"


def test_mate_on_curved_port_is_not_planar_error():
    class Pair(Part):
        def build(self):
            self.a, self.b = Rod(), Rod()
            mate(self.a.side, self.b.end)

    with pytest.raises(KernelOpError) as exc:
        evaluate(Pair())
    assert exc.value.code == "not-planar"
    assert "pair.a.body.side is curved" in str(exc.value)


class ConsumedTop(Part):
    """`cap` sits on `body.top` and covers it completely, consuming the tag."""

    def build(self):
        self.body = Box(20 * mm, 20 * mm, 10 * mm)
        self.cap = Box(20 * mm, 20 * mm, 5 * mm).on(self.body.top)


def test_shell_with_consumed_opening_is_cardinality_error():
    class Cup(ConsumedTop):
        def build(self):
            super().build()
            self.hollow = Shell(self.body.top, 2 * mm)

    with pytest.raises(ReferenceCardinalityError) as exc:
        evaluate(Cup())
    assert (exc.value.expected, exc.value.actual) == (">=1", 0)
    assert str(exc.value) == "cup.hollow: cup.body.top: expected at least 1 face, got 0 (consumed by 'cup.cap')"


def test_fillet_edges_of_consumed_face_is_cardinality_error():
    class Rounded(ConsumedTop):
        def build(self):
            super().build()
            self.round = Fillet(1 * mm, edges_of=self.body.top)

    with pytest.raises(ReferenceCardinalityError, match=r"got 0 \(consumed by 'rounded.cap'\)"):
        evaluate(Rounded())


def test_fillet_edges_between_consumed_face_is_cardinality_error():
    class Rounded(ConsumedTop):
        def build(self):
            super().build()
            self.round = Fillet(1 * mm, edges_between=(self.body.front, self.body.top))

    with pytest.raises(ReferenceCardinalityError, match=r"rounded.body.top: expected at least 1 face, got 0"):
        evaluate(Rounded())


def test_cylinder_off_the_part_is_not_a_single_solid():
    class Split(Part):
        def build(self):
            self.body = Box(20 * mm, 20 * mm, 10 * mm)
            self.peg = Cylinder(3 * mm, 5 * mm).on(self.body.top, offset=(40 * mm, 0 * mm))

    with pytest.raises(KernelOpError, match=r"^split.peg: does not touch the body \(result would be 2 separate solids\); features join the body in the order build\(\) assigns them") as exc:
        evaluate(Split())
    assert exc.value.code == "invalid-solid"


def test_cut_that_splits_the_body_is_not_a_single_solid():
    # A through hole wider than the bar cuts it in two.
    class Bar(Part):
        def build(self):
            self.body = Box(40 * mm, 4 * mm, 4 * mm)
            self.slot = Holes(10 * mm).through(self.body.top)

    with pytest.raises(KernelOpError, match=r"^bar.slot: splits the body into 2 pieces$") as exc:
        evaluate(Bar())
    assert exc.value.code == "invalid-solid"


def test_mates_apply_in_dependency_order_not_declaration_order():
    class Tower(Part):
        def build(self):
            self.a, self.b, self.c = Plate(), Plate(), Plate()
            mate(self.b.top, self.c.bottom)  # declared before b itself is placed
            mate(self.a.top, self.b.bottom)

    t = Tower().record()
    built = evaluate(t)
    assert centroid(one(built, t.c.bottom.ref)) == pytest.approx(centroid(one(built, t.b.top.ref)))
    assert bounds(built.shape)[5] == pytest.approx(9, abs=1e-6)


def test_mate_cycle_is_a_model_error():
    from aicad.core.graph import ModelError

    class Loop(Part):
        def build(self):
            self.a, self.b = Plate(), Plate()
            mate(self.a.top, self.b.bottom)
            mate(self.b.top, self.a.bottom)

    with pytest.raises(ModelError, match=r"^loop: joint cycle: loop\.b -> loop\.a -> loop\.b$"):
        evaluate(Loop())


def test_evaluate_keeps_failing_after_a_failed_build():
    from aicad.core.units import UnitError

    class HalfBuilt(Part):
        def build(self):
            self.base = Box(10 * mm, 10 * mm, 10 * mm)
            self.bad = Box(10, 10 * mm, 10 * mm)  # bare number: UnitError

    part = HalfBuilt()
    with pytest.raises(UnitError):
        evaluate(part)
    with pytest.raises(UnitError):
        evaluate(part)


def test_a_reference_error_names_every_feature_that_split_the_face():
    class Grooved(Part):
        def build(self):
            self.base = Box(40 * mm, 30 * mm, 10 * mm)
            self.a = Holes(6 * mm, at=[(0 * mm, 5 * mm)]).through(self.base.front)  # a groove across the top
            self.b = Holes(6 * mm, at=[(0 * mm, 5 * mm)]).through(self.base.left)  # and one the other way
            self.pad = Box(2 * mm, 2 * mm, 2 * mm).on(self.base.top)

    with pytest.raises(ReferenceCardinalityError) as exc:
        evaluate(Grooved())
    assert str(exc.value) == (
        "grooved.pad: grooved.base.top: expected 1 face, got 4 (split by 'grooved.b', earlier by 'grooved.a'): "
        "the pieces' centres are (-11.5, -9, 10); (-11.5, 9, 10); (11.5, 9, 10); (11.5, -9, 10), and its frame's "
        "origin lies on none of them; anchor it on a datum instead (self.seat = Datum.offset(...), and port or "
        "place on that); gap(), distance() and aicad measure take its 4 pieces as they are (aicad help addressing)"
    )

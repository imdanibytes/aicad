"""Blind holes: `Holes(diameter, depth)` drills `depth` into the face and
leaves a flat `bottom` there; without a depth, or with one reaching through
the body, the hole goes through and has no bottom."""
import math

import pytest

from aicad.catalog import insert_hole
from aicad.catalog.data import M3_HEATSET
from aicad.core.features import Box, Holes
from aicad.core.part import Part
from aicad.core.units import deg, mm
from aicad.errors import AicadError
from aicad.kernel.evaluate import evaluate
from aicad.kernel.feature_apply import _is_derived
from aicad.kernel.faces import centroid, is_planar, plane_normal, volume
from aicad.kernel.ops import DERIVED_ROLES
from aicad.refs.faceset import ReferenceCardinalityError, UnknownReferenceError

W, D, T = 40.0, 30.0, 10.0  # the plate


def plate(diameter, depth=None, at=((0, 0),), face="top"):
    class Plate(Part):
        def build(self):
            self.base = Box(W * mm, D * mm, T * mm)
            self.hole = Holes(diameter, depth, at=[(u * mm, v * mm) for u, v in at]).through(getattr(self.base, face))

    return Plate().record()


def removed(built):
    return W * D * T - volume(built.body.shape)


def test_blind_hole_has_its_depth_and_a_flat_bottom_there():
    p = plate(3 * mm, 4 * mm, at=[(5, -3)])
    built = evaluate(p)
    bottom = built.faces(p.hole.bottom).one().face
    assert is_planar(bottom)
    assert plane_normal(bottom) == pytest.approx((0, 0, 1), abs=1e-9)  # facing up, out of the hole
    assert centroid(bottom) == pytest.approx((5, -3, T - 4), abs=1e-6)
    wall = built.faces(p.hole.wall).one().face
    assert centroid(wall) == pytest.approx((5, -3, T - 2), abs=1e-6)  # halfway down the 4mm
    assert removed(built) == pytest.approx(math.pi * 1.5**2 * 4, rel=1e-6)


def test_each_blind_hole_has_a_bottom():
    p = plate(3 * mm, 2 * mm, at=[(-10, 0), (10, 0)])
    built = evaluate(p)
    bottoms = built.faces(p.hole.bottom)
    assert len(bottoms) == 2
    assert sorted(centroid(k.face)[0] for k in bottoms) == pytest.approx([-10, 10], abs=1e-6)
    assert removed(built) == pytest.approx(2 * math.pi * 1.5**2 * 2, rel=1e-6)


def test_blind_hole_on_a_side_face_goes_in_along_its_normal():
    p = plate(2 * mm, 3 * mm, face="front")
    built = evaluate(p)
    bottom = built.faces(p.hole.bottom).one().face
    assert plane_normal(bottom) == pytest.approx((0, -1, 0), abs=1e-9)
    assert centroid(bottom) == pytest.approx((0, -D / 2 + 3, T / 2), abs=1e-6)


def test_insert_hole_makes_a_blind_hole_for_the_insert():
    d, depth = insert_hole(M3_HEATSET)

    class Mount(Part):
        def build(self):
            self.base = Box(W * mm, D * mm, T * mm)
            self.insert = Holes(*insert_hole(M3_HEATSET)).through(self.base.top)

    p = Mount().record()
    built = evaluate(p)
    bottom = built.faces(p.insert.bottom).one().face
    assert centroid(bottom)[2] == pytest.approx(T - depth.value, abs=1e-6)
    assert removed(built) == pytest.approx(math.pi * (d.value / 2) ** 2 * depth.value, rel=1e-6)


@pytest.mark.parametrize("depth", [T, T + 5, 100.0])
def test_a_depth_reaching_through_the_body_is_a_through_hole(depth):
    blind, through = plate(3 * mm, depth * mm), plate(3 * mm)
    got, want = evaluate(blind), evaluate(through)
    assert removed(got) == pytest.approx(removed(want), rel=1e-9)
    assert removed(got) == pytest.approx(math.pi * 1.5**2 * T, rel=1e-6)
    faces = got.faces(blind.hole.bottom)
    assert len(faces) == 0  # no bottom face: it would lie outside the body
    with pytest.raises(ReferenceCardinalityError) as exc:
        faces.one()
    assert "plate.hole" in str(exc.value)


def test_a_through_hole_has_no_bottom_reference():
    p = plate(3 * mm)
    with pytest.raises(UnknownReferenceError):
        evaluate(p).faces(p.hole.bottom)


@pytest.mark.parametrize("depth", [0 * mm, -2 * mm])
def test_a_non_positive_depth_is_invalid_size(depth):
    with pytest.raises(AicadError) as exc:
        Holes(3 * mm, depth)
    assert exc.value.code == "invalid-size"
    assert str(exc.value).startswith("Holes depth: must be > 0")


def test_depth_must_be_a_length():
    with pytest.raises(AicadError) as exc:
        Holes(3 * mm, 5 * deg)
    assert exc.value.code == "unit-mismatch"


def test_the_bottom_is_derived():
    p = plate(3 * mm, 4 * mm)
    built = evaluate(p)
    assert "bottom" in Holes.ROLES
    assert "bottom" in DERIVED_ROLES["holes"]
    assert _is_derived(p.hole.bottom.tag)
    assert p.hole.bottom.tag not in built.body.frames  # derived faces have no nominal frame

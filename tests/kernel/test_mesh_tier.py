"""The mesh tier of a pair's distance (`kernel.measure.triangles`, sweep speed, issue #29): triangle distances that are
known, a tree's walk against every pair read one by one, the bound a unit's mesh gives against OCCT's distance, and
what a unit with no mesh says."""
import math

import numpy as np
import pytest
from OCP.BRepAlgoAPI import BRepAlgoAPI_Cut
from OCP.BRepBndLib import BRepBndLib
from OCP.BRepExtrema import BRepExtrema_DistShapeShape
from OCP.BRepPrimAPI import BRepPrimAPI_MakeBox, BRepPrimAPI_MakeCylinder
from OCP.Bnd import Bnd_Box
from OCP.TopLoc import TopLoc_Location
from OCP.gp import gp_Ax1, gp_Ax2, gp_Dir, gp_Pnt, gp_Trsf, gp_Vec

from aicad.kernel.faces import faces_of
from aicad.kernel.measure import triangles


class Unit:
    """What the mesh tier reads of a `distance._Unit`: its faces with their boxes, a point of it, and `holds`."""

    def __init__(self, shape, inside=False):
        self.shape, self.inside = shape, inside
        self.whole, self.pieces = faces_of(shape), []
        for face in self.whole:
            box = Bnd_Box()
            BRepBndLib.Add_s(face, box, False)
            self.pieces.append([(face, box)])
        self.points = [gp_Pnt(0, 0, 0)]

    def holds(self, points, trsf=None) -> bool:
        return self.inside


def _tri(*points) -> np.ndarray:
    return np.array([points], dtype=float)


def test_two_triangles_distances_are_the_known_ones():
    flat = _tri((0, 0, 0), (4, 0, 0), (0, 4, 0))
    assert triangles.tri_distance(flat, flat + (0, 0, 3))[0] == pytest.approx(3.0)  # face to face
    assert triangles.tri_distance(flat, _tri((1, 1, 2), (1, 1, 5), (2, 1, 5)))[0] == pytest.approx(2.0)  # a vertex's foot
    assert triangles.tri_distance(flat, _tri((6, -1, 0), (6, 5, 0), (9, 0, 0)))[0] == pytest.approx(2.0)  # edge to vertex
    # two edges that cross, one 1.5 over the other
    assert triangles.tri_distance(flat, _tri((1, -1, 1.5), (-1, 1, 1.5), (0, 0, 9)))[0] == pytest.approx(1.5)
    assert triangles.tri_distance(flat, _tri((1, 1, -1), (1, 1, 1), (1, 2, 1)))[0] == 0.0  # one through the other
    assert triangles.tri_distance(flat, flat)[0] == 0.0
    far = _tri((10, 10, 10), (11, 10, 10), (10, 11, 10))
    assert triangles.tri_distance(flat, far)[0] == pytest.approx(math.dist((2, 2, 0), (10, 10, 10)), abs=1e-9)


def test_a_triangle_no_wider_than_a_point_or_a_line_is_read_as_one():
    flat = _tri((0, 0, 0), (4, 0, 0), (0, 4, 0))
    assert triangles.tri_distance(flat, _tri((1, 1, 2), (1, 1, 2), (1, 1, 2)))[0] == pytest.approx(2.0)
    assert triangles.tri_distance(flat, _tri((1, 1, 2), (1, 1, 6), (1, 1, 4)))[0] == pytest.approx(2.0)
    # a point on a line (the fuzz's find: read as 1 apart, the line's end's distance)
    line, dot = _tri((0, 0, 0), (0, 0, 0), (0, 0, 2)), _tri((0, 0, 1), (0, 0, 1), (0, 0, 1))
    assert triangles.tri_distance(line, dot)[0] == 0.0 and triangles.tri_distance(dot, line)[0] == 0.0


def _holed():
    """A 40 x 40 x 10 plate with a 12mm bore through it along z, at the origin."""
    plate = BRepPrimAPI_MakeBox(gp_Pnt(-20, -20, 0), 40, 40, 10).Shape()
    bore = BRepPrimAPI_MakeCylinder(gp_Ax2(gp_Pnt(0, 0, -1), gp_Dir(0, 0, 1)), 6, 12).Shape()
    return BRepAlgoAPI_Cut(plate, bore).Shape()


def _pin(radius=5.0):
    return BRepPrimAPI_MakeCylinder(gp_Ax2(gp_Pnt(0, 0, -5), gp_Dir(0, 0, 1)), radius, 20).Shape()


def test_a_units_triangles_lie_on_its_faces_and_keep_their_faces():
    unit = Unit(_holed())
    tree = triangles.mesh_of(unit)
    assert tree is triangles.mesh_of(unit)  # made once
    real = tree.tris[:tree.count]
    assert set(np.unique(tree.face)) == set(range(len(unit.whole)))
    assert np.abs(real[..., 2]).max() <= 10 + 1e-9 and np.abs(real[..., :2]).max() <= 20 + 1e-9
    wall = real[np.isclose(np.hypot(real[..., 0], real[..., 1]), 6, atol=0.05).all(axis=1)]
    assert len(wall) > 8  # the bore's wall, its vertices on the cylinder (a halved strip's within its chord)
    # none longer than `BIG`: a flat face is cut up, not left as two triangles
    edges = np.linalg.norm(np.roll(real, -1, axis=1) - real, axis=2)
    assert (edges.max(axis=1) <= triangles.BIG + 1e-9).all()


def test_the_shape_itself_is_left_with_no_triangles():
    from OCP.BRep import BRep_Tool

    shape = _holed()
    triangles.mesh_of(Unit(shape))
    assert all(BRep_Tool.Triangulation_s(face, TopLoc_Location()) is None for face in faces_of(shape))


def _every_pair(tx, ty, rotation, shift) -> float:
    a = tx.tris[:tx.count] @ rotation.T + shift
    b = ty.tris[:ty.count]
    rows = max(1, 200_000 // len(b))  # a few rows of the table at a time
    return min(float(triangles.tri_distance(np.repeat(a[i:i + rows], len(b), axis=0),
                                       np.tile(b, (len(a[i:i + rows]), 1, 1))).min())
               for i in range(0, len(a), rows))


@pytest.mark.parametrize("turn, shift", [(0.0, (0, 0, 0)), (0.2, (0.3, 0, 0)), (1.1, (9, 2, 1)), (2.0, (0, 0, 14))])
def test_the_walk_finds_what_reading_every_pair_finds(turn, shift):
    # a 3mm pin through a 9 x 9 x 3 plate bored 4.4: a few hundred triangles each, every pair of them read
    plate = BRepAlgoAPI_Cut(BRepPrimAPI_MakeBox(gp_Pnt(-4.5, -4.5, 0), 9, 9, 3).Shape(), BRepPrimAPI_MakeCylinder(
        gp_Ax2(gp_Pnt(0, 0, -1), gp_Dir(0, 0, 1)), 2.2, 5).Shape()).Shape()
    pin = BRepPrimAPI_MakeCylinder(gp_Ax2(gp_Pnt(0, 0, -2), gp_Dir(0, 0, 1)), 1.5, 7).Shape()
    tx, ty = triangles.mesh_of(Unit(pin)), triangles.mesh_of(Unit(plate))
    assert tx.count * ty.count < 3_000_000
    trsf = gp_Trsf()
    trsf.SetRotation(gp_Ax1(gp_Pnt(0, 0, 0), gp_Dir(0, 1, 0)), turn)
    move = gp_Trsf()
    move.SetTranslation(gp_Vec(*shift))
    rotation, offset = triangles.matrix(move.Multiplied(trsf))
    found = triangles.closest(tx, ty, rotation, offset)
    assert found[0] == pytest.approx(_every_pair(tx, ty, rotation, offset), abs=1e-9)
    assert (found[3] <= found[0] + 1e-12).all() and len(found[1]) == len(found[2]) >= 1


def test_a_pin_in_its_bore_is_proved_apart_and_its_bound_is_under_the_true_gap(monkeypatch):
    monkeypatch.setattr(triangles, "WALK", 50_000_000)  # the whole bore, 1mm round the pin: read to the end
    pin, plate = Unit(_pin()), Unit(_holed())
    bound = triangles.apart(pin, plate, None, None, 0.0)
    assert bound == pytest.approx(triangles.ENOUGH, abs=1e-9)  # 1mm round: proved, by no more than `ENOUGH`
    shifted = gp_Trsf()
    shifted.SetTranslation(gp_Vec(0.5, 0, 0))
    exact = BRepExtrema_DistShapeShape(pin.shape.Moved(TopLoc_Location(shifted)), plate.shape).Value()
    assert exact == pytest.approx(0.5, abs=1e-6)
    assert triangles.apart(pin, plate, shifted, None, 0.0) <= exact
    assert triangles.apart(pin, plate, shifted, None, 0.45) is None  # not past `clear` by the meshes' slack: read exactly
    assert 0.5 - 2 * triangles.SLACK - 0.05 <= triangles.apart(pin, plate, None, shifted, 0.0) <= exact  # the plate moved
    assert 0.5 - 2 * triangles.SLACK - 0.05 <= triangles.apart(pin, plate, shifted, None, 0.0, whole=True) <= exact


def test_a_pair_far_apart_is_proved_by_no_more_than_enough():
    pin, plate = Unit(_pin()), Unit(_holed())
    away = gp_Trsf()
    away.SetTranslation(gp_Vec(200, 0, 0))
    assert triangles.apart(pin, plate, away, None, 0.0) == pytest.approx(triangles.ENOUGH, abs=1e-9)


def test_one_inside_the_other_is_not_proved_apart():
    """A small block wholly inside a hollow one has faces apart: the classifier's word (`holds`) stands."""
    inner = Unit(BRepPrimAPI_MakeBox(gp_Pnt(-1, -1, -1), 2, 2, 2).Shape())
    outer = Unit(BRepPrimAPI_MakeBox(gp_Pnt(-9, -9, -9), 18, 18, 18).Shape(), inside=True)
    assert triangles.apart(inner, outer, None, None, 0.0) is None


def test_a_unit_too_big_or_with_no_faces_has_no_mesh(monkeypatch):
    assert triangles._meshed([]) is None
    monkeypatch.setattr(triangles, "MOST", 10)
    assert triangles.mesh_of(Unit(_holed())) is None
    assert triangles.apart(Unit(_pin()), Unit(_holed()), None, None, 0.0) is None


def test_a_pair_close_over_a_wide_area_is_left_to_the_exact_reading(monkeypatch):
    """The pin 1mm round in its bore, all the way round and along: a walk too short for it runs out, and says so."""
    monkeypatch.setattr(triangles, "WALK", 10_000)
    pin, plate = Unit(_pin()), Unit(_holed())
    spent: list = []
    assert triangles.apart(pin, plate, None, None, 0.0, spent=spent) is None and spent == [True]
    away = gp_Trsf()
    away.SetTranslation(gp_Vec(200, 0, 0))
    spent.clear()
    assert triangles.apart(pin, plate, away, None, 0.0, spent=spent) is not None and not spent

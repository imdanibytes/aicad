"""A rigid pair proved apart over a stretch of a sweep by its own relative motion (`kernel.measure.swept`, sweep
speed, issue #29): what a pair's poses are read as (fixed, a turn, a slide, free), a journal in its bearing proved
for the whole sweep by its envelope, a key that meets a lug proved only where it is clear of it, and the path bound
of a motion that is neither a turn nor a slide."""
import math
from types import SimpleNamespace

import numpy as np
import pytest
from OCP.BRepAlgoAPI import BRepAlgoAPI_Cut, BRepAlgoAPI_Fuse
from OCP.BRepExtrema import BRepExtrema_DistShapeShape
from OCP.BRepPrimAPI import BRepPrimAPI_MakeBox, BRepPrimAPI_MakeCylinder
from OCP.TopLoc import TopLoc_Location
from OCP.gp import gp_Ax1, gp_Ax2, gp_Dir, gp_Pnt, gp_Trsf, gp_Vec

from aicad.kernel.measure import triangles
from aicad.kernel.measure.sweep import _moved_apart
from aicad.kernel.measure.swept import Kept, Relative, apart_over
from tests.kernel.test_mesh_tier import Unit

TS = [0.0, 0.25, 0.5, 0.75, 1.0]


def _turned(angle: float, about=(0, 0, 0), axis=(0, 0, 1)) -> gp_Trsf:
    trsf = gp_Trsf()
    trsf.SetRotation(gp_Ax1(gp_Pnt(*about), gp_Dir(*axis)), angle)
    return trsf


def _shifted(*by) -> gp_Trsf:
    trsf = gp_Trsf()
    trsf.SetTranslation(gp_Vec(*by))
    return trsf


def test_two_units_moved_alike_are_fixed():
    relative = Relative(lambda t: (_turned(2 * t), _turned(2 * t)), TS)
    assert relative.kind == "fixed"
    assert Relative(lambda t: (None, None), TS).kind == "fixed"


def test_a_turn_is_read_with_its_axis_whatever_else_moves_both():
    """The first turns about a line through (30, 10) along z, and both ride a carrier that turns and shifts: seen
    from the second, a turn about that line."""
    carrier = lambda t: _shifted(40 * t, 0, 5 * t).Multiplied(_turned(1.3 * t, axis=(0, 1, 0)))  # noqa: E731
    relative = Relative(lambda t: (carrier(t).Multiplied(_turned(3.0 * t, about=(30, 10, 0))), carrier(t)), TS)
    assert relative.kind == "turn"
    assert abs(relative.axis @ np.array([0, 0, 1.0])) == pytest.approx(1.0, abs=1e-9)
    assert relative.origin[:2] == pytest.approx([30, 10], abs=1e-6)


def test_a_slide_is_read_with_its_line_and_a_screw_is_free():
    relative = Relative(lambda t: (_shifted(3 * t, 4 * t, 0), None), TS)
    assert relative.kind == "slide" and abs(relative.axis @ np.array([0.6, 0.8, 0])) == pytest.approx(1.0)
    screw = Relative(lambda t: (_shifted(0, 0, 5 * t).Multiplied(_turned(2 * t)), None), TS)
    assert screw.kind == "free"
    wander = Relative(lambda t: (_shifted(10 * t, 10 * t * t, 0), None), TS)
    assert wander.kind == "free"


def test_a_sphere_is_reached_no_farther_than_its_points_move():
    relative = Relative(lambda t: (_turned(2.0 * t), None), TS)
    centre, radius = np.array([[50.0, 0, 0]]), np.array([3.0])
    rotation, shift = relative.at(0.5)
    reach = relative.reach(0.4, 0.6, centre @ rotation.T + shift, radius)[0]
    assert reach >= 53 * 0.2  # its farthest point's arc from the middle to either end: 53mm at 0.2 rad
    assert reach <= 1.3 * 53 * 0.2 + 3 * 0.2


def _bored():
    """A 60 x 60 x 10 plate bored 20.6 through at the origin, a lug standing on it from 16 to 22 out along +x."""
    plate = BRepPrimAPI_MakeBox(gp_Pnt(-30, -30, 0), 60, 60, 10).Shape()
    bore = BRepPrimAPI_MakeCylinder(gp_Ax2(gp_Pnt(0, 0, -1), gp_Dir(0, 0, 1)), 10.3, 12).Shape()
    lug = BRepPrimAPI_MakeBox(gp_Pnt(16, -3, 10), 6, 6, 8).Shape()
    return BRepAlgoAPI_Fuse(BRepAlgoAPI_Cut(plate, bore).Shape(), lug).Shape()


def _journal(key: bool):
    """A 20mm journal through the bore, with a key standing 14 to 20 out along -x above the plate (`key`)."""
    shaft = BRepPrimAPI_MakeCylinder(gp_Ax2(gp_Pnt(0, 0, -5), gp_Dir(0, 0, 1)), 10, 30).Shape()
    if not key:
        return shaft
    arm = BRepPrimAPI_MakeBox(gp_Pnt(-20, -2, 12), 12, 4, 4).Shape()
    return BRepAlgoAPI_Fuse(shaft, arm).Shape()


def _pair(key: bool, clear: float = 0.0):
    journal, plate = Unit(_journal(key)), Unit(_bored())
    relative = Relative(lambda t: (_turned(2 * math.pi * t), None), TS)
    return journal, plate, Kept(triangles.mesh_of(journal), triangles.mesh_of(plate), relative, clear)


def test_a_journal_in_its_bearing_is_clear_for_the_whole_sweep():
    """0.3mm round its bore, turning about it: nothing of either can reach the other, at any pose."""
    _, _, envelope = _pair(key=False)
    assert envelope.kind == "turn" and envelope.clear
    assert apart_over(envelope, 0.0, 1.0)


@pytest.mark.parametrize("gap", [0.075, 0.02])
def test_a_close_fits_journal_is_told_from_its_bearing(gap):
    """GitHub #255: a shaft closer to its bore than the usual mesh can tell (0.2mm) is meshed finer there, and proved
    clear for the whole turn, not bisected; one that touches is not."""
    def bored(r):
        plate = BRepPrimAPI_MakeBox(gp_Pnt(-15, -15, 0), 30, 30, 8).Shape()
        return Unit(BRepAlgoAPI_Cut(plate, BRepPrimAPI_MakeCylinder(r, 8).Shape()).Shape())

    shaft = Unit(BRepPrimAPI_MakeCylinder(gp_Ax2(gp_Pnt(0, 0, -5), gp_Dir(0, 0, 1)), 3, 20).Shape())
    decl = SimpleNamespace(clear=SimpleNamespace(value=0.0), ts=TS)
    pose = lambda t: (_turned(2 * math.pi * t), None)  # noqa: E731
    assert _moved_apart(decl, shaft, bored(3 + gap), pose, None)(0.0, 1.0, gap, gap) == math.inf
    assert _moved_apart(decl, shaft, bored(3.0), pose, None)(0.0, 1.0, gap, gap) is None


def test_a_key_that_meets_a_lug_is_proved_only_where_it_is_clear_of_it():
    """The key sweeps through the lug at half a turn: only the key's and the lug's triangles are left open; a
    stretch away from the lug is proved, one through it never."""
    journal, plate, envelope = _pair(key=True)
    assert not envelope.clear
    tx, ty = envelope.tx, envelope.ty
    assert 0 < envelope.open_x.sum() < len(tx.tris) / 2 and 0 < envelope.open_y.sum() < len(ty.tris) / 2
    open_y = ty.tris[envelope.open_y]
    assert open_y[..., 2].min() >= 10 - 1e-6 and open_y[..., 0].min() >= 16 - 1e-6  # the lug's alone
    assert apart_over(envelope, 0.0, 0.125) and apart_over(envelope, 0.8, 0.9)
    assert not apart_over(envelope, 0.4, 0.6) and not apart_over(envelope, 0.0, 1.0)
    for t in (0.0, 0.05, 0.125, 0.8, 0.85, 0.9):
        moved = journal.shape.Moved(TopLoc_Location(_turned(2 * math.pi * t)))
        assert BRepExtrema_DistShapeShape(moved, plate.shape).Value() > envelope.need
    half = journal.shape.Moved(TopLoc_Location(_turned(math.pi)))
    assert BRepExtrema_DistShapeShape(half, plate.shape).Value() == pytest.approx(0.0, abs=1e-9)


def test_a_carriage_over_its_rail_is_clear_for_the_whole_slide():
    """A carriage 0.5mm over a long rail, sliding along it: their shadows across the slide never meet."""
    rail = Unit(BRepPrimAPI_MakeBox(gp_Pnt(-200, -5, -10), 400, 10, 10).Shape())
    carriage = Unit(BRepPrimAPI_MakeBox(gp_Pnt(-15, -10, 0.5), 30, 20, 12).Shape())
    relative = Relative(lambda t: (_shifted(-150 + 300 * t, 0, 0), None), TS)
    envelope = Kept(triangles.mesh_of(carriage), triangles.mesh_of(rail), relative, 0.0)
    assert envelope.kind == "slide" and envelope.clear and apart_over(envelope, 0.0, 1.0)
    stop = Unit(BRepPrimAPI_MakeBox(gp_Pnt(100, -5, 0.5), 5, 10, 5).Shape())  # in the carriage's way
    blocked = Kept(triangles.mesh_of(carriage), triangles.mesh_of(stop), relative, 0.0)
    assert not blocked.clear and apart_over(blocked, 0.0, 0.25) and not apart_over(blocked, 0.5, 1.0)


def test_a_free_motion_is_proved_by_its_points_paths_alone():
    """A block that turns as it travels past a post: no envelope, every triangle open; proved where its path keeps
    it off the post, not where it passes 1mm from it."""
    block = Unit(BRepPrimAPI_MakeBox(gp_Pnt(-5, -5, -5), 10, 10, 10).Shape())
    post = Unit(BRepPrimAPI_MakeCylinder(gp_Ax2(gp_Pnt(0, 9, -20), gp_Dir(0, 0, 1)), 1, 40).Shape())
    pose = lambda t: (_shifted(-60 + 120 * t, 0, 0).Multiplied(_turned(0.2 * t, axis=(1, 0, 0))), None)  # noqa: E731
    relative = Relative(pose, TS)
    envelope = Kept(triangles.mesh_of(block), triangles.mesh_of(post), relative, 0.0)
    assert relative.kind == "free" and envelope.kind is None and not envelope.clear
    assert apart_over(envelope, 0.0, 0.1) and apart_over(envelope, 0.3, 0.35)
    assert not apart_over(envelope, 0.0, 1.0)


def _passing(clearance: float):
    """A 10mm block that turns as it travels 60mm along x over the first part of a 400mm rail, `clearance` over it."""
    rail = Unit(BRepPrimAPI_MakeBox(gp_Pnt(-50, -4, -10), 400, 8, 10).Shape())
    block = Unit(BRepPrimAPI_MakeBox(gp_Pnt(-5, -5, 0), 10, 10, 10).Shape())
    pose = lambda t: (_shifted(60 * t, 0, clearance + 8).Multiplied(_turned(0.5 * t)), None)  # noqa: E731
    relative = Relative(pose, TS)
    assert relative.kind == "free"
    return block, rail, Kept(triangles.mesh_of(block), triangles.mesh_of(rail), relative, 0.0)


def test_a_free_motion_that_passes_nowhere_near_is_clear_for_the_whole_sweep():
    """The block's sweep stays 30mm over the rail: no triangle of either comes near the other's at any pose."""
    _, _, envelope = _passing(30.0)
    assert envelope.clear and apart_over(envelope, 0.0, 1.0)


def test_a_free_motions_sweep_leaves_open_only_what_it_passes():
    """2mm over the rail's first 70mm: the rail's top there is open, with the block's underside; the rail's far
    300mm, its underside and the block's top are not."""
    _, _, envelope = _passing(-6.0)
    assert not envelope.clear
    rail = envelope.ty.tris[envelope.open_y]
    assert len(rail) and rail[..., 0].max() < 100 and rail[..., 0].min() < 0 and rail[..., 0].max() > 55
    assert (envelope.ty.tris[~envelope.open_y][..., 0].min(axis=1) > 60).any()
    block = envelope.tx.tris[envelope.open_x]
    assert len(block) and block[..., 2].min() == pytest.approx(0.0, abs=1e-9)
    assert (envelope.tx.tris[~envelope.open_x][..., 2].min(axis=1) >= 10 - 1e-9).any()  # its top is not
    assert apart_over(envelope, 0.0, 0.02) and not apart_over(envelope, 0.0, 1.0)


def test_the_unit_with_fewer_triangles_is_the_one_swept_whichever_is_named_first():
    block, rail, envelope = _passing(-6.0)
    back = Relative(lambda t: (None, _shifted(60 * t, 0, 2.0).Multiplied(_turned(0.5 * t))), TS)
    other = Kept(triangles.mesh_of(rail), triangles.mesh_of(block), back, 0.0)
    assert (other.open_x == envelope.open_y).all() and (other.open_y == envelope.open_x).all()

"""OCCT-1111: a round boss that touches a wall along its seam is not taken off by the body it was joined to.

What: a Ø8 x 6mm boss on a plate, its seam (toward +x) on the line where it touches a wall; the two joined, and an equal
boss cut by the joined body, which holds all of it.
Expected: nothing is left of the boss. Turned half round, so that the seam is away from the wall, nothing is.
Actual: the whole boss is left (302mm3), done and without an error.

Pure OCP, no aicad import.
"""
import pytest
from OCP.BRepAlgoAPI import BRepAlgoAPI_Cut, BRepAlgoAPI_Fuse
from OCP.BRepGProp import BRepGProp
from OCP.BRepPrimAPI import BRepPrimAPI_MakeBox, BRepPrimAPI_MakeCylinder
from OCP.gp import gp_Ax2, gp_Dir, gp_Pnt
from OCP.GProp import GProp_GProps

ENTRY = "OCCT-1111"
GUARD = "kernel/nondestructive.py `_run` and kernel/ops.py `fuse`"
BOSS = 301.593  # mm3


def _volume(shape) -> float:
    props = GProp_GProps()
    BRepGProp.VolumeProperties_s(shape, props)
    return props.Mass()


@pytest.mark.parametrize("seam, left", [(1, BOSS), (-1, 0.0)])
def test_a_boss_whose_seam_touches_a_wall_outlives_the_cut(seam, left):
    base = BRepAlgoAPI_Fuse(BRepPrimAPI_MakeBox(gp_Pnt(0, 0, 0), 30, 20, 2).Shape(),
                            BRepPrimAPI_MakeBox(gp_Pnt(28, 0, 2), 2, 20, 18).Shape()).Shape()
    at = gp_Ax2(gp_Pnt(24, 10, 2), gp_Dir(0, 0, 1), gp_Dir(seam, 0, 0))
    # made twice: the body shares faces with the one it was joined to, and a cut knows shared faces
    joined = BRepAlgoAPI_Fuse(base, BRepPrimAPI_MakeCylinder(at, 4, 6).Shape()).Shape()
    cut = BRepAlgoAPI_Cut(BRepPrimAPI_MakeCylinder(at, 4, 6).Shape(), joined)
    assert cut.IsDone()
    assert _volume(cut.Shape()) == pytest.approx(left, abs=0.01), (
        f"{ENTRY}: the cut changed; look again at the entry and at {GUARD}")

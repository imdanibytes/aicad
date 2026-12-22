"""A pair proved clear over a straight pull on its meshes (`kernel.measure.pulled.clear`), where the walk of the two
trees is long: a curved shell pulled sideways off what it wraps, and a thin ring over a wheel of many spokes (GitHub
#253, #254). Each used to outgrow a limit of the walk, silently, and was then read by OCCT for minutes."""
import math

import pytest
from OCP.BRepAlgoAPI import BRepAlgoAPI_Common, BRepAlgoAPI_Cut
from OCP.BRepPrimAPI import BRepPrimAPI_MakeBox, BRepPrimAPI_MakeCylinder, BRepPrimAPI_MakeTorus
from OCP.gp import gp_Ax2, gp_Dir, gp_Pnt

from aicad.kernel import states
from aicad.kernel.common import compound


def _tube(outer, inner, z, height):
    at = gp_Ax2(gp_Pnt(0, 0, z), gp_Dir(0, 0, 1))
    return BRepAlgoAPI_Cut(BRepPrimAPI_MakeCylinder(at, outer, height).Shape(),
                           BRepPrimAPI_MakeCylinder(at, inner, height).Shape()).Shape()


def _body(shape):
    return states._Body("k", None, shape, states._box(shape), shape, None)


def _half(shape):
    """The half of `shape` at y > 0."""
    return BRepAlgoAPI_Common(shape, BRepPrimAPI_MakeBox(gp_Pnt(-300, 0, -50), 600, 300, 100).Shape()).Shape()


@pytest.mark.parametrize("clearance, proved", [(1.1, True), (-1.0, False)])
def test_a_half_shell_pulled_sideways_off_a_ring(clearance, proved):
    """Its shadow along the pull lies over the ring's all the way, and so does its span: only the two at once tell."""
    ring = compound([BRepPrimAPI_MakeTorus(gp_Ax2(gp_Pnt(0, 0, z), gp_Dir(0, 0, 1)), 212, 1.5).Shape() for z in (3, 8)])
    shell = _half(_tube(218, 213.5 + clearance, 0, 11))
    assert states._pulled_apart(_body(shell), _body(ring), (0.0, 1.0, 0.0), 0.0, 300.0) is proved


def test_a_ring_pulled_along_a_wheel_of_spokes():
    """The rim's shadow lies 1.1mm outside the spokes' ends, at every point of the pull."""
    def spoke(k):
        a = 2 * math.pi * k / 24
        way = gp_Dir(math.cos(a), math.sin(a), 0)
        return BRepPrimAPI_MakeCylinder(gp_Ax2(gp_Pnt(0, 0, 5), way), 1.5, 210).Shape()

    wheel, rim = compound([spoke(k) for k in range(24)]), _tube(216, 211.1, 0, 12)
    assert states._pulled_apart(_body(rim), _body(wheel), (0.0, 0.0, 1.0), 0.0, 100.0)

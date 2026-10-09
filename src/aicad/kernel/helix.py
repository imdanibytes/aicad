"""The helical machinery (G2a spec §1): true helices (a 2D line on a cylindrical surface, OCCT's own recipe and
build123d's `Edge.make_helix`), the straight spine of a twisted extrude, and (Task 2) the helical sweep with its
OCCT-043 clipping, volume guard and per-turn retry."""
import math

from OCP.BRepBuilderAPI import BRepBuilderAPI_MakeEdge, BRepBuilderAPI_MakeWire
from OCP.BRepLib import BRepLib
from OCP.Geom import Geom_CylindricalSurface
from OCP.Geom2d import Geom2d_Line, Geom2d_TrimmedCurve
from OCP.gp import gp_Ax3, gp_Dir, gp_Dir2d, gp_Pnt, gp_Pnt2d


def _cross(a, b) -> tuple:
    return (a[1] * b[2] - a[2] * b[1], a[2] * b[0] - a[0] * b[2], a[0] * b[1] - a[1] * b[0])


def helix_wire(origin, axis, x_dir, radius: float, pitch: float, s0: float, s1: float, *, right: bool = True):
    """A helix of `pitch` (axial advance per turn, mm) at `radius` about the line through `origin` along `axis`,
    from axial position `s0` to `s1` (s1 > s0), at angle ±2π·s/pitch from `x_dir` (+ for a right hand, turning
    toward axis × x_dir). Built as a line on a `Geom_CylindricalSurface` whose x is turned to the start, so the
    2D line starts at U = 0, then given its 3D curve (`BRepLib.BuildCurves3d_s`, as build123d does)."""
    hand = 1.0 if right else -1.0
    start = hand * 2 * math.pi * s0 / pitch
    y_dir = _cross(axis, x_dir)
    x0 = tuple(math.cos(start) * a + math.sin(start) * b for a, b in zip(x_dir, y_dir))
    p0 = tuple(o + s0 * a for o, a in zip(origin, axis))
    surface = Geom_CylindricalSurface(gp_Ax3(gp_Pnt(*p0), gp_Dir(*axis), gp_Dir(*x0)), radius)
    length = math.hypot(2 * math.pi, pitch) * (s1 - s0) / pitch
    line = Geom2d_TrimmedCurve(Geom2d_Line(gp_Pnt2d(0.0, 0.0), gp_Dir2d(hand * 2 * math.pi, pitch)), 0.0, length,
                               True)
    edge = BRepBuilderAPI_MakeEdge(line, surface).Edge()
    BRepLib.BuildCurves3d_s(edge, 1e-9, MaxSegment=2000)
    return BRepBuilderAPI_MakeWire(edge).Wire()


def straight_wire(origin, axis, length: float):
    """The segment from `origin` `length` along `axis`."""
    end = tuple(o + length * a for o, a in zip(origin, axis))
    return BRepBuilderAPI_MakeWire(BRepBuilderAPI_MakeEdge(gp_Pnt(*origin), gp_Pnt(*end)).Edge()).Wire()

"""OCCT-052: `BRepExtrema_DistShapeShape(...).InnerSolution()` is never set for a compound holding a solid, against a
vertex inside that solid.

What: the 400 x 200 x 10 base plate of W1's seated fuzz case (a box, x -200..200, y -100..100, z -10..0) and a vertex
4mm inside it at (0, 0, -4): `BRepExtrema_DistShapeShape(shape, vertex)`, either order.
Expected (the documentation, "True if one of the shapes is a solid and the other shape is completely or partially
inside the solid"): with the solid alone, `InnerSolution()` True and `Value()` 0. A compound is not a solid by its
type, so by the letter of that sentence it is not covered; nothing says a compound's solids are not read.
Actual: the box alone (placed or not) and a compsolid holding it read inside, 0; a compound holding it (aicad's placed
body) reads `InnerSolution()` False and `Value()` 4.0, the distance to the nearest face, as if the vertex were
outside. The same for a compound holding the box against a small box wholly inside it (3.0, its distance to the
nearest face). W1's seated rule read a clip port 4mm inside its base plate as "4mm off base" (fix batch 5's fuzz run).

Pure OCP; no aicad imports.
"""
import OCP
from OCP.BRep import BRep_Builder
from OCP.BRepBuilderAPI import BRepBuilderAPI_MakeVertex
from OCP.BRepExtrema import BRepExtrema_DistShapeShape
from OCP.BRepPrimAPI import BRepPrimAPI_MakeBox
from OCP.gp import gp_Pnt, gp_Trsf, gp_Vec
from OCP.TopLoc import TopLoc_Location
from OCP.TopoDS import TopoDS_Compound, TopoDS_CompSolid

OCCT = getattr(OCP, "__version__", "unknown")
FIXED = (f"OCCT-052 appears fixed in this OCCT version ({OCCT}): re-check the guards at "
         "src/aicad/kits/wiring/kernel/measured.py:_gap (it classifies the point against each solid too) and "
         "src/aicad/kernel/measure/sweep.py:_touched_end, and the catalog entry")


def _plate():
    return BRepPrimAPI_MakeBox(gp_Pnt(-200, -100, -10), 400, 200, 10).Shape()


def _vertex():
    return BRepBuilderAPI_MakeVertex(gp_Pnt(0, 0, -4)).Vertex()


def _compound(*shapes):
    out = TopoDS_Compound()
    builder = BRep_Builder()
    builder.MakeCompound(out)
    for s in shapes:
        builder.Add(out, s)
    return out


def _read(a, b) -> tuple:
    dist = BRepExtrema_DistShapeShape(a, b)
    assert dist.IsDone()
    return dist.InnerSolution(), round(dist.Value(), 9)


def _moved(shape):
    t = gp_Trsf()
    t.SetTranslation(gp_Vec(10, 0, 0))
    return shape.Moved(TopLoc_Location(t))


def test_a_solid_or_a_compsolid_reads_the_vertex_inside():
    """The control: the plate alone, placed or not, and a compsolid holding it, either order: inside, 0."""
    solid = BRepPrimAPI_MakeBox(gp_Pnt(-200, -100, -10), 400, 200, 10).Solid()
    held = TopoDS_CompSolid()
    builder = BRep_Builder()
    builder.MakeCompSolid(held)
    builder.Add(held, solid)
    for shape in (_plate(), _moved(_plate()), held):
        assert _read(shape, _vertex()) == (True, 0.0)
        assert _read(_vertex(), shape) == (True, 0.0)


def test_a_compound_holding_the_solid_reads_the_vertex_outside():
    """The plate in a compound (alone, placed, or with another solid far off), either order: InnerSolution False and
    the 4mm to the nearest face."""
    far = BRepPrimAPI_MakeBox(gp_Pnt(500, 0, 0), 10, 10, 10).Shape()
    for shape in (_compound(_plate()), _compound(_moved(_plate())), _compound(_plate(), far)):
        assert _read(shape, _vertex()) == (False, 4.0), FIXED
        assert _read(_vertex(), shape) == (False, 4.0), FIXED


def test_a_compound_holding_the_solid_reads_a_small_solid_inside_it_outside():
    """A 2mm cube at (-1..1, -1..1, -5..-3), wholly inside the plate: alone against the plate, inside (0); against the
    plate in a compound, outside, its 3mm to the nearest face (`_touched_end` passes the bracket's box, a solid,
    second: a part's points inside the box are read; a box inside one of a part's solids is not)."""
    small = BRepPrimAPI_MakeBox(gp_Pnt(-1, -1, -5), 2, 2, 2).Shape()
    assert _read(_plate(), small) == (True, 0.0)
    assert _read(_compound(_plate()), small) == (False, 3.0), FIXED

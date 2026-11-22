"""A check's location among tied closest points (`kernel.measure.distance._solutions`, `solution_pairs`, `_midpoint`):
OCCT lists equally near solutions in an order that differed between two machines on the same build (theaiserver's
full suite, master 9f82822d: a stage's `turns` location (11, 0, 10.25) against the recorded (-7.41, 5.66, 10.25),
both 4.5mm; the chain rigs, gripper, chair and gearbox alike), so the first pair, which a check reports, is chosen by
`_pair_key` order instead: the same whatever order the solutions come in."""
import itertools

from hypothesis import given
from hypothesis import strategies as st
from OCP.BRep import BRep_Builder
from OCP.BRepExtrema import BRepExtrema_DistShapeShape
from OCP.BRepPrimAPI import BRepPrimAPI_MakeBox, BRepPrimAPI_MakeSphere
from OCP.gp import gp_Pnt
from OCP.TopoDS import TopoDS_Compound

from aicad.kernel.measure.distance import _midpoint, _pair_key, _solutions, solution_pairs


def _compound(shapes):
    out, builder = TopoDS_Compound(), BRep_Builder()
    builder.MakeCompound(out)
    for s in shapes:
        builder.Add(out, s)
    return out


def _balls(order):
    """Four 2mm balls at (±10, ±10, 0), compounded in `order`: each as far from a 2mm cube about the origin (its
    nearest point a vertical edge's), so their nearest points tie."""
    centres = [(10, 10, 0), (-10, 10, 0), (10, -10, 0), (-10, -10, 0)]
    return _compound([BRepPrimAPI_MakeSphere(gp_Pnt(*centres[i]), 2.0).Shape() for i in order])


CUBE = BRepPrimAPI_MakeBox(gp_Pnt(-1, -1, -1), 2, 2, 2).Shape()


def test_tied_solutions_give_one_location_whatever_the_construction_order():
    seen = set()
    for order in itertools.permutations(range(4)):
        value, pairs = _solutions(_balls(order), CUBE)
        assert len(pairs) >= 2, "the fixture should tie"  # several equally near points
        seen.add((round(value, 9), pairs[0], _midpoint(pairs)))
        seen.add((round(value, 9), pairs[0], _midpoint(pairs[::-1])))
    assert len(seen) == 1, seen


def test_solution_pairs_are_sorted_and_the_same_either_way_round():
    a, b = _balls((3, 1, 0, 2)), CUBE
    d = BRepExtrema_DistShapeShape(a, b)
    pairs = solution_pairs(d)
    assert pairs == sorted(pairs, key=_pair_key)
    back = solution_pairs(BRepExtrema_DistShapeShape(b, a))
    assert sorted((q, p) for p, q in back) == sorted(pairs)


@given(st.permutations(list(range(6))))
def test_midpoint_reads_the_same_pair_in_any_order(perm):
    pairs = [((float(i), 0.0, -0.0), (float(i), 1.0, 0.0)) for i in range(6)]
    pairs[2] = ((1e-13, 5.0, 0.0), (0.0, 6.0, 0.0))  # float noise against 0.0 does not reorder it
    want = _midpoint(pairs)
    assert _midpoint([pairs[i] for i in perm]) == want

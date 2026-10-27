"""Track B (sweep speed) fuzz: two speed-ups that must read exactly what they replace.

- `kernel.measure._extrema` (B2), a distance over OCCT's threads for a reader of its value alone, gives the value a
  single-threaded `BRepExtrema_DistShapeShape` gives (not always its solutions: touching, the threads found a second
  one, so `_solutions` stays single-threaded): random solids, faces and edges, apart, touching and overlapping;
- `kernel.states._near_pairs` (B3) picks the cut-off and the faces `_gap` picked reading every pair's boxes one by
  one: random faces of random boxes, shifted.

`ci` runs the default examples; `--hypothesis-profile=fuzz` the long run.
"""
from hypothesis import given, settings
from hypothesis import strategies as st
from OCP.BRepAlgoAPI import BRepAlgoAPI_Cut
from OCP.BRepBndLib import BRepBndLib
from OCP.BRepExtrema import BRepExtrema_DistShapeShape
from OCP.BRepPrimAPI import BRepPrimAPI_MakeBox, BRepPrimAPI_MakeCylinder, BRepPrimAPI_MakeSphere
from OCP.Bnd import Bnd_Box
from OCP.gp import gp_Ax2, gp_Dir, gp_Pnt

from aicad.kernel.faces import edges_of, faces_of

point = st.tuples(*(st.floats(-20, 20) for _ in range(3)))
size = st.tuples(*(st.floats(0.5, 15) for _ in range(3)))
axis = st.sampled_from(((0, 0, 1), (1, 0, 0), (0, 1, 1), (1, 1, 1), (1, -2, 0.5)))


@st.composite
def solids(draw):
    """A box, a cylinder, a sphere, or a box with a cylinder cut through it, somewhere."""
    kind = draw(st.sampled_from(("box", "cylinder", "sphere", "holed")))
    at, s = draw(point), draw(size)
    if kind == "box":
        return BRepPrimAPI_MakeBox(gp_Pnt(*at), *s).Shape()
    if kind == "sphere":
        return BRepPrimAPI_MakeSphere(gp_Pnt(*at), s[0]).Shape()
    cyl = BRepPrimAPI_MakeCylinder(gp_Ax2(gp_Pnt(*at), gp_Dir(*draw(axis))), s[0] / 2, s[1] + 1).Shape()
    if kind == "cylinder":
        return cyl
    box = BRepPrimAPI_MakeBox(gp_Pnt(at[0] - s[0], at[1] - s[1], at[2] - 2), 2 * s[0], 2 * s[1], 4.0).Shape()
    return BRepAlgoAPI_Cut(box, cyl).Shape()


@st.composite
def shapes(draw):
    """A solid, or one of its faces or edges."""
    solid = draw(solids())
    part = draw(st.sampled_from(("solid", "face", "edge")))
    if part == "solid":
        return solid
    items = faces_of(solid) if part == "face" else edges_of(solid)
    return items[draw(st.integers(0, len(items) - 1))]


def _read(dist) -> tuple:
    return (True, dist.Value()) if dist.IsDone() else (False,)


@given(shapes(), shapes())
@settings(deadline=None)
def test_a_threaded_distance_reads_the_value_a_single_thread_reads(a, b):
    from aicad.kernel.measure import _extrema

    assert _read(_extrema(a, b)) == _read(BRepExtrema_DistShapeShape(a, b))


def _boxed(shape) -> list:
    out = []
    for face in faces_of(shape):
        box = Bnd_Box()
        BRepBndLib.Add_s(face, box, False)
        out.append((face, box))
    return out


@given(st.lists(st.tuples(point, size), min_size=1, max_size=4), st.lists(st.tuples(point, size), min_size=1,
                                                                            max_size=4),
       st.sampled_from(((1.0, 0.0, 0.0), (0.0, -1.0, 0.0), (0.0, 0.0, 1.0), (0.6, 0.8, 0.0))), st.floats(0, 40))
@settings(deadline=None)
def test_the_near_pairs_are_the_ones_every_pairs_boxes_pick(movers, others, d, t):
    from aicad.kernel import states

    front = [fb for at, s in movers for fb in _boxed(BRepPrimAPI_MakeBox(gp_Pnt(*at), *s).Shape())]
    back = [fb for at, s in others for fb in _boxed(BRepPrimAPI_MakeBox(gp_Pnt(*at), *s).Shape())]
    trsf = states._shift(d, t)
    moved = [(f, b.Transformed(trsf)) for f, b in front]
    lows = sorted((bx.Distance(by), i, j) for i, (_, bx) in enumerate(moved) for j, (_, by) in enumerate(back))
    cut = lows[0][0] + 10.0
    want = (cut, {i for low, i, _ in lows if low <= cut}, {j for low, _, j in lows if low <= cut})
    assert states._near_pairs(front, back, trsf, (states._corners(front), states._corners(back))) == want
    assert states._gap(front, back, d, t, (states._corners(front), states._corners(back))) == \
        states._gap(front, back, d, t)

"""Lamp after-probe (sweep speed) fuzz: a layered linkage sweep's swept bound (`kernel.measure.sweep_bounds.planar_gap`)
is a lower bound on a pair's distance over the interval it is asked about, so `_refine` never skips an interval in
which the pair comes within `clear`.

For random boxes and cylinders, one turning in a random plane about a random axis along its normal (and shifting
across it), the other still: the bound over a random interval, at the pair's rate (the most a point of the mover moves
per unit of t: w x its farthest corner's reach from the axis + |s|), is never more than their exact distance (OCCT's)
at any of a dense run of t in the interval: their faces' distance, which the bound holds (whether one lies inside
the other cannot change while their faces stay apart, and `_refine` asks only between readings where they are apart).

`ci` runs a few examples; the `fuzz` profile `FUZZ_EXAMPLES` (`AICAD_FUZZ_PLANAR_SWEEP` overrides it), e.g.

    uv run pytest -q -p no:randomly tests/mech/test_fuzz_planar_sweep_bound.py --hypothesis-profile=fuzz
"""
import math
import os

import numpy as np
from hypothesis import given, settings
from hypothesis import strategies as st
from OCP.Bnd import Bnd_Box
from OCP.BRepBndLib import BRepBndLib
from OCP.BRepExtrema import BRepExtrema_DistShapeShape
from OCP.BRepPrimAPI import BRepPrimAPI_MakeBox, BRepPrimAPI_MakeCylinder
from OCP.gp import gp_Ax1, gp_Ax2, gp_Dir, gp_Pnt, gp_Trsf, gp_Vec
from OCP.TopAbs import TopAbs_FACE, TopAbs_SHELL
from OCP.TopExp import TopExp_Explorer
from OCP.TopLoc import TopLoc_Location

from aicad.kernel.measure.sweep_bounds import planar_gap, plane_basis

FUZZ = settings.default.max_examples >= 1000
FUZZ_EXAMPLES = int(os.environ.get("AICAD_FUZZ_PLANAR_SWEEP", "300"))
DENSE = 41  # t's read across the interval
SLACK = 1e-6  # mm: OCCT's own distance error


def examples(ci: int) -> settings:
    return settings(max_examples=FUZZ_EXAMPLES if FUZZ else ci, deadline=None)


class _Faces:
    """A stand-in `_Unit`: a shape's faces, each with its box, as `planar_gap` reads them."""

    def __init__(self, shape):
        self.faces = []
        shell = TopExp_Explorer(shape, TopAbs_SHELL)
        self.shape = shell.Current()  # its faces' distance: the bound's claim (inside or not is read at the ends)
        ex = TopExp_Explorer(shape, TopAbs_FACE)
        while ex.More():
            box = Bnd_Box()
            BRepBndLib.Add_s(ex.Current(), box, False)
            self.faces.append((ex.Current(), box))
            ex.Next()


def _solid(kind, corner, size):
    if kind == "box":
        return BRepPrimAPI_MakeBox(gp_Pnt(*corner), *size).Shape()
    axis = gp_Ax2(gp_Pnt(*corner), gp_Dir(0, 0, 1) if size[2] >= size[0] else gp_Dir(1, 0, 0))
    return BRepPrimAPI_MakeCylinder(axis, min(size[0], size[1]) / 2, max(size)).Shape()


coord = st.floats(-60.0, 60.0, allow_nan=False)
size = st.floats(1.0, 40.0, allow_nan=False)
solid = st.tuples(st.sampled_from(("box", "cylinder")), st.tuples(coord, coord, coord), st.tuples(size, size, size))
unit_vec = st.tuples(st.floats(-1, 1), st.floats(-1, 1), st.floats(-1, 1)).filter(lambda v: math.hypot(*v) > 0.2)


@examples(ci=25)
@given(x=solid, y=solid, normal=st.one_of(st.sampled_from(((0, 0, 1), (0, -1, 0), (1, 0, 0))), unit_vec),
       centre=st.tuples(coord, coord, coord), w=st.floats(-3.0, 3.0),
       s=st.tuples(st.floats(-40, 40), st.floats(-40, 40)), t0=st.floats(0.0, 1.0), width=st.floats(0.001, 1.0))
def test_the_planar_bound_never_passes_a_pair_closer_than_it(x, y, normal, centre, w, s, t0, width):
    ux, uy = _Faces(_solid(*x)), _Faces(_solid(*y))
    basis = plane_basis(normal)
    n = basis[2]
    shift = s[0] * basis[0] + s[1] * basis[1]  # across the normal: a planar motion keeps each point's place along it

    def trsf(t):
        turn, move = gp_Trsf(), gp_Trsf()
        turn.SetRotation(gp_Ax1(gp_Pnt(*centre), gp_Dir(*n)), w * t)
        move.SetTranslation(gp_Vec(*(shift * t)))
        return move.Multiplied(turn)

    # the mover's rate: w x its faces' boxes' farthest corner from the axis (they hold it) + |s|
    corners = []
    for _, box in ux.faces:
        lo, hi = box.CornerMin(), box.CornerMax()
        corners += [(a, b, c) for a in (lo.X(), hi.X()) for b in (lo.Y(), hi.Y()) for c in (lo.Z(), hi.Z())]
    rel = np.array(corners) - np.array(centre)
    reach = float(np.sqrt(np.maximum((rel * rel).sum(axis=1) - (rel @ n) ** 2, 0.0)).max())
    rate = abs(w) * reach + float(np.linalg.norm(shift))
    t1 = min(1.0, t0 + width)
    bound = planar_gap(ux, uy, lambda t: (trsf(t), None), n, rate)(t0, t1, 0.0, 0.0)
    for t in np.linspace(t0, t1, DENSE):
        d = BRepExtrema_DistShapeShape(ux.shape.Moved(TopLoc_Location(trsf(float(t)))), uy.shape).Value()
        assert bound <= d + SLACK, (bound, d, float(t))


def _pipe(points, r):
    """A pipe of radius `r` along a line (two points) or an arc (start, end, middle), as a cable's piece is drawn."""
    from OCP.BRepBuilderAPI import (
        BRepBuilderAPI_MakeEdge,
        BRepBuilderAPI_MakeFace,
        BRepBuilderAPI_MakeWire,
    )
    from OCP.BRepOffsetAPI import BRepOffsetAPI_MakePipe
    from OCP.GC import GC_MakeArcOfCircle
    from OCP.gp import gp_Circ

    a, b = gp_Pnt(*points[0]), gp_Pnt(*points[1])
    if len(points) == 2:
        edge = BRepBuilderAPI_MakeEdge(a, b).Edge()
        tangent = gp_Dir(gp_Vec(a, b))
    else:
        arc = GC_MakeArcOfCircle(a, gp_Pnt(*points[2]), b).Value()
        edge = BRepBuilderAPI_MakeEdge(arc).Edge()
        p, v = gp_Pnt(), gp_Vec()
        arc.D1(arc.FirstParameter(), p, v)
        tangent = gp_Dir(v)
    circle = BRepBuilderAPI_MakeEdge(gp_Circ(gp_Ax2(a, tangent), r)).Edge()
    face = BRepBuilderAPI_MakeFace(BRepBuilderAPI_MakeWire(circle).Wire()).Face()
    return BRepOffsetAPI_MakePipe(BRepBuilderAPI_MakeWire(edge).Wire(), face).Shape()


def _built(shape):
    from aicad.kernel.evaluate import Built
    from aicad.kernel.tagged import TaggedShape, TagTable

    return Built(None, TaggedShape(shape, TagTable({})))


near = st.floats(-25.0, 25.0, allow_nan=False)
point = st.tuples(near, near, near)


def _cable(pieces, r):
    """`_Pieces` of pipes along `pieces` ((a, b, middle or None)), those OCCT sweeps; None when none."""
    from aicad.kernel.measure.distance import _Pieces

    keys, shapes = [], []
    for a, b, mid in pieces:
        if math.dist(a, b) < 1.0 or (mid is not None and (min(math.dist(a, mid), math.dist(b, mid)) < 1.0 or
                                                          np.linalg.norm(np.cross(np.subtract(b, a),
                                                                                  np.subtract(mid, a))) < 1.0)):
            continue
        pts = (a, b) if mid is None else (a, b, mid)
        try:
            shapes.append(_pipe(pts, r))
        except Exception:  # noqa: BLE001, S112  a pipe OCCT will not sweep (a tight arc): not a cable's
            continue
        keys.append((*pts, r))
    return _Pieces(_built(shapes[0]), [_built(s) for s in shapes], keys) if keys else None


pieces_ = st.lists(st.tuples(point, point, st.one_of(st.none(), point)), min_size=1, max_size=3)


@examples(ci=25)
@given(box=st.tuples(st.tuples(near, near, near), st.tuples(size, size, size)), pieces=pieces_,
       r=st.floats(0.5, 4.0), others=st.one_of(st.none(), pieces_), r_other=st.floats(0.5, 4.0))
def test_the_spine_bound_never_passes_a_cable_closer_than_it(box, pieces, r, others, r_other):
    """A cable's pieces (pipes along lines and arcs) against a box, or another cable's: the centre lines' bound
    (`spine_gap`) is never more than the exact distance, faces and insides both (`_Pieces.distance`)."""
    from aicad.kernel.measure.distance import _Unit
    from aicad.kernel.measure.sweep_bounds import spine_gap

    cable = _cable(pieces, r)
    other = _Unit(_built(_solid("box", *box)), divide=True) if others is None else _cable(others, r_other)
    if cable is None or other is None:
        return
    bound = spine_gap(cable, other, None, None)
    exact = cable.distance(other)[0]
    assert bound is None or bound <= exact + SLACK, (bound, exact)


def _member(items):
    """`_Pieces` of a member's `Bar`s and `Hoop`s, keyed as a sweep keys them (`kernel.member_body.MemberBody.unit`);
    None when none is made."""
    from aicad.kernel.measure.distance import _Pieces, _Unit
    from aicad.kernel.member_body import solid_of
    from aicad.mechanism.member import Hoop

    keys, units = [], []
    for item in items:
        solid = solid_of(item)
        if solid is None:
            continue
        keys.append((item.start, item.end, item.radius) if not isinstance(item, Hoop) else (
            item.centre, tuple(c + n for c, n in zip(item.centre, item.normal)), (item.inner, item.outer,
                                                                                   item.thickness)))
        units.append(_Unit(_built(solid), divide=False))
    if not keys:
        return None
    from aicad.kernel.common import compound

    return _Pieces(_built(compound([u.shape for u in units])), None, keys, list(range(len(keys))), units=units)


def _item(kind, a, b, r, inner, thick):
    from aicad.mechanism.member import Bar, Hoop

    if kind == "bar":
        return Bar(a, b, r)
    n = np.subtract(b, a)
    if np.linalg.norm(n) < 1e-3:
        n = np.array([0.0, 0.0, 1.0])
    return Hoop(a, tuple(float(v) for v in n / np.linalg.norm(n)), inner, inner + r, thick)


item_ = st.tuples(st.sampled_from(("bar", "hoop")), point, point, st.floats(0.5, 6.0), st.floats(0.5, 6.0),
                  st.floats(0.3, 6.0))


@examples(ci=25)
@given(box=st.tuples(st.tuples(near, near, near), st.tuples(size, size, size)),
       items=st.lists(item_, min_size=1, max_size=3), others=st.one_of(st.none(), pieces_), r_other=st.floats(0.5, 4.0))
def test_the_spine_bound_never_passes_a_member_closer_than_it(box, items, others, r_other):
    """A member's pieces (a coil's `Bar`s, a hook's `Hoop` loops, each a solid as `member_body.solid_of` makes it,
    keyed as a sweep keys it) against a box or a cable: `spine_gap` (a loop by the cylinder that holds it) is never
    more than the exact distance."""
    from aicad.kernel.measure.distance import _Unit
    from aicad.kernel.measure.sweep_bounds import spine_gap

    member = _member([_item(*i) for i in items])
    other = _Unit(_built(_solid("box", *box)), divide=True) if others is None else _cable(others, r_other)
    if member is None or other is None:
        return
    for x, y in ((member, other), (other, member)) if others is not None else ((member, other),):
        bound = spine_gap(x, y, None, None)
        exact = x.distance(y)[0]
        assert bound is None or bound <= exact + SLACK, (bound, exact)

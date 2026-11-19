"""R2 fix D2's properties: two tip_ok checks share a loop's geometry exactly when they read the same node, profile,
tip, work, slides and poses (`kernel.tip._reads`), whatever their loads, cuts, torques and targets; a block's bores are
filled whole (`_bored`): a box bored through, or counterbored, on any axis, filled to its box exactly, and a turned
part's own outside (a convex cylinder) never counted."""
import math
from types import SimpleNamespace

import pytest
from hypothesis import given
from hypothesis import strategies as st

from aicad.structure.kernel import stiffness_measured as tip
from aicad.structure.kernel import stiffness_loops

_OBJECTS = [object() for _ in range(12)]  # what a declaration names, by identity


@given(st.lists(st.integers(0, 1), min_size=6, max_size=6), st.lists(st.integers(0, 1), min_size=6, max_size=6),
       st.floats(1.0, 100.0), st.floats(1.0, 100.0), st.sampled_from([None, 0.5]), st.sampled_from([(), (1.0, 3.05)]))
def test_two_checks_share_a_key_exactly_when_they_read_the_same(a, b, fa, fb, torque, peak):
    """Each of the six read fields from one of two objects (a pose's position by value): equal keys iff the picks
    agree; the check's own fields (its load, its cut's peak, its torque) never part the keys."""
    def reads(picks, force, torque_, peak_):
        node, profile, port, work, slide, at = picks
        return stiffness_loops._reads(_OBJECTS[node], SimpleNamespace(
            point=_OBJECTS[2 + port], ground=_OBJECTS[4 + work], slides=(_OBJECTS[6 + slide],),
            end="aicad.kits.cnc.kernel.tip_tool:ToolEnd",
            poses=(("p", ((_OBJECTS[8], 10.0 * (1 + at)),)),), loads=(("x", (1, 0, 0), force),), peak=peak_,
            torque=torque_), _OBJECTS[10 + profile])[0]

    assert (reads(a, fa, torque, peak) == reads(b, fb, None, ())) == (a == b)


def _box(w, d, h):
    from OCP.BRepPrimAPI import BRepPrimAPI_MakeBox

    return BRepPrimAPI_MakeBox(w, d, h).Shape()


def _cylinder(r, length, at, axis):
    from OCP.BRepPrimAPI import BRepPrimAPI_MakeCylinder
    from OCP.gp import gp_Ax2, gp_Dir, gp_Pnt

    return BRepPrimAPI_MakeCylinder(gp_Ax2(gp_Pnt(*at), gp_Dir(*axis)), r, length).Shape()


def _cut(a, b):
    from OCP.BRepAlgoAPI import BRepAlgoAPI_Cut

    op = BRepAlgoAPI_Cut(a, b)
    op.Build()
    assert op.IsDone()
    return op.Shape()


@given(st.floats(10.0, 60.0), st.floats(10.0, 60.0), st.floats(10.0, 60.0), st.sampled_from([0, 1, 2]),
       st.floats(0.15, 0.4), st.floats(0.3, 0.7), st.floats(0.3, 0.7), st.booleans(), st.floats(0.2, 0.8))
def test_a_bore_is_filled_whole_on_any_axis_through_or_counterbored(w, d, h, axis, rf, u, v, counterbored, depth):
    """A box bored along one of its axes, its bore's radius `rf` of the smaller cross extent, anywhere it fits; a
    counterbore of 1.5x the radius, `depth` of the way down: `_bored` is the hole's own volume, so the box's volume and
    its bores' make the box."""
    from aicad.kernel.faces import volume

    dims = (w, d, h)
    cross = [i for i in range(3) if i != axis]
    r = rf * min(dims[cross[0]], dims[cross[1]])
    big = 1.5 * r
    at = [0.0, 0.0, 0.0]
    for i, f in zip(cross, (u, v)):  # the bore's centre, its counterbore inside the box
        at[i] = big + f * (dims[i] - 2 * big) if dims[i] > 2 * big else dims[i] / 2
    if counterbored and any(dims[i] <= 2 * big for i in cross):
        counterbored = False
    direction = tuple(1.0 if i == axis else 0.0 for i in range(3))
    start = list(at)
    start[axis] = -1.0
    shape = _cut(_box(w, d, h), _cylinder(r, dims[axis] + 2, start, direction))
    want = math.pi * r * r * dims[axis]
    if counterbored:
        shape = _cut(shape, _cylinder(big, depth * dims[axis] + 1, start, direction))
        want += math.pi * (big * big - r * r) * depth * dims[axis]
    assert stiffness_loops._bored(shape) == pytest.approx(want, rel=1e-6)
    assert volume(shape) + stiffness_loops._bored(shape) == pytest.approx(w * d * h, rel=1e-6)


@given(st.floats(2.0, 40.0), st.floats(2.0, 80.0))
def test_a_turned_parts_own_outside_is_never_a_bore(r, length):
    assert stiffness_loops._bored(_cylinder(r, length, (0.0, 0.0, 0.0), (0.0, 0.0, 1.0))) == 0.0

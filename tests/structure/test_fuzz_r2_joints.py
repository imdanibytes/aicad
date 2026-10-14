"""R2 Task 4's properties: a face-to-face joint's edge reading is never softer than its centroid's (the parallel-axis
theorem), its band is ordered, its decompression moment grows with the torque and its closure break-even inverts it;
every bracket band is ordered and two brackets are never softer than one."""
import math

from hypothesis import assume, given
from hypothesis import strategies as st

from aicad.structure import joint_springs as js

coord = st.floats(-40.0, 40.0)


@given(st.lists(st.tuples(coord, coord), min_size=2, max_size=8, unique=True), st.floats(0.5, 20.0),
       st.floats(0.5, 20.0), st.sampled_from([3.0, 4.0, 5.0, 6.0]))
def test_a_face_to_face_joints_edge_reading_and_band(points, du, dv, d):
    mu = sum(p[0] for p in points) / len(points)
    mv = sum(p[1] for p in points) / len(points)
    pts = [(u - mu, v - mv) for u, v in points]
    edge = (min(p[0] for p in pts) - du, max(p[0] for p in pts) + du, min(p[1] for p in pts) - dv,
            max(p[1] for p in pts) + dv)
    joint = js.face_to_face(pts, edge, d)
    centroid_u = 10e3 * sum(p[1] ** 2 for p in pts)
    assume(centroid_u > 0)
    assert joint.band.soft[4] >= centroid_u * (1 - 1e-12)
    for k in range(6):
        assert joint.band.soft[k] <= joint.band.centre[k] <= joint.band.stiff[k]
    lo, hi = js.face_to_face(pts, edge, d, 1.0), js.face_to_face(pts, edge, d, 4.0)
    assert hi.m_dec[0] > lo.m_dec[0] and hi.slip > lo.slip
    moment = 0.37 * lo.m_dec[0]
    assert math.isclose(lo.closure(moment, 0.0) * lo.n * lo.width[1] / 6, moment, rel_tol=1e-9)


@given(st.floats(15.0, 50.0), st.booleans())
def test_bracket_bands_are_ordered_and_two_are_stiffer_than_one(size, torsion):
    one, two = js.bracket(size, 1, in_torsion=torsion), js.bracket(size, 2, in_torsion=torsion)
    for band in (one, two):
        for k in range(6):
            assert band.soft[k] <= band.centre[k] <= band.stiff[k]
    for k in (4, 5):
        assert two.soft[k] >= one.soft[k] and two.stiff[k] >= one.stiff[k]

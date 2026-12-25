"""R2 Task 4's properties: a face-to-face joint's edge reading is never softer than its centroid's (the parallel-axis
theorem), its band is ordered, its decompression moment grows with the torque and its closure break-even inverts it;
every bracket band is ordered and two brackets are never softer than one (every dof, every end); the closure sums
its rows (biaxial bending opens a corner first) and a torqued joint's opening is its inverse."""
import math

from hypothesis import assume, given
from hypothesis import strategies as st

from aicad.kits.structure import joint_springs as js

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
    for k in range(6):  # T4 I1: every dof, at every end (a second bracket halved the torsion centre)
        for end in ("stiff", "centre", "soft"):
            assert two.at(end)[k] >= one.at(end)[k]
    plain = js.bracket(size, 1)
    for end in ("stiff", "centre", "soft"):  # the friction pivot flag never stiffens a joint
        assert one.at(end)[3] <= plain.at(end)[3]


@given(st.floats(-5e4, 5e4), st.floats(-5e4, 5e4), st.floats(5.0, 60.0), st.floats(5.0, 60.0),
       st.floats(0.2, 10.0))
def test_closure_sums_the_rows_and_inverts_the_opening(m_u, m_v, bu, bv, torque):
    """T4 I2: the closure at (M_u, M_v) is the sum of the uniaxial closures (the corner opens first), and a torqued
    joint's `opening` at those moments is closure/F_p."""
    pts = [(-bu / 3, -bv / 3), (bu / 3, -bv / 3), (bu / 3, bv / 3), (-bu / 3, bv / 3)]
    edge = (-bu / 2, bu / 2, -bv / 2, bv / 2)
    joint = js.face_to_face(pts, edge, 5.0)
    assert math.isclose(joint.closure(m_u, m_v), joint.closure(m_u, 0.0) + joint.closure(0.0, m_v), rel_tol=1e-12,
                        abs_tol=1e-12)
    tight = js.face_to_face(pts, edge, 5.0, torque)
    assert math.isclose(tight.opening(m_u, m_v), tight.closure(m_u, m_v) / tight.preload, rel_tol=1e-9,
                        abs_tol=1e-12)


@given(st.lists(st.floats(1e3, 1e10), min_size=3, max_size=3), st.sampled_from(["single", "line", "spread"]))
def test_a_bounded_joints_band_lies_between_rigid_and_pinned_and_is_never_pinned_inside(turn, pattern):
    """T4 I3: a bounded joint's soft end is finite and positive on every dof (never pinned inside the band), rigid
    where E1's pinned bound holds it, half the member's own turn where pinning frees it; ordered stiff ≥ centre ≥
    soft."""
    held = {"single": (0, 1, 2), "line": (0, 1, 2, 3, 5), "spread": (0, 1, 2, 3, 4, 5)}[pattern]
    band = js.bounded("a group", held, tuple(turn), "a member")
    for d in range(6):
        assert band.stiff[d] == math.inf and 0 < band.soft[d] <= band.centre[d] <= band.stiff[d]
        if d in held:
            assert band.soft[d] == math.inf
        else:
            assert math.isclose(band.soft[d], 0.5 * turn[d - 3], rel_tol=1e-12)

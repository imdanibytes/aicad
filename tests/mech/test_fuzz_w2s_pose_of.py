"""Fuzz W2's nested poses (#88): `mech.slider_crank` closes its loop for any crank, rod, line and offset (the pin on
the crank's circle, the rod its length, the slider on its line beyond the pin, the rod's turn along it), and stands
the rod and the slider where the `mech.Linkage` solve (Newton's) puts them, a turn later the same. `ci` profile in the
suite; `--hypothesis-profile=fuzz` for more."""
import math

from hypothesis import given
from hypothesis import strategies as st

from aicad.kits import mech
from tests.mech.test_fuzz_linkage_slide import _build


@st.composite
def cranks(draw):
    """`(r, l, e)`: a crank, a rod longer than r + |e| by at least 15% of r, a line offset."""
    r = draw(st.floats(5, 200))
    e = draw(st.floats(-0.8, 0.8)) * r
    return r, r + abs(e) + draw(st.floats(0.15, 6)) * r, e


@given(cranks(), st.floats(0, 360), st.floats(-180, 180), st.floats(-720, 720))
def test_the_closed_form_closes(sc, line, throw, at):
    r, l, e = sc
    d = (math.cos(math.radians(line)), math.sin(math.radians(line)))
    n = (-d[1], d[0])
    (pu, pv, turn), (su, sv, slid) = mech.slider_crank(at, crank=r, rod=l, along=d, throw=throw, offset=e)
    tol = 1e-9 * max(1.0, l)
    assert abs(math.hypot(pu, pv) - r) < tol  # the pin on the crank's circle
    assert abs(math.hypot(su - pu, sv - pv) - l) < tol  # the rod its length
    assert abs(su * n[0] + sv * n[1] - e) < tol and slid == 0.0  # the slider on its line, unturned
    assert (su - pu) * d[0] + (sv - pv) * d[1] > 0  # beyond the pin along the line
    c, s = math.cos(math.radians(turn)), math.sin(math.radians(turn))
    along = (c * d[0] - s * d[1], s * d[0] + c * d[1])  # the line turned by the rod's turn: the rod's way
    assert math.dist(along, ((su - pu) / l, (sv - pv) / l)) < 1e-9
    # the pin at throw + at round from the line, anticlockwise
    want = math.radians(line + throw + at)
    assert math.dist((pu, pv), (r * math.cos(want), r * math.sin(want))) < tol


@given(cranks(), st.floats(-720, 720))
def test_the_closed_form_is_the_linkage_solve(sc, t):
    r, l, e = sc
    lk, (_, _, rod, piston) = _build(r, l, e, 0.0)
    want, built = (mech.slider_crank(x, crank=r, rod=l, along=(1, 0), offset=e) for x in (t, 0.0))
    for link, (u, v, turn), (_, _, turn0) in zip((rod, piston), want, built):
        got = lk.pose(link, t)
        assert math.dist(got[:2], (u, v)) < 1e-6 * max(1.0, l)
        # the solve turns a link from as built (this rod built unturned, leaning to its pin): the turns agree from there
        assert abs((got[2] - (turn - turn0) + 180) % 360 - 180) < 1e-6

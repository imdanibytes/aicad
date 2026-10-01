"""Fuzzing `Draft` (M2b Task 6; spec §3.4, §8.8 `Draft`): a random box, one
of its faces, one of that face's four edges, and a neutral plane through
that edge square to the face (its pull direction either way along the
face, across the edge), drafted by an angle in +-[0.5deg, 10deg]. Each
case either

- builds one valid solid, every face tagged, the drafted face (and only
  it) carrying `draft.faces`, standing `|angle|` from the pull direction,
  and the volume moved by the wedge `L H^2 tan(a) / 2` (L the edge's
  length, H the face's extent across it), less for a positive angle and
  more for a negative one; or
- is a clean `feature-failed` naming the drafted face, which it must be
  when the tilted face would pass the box's far side (`H tan a` beyond the
  box's depth behind the face).

The oracles are written here, never taken from `faceops`, `explain`,
`frames` or `sweeps` (the M2a review, finding 6)."""
import math

from hypothesis import assume, event, given
from hypothesis import strategies as st

from aicad.kernel import faceops
from aicad.kernel.faces import exact_volume, is_valid, plane_normal, solids_of
from aicad.kernel.frames import Frame
from aicad.kernel.ops import extrude
from aicad.kernel.sketch import sketch_face
from aicad.kernel.tagged import KernelOpError
from aicad.refs.faceset import resolve
from aicad.refs.tags import Tag
from tests.kernel.invariants import assert_all_faces_tagged

WORLD = Frame((0.0, 0.0, 0.0), (1.0, 0.0, 0.0), (0.0, 1.0, 0.0), (0.0, 0.0, 1.0))
# role, key, the axis of its normal, the sign of its normal
FACES = [("end", None, 2, 1), ("start", None, 2, -1), ("side", "+u", 0, 1), ("side", "-u", 0, -1),
         ("side", "+v", 1, 1), ("side", "-v", 1, -1)]
MARGIN = 1e-3  # mm: cases this close to passing the far side are left out


def _axis(i, sign=1.0):
    return tuple(sign * (1.0 if j == i else 0.0) for j in range(3))


def _frame(origin, n):
    a = (1.0, 0.0, 0.0) if abs(n[0]) < 0.9 else (0.0, 1.0, 0.0)
    u = (a[1] * n[2] - a[2] * n[1], a[2] * n[0] - a[0] * n[2], a[0] * n[1] - a[1] * n[0])
    k = math.sqrt(sum(c * c for c in u))
    u = tuple(c / k for c in u)
    v = (n[1] * u[2] - n[2] * u[1], n[2] * u[0] - n[0] * u[2], n[0] * u[1] - n[1] * u[0])
    return Frame(origin, u, v, n)


@st.composite
def cases(draw):
    size = (draw(st.floats(5, 60)), draw(st.floats(5, 60)), draw(st.floats(5, 60)))
    role, key, i, sign = draw(st.sampled_from(FACES))
    across = draw(st.sampled_from([j for j in range(3) if j != i]))  # the pull direction's axis
    at_high = draw(st.booleans())  # the edge at the + or - end of `across`
    pull_sign = draw(st.sampled_from([1.0, -1.0]))
    magnitude = draw(st.floats(0.5, 10))
    angle = magnitude * draw(st.sampled_from([1.0, -1.0]))
    return size, (role, key, i, sign), across, at_high, pull_sign, angle


def _box(size):
    w, d, h = size
    return extrude("b", sketch_face("rect", {"du": w, "dv": d}, WORLD), h)


@given(cases())
def test_a_random_draft_builds_the_wedge_or_names_the_face(case):
    size, (role, key, i, sign), across, at_high, pull_sign, angle = case
    w, d, h = size
    lo = (-w / 2, -d / 2, 0.0)
    hi = (w / 2, d / 2, h)
    # the edge: on the face (axis i at its side), at one end of `across`, running along the third axis
    along = 3 - i - across
    origin = [0.0, 0.0, 0.0]
    origin[i] = hi[i] if sign > 0 else lo[i]
    origin[across] = hi[across] if at_high else lo[across]
    origin[along] = lo[along]
    pull = _axis(across, pull_sign)
    L = hi[along] - lo[along]  # the edge's length
    H = hi[across] - lo[across]  # the face's extent across the edge
    depth = hi[i] - lo[i]  # the box behind the face
    t = math.tan(math.radians(abs(angle)))
    passes = angle > 0 and H * t >= depth
    assume(abs(H * t - depth) > MARGIN or angle < 0)
    b = _box(size)
    tag = Tag("b", role, key=key)
    label = str(tag)
    before = exact_volume(b.shape)
    try:
        d_ = faceops.draft(b, [(label, resolve(b.table, tag))], angle, _frame(tuple(origin), pull), "draft")
    except KernelOpError as err:
        event("feature-failed")
        assert err.code == "feature-failed", err
        assert label in err.message, err.message
        return
    assert not passes, f"built a draft whose face passes the box's far side ({H * t} >= {depth})"
    event("built")
    assert is_valid(d_.shape) and len(solids_of(d_.shape)) == 1
    assert_all_faces_tagged(d_)
    drafted = d_.table.faces_with(Tag("draft", "faces"))
    assert len(drafted) == 1 and set(drafted) == set(d_.table.faces_with(tag))
    n = plane_normal(drafted[0].face)
    assert abs(abs(sum(a * b_ for a, b_ in zip(n, pull))) - math.sin(math.radians(abs(angle)))) < 1e-9
    wedge = L * H**2 * t / 2
    change = exact_volume(d_.shape) - before
    assert (change < 0) if angle > 0 else (change > 0)
    assert abs(abs(change) - wedge) <= 1e-9 * max(before, 1.0), (change, wedge)

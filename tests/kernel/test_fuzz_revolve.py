"""Fuzzing `Revolve` through the DSL (M2b Task 3; spec §3.4, §8.8):
random star-shaped profiles of 3-7 points on one side of the axis line
(touching it or clear of it), about u or v, the line moved by `offset`,
random angles in (0, 360deg], random turns and frame normals. Each case
builds one valid solid with every face tagged, whose volume is Pappus's
(the profile's area times its centroid's distance from the line times
the angle, by the shoelace formula written here); a partial revolve has
its `start` and `end`, each facing out of the solid, a full one neither.

Oracles are written here, never taken from `sweeps`, `frames` or
`evaluate` (the M2a review, finding 6)."""
import math

from hypothesis import example, given
from hypothesis import strategies as st

from aicad import Datum, Part, Revolve, Sketch, deg, mm
from aicad.kernel.evaluate import evaluate
from aicad.kernel.faces import is_valid, plane_normal, solids_of, volume
from aicad.kernel.tagged import KernelOpError
from tests.kernel import fuzz_isolation
from tests.kernel.fuzz_isolation import note
from tests.kernel.invariants import assert_all_faces_tagged

NORMALS = ["+z", "-y", "+x", (1.0, 2.0, 3.0), (-1.0, 0.5, -0.2)]


def _star(centre, angles, radii):
    """A simple counterclockwise polygon: points at increasing angles about
    `centre`, each at its own radius."""
    order = sorted(zip(angles, radii))
    return [(centre[0] + r * math.cos(a), centre[1] + r * math.sin(a)) for a, r in order]


def _area_and_centroid(points):
    a = cx = cy = 0.0
    for p, q in zip(points, points[1:] + points[:1]):
        c = p[0] * q[1] - q[0] * p[1]
        a += c / 2
        cx += (p[0] + q[0]) * c / 6
        cy += (p[1] + q[1]) * c / 6
    return a, (cx / a, cy / a)


@st.composite
def cases(draw):
    n = draw(st.integers(3, 7))
    # angles spread round the circle (each in its own sector), so the star is simple
    angles = [2 * math.pi * (i + draw(st.floats(0.3, 0.7))) / n for i in range(n)]  # gaps under a half turn
    radii = [draw(st.floats(0.5, 20.0)) for _ in range(n)]
    centre = (draw(st.floats(-30, 30)), draw(st.floats(-30, 30)))
    points = _star(centre, angles, radii)
    axis = draw(st.sampled_from(["u", "v"]))
    k = 0 if axis == "v" else 1  # the coordinate across the line
    lo, hi = min(p[k] for p in points), max(p[k] for p in points)
    gap = draw(st.sampled_from([0.0, 0.0, 0.3, 5.0]))
    side = draw(st.sampled_from([1, -1]))
    offset = lo - gap if side > 0 else hi + gap  # the line below (the profile on its + side) or above it
    angle = draw(st.one_of(st.just(360.0), st.floats(0.5, 360.0)))
    turn = draw(st.floats(-180, 180))
    normal = draw(st.sampled_from(NORMALS))
    return points, axis, offset, angle, turn, normal


def _build(points, axis, offset, angle, turn, normal):
    class Turned(Part):
        def build(self):
            self.f = Datum.frame(normal=normal, turn=turn * deg)
            sketch = Sketch.polygon(points=[(u * mm, v * mm) for u, v in points]).on(self.f)
            self.body = Revolve(sketch, angle=angle * deg, axis=axis, offset=offset * mm)

    p = Turned()
    return p, evaluate(p)


@given(cases())
@example(([(0.0, 0.0), (10.0, 0.0), (5.0, 10.0)], "v", 0.0, 360.0, 0.0, "-y"))  # the spike's triangle
@example(([(0.0, 0.0), (10.0, 0.0), (5.0, 10.0)], "u", 0.0, 90.0, 30.0, (1.0, 2.0, 3.0)))  # an edge on the line
# one vertex on the line (a cone apex MakeRevol rebuilds; the fuzz's first find); then the kernel's limits
# (seed 2): a hair short of a whole turn, an edge a hair off the line, an edge a hair off parallel to it
@example(([(0.5000000000000001, 0.8660254037844386), (-1.0, 1.2246467991473532e-16),
           (0.5000000000000001, -0.8660254037844386)], "u", -0.8660254037844386, 359.99999999999994, 0.0, "+z"))
@example(([(0.39806276613144453, 0.3025657518949937), (-0.679806287816076, 0.3026692597888281),
           (0.5000000000000001, -0.8660254037844386)], "u", 0.3026692597888281, 360.0, 0.0, "+z"))
@example(([(0.3979184523044418, 0.3027555207021628), (-0.679806287816076, 0.3026692597888281),
           (0.5000000000000001, -0.8660254037844386)], "u", -0.8660254037844386, 360.0, 0.0, "+z"))
@example(([(0.0, 1.0), (-1.0, 0.0), (0.5, -0.8660254037844386)], "u", -0.8660254037844386, 360.0, 0.0, "+z"))
def test_random_revolves_are_valid_tagged_and_pappus(case):
    fuzz_isolation.run(_check, case)  # in a worker process (fuzz_isolation)


def _check(case):
    note("revolve")  # a native crash in here is not a known one (fuzz_isolation)
    points, axis, offset, angle, turn, normal = case
    try:
        p, built = _build(points, axis, offset, angle, turn, normal)
    except KernelOpError as err:
        # the kernel's limits (M2b Task 3): refused, never built wrong, and only near them
        why = _near_a_limit(points, axis, offset, angle)
        assert why, f"refused away from every kernel limit: {err}"
        assert err.code == "feature-failed" and err.cause is not None and any(w in err.cause for w in why), (
            why, err.cause)
        return
    body = built.body
    assert is_valid(body.shape)
    assert len(solids_of(body.shape)) == 1
    assert_all_faces_tagged(body)
    area, c = _area_and_centroid(points)
    distance = abs(c[0 if axis == "v" else 1] - offset)
    expected = area * distance * math.radians(angle)
    assert abs(volume(body.shape) - expected) <= 1e-7 * expected
    if angle == 360:
        assert "start" not in p.body.role_names() and "end" not in p.body.role_names()
        return
    # the sketch frame, by the face-frame rule and the turn (written here), and the axis line in it
    u, v, n = _frame(normal, turn)
    line_dir = v if axis == "v" else u
    line_point = _scale(offset, u) if axis == "v" else _scale(offset, v)
    c3 = _add(_scale(c[0], u), _scale(c[1], v))
    step = min(1.0, angle / 2)
    for role, turned in (("start", step), ("end", angle - step)):
        (face,) = [k.face for k in built.faces(getattr(p.body, role))]
        frame = built.frame_of(getattr(p.body, role))
        assert all(abs(a - b) <= 1e-7 for a, b in zip(plane_normal(face), frame.n))
        # the cap faces out of the solid: the profile's centroid turned a little into the sweep lies behind it
        inside = _rodrigues(c3, line_point, line_dir, turned)
        assert _dot(_sub(inside, frame.origin), frame.n) < 0
        # and the axis line lies in the cap's plane, along its v (axis "v") or u (axis "u")
        assert abs(_dot(_sub(line_point, frame.origin), frame.n)) <= 1e-6 * max(1.0, abs(offset))
        along = frame.v if axis == "v" else frame.u
        assert abs(abs(_dot(along, line_dir)) - 1) <= 1e-9
        assert abs(_dot(frame.v, line_dir) - 1) <= 1e-9 if axis == "v" else True


def _near_a_limit(points, axis, offset, angle):
    """The words a refusal may use when the case is near one of the
    kernel's limits (empty when it is near none): an angle within 1e-8 rad
    of a whole turn; an edge within 1e-3 rad of parallel or square to the
    axis but not exactly (OCCT sweeps it as a cylinder or a plane); an edge
    within 1e-3mm of the axis but not on it (OCCT sweeps nothing from it)."""
    why = []
    if angle < 360 and math.radians(360 - angle) <= 1e-8:
        why.append("whole turn")
    k = 0 if axis == "v" else 1
    for a, b in zip(points, points[1:] + points[:1]):
        ra, rb = abs(a[k] - offset), abs(b[k] - offset)
        za, zb = a[1 - k], b[1 - k]
        tilt = math.atan2(abs(rb - ra), abs(zb - za))
        if 0 < tilt < 1e-3:
            why.append("off parallel")
        if 0 < math.pi / 2 - tilt < 1e-3:
            why.append("off square")
        if 0 < max(ra, rb) < 1e-3:
            why.append("without being on it")
    return why


def _add(*vs):
    return tuple(sum(c) for c in zip(*vs))


def _sub(a, b):
    return tuple(x - y for x, y in zip(a, b))


def _scale(k, a):
    return tuple(k * x for x in a)


def _dot(a, b):
    return sum(x * y for x, y in zip(a, b))


def _cross(a, b):
    return (a[1] * b[2] - a[2] * b[1], a[2] * b[0] - a[0] * b[2], a[0] * b[1] - a[1] * b[0])


def _unit(a):
    return _scale(1 / math.sqrt(_dot(a, a)), a)


def _rodrigues(p, point, k, degrees):
    a = math.radians(degrees)
    r = _sub(p, point)
    return _add(point, _scale(math.cos(a), r), _scale(math.sin(a), _cross(k, r)),
                _scale(_dot(k, r) * (1 - math.cos(a)), k))


def _frame(normal, turn):
    """(u, v, n) of `Datum.frame(normal=, turn=)` at the origin: n the unit
    normal, v +z projected onto the plane (+y when n is along z), u = v x n,
    then u and v turned `turn` degrees about n."""
    named = {"+x": (1.0, 0.0, 0.0), "-y": (0.0, -1.0, 0.0), "+z": (0.0, 0.0, 1.0)}
    n = _unit(named.get(normal, normal) if isinstance(normal, str) else normal)
    up = (0.0, 1.0, 0.0) if abs(n[2]) > 0.9 else (0.0, 0.0, 1.0)
    u0 = _unit(_cross(up, n))
    v0 = _cross(n, u0)
    t = math.radians(turn)
    return (_add(_scale(math.cos(t), u0), _scale(math.sin(t), v0)),
            _add(_scale(-math.sin(t), u0), _scale(math.cos(t), v0)), n)

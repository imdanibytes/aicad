"""Fuzzing `Loft` through the DSL (M2b Task 4; spec §3.4, §8.8): random
rect → rect lofts, two or three sections, of random sizes and heights,
each section turned up to 60deg from the one before, on random frame
normals, ruled or smooth. Each case builds one valid solid with every face
tagged, or is refused with a clean `feature-failed` whose cause says the
sides cross (a ruled one only when the corners' own sections turn inside
out; a smooth one's B-spline sides can also overshoot a section); a built
one has:

- the volume of its ruled segments (the prismatoid of each: h/6 (A0 +
  4 Am + A1), Am the polygon of the corners' midpoints, written here; exact
  for a ruled loft between parallel sections) to 1e-7, integrated exactly;
  a smooth loft of two sections is ruled (the same solid);
- `start` and `end` on the first and last section's planes, facing out of
  the solid, with the cap frames (the section's frame, flipped at `start`);
- each keyed side of an untwisted segment a plane facing its key's
  direction, with that as its nominal frame's n.

Oracles are written here, never taken from `sweeps`, `frames` or
`evaluate` (the M2a review, finding 6)."""
import math

from hypothesis import example, given
from hypothesis import strategies as st

from aicad import Datum, Loft, Part, Sketch, deg, mm
from aicad.kernel.evaluate import evaluate
from aicad.kernel.faces import exact_volume, is_planar, is_valid, plane_normal, solids_of
from aicad.kernel.tagged import KernelOpError
from tests.kernel import fuzz_isolation
from tests.kernel.fuzz_isolation import note
from tests.kernel.invariants import assert_all_faces_tagged

NORMALS = ["+z", "-y", "+x", (1.0, 2.0, 3.0), (-1.0, 0.5, -0.2)]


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


def _frame(normal):
    """(u, v, n) of `Datum.frame(normal=)` at the origin: n the unit
    normal, v +z projected onto the plane (+y when n is along z), u = v x n."""
    named = {"+x": (1.0, 0.0, 0.0), "-y": (0.0, -1.0, 0.0), "+z": (0.0, 0.0, 1.0)}
    n = _unit(named.get(normal, normal) if isinstance(normal, str) else normal)
    up = (0.0, 1.0, 0.0) if abs(n[2]) > 0.9 else (0.0, 0.0, 1.0)
    u = _unit(_cross(up, n))
    return u, _cross(n, u), n


def _corners(du, dv, turn):
    c, s = math.cos(math.radians(turn)), math.sin(math.radians(turn))
    pts = [(-du / 2, -dv / 2), (du / 2, -dv / 2), (du / 2, dv / 2), (-du / 2, dv / 2)]
    return [(c * x - s * y, s * x + c * y) for x, y in pts]


def _shoelace(pts):
    return sum(p[0] * q[1] - q[0] * p[1] for p, q in zip(pts, pts[1:] + pts[:1])) / 2


def _mid(a, b):
    return [((p[0] + q[0]) / 2, (p[1] + q[1]) / 2) for p, q in zip(a, b)]


def _prismatoid(a, b, h):
    return h / 6 * (_shoelace(a) + 4 * _shoelace(_mid(a, b)) + _shoelace(b))


def _inside_out(a, b, samples=64) -> bool:
    """Whether the section of the ruled segment from polygon `a` to `b`
    turns inside out (its corners' polygon's area reaches zero or below)
    somewhere along it."""
    for i in range(samples + 1):
        t = i / samples
        pts = [((1 - t) * p[0] + t * q[0], (1 - t) * p[1] + t * q[1]) for p, q in zip(a, b)]
        if _shoelace(pts) <= 0:
            return True
    return False


@st.composite
def cases(draw):
    n = draw(st.integers(2, 3))
    sections, turn, height = [], draw(st.floats(-180, 180)), 0.0
    for i in range(n):
        if i:
            turn += draw(st.floats(-60, 60))
            height += draw(st.floats(2, 50))
        sections.append((draw(st.floats(2, 60)), draw(st.floats(2, 60)), turn, height))
    return sections, draw(st.booleans()), draw(st.sampled_from(NORMALS))


def _part(sections, ruled, normal):
    class Lofted(Part):
        def build(self):
            self.f = Datum.frame(normal=normal)
            self.body = Loft([Sketch.rect(du * mm, dv * mm).on(self.f, lift=h * mm, turn=t * deg)
                              for du, dv, t, h in sections], ruled=ruled)

    return Lofted()


def _check(sections, ruled, normal):
    note("loft")  # a native crash in here is not a known one (fuzz_isolation)
    p = _part(sections, ruled, normal)
    corners = [_corners(du, dv, t) for du, dv, t, _ in sections]
    crossing = any(_inside_out(a, b) for a, b in zip(corners, corners[1:]))
    try:
        built = evaluate(p)
    except KernelOpError as err:
        assert err.code == "feature-failed", err
        assert err.cause and err.cause.startswith("loft sides cross each other"), err
        if ruled or len(sections) == 2:
            assert crossing, f"refused, though no segment's corners turn inside out: {err}"
        else:  # a smooth loft's B-spline sides can overshoot a section (the corners say nothing of that)
            assert "use ruled=True" in err.cause
        return
    body = built.body
    assert is_valid(body.shape) and len(solids_of(body.shape)) == 1
    assert_all_faces_tagged(body)
    assert not crossing
    u, v, n = _frame(normal)
    if ruled or len(sections) == 2:
        expected = sum(_prismatoid(a, b, s2[3] - s1[3])
                       for a, b, s1, s2 in zip(corners, corners[1:], sections, sections[1:]))
        assert exact_volume(body.shape) == _approx(expected, 1e-7)
    for role, (du, dv, t, h), sign in (("start", sections[0], -1), ("end", sections[-1], 1)):
        face = built.faces(getattr(p.body, role)).one().face
        assert _dot(plane_normal(face), n) == _approx(sign, 1e-12)
        frame = built.frame_of(getattr(p.body, role))
        c, s = math.cos(math.radians(t)), math.sin(math.radians(t))
        fu = _add(_scale(c, u), _scale(s, v))
        fv = _add(_scale(-s, u), _scale(c, v))
        assert frame.n == _approx(_scale(sign, n), 1e-9)
        assert frame.u == _approx(_scale(sign, fu), 1e-9)
        assert frame.v == _approx(fv, 1e-9)
        assert _dot(_sub(frame.origin, _scale(h, n)), n) == _approx(0, 1e-9 * max(1.0, h))
    if len(sections) == 2 and sections[0][2] == sections[1][2]:  # untwisted: planar sides
        c, s = math.cos(math.radians(sections[0][2])), math.sin(math.radians(sections[0][2]))
        fu = _add(_scale(c, u), _scale(s, v))
        fv = _add(_scale(-s, u), _scale(c, v))
        for key, direction in (("+u", fu), ("-u", _scale(-1, fu)), ("+v", fv), ("-v", _scale(-1, fv))):
            face = built.faces(p.body.side[key]).one().face
            assert is_planar(face)
            normal_ = plane_normal(face)
            across = _unit(_sub(normal_, _scale(_dot(normal_, n), n)))
            assert across == _approx(direction, 1e-9)
            assert built.frame_of(p.body.side[key]).n == _approx(normal_, 1e-12)


def _approx(x, tol):
    import pytest

    return pytest.approx(x, rel=tol, abs=tol)


@given(cases())
# the ci run's first find: a smooth loft whose sides overshoot its last section (refused)
@example(([(2.0, 2.0, 0.0, 0.0), (2.0, 2.0, 0.0, 2.0), (2.0, 11.0, 0.0, 4.0)], False, "+z"))
def test_a_random_rect_loft_builds_right_or_is_refused(case):
    fuzz_isolation.run(_check, *case)  # in a worker process (fuzz_isolation)


@given(st.floats(2, 60), st.floats(2, 60), st.floats(0.2, 3), st.floats(2, 50), st.sampled_from(NORMALS))
def test_an_untwisted_rect_loft_is_its_prismatoid(du, dv, scale, h, normal):
    fuzz_isolation.run(_check, [(du, dv, 0.0, 0.0), (du * scale, dv * scale, 0.0, h)], False, normal)

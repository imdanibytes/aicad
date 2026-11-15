"""Property-based fuzz of members (engine spec §4's E4 fuzz, `aicad.mechanism.member`):

- a member's forces on its two ends are equal and opposite, along the line between them;
- an extension spring's force at its solved length is rate (L - L0) + F0 past its free length (and 0 under it); a
  compression spring's push is rate (L0 - L);
- a member's shape spans its two ports: its rod along the line between them, a loop round each, every point within
  its `reach` of that line, its primitives apart (a boolean common reads a compound of overlapping solids as 0); and at random poses of a swing (the kernel's ends, moved by the pose) its solid holds both
  ports' points.

`ci` runs a few examples; the `fuzz` profile runs `FUZZ_EXAMPLES` (`AICAD_FUZZ_E4` overrides it):

    uv run pytest -q -p no:randomly tests/mech/test_fuzz_e4_members.py --hypothesis-profile=fuzz
"""
import functools
import math
import os

from hypothesis import Phase, given, settings
from hypothesis import strategies as st

from aicad import mm
from aicad.kits import mech
from aicad.kits.mech.extension import compression_state
from aicad.mechanism.member import MemberEnd, Hoop, Bar, to_segment

FUZZ = settings.default.max_examples >= 1000
FUZZ_EXAMPLES = int(os.environ.get("AICAD_FUZZ_E4", "300"))


def examples(ci: int) -> settings:
    return settings(max_examples=FUZZ_EXAMPLES if FUZZ else ci, deadline=None,
                    phases=[p for p in Phase if p is not Phase.explain])


coord = st.floats(-300, 300, allow_nan=False)
point = st.tuples(coord, coord, coord)
unit = st.tuples(st.floats(-1, 1), st.floats(-1, 1), st.floats(-1, 1)).filter(
    lambda v: sum(c * c for c in v) > 0.01).map(lambda v: tuple(c / math.sqrt(sum(x * x for x in v)) for c in v))


@st.composite
def specs(draw):
    d = draw(st.floats(0.3, 4.0))
    w = draw(st.floats(4.0, 16.0))
    return mech.ExtensionSpec(d * mm, w * d * mm, draw(st.integers(3, 80)), initial_stress=draw(st.floats(0, 150)),
                              loops=draw(st.sampled_from(["full", "half"])),
                              material=draw(st.sampled_from(["music_wire", "stainless_302"])))


def _dist_to_line(p, a, u) -> float:
    rel = [x - y for x, y in zip(p, a)]
    along = sum(x * y for x, y in zip(rel, u))
    return math.sqrt(max(sum(x * x for x in rel) - along * along, 0.0))


@examples(60)
@given(specs(), point, point, unit, unit, st.floats(0, 8))
def test_forces_are_equal_and_opposite_and_on_the_force_line(spec, a, b, na, nb, pin):
    if math.dist(a, b) < 1e-3:
        return
    s = spec.state(MemberEnd(a, na), MemberEnd(b, nb), pin)
    assert all(abs(x + y) < 1e-9 * max(1.0, abs(s.force)) for x, y in zip(s.force_on_a, s.force_on_b))
    u = [(q - p) / math.dist(a, b) for p, q in zip(a, b)]
    assert abs(sum(f * c for f, c in zip(s.force_on_a, u)) - s.force) < 1e-6 * max(1.0, abs(s.force))
    L = math.dist(a, b) + pin
    assert math.isclose(s.length, L, rel_tol=1e-12, abs_tol=1e-9)
    if L >= spec.free.value:
        want = spec.rate.value * (L - spec.free.value) + spec.initial.value
        assert math.isclose(s.force, want, rel_tol=1e-9, abs_tol=1e-9)
    else:
        assert s.force == 0.0 and not s.ok


@examples(40)
@given(st.floats(0.5, 3), st.floats(5, 12), st.integers(3, 20), st.floats(1.2, 3), point, unit, st.floats(1, 200))
def test_a_compression_spring_pushes_equal_and_opposite(d, w, n, over, a, u, length):
    spring = mech.CompressionSpring(d * mm, w * d * mm, n, (n + 2) * d * over * mm)
    b = tuple(p + length * c for p, c in zip(a, u))
    s = compression_state(spring, MemberEnd(a), MemberEnd(b))
    push = max(spring.rate.value * (spring.free.value - s.length), 0.0)
    assert math.isclose(-s.force, push, rel_tol=1e-9, abs_tol=1e-9)
    assert all(abs(x + y) < 1e-9 * max(1.0, push) for x, y in zip(s.force_on_a, s.force_on_b))


@examples(60)
@given(specs(), point, point, unit, unit, st.floats(0, 0.95))
def test_the_shape_spans_its_ports_within_its_reach(spec, a, b, na, nb, share):
    if math.dist(a, b) < 1e-3:
        return
    pin = share * spec.loop_bore.value  # a pin through its loops (`SpringBetween` refuses a wider one)
    tol = 1e-9 * (1 + max(map(abs, (*a, *b))))
    s = spec.state(MemberEnd(a, na), MemberEnd(b, nb), pin)
    u = [(q - p) / math.dist(a, b) for p, q in zip(a, b)]
    rods = [x for x in s.shape if isinstance(x, Bar)]
    rings = [x for x in s.shape if isinstance(x, Hoop)]
    assert len(rods) == 1 and len(rings) == 2
    for p in (rods[0].start, rods[0].end):
        assert _dist_to_line(p, a, u) < tol * 100
    for ring, port in zip(rings, (a, b)):
        # the pin through the port lies inside the loop, touching its inside: centre to port <= inner - pin/2 (unless
        # so slack its loops are drawn short)
        assert s.length < 2 * spec.loop.value or math.dist(ring.centre, port) <= ring.inner - pin / 2 + tol * 100
        assert abs(sum(x * y for x, y in zip(ring.normal, u))) < 1e-6  # a loop's plane holds the spring's line
    spans = sorted([tuple(sorted(sum(p * c for p, c in zip(q, u)) for q in (rods[0].start, rods[0].end)))]
                   + [(sum(p * c for p, c in zip(r.centre, u)) - r.outer, sum(p * c for p, c in zip(r.centre, u))
                       + r.outer) for r in rings])  # along the line (a loop's plane holds it): apart
    assert all(x[1] < y[0] for x, y in zip(spans, spans[1:])), spans
    for item in s.shape:  # every point within reach of the segment between the ports
        if isinstance(item, Bar):
            far, ends = item.radius, (item.start, item.end)
        else:
            far, ends = item.outer, (item.centre,)
        for p in ends:
            assert to_segment(p, a, b) + far <= s.reach + tol * 100


@functools.cache
def _lever():
    from aicad import build
    from tests.mech.test_e4_members import Lever

    rig = type("Lever", (Lever,), {"post": (30.0, -10.0), "top": 90.0})()
    return build(rig, checks=False).built


@examples(12)
@given(st.floats(0, 90))
def test_at_random_poses_the_solid_holds_both_ports(angle):
    from aicad import deg
    from aicad.checks import RigidSweep
    from aicad.kernel.faces import bounds
    from aicad.kernel.measure import _step_moves
    from aicad.kernel.member_body import end_of, member_built, state_at

    node = _lever()
    lever = node.part
    moved = lever.swing.to(angle * deg)
    moves = _step_moves(node, RigidSweep(name="fuzz"), moved.moves)
    state = state_at(node, lever.spring, moves)
    x0, y0, z0, x1, y1, z1 = bounds(member_built(lever.spring, state).shape)
    for port in lever.spring.ends:
        p = end_of(node, port, moves).point
        assert x0 - 1e-6 <= p[0] <= x1 + 1e-6 and y0 - 1e-6 <= p[1] <= y1 + 1e-6 and z0 - 1e-6 <= p[2] <= z1 + 1e-6
    tail = end_of(node, lever.tail.hook, moves).point
    t = math.radians(angle)
    assert math.dist(tail[:2], (80 * math.cos(t), 80 * math.sin(t))) < 1e-6  # the arm's end moved by the pose


@examples(80)
@given(point, point, point, st.tuples(st.floats(0, 80), st.floats(0, 80), st.floats(0, 80)))
def test_the_capsule_bound_never_exceeds_the_distance(a, b, lo, size):
    """`_Bands.far`'s segment-to-box distance (a sweep proves a member's pair apart by it, making no solid) is a lower
    bound: never more than the distance from any point of the segment to the box, and close under the least."""
    from aicad.kernel.measure.sweep_bands import GOLDEN, _segment_box

    hi = tuple(p + s for p, s in zip(lo, size))
    got = _segment_box(a, b, lo, hi)

    def at(s: float) -> float:
        p = [p0 + s * (p1 - p0) for p0, p1 in zip(a, b)]
        return math.sqrt(sum(max(l0 - c, 0.0, c - h0) ** 2 for c, l0, h0 in zip(p, lo, hi)))

    least = min(at(i / 2000) for i in range(2001))
    assert got <= least + 1e-9
    assert got >= least - 1e-6 - math.dist(a, b) * (2 * 0.618 ** GOLDEN + 1 / 2000)

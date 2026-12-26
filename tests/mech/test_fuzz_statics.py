"""Property-based fuzz of the virtual-work statics (engine spec §4's E5 fuzz, `aicad.kits.mech.statics`):

- a statically balanced mechanism (a bar and a zero-free-length spring, k a b = m g r) has no residual at any pose
  where the spring is taut, and is read slack (no force, not taut) where it is shorter than its free length;
- the generalised force from finite differences matches the analytic one: a swinging bar's m g (x cos + z sin), a block
  on a vertical slide's weight, a stated load's F b cos;
- it is the same whatever order the motions are listed in;
- the stencil differentiates a quadratic exactly inside and at the ends of a range; a rotation's turn rate is its axis
  times its rate.

`ci` runs a few examples; the `fuzz` profile runs `FUZZ_EXAMPLES` (`AICAD_FUZZ_E5` overrides it):

    uv run pytest -q -p no:randomly tests/mech/test_fuzz_statics.py --hypothesis-profile=fuzz
"""
import functools
import math
import os

from hypothesis import Phase, given, settings
from hypothesis import strategies as st

from aicad import build
from aicad.core.units import N
from aicad.kernel.mass import MassReader
from aicad.mechanism import Coordinate
from aicad.core.surroundings import STANDARD_GRAVITY as G
from aicad.kits.mech.statics import stencil, turn_rate
from aicad.profile import Profile
from aicad.kits.structure.holds import Load

from tests.mech.e5_rigs import ZERO, Pendulum, balancing_a, statics

FUZZ = settings.default.max_examples >= 1000
FUZZ_EXAMPLES = int(os.environ.get("AICAD_FUZZ_E5", "200"))


def examples(ci: int, fuzz: int = FUZZ_EXAMPLES) -> settings:
    return settings(max_examples=fuzz if FUZZ else ci, deadline=None,
                    phases=[p for p in Phase if p is not Phase.explain])


@functools.cache
def _plain():
    return build(Pendulum(), checks=False)


angle = st.floats(-30, 60, allow_nan=False)


@examples(4, 40)
@given(st.floats(60, 85), angle)
def test_a_statically_balanced_bar_has_no_residual(b, q):
    probe = build(type("P", (Pendulum,), {"spring": ZERO, "b": b})(), checks=False)
    a = balancing_a(probe, ZERO)
    result = build(type("B", (Pendulum,), {"spring": ZERO, "b": b, "a": a})(), checks=False)
    got = statics(result, [result.built.part.swing]).at((q,))
    [(_, force, _, length, taut)] = got.springs[0]
    if length < ZERO.free.value:  # shorter than its loops' free length: slack, F = k L does not hold (no balance)
        assert not taut and force == 0.0 and got.members[0] == 0.0, got
        return
    assert taut, got
    assert abs(got.total[0]) <= 1e-7 * abs(got.members[0]) + 1e-12, got


@examples(20)
@given(angle)
def test_a_swinging_bars_force_matches_the_analytic_one(q):
    result = _plain()
    rig = result.built.part
    grams, (x, _, z) = MassReader(result.built, Profile()).centre([rig.bar, rig.tail])
    a = math.radians(q)
    want = grams / 1000 * G * (x * math.cos(a) + z * math.sin(a)) / 1000
    got = statics(result, [rig.swing], loads=[Load(rig.tail.hook, (0 * N, 0 * N, -2 * N))]).at((q,))
    assert math.isclose(got.gravity[0], want, rel_tol=1e-6, abs_tol=1e-12)
    assert math.isclose(got.loads[0], 2 * rig.b / 1000 * math.cos(a), rel_tol=1e-6, abs_tol=1e-12)


@examples(20)
@given(st.floats(0, 50))
def test_a_block_on_a_vertical_slide_weighs_its_weight(z):
    result = _plain()
    rig = result.built.part
    grams = MassReader(result.built, Profile())(rig.block)
    got = statics(result, [rig.lift]).at((z,))
    assert math.isclose(got.gravity[0], -grams / 1000 * G, rel_tol=1e-6)


@examples(20)
@given(angle, st.floats(0, 50))
def test_the_order_motions_are_listed_in_changes_nothing(q, z):
    result = _plain()
    rig = result.built.part
    one = statics(result, [rig.swing, rig.lift]).at((q, z))
    two = statics(result, [rig.lift, rig.swing]).at((z, q))
    for x, y in ((one.gravity, two.gravity[::-1]), (one.inertia, two.inertia[::-1])):
        assert all(math.isclose(p, r, rel_tol=1e-9, abs_tol=1e-15) for p, r in zip(x, y))


@examples(50, 2000)
@given(st.floats(-100, 100), st.floats(1, 100), st.floats(0, 1), st.floats(-5, 5), st.floats(-5, 5),
       st.floats(-5, 5), st.sampled_from(["mm", "deg"]))
def test_the_stencil_differentiates_a_quadratic_exactly(lo, span, t, c0, c1, c2, unit):
    c = Coordinate("x", lo, lo + span, lo, unit, 4)
    v = lo + t * span
    h, points = stencil(c, v)
    assert all(lo - 1e-9 <= p <= lo + span + 1e-9 for p, _ in points)
    got = sum(w * (c0 + c1 * p + c2 * p * p) for p, w in points) / h
    assert math.isclose(got, c1 + 2 * c2 * v, rel_tol=1e-6, abs_tol=1e-6 * (1 + abs(c2) * (abs(v) + 1)))


@examples(50, 2000)
@given(st.tuples(st.floats(-1, 1), st.floats(-1, 1), st.floats(-1, 1)).filter(lambda u: sum(c * c for c in u) > 0.01),
       st.floats(-3, 3), st.floats(-3, 3))
def test_a_rotations_turn_rate_is_its_axis_times_its_rate(axis, rate, at):
    n = math.sqrt(sum(c * c for c in axis))
    u = tuple(c / n for c in axis)

    def rot(theta):
        c, s = math.cos(theta), math.sin(theta)
        x, y, z = u
        return ((c + x * x * (1 - c), x * y * (1 - c) - z * s, x * z * (1 - c) + y * s),
                (y * x * (1 - c) + z * s, c + y * y * (1 - c), y * z * (1 - c) - x * s),
                (z * x * (1 - c) - y * s, z * y * (1 - c) + x * s, c + z * z * (1 - c)))

    h = 1e-4
    w = turn_rate([rot(rate * (at - h)), rot(rate * (at + h))], [-0.5, 0.5], h, rot(rate * at))
    assert all(math.isclose(a, rate * b, abs_tol=1e-6) for a, b in zip(w, u))

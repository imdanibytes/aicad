"""Property-based fuzz of `aicad.mechanism` (E1): random slides and swings on the slide and pen-lift rigs, built
anywhere in random ranges, sampled at random steps.

The invariants (engine spec §4's E1 fuzz):

- `moves` at the built coordinates is the identity (every Shift and Rotate zero);
- the sampler's poses lie within every range, include both ends, and come in order, `steps + 1` of them; several
  coordinates: each one's line with the others where they are built;
- one coordinate's pose is its motion's own `to()` (its moves; its label the motion's `label` at the position to
  1e-6, as `turns`' steps are labelled);
- `turns_ok(self, slide)` is `Mech(self, [slide]).sweep()`;
- nested (amendment (e): the two-arm rig of `test_e1_nested.py`, built at random poses): the moves at the built
  coordinates are the identity, and a pose moves each upper pin as the upper linkage puts it in the elbow block's
  frame and the lower one then carries that frame, worked by hand.

`ci` runs a few examples of each; the `fuzz` profile runs `FUZZ_EXAMPLES` (`AICAD_FUZZ_E1` overrides it):

    uv run pytest -q -p no:randomly tests/mech/test_fuzz_e1_mechanism.py --hypothesis-profile=fuzz
"""
import dataclasses
import os

from hypothesis import Phase, given, settings
from hypothesis import strategies as st

from aicad import deg, mm
from aicad.checks import Rotate, Shift
from aicad.kits import mech
from aicad.mechanism import Mech
from tests.mech.test_e1_nested import Arm, applied
from tests.mech.test_slide import Glide
from tests.mech.test_swing import PenLift

FUZZ = settings.default.max_examples >= 1000
FUZZ_EXAMPLES = int(os.environ.get("AICAD_FUZZ_E1", "300"))


def examples(ci: int) -> settings:
    return settings(max_examples=FUZZ_EXAMPLES if FUZZ else ci, deadline=None,
                    phases=[p for p in Phase if p is not Phase.explain])


GLIDE = Glide().record()
PEN = PenLift().record()
AXES = ("+x", "-x", "+y", "-y", "+z", "-z")


@st.composite
def ranges(draw, lo=-200.0, hi=200.0):
    """`(low, high, at)`: a range at least 0.5 long, built somewhere in it."""
    a = draw(st.floats(lo, hi - 1))
    b = draw(st.floats(a + 0.5, hi))
    at = draw(st.floats(a, b))
    return a, b, at


@st.composite
def slides(draw):
    lo, hi, at = draw(ranges())
    along = draw(st.one_of(st.sampled_from(AXES), st.tuples(*[st.floats(-1, 1)] * 3).filter(
        lambda v: sum(c * c for c in v) > 0.01)))
    carried = draw(st.sampled_from(([], [GLIDE.bearings], [GLIDE.bearings, GLIDE.nut])))
    return mech.Slide(GLIDE.carriage, along=along, range=(lo * mm, hi * mm), at=at * mm, carried=carried,
                      rides=[GLIDE.rods, GLIDE.screw])


@st.composite
def swings(draw):
    lo, hi, at = draw(ranges(-170.0, 170.0))
    return mech.Swing(PEN.horn, about=PEN.servo.shaft, range=(lo * deg, hi * deg), at=at * deg, rides=[PEN.servo])


def _moved_nothing(moved) -> bool:
    for _, m in moved.moves:
        if isinstance(m, Shift) and any(c != 0 for c in m.vector):
            return False
        if isinstance(m, Rotate) and m.degrees != 0:
            return False
    return True


@st.composite
def motions(draw):
    """`(rig, motion, unit)`: a slide on the glide or a swing on the pen lift."""
    if draw(st.booleans()):
        return GLIDE, draw(slides()), mm
    return PEN, draw(swings()), deg


@examples(60)
@given(motions(), st.integers(1, 12))
def test_one_coordinates_poses(case, steps):
    rig, motion, unit = case
    m = Mech(rig, [motion])
    [c] = m.coordinates
    assert c.lo == motion.lo and c.hi == motion.hi and c.at == motion.at
    assert _moved_nothing(m.moves(m.built))
    poses = m.poses(steps=steps)
    qs = [p.q[0] for p in poses]
    assert len(qs) == steps + 1 and qs[0] == c.lo and abs(qs[-1] - c.hi) < 1e-9
    assert qs == sorted(qs) and all(c.lo <= q <= c.hi + 1e-9 for q in qs)
    for pose in poses:
        own = motion.to(min(pose.q[0], c.hi) * unit)
        assert pose.label == motion.label(round(pose.q[0], 6))  # the sweep's steps' labels, to 1e-6 as built
        assert [(id(u), mo) for u, mo in pose.moved.moves] == [(id(u), mo) for u, mo in own.moves]


@examples(40)
@given(st.lists(slides(), min_size=2, max_size=3), st.integers(1, 6))
def test_several_coordinates_sweep_each_line(many, steps):
    m = Mech(GLIDE, many)
    assert _moved_nothing(m.moves(m.built))
    poses = m.poses(steps=steps)
    assert len(poses) == len(many) * (steps + 1)
    built = m.built
    for k, c in enumerate(m.coordinates):
        line = poses[k * (steps + 1):(k + 1) * (steps + 1)]
        assert all(p.q[:k] + p.q[k + 1:] == built[:k] + built[k + 1:] for p in line)
        qs = [p.q[k] for p in line]
        assert qs[0] == c.lo and abs(qs[-1] - c.hi) < 1e-9 and qs == sorted(qs)


@examples(30)
@given(slides(), st.one_of(st.none(), st.integers(1, 12)))
def test_turns_is_the_mechanisms_sweep(slide, steps):
    assert (dataclasses.replace(mech.turns_ok(GLIDE, slide, steps=steps), source=None)
            == Mech(GLIDE, [slide]).sweep(steps=steps))


ANGLES = st.floats(-10.0, 40.0)  # the arm's ranges


@examples(25)
@given(ANGLES, ANGLES, st.tuples(*[st.floats(-300, 300)] * 3))
def test_nested_moves_at_the_built_coordinates_are_the_identity(shoulder, elbow, p):
    arm = Arm(shoulder=shoulder * deg, elbow=elbow * deg).record()
    m = Mech(arm, [arm.lower, arm.upper])
    assert m.parents == (None, (0, m.kinds[0].bodies().index(next(
        b for b in m.kinds[0].bodies() if arm.elbow_block in b.units))))
    for _, motion in m.moves(m.built).moves:
        assert max(abs(a - b) for a, b in zip(applied(motion, p), p)) < 1e-6


@examples(25)
@given(ANGLES, ANGLES, ANGLES, ANGLES, st.integers(0, 3), st.booleans())
def test_a_nested_pose_is_the_outer_after_the_inner(shoulder, elbow, a, b, pin, flipped):
    arm = Arm(shoulder=shoulder * deg, elbow=elbow * deg).record()
    lo, up = arm.lower, arm.upper
    m = Mech(arm, [up, lo] if flipped else [lo, up])
    moved = m.moves((b, a) if flipped else (a, b))
    pin = up.pins[pin]
    [motion] = [mo for u, mo in moved.moves if u is pin.b]
    built = up.world(*up.pin_point(pin))
    want = lo.world(*lo.point(arm.elbow_block, up.pin_point(pin, b), a))
    assert max(abs(x - y) for x, y in zip(applied(motion, built), want)) < 1e-6

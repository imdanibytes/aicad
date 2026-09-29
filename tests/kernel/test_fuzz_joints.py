"""Joint fuzz (spec §3.6, §8.8's fuzz column): random anchor and moving
frames, offsets, turns and flips. `joint_transform` is rigid and proper,
carries the moving frame onto the target frame (computed here from the
rule, independently of `aicad.kernel.frames`), and `flip` is an involution
of the facing rule: the facing result is the flipped result followed by a
half-turn about the target's v. `mate_transform` is the plain joint."""
import math

import pytest
from hypothesis import given, settings
from hypothesis import strategies as st
from OCP.gp import gp_Ax1, gp_Dir, gp_Pnt, gp_Trsf

from aicad import Assembly, Box, Datum, Part, deg, joint, mm
from aicad.kernel.evaluate import evaluate
from aicad.kernel.frames import Frame, frame_from_normal, joint_transform, mate_transform

TOL = 1e-6

unit = st.floats(-1, 1, allow_nan=False)
coord = st.floats(-500, 500, allow_nan=False)
angle = st.floats(-360, 360, allow_nan=False)
frames = st.builds(
    lambda o, n, t: frame_from_normal(o, n if sum(c * c for c in n) > 1e-4 else (0.0, 0.0, 1.0), t),
    st.tuples(coord, coord, coord), st.tuples(unit, unit, unit), angle,
)


def _matrix(trsf: gp_Trsf) -> list[list[float]]:
    return [[trsf.Value(r, c) for c in (1, 2, 3, 4)] for r in (1, 2, 3)]


def _det(m) -> float:
    return (m[0][0] * (m[1][1] * m[2][2] - m[1][2] * m[2][1]) - m[0][1] * (m[1][0] * m[2][2] - m[1][2] * m[2][0])
            + m[0][2] * (m[1][0] * m[2][1] - m[1][1] * m[2][0]))


def _target(anchor: Frame, offset, turn: float, flip: bool) -> Frame:
    """The rule, written out: the origin at `offset` in the anchor frame;
    u and v turned `turn` degrees about n (counterclockwise from n); then
    facing (u -> -u, n -> -n) unless `flip`."""
    c, s = math.cos(math.radians(turn)), math.sin(math.radians(turn))
    origin = tuple(o + offset[0] * a + offset[1] * b + offset[2] * n
                   for o, a, b, n in zip(anchor.origin, anchor.u, anchor.v, anchor.n))
    u = tuple(c * a + s * b for a, b in zip(anchor.u, anchor.v))
    v = tuple(-s * a + c * b for a, b in zip(anchor.u, anchor.v))
    if flip:
        return Frame(origin, u, v, anchor.n)
    return Frame(origin, tuple(-x for x in u), v, tuple(-x for x in anchor.n))


def assert_frame(got: Frame, want: Frame, tol: float = TOL):
    for a, b in zip((got.origin, got.u, got.v, got.n), (want.origin, want.u, want.v, want.n)):
        assert a == pytest.approx(b, abs=tol)


@given(frames, frames, st.tuples(coord, coord, coord), angle, st.booleans())
def test_joint_transform_is_rigid_proper_and_lands_on_the_target(anchor, moving, offset, turn, flip):
    trsf = joint_transform(anchor, moving, offset, turn, flip)
    m = _matrix(trsf)
    assert _det(m) == pytest.approx(1.0, abs=1e-9)
    for r in range(3):
        for c in range(3):
            assert sum(m[k][r] * m[k][c] for k in range(3)) == pytest.approx(1.0 if r == c else 0.0, abs=1e-9)
    assert_frame(moving.transformed(trsf), _target(anchor, offset, turn, flip))


@given(frames, frames, st.tuples(coord, coord, coord), angle)
def test_flip_is_an_involution_of_the_facing_rule(anchor, moving, offset, turn):
    facing = joint_transform(anchor, moving, offset, turn, False)
    flipped = joint_transform(anchor, moving, offset, turn, True)
    target = moving.transformed(flipped)
    half = gp_Trsf()
    half.SetRotation(gp_Ax1(gp_Pnt(*target.origin), gp_Dir(*target.v)), math.pi)
    composed = half.Multiplied(flipped)
    for row_a, row_b in zip(_matrix(composed), _matrix(facing)):
        assert row_a == pytest.approx(row_b, abs=TOL)


@given(frames, frames)
def test_a_mate_is_the_plain_joint(anchor, moving):
    for row_a, row_b in zip(_matrix(mate_transform(anchor, moving)), _matrix(joint_transform(anchor, moving))):
        assert row_a == pytest.approx(row_b, abs=TOL)
    assert_frame(moving.transformed(mate_transform(anchor, moving)), anchor.flipped())


class Marked(Part):
    def build(self):
        self.body = Box(6 * mm, 8 * mm, 10 * mm)
        self.frame = Datum.frame(at=(1 * mm, 2 * mm, 3 * mm), normal=(1, 1, 0), turn=10 * deg)
        self.port("mark", self.frame)
        self.port("top", self.body.top)


directions = st.sampled_from(["+x", "-x", "+y", "-y", "+z", "-z", (1, 2, 3), (-1, 0, 1)])


@settings(max_examples=15, deadline=None)
@given(st.tuples(coord, coord, coord), directions, angle, st.tuples(coord, coord, coord), angle, st.booleans(),
       st.booleans())
def test_an_evaluated_joint_lands_on_the_target(at, normal, spin, offset, turn, flip, by_face):
    class Kit(Assembly):
        def build(self):
            self.dock = Datum.frame(at=tuple(c * mm for c in at), normal=normal, turn=spin * deg)
            self.m = Marked()
            joint(self.dock, self.m.top if by_face else self.m.mark, offset=tuple(c * mm for c in offset),
                  turn=turn * deg, flip=flip)

    kit = Kit()
    built = evaluate(kit)
    moved = built.frame_of(kit.m.body.top if by_face else kit.m.frame)
    assert_frame(moved, _target(built.frame_of(kit.dock), offset, turn, flip))

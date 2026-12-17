"""Property-based fuzz of `mech.tie` and `Mech` over ties (one motion state, W2 spec §4): random trees of swings (and a
slide on long rails) tied down from a slide, each at a random ratio and phase, on recorded rigs (no OCCT build).

The invariants:

- the mechanism has one free coordinate, the root's, whichever member of the family it is made from;
- at any free value q, `Mech.values(q)` gives each motion the value its chain of ties maps q to, composed by hand;
- `Mech.moves(q)` moves each motion's parts as that motion's own pose at its mapped value (`Swing.rotate`,
  `Slide.shift`): a tied pose is the driver's pose mapped by the tie;
- `to()` of any member at its mapped value is the same pose of the whole family.

`ci` runs a few examples; the `fuzz` profile runs `FUZZ_EXAMPLES` (`AICAD_FUZZ_W2S_TIE` overrides it):

    uv run pytest -q -p no:randomly tests/mech/test_fuzz_w2s_tie.py --hypothesis-profile=fuzz
"""
import math
import os

from hypothesis import Phase, given, settings
from hypothesis import strategies as st

from aicad import deg, mm
from aicad.checks import Rotate, Shift
from aicad.kits import mech
from aicad.mechanism import Mech
from tests.mech.test_slide import Glide
from tests.mech.test_swing import PenLift

FUZZ = settings.default.max_examples >= 1000
FUZZ_EXAMPLES = int(os.environ.get("AICAD_FUZZ_W2S_TIE", "300"))
TOL = 1e-6


def examples(ci: int) -> settings:
    return settings(max_examples=FUZZ_EXAMPLES if FUZZ else ci, deadline=None,
                    phases=[p for p in Phase if p is not Phase.explain])


GLIDE, RAIL = Glide().record(), Glide().record()
PENS = tuple(PenLift().record() for _ in range(4))

ratios = st.one_of(st.floats(-3, -0.1), st.floats(0.1, 3))
phases = st.floats(-180, 180)


@st.composite
def trees(draw):
    """`(parents, ratios, phases, slide_leaf)`: swing k (1..n) tied to motion parents[k] (0: the root slide, j: swing
    j < k), and whether a slide on long rails hangs from the last swing."""
    n = draw(st.integers(1, len(PENS)))
    parents = [draw(st.integers(0, k - 1)) for k in range(1, n + 1)]
    return parents, [draw(ratios) for _ in parents], [draw(phases) for _ in parents], draw(st.booleans())


def rig(tree):
    """The motions (the root slide first) and each one's value as `(ratio, phase)` of the root's, composed by hand."""
    parents, rs, ps, leaf = tree
    root = mech.Slide(GLIDE.carriage, along="+z", range=(0 * mm, 60 * mm), carried=[GLIDE.bearings, GLIDE.nut],
                      rides=[GLIDE.rods, GLIDE.screw])
    motions, maps = [root], [(1.0, 0.0)]
    for k, (parent, r, p) in enumerate(zip(parents, rs, ps)):
        pen = PENS[k]
        w = mech.Swing(pen.horn, about=pen.servo.shaft, range=None, rides=[pen.servo])
        mech.tie(w, to=motions[parent], ratio=r, phase=p * deg)  # deg per mm from the root slide, else per deg
        pr, pp = maps[parent]
        motions.append(w)
        maps.append((pr * r, pp * r + p))
    if leaf:  # built where the tie puts it at the root's 0 (a slide with no at= stands at its range's low end)
        pr, pp = maps[-1]
        far = mech.Slide(RAIL.carriage, along="+x", range=(-1e5 * mm, 1e5 * mm), at=(pp * 0.5 + 1.0) * mm,
                         carried=[RAIL.bearings, RAIL.nut], rides=[RAIL.rods, RAIL.screw])
        mech.tie(far, to=motions[-1], ratio=0.5, phase=1 * mm)
        motions.append(far)
        maps.append((pr * 0.5, pp * 0.5 + 1.0))
    return motions, maps


def same(a, b) -> bool:
    if isinstance(a, Rotate) and isinstance(b, Rotate):
        return a.about is b.about and math.isclose(a.degrees, b.degrees, abs_tol=TOL)
    if isinstance(a, Shift) and isinstance(b, Shift):
        return a.frame is b.frame and all(math.isclose(x, y, abs_tol=TOL) for x, y in zip(a.vector, b.vector))
    return False


def own(motion, v):
    return motion.rotate(v) if isinstance(motion, mech.Swing) else motion.shift(v)


@examples(ci=25)
@given(tree=trees(), t=st.floats(0, 1), start=st.integers(0, 10))
def test_a_tied_pose_is_each_motion_at_its_mapped_value(tree, t, start):
    motions, maps = rig(tree)
    m = Mech(GLIDE, [motions[start % len(motions)]])
    assert len(m.coordinates) == 1 and m.coordinates[0].name == "carriage"
    q = 60.0 * t
    values = m.values((q,))
    moved = {id(u): x for u, x in m.moves((q,)).moves}
    for motion, (r, p) in zip(motions, maps):
        v = r * q + p
        i = next(i for i, k in enumerate(m.kinds) if k.motion is motion)
        assert math.isclose(values[i][0], v, abs_tol=TOL)
        assert all(same(moved[id(u)], own(motion, v)) for u in motion.moving)


@examples(ci=15)
@given(tree=trees(), t=st.floats(0, 1), pick=st.integers(0, 10))
def test_to_of_any_member_is_the_family_pose(tree, t, pick):
    motions, maps = rig(tree)
    q = 60.0 * t
    m = Mech(GLIDE, [motions[0]])
    want = {id(u): x for u, x in m.moves((q,)).moves}
    k = pick % len(motions)
    r, p = maps[k]
    v = r * q + p
    got = motions[k].to(v * (deg if isinstance(motions[k], mech.Swing) else mm))
    assert {id(u) for u, _ in got.moves} == set(want)
    assert all(same(x, want[id(u)]) for u, x in got.moves)

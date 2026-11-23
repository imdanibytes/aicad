"""GitHub #69 (build-order speed) fuzz: the two speed-ups of a straight pull must read exactly what they replace.

- `kernel.states._pulled_apart` (`kernel.measure.pulled.clear`), a pair proved clear over a pull on its meshes, is
  sound: wherever it says clear, the exact walk (`_Travel`, the proof left out) goes clear too, and the two facing
  sets' exact distance at points along the pull is more than `TOUCH`; over a first stretch of the pull, the walk
  meets nothing short of its end; and `_travel`'s answer is the same with the proof as without. Random boxes, cylinders, spheres and holed blocks, turned and placed (`_Body.base`, `trsf`),
  pulled along random directions;
- `kernel.states._sweep` with its proofs and kept walks (`walks=`): a sweep that reuses the walks of earlier sweeps
  (other lengths, other obstacles, in any order) gives what a fresh sweep without proofs gives.

`ci` runs the default examples; `--hypothesis-profile=fuzz` the long run.
"""
import math
from types import SimpleNamespace
from unittest import mock

from hypothesis import event, given, settings
from hypothesis import strategies as st
from OCP.BRepAlgoAPI import BRepAlgoAPI_Cut
from OCP.BRepPrimAPI import BRepPrimAPI_MakeBox, BRepPrimAPI_MakeCylinder, BRepPrimAPI_MakeSphere
from OCP.TopLoc import TopLoc_Location
from OCP.gp import gp_Ax1, gp_Ax2, gp_Dir, gp_Pnt, gp_Trsf, gp_Vec

from aicad.kernel import states
from aicad.kernel.measure import _extrema

point = st.tuples(*(st.floats(-25, 25) for _ in range(3)))
size = st.tuples(*(st.floats(1.0, 15) for _ in range(3)))
axis = st.sampled_from(((0, 0, 1), (1, 0, 0), (0, 1, 1), (1, 1, 1), (1, -2, 0.5)))
direction = st.one_of(st.sampled_from(states.SIX), st.tuples(*(st.floats(-1, 1) for _ in range(3))).filter(
    lambda v: sum(c * c for c in v) > 0.04))


@st.composite
def solids(draw):
    """A box, a cylinder, a sphere, or a box with a cylinder cut through it, somewhere."""
    kind = draw(st.sampled_from(("box", "cylinder", "sphere", "holed")))
    at, s = draw(point), draw(size)
    if kind == "box":
        return BRepPrimAPI_MakeBox(gp_Pnt(*at), *s).Shape()
    if kind == "sphere":
        return BRepPrimAPI_MakeSphere(gp_Pnt(*at), s[0]).Shape()
    cyl = BRepPrimAPI_MakeCylinder(gp_Ax2(gp_Pnt(*at), gp_Dir(*draw(axis))), s[0] / 2, s[1] + 1).Shape()
    if kind == "cylinder":
        return cyl
    box = BRepPrimAPI_MakeBox(gp_Pnt(at[0] - s[0], at[1] - s[1], at[2] - 2), 2 * s[0], 2 * s[1], 4.0).Shape()
    return BRepAlgoAPI_Cut(box, cyl).Shape()


@st.composite
def placings(draw):
    """None (as built), or a turn about a random axis and a shift."""
    if draw(st.booleans()):
        return None
    trsf = gp_Trsf()
    trsf.SetRotation(gp_Ax1(gp_Pnt(0, 0, 0), gp_Dir(*draw(axis))), draw(st.floats(-math.pi, math.pi)))
    shift = gp_Trsf()
    shift.SetTranslation(gp_Vec(*draw(point)))
    return shift.Multiplied(trsf)


def _body(shape, trsf, unit=None):
    placed = shape if trsf is None else shape.Moved(TopLoc_Location(trsf))
    return states._Body("k", unit, placed, states._box(placed), shape, trsf)


def _unit(d):
    n = math.sqrt(sum(c * c for c in d))
    return tuple(c / n for c in d)


def _exact(mover, other, d, length):
    with mock.patch.object(states, "_pulled_apart", lambda *a: False):
        return states._travel(mover, other, d, length)


@settings(deadline=None)
@given(solids(), placings(), solids(), placings(), direction, st.floats(1.0, 80.0), st.floats(0.0, 1.0))
def test_a_pull_proved_clear_on_the_meshes_is_clear_exactly(a, pa, b, pb, d, length, part):
    d = _unit(d)
    mover, other = _body(a, pa), _body(b, pb)
    exact = _exact(mover, other, d, length)
    reach = part * length  # a stretch proved clear (`_Travel.proved`): the walk meets nothing short of it
    if states._pulled_apart(mover, other, d, 0.0, reach):
        assert exact is None or exact > reach, (exact, reach)
    proved = states._pulled_apart(mover, other, d, 0.0, length)
    event(f"proved {proved}, exact {'clear' if exact is None else 'meets'}")
    if proved:
        assert exact is None, (exact, d, length)
        front, back = mover.facing(d, 1), other.facing(d, -1)
        for k in range(9):  # the facing sets' exact distance along the pull
            t = length * k / 8
            moved = states._compound(f.Moved(TopLoc_Location(states._shift(d, t))) for f, _ in front)
            dist = _extrema(moved, states._compound(f for f, _ in back))
            assert dist.IsDone() and dist.Value() > states.TOUCH, (t, dist.Value())
    assert states._travel(_body(a, pa), _body(b, pb), d, length) == exact


@settings(deadline=None)
@given(solids(), st.lists(solids(), min_size=1, max_size=3), direction,
       st.lists(st.floats(2.0, 80.0), min_size=1, max_size=3), st.randoms(use_true_random=False))
def test_a_sweep_reusing_kept_walks_answers_as_a_fresh_one(a, obstacles, d, lengths, rnd):
    d = _unit(d)
    units = [SimpleNamespace() for _ in range(1 + len(obstacles))]  # each body's unit: the walks are kept by it
    mover = _body(a, None, units[0])
    others = [_body(s, None, u) for s, u in zip(obstacles, units[1:])]
    walks: dict = {}
    for length in lengths:
        subset = others[:]
        rnd.shuffle(subset)
        subset = subset[:rnd.randint(1, len(subset))]
        for some in (subset, others):  # some obstacles, then all of them, on the same kept walks
            with mock.patch.object(states, "_pulled_apart", lambda *a: False):  # the exact sweep: no proofs
                fresh = states._sweep([_body(a, None)], [_body(o.base, None) for o in some], d, length)
            kept = states._sweep([mover], some, d, length, walks)
            assert (fresh is None) == (kept is None), (fresh, kept)
            if fresh is not None:
                assert fresh[0] == kept[0] and some.index(kept[2]) == [o.base for o in some].index(fresh[2].base)


def test_a_kept_walk_that_met_its_obstacle_far_off_waits_for_its_round():
    """Pair A meets its obstacle 40mm out and is kept done; a later sweep with B 10mm out names B, not A."""
    box = lambda x, z: BRepPrimAPI_MakeBox(gp_Pnt(x, 0, z), 10, 10, 5).Shape()  # noqa: E731
    mover = _body(box(0, 0), None, SimpleNamespace())
    far = _body(box(0, 45), None, SimpleNamespace())
    near = _body(box(0, 15), None, SimpleNamespace())
    walks: dict = {}
    first = states._sweep([mover], [far], (0.0, 0.0, 1.0), 60.0, walks)
    assert first is not None and 40.0 <= first[0] <= 40.0 + states.STEP + 1e-6, first
    second = states._sweep([mover], [far, near], (0.0, 0.0, 1.0), 60.0, walks)
    assert second is not None and second[2] is near and 10.0 <= second[0] <= 10.0 + states.STEP + 1e-6, second

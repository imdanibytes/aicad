"""E1 (engine spec §2.1-2.2; plan amendment (b) and task 2): `aicad.mechanism`'s types and each `mech` motion's
`kinematics()`: coordinates and bodies on small rigs, the built pose is the identity, the sampler's poses lie in range
with both ends in order, and one Slide's, Swing's and Linkage's poses are their own `to()`s. `turns_ok` dispatches
through `Mech.sweep` (the declarations themselves: `test_e1_turns_golden.py`)."""
import dataclasses

import pytest

from aicad import deg, mm
from aicad.checks import Composed, Moved, Planar, Rotate, Shift, Spin
from aicad.core.graph import ModelError
from aicad.kits import mech
from aicad.kits.mech.checks import GEAR_STEPS, _samples, lift_span, train_lifts
from aicad.kits.mech.kinds import (
    FollowerKind,
    LinkageKind,
    MeshKind,
    PlanetaryKind,
    SlideKind,
    SwingKind,
    TrainKind,
)
from aicad.mechanism import Body, Coordinate, Mech, MechanismError, MotionKind, Posed
from tests.mech.test_lead_screw import Stand
from tests.mech.test_linkage import FourBar
from tests.mech.test_slide import Glide
from tests.mech.test_swing import PenLift
from tests.mech.test_turns import GB
from tests.mech.test_turns import Train as Planetary


def ids(units) -> set:
    return {id(u) for u in units}


def motions(moved: Moved) -> list:
    return [(id(u), m) for u, m in moved.moves]


def identity(motion) -> bool:
    """A motion that moves nothing."""
    if isinstance(motion, Composed):
        return all(identity(m) for m in motion.motions)
    if isinstance(motion, Shift):
        return all(c == 0 for c in motion.vector)
    if isinstance(motion, Rotate):
        return motion.degrees == 0
    if isinstance(motion, Planar):
        return motion.turn == 0 and all(c == 0 for c in motion.shift)
    if isinstance(motion, Spin):
        return motion.turn == 0 and all(c == 0 for c in motion.shift)
    return all(abs(c) < 1e-9 for c in motion)  # a planetary's planar_motion (turn, du, dv)


@pytest.fixture(scope="module")
def glide():
    return Glide().record()


@pytest.fixture(scope="module")
def pen():
    return PenLift().record()


@pytest.fixture(scope="module")
def four():
    return FourBar().record()


@pytest.fixture(scope="module")
def stand():
    return Stand().record()


@pytest.fixture(scope="module")
def planetary():
    return Planetary(crank=2 * deg).record()


# --- coordinates and bodies -------------------------------------------------------------------------------------


def test_a_slide_is_one_length_coordinate_and_one_body(glide):
    slide = glide.slide()
    kind = slide.kinematics()
    assert isinstance(kind, SlideKind) and isinstance(kind, MotionKind) and kind.motion is slide
    m = Mech(glide, [slide])
    assert m.coordinates == (Coordinate("carriage", 0.0, 60.0, 0.0, "mm", 10),)
    [body] = m.bodies
    assert body.coordinate == 0 and not body.dependent
    assert ids(body.units) == ids((glide.carriage, *glide.bearings.instances, glide.nut))
    rides = ids((*glide.rods.instances, glide.screw))
    assert not ids(m.still) & (rides | ids(body.units)) and ids(m.still) == {id(glide.base), id(glide.top)}
    assert {(id(a), id(b)) for a, b in m.touching} == {(id(a), r) for a in body.units for r in rides}


def test_a_swing_and_its_follower(pen):
    swing = pen.lift()
    follower = mech.Follower(pen.collar, along="+z", rides_on=swing)
    assert isinstance(follower.kinematics(), FollowerKind) and isinstance(swing.kinematics(), SwingKind)
    m = Mech(pen, [swing, follower])
    assert m.coordinates == (Coordinate("horn", 0.0, 30.0, 0.0, "deg", 10),)
    turned, lifted = m.bodies
    assert turned == Body((pen.horn,), 0) and lifted == Body((pen.collar,), None, True)
    assert ids(m.still) == set()  # the servo rides, the horn turns, the collar is lifted
    assert (id(pen.collar), id(pen.horn)) in {(id(a), id(b)) for a, b in m.touching}
    assert m.moves((10.0,)).label == "horn at 10deg"  # the follower is the kernel's to solve


def test_a_linkage_is_its_drive_and_a_body_per_moving_link(four):
    kind = four.lk.kinematics()
    assert isinstance(kind, LinkageKind)
    m = Mech(four, [four.lk])
    assert m.coordinates == (Coordinate("crank", -20.0, 40.0, 0.0, "deg", 12),)
    bodies = {b.units[0].name: b for b in m.bodies}
    assert set(bodies) == {"input", "coupler", "output"}
    assert not bodies["input"].dependent and bodies["coupler"].dependent and bodies["output"].dependent
    assert ids(m.still) == {id(four.ground)}  # the ground link stays
    assert len(kind.rates()) == 3 and all(r.turn > 0 for r in kind.rates())


class Riding(FourBar):
    """The four-bar with a second linkage of its links whose coupler rides the ground (made in its build(), its
    frame)."""

    def build(self):
        super().build()
        self.riding = mech.Linkage(self.ground, list(self.lk.pins), drive="a", range=(-20 * deg, 40 * deg),
                                   name="crank", rides=[(self.coupler, self.ground)])


def test_a_linkages_rides_bear_and_are_swept_never_touching():
    """Review of amendment (b): a `rides` pair is swept (as `RigidSweep.bears`), so it is no touching pair."""
    four = Riding().record()
    lk, riding = four.lk, four.riding
    kind = riding.kinematics()
    pair = (id(four.coupler), id(four.ground))
    assert pair not in {(id(a), id(b)) for a, b in kind.touching()}
    assert {pair, pair[::-1]} == {(id(a), id(b)) for a, b in kind.bearing()}
    assert lk.kinematics().bearing() == () and Mech(four, [riding]).bearing == kind.bearing()


def test_a_train_is_its_input_turn(stand):
    train = stand.train()
    kind = train.kinematics()
    assert isinstance(kind, TrainKind)
    m = Mech(stand, [train])
    [c] = m.coordinates
    assert c.unit == "deg" and c.name == "screw" and not c.sampled and c.at == 0.0
    screw, nut = m.bodies
    assert not screw.dependent and nut.dependent and id(stand.carriage) in ids(nut.units)
    assert identity_moved(m.moves(m.built))


def test_a_planetary_and_a_pair_are_sampled_over_a_mesh_period(planetary):
    p = planetary
    kind = PlanetaryKind(p, GB, p.sun, p.planets, p.ring, None)
    m = Mech(p, [kind])
    [c] = m.coordinates
    assert c.sampled and c.at == pytest.approx(2.0) and c.period == pytest.approx(GB.mesh_period.value)
    assert [b.dependent for b in m.bodies] == [True, True] and ids(m.still) == {id(p.ring)}
    poses = m.poses()
    assert len(poses) == 5 and poses[0].label == "crank 2deg"  # one period: its end is its start
    assert identity_moved(poses[0].moved)
    pair = Mech(None, [MeshKind(p.sun, p.planets.instances[0], GB.sun_planet)])
    assert pair.coordinates[0].sampled and identity_moved(pair.moves((0.0,))) and pair.still == ()


# --- the identity, the sampler, the kinds' own poses ------------------------------------------------------------


def identity_moved(moved: Moved) -> bool:
    return bool(moved.moves) and all(identity(m) for _, m in moved.moves)


@pytest.mark.parametrize("rig, motion", [
    ("glide", lambda r: [r.slide()]), ("pen", lambda r: [r.lift()]), ("four", lambda r: [r.lk]),
    ("glide", lambda r: [r.slide(), mech.Slide(r.carriage, along="+x", range=(-5 * mm, 5 * mm))]),
])
def test_moves_at_the_built_values_is_the_identity(rig, motion, request):
    r = request.getfixturevalue(rig)
    m = Mech(r, motion(r))
    assert identity_moved(m.moves(m.built))


@pytest.mark.parametrize("rig, motion", [
    ("glide", lambda r: r.slide()), ("pen", lambda r: r.lift()), ("four", lambda r: r.lk)])
@pytest.mark.parametrize("steps", [None, 1, 3])
def test_poses_lie_in_range_with_both_ends_in_order(rig, motion, steps, request):
    r = request.getfixturevalue(rig)
    m = Mech(r, [motion(r)])
    [c] = m.coordinates
    poses = m.poses(steps=steps)
    assert all(isinstance(p, Posed) for p in poses)
    qs = [p.q[0] for p in poses]
    assert len(qs) == (c.default_steps if steps is None else steps) + 1
    assert qs[0] == c.lo and qs[-1] == pytest.approx(c.hi) and qs == sorted(qs)
    assert all(c.lo <= q <= c.hi + 1e-9 for q in qs)


@pytest.mark.parametrize("rig, motion, unit", [
    ("glide", lambda r: r.slide(), mm), ("pen", lambda r: r.lift(), deg), ("four", lambda r: r.lk, deg)])
def test_one_motions_poses_are_its_own_to(rig, motion, unit, request):
    r = request.getfixturevalue(rig)
    the = motion(r)
    for pose in Mech(r, [the]).poses(steps=4):
        own = the.to(pose.q[0] * unit)
        assert pose.label == own.label == the.label(pose.q[0])
        assert motions(pose.moved) == motions(own)


def test_over_samples_from_where_it_is_built(glide):
    m = Mech(glide, [glide.slide()])
    assert [p.q[0] for p in m.poses(over=30.0, steps=3)] == [0.0, 10.0, 20.0, 30.0]
    with pytest.raises(MechanismError, match="whole number"):
        m.poses(steps=0)


def test_several_coordinates_sweep_each_line_with_the_others_built(glide):
    z, x = glide.slide(), mech.Slide(glide.carriage, along="+x", range=(-5 * mm, 5 * mm), at=0 * mm)
    m = Mech(glide, [z, x])
    poses = m.poses(steps=2)
    assert [p.q for p in poses] == [(0.0, 0.0), (30.0, 0.0), (60.0, 0.0), (0.0, -5.0), (0.0, 0.0), (0.0, 5.0)]
    assert poses[2].label == "carriage at 60mm, carriage at 0mm"
    [(_, motion)] = [(u, mo) for u, mo in poses[5].moved.moves if u is glide.carriage]
    assert motion == Shift((5.0, 0.0, 0.0))
    with pytest.raises(MechanismError, match="one coordinate"):
        m.poses(over=10.0)


# --- turns_ok through the mechanism -----------------------------------------------------------------------------


def test_turns_is_the_mechanisms_sweep(glide, pen):
    slide = glide.slide()
    assert dataclasses.replace(mech.turns_ok(glide, slide), source=None) == Mech(glide, [slide]).sweep()
    with pytest.raises(MechanismError, match="swing it rides on"):
        Mech(pen, [mech.Follower(pen.collar, along="+z", rides_on=pen.lift())]).sweep()


@pytest.mark.parametrize("call, words", [
    (lambda r: mech.turns_ok(r, r.lift(), over=5 * deg), "turns of a swing takes no over"),
    (lambda r: mech.turns_ok(r, [r.lift()], over=5 * deg), "turns of a list takes no over"),
    (lambda r: mech.turns_ok(r, r.lift(), allow=[]), "turns allow= is for slides"),
    (lambda r: mech.turns_ok(r, [mech.Follower(r.collar, along="+z", rides_on=r.lift())]),
     "turns takes a list of Slides"),
    (lambda r: mech.turns_ok(r, mech.Follower(r.collar, along="+z", rides_on=r.lift())),
     "turns of a pair: give the pair's Mesh"),
])
def test_the_refusals_keep_their_words(pen, call, words):
    with pytest.raises(ModelError) as err:
        call(pen)
    assert words in str(err.value), str(err.value)


# --- a train's kind takes turns_ok's own steps (review of amendment (b)) ----------------------------------------


def _train_rigs():
    """(rig, its train, turns_ok's over=, steps=): gear trains, lead screws and belts (both layouts, a nested one)."""
    from aicad.profile import Profile, using
    from tests.mech.test_belt_motion import Axis
    from tests.mech.test_lead_screw import Geared
    from tests.mech.test_train import SPUR, Carried, Handled

    class Belted(Axis):  # mid-range: either sign keeps to it
        start = 50 * mm

    class Under(Belted):
        under = True

    with using(Profile()):
        stand, geared, carried, handled = Stand().record(), Geared().record(), Carried().record(), Handled().record()
        belted, under = Belted().record(), Under().record()
    belt = lambda r: mech.Train([(r.belt, r.pulley, r.slide())])  # noqa: E731
    return [
        ("stand", stand, stand.train(), 60 * mm, None), ("stand down", stand, stand.train(), -5 * mm, 3),
        ("geared", geared, geared.train(), 40 * mm, 4),
        ("carried", carried, carried.train(), 30 * deg, 4), ("carried default", carried, carried.train(), None, None),
        ("handled", handled, mech.Train([(SPUR, handled.a, handled.b)], carried=[(handled.handle, handled.a)]),
         None, None),
        ("belt", belted, belt(belted), 360 * deg, None), ("belt mm", belted, belt(belted), -30 * mm, 3),
        ("belt under", under, belt(under), 30 * mm, None), ("belt default", belted, belt(belted), None, 4),
    ]


def _same(moved: Moved, step) -> bool:
    return (moved.label, moved.moves) == (step[0], tuple(step[1]))


@pytest.mark.parametrize("case", range(10))
def test_a_trains_moves_are_its_sweeps_steps(case):
    label, rig, train, over, steps = _train_rigs()[case]
    decl = mech.turns_ok(rig, train, over=over, steps=steps)
    lifts = train_lifts(train)
    kind = train.kinematics()
    if not lifts:  # a gear train: sampled
        n = GEAR_STEPS if steps is None else steps
        span = (train.period.value if over is None else over.value)
        ds = _samples(n, span, over is not None)
        assert len(ds) == len(decl.steps)
        assert all(_same(kind.moves((d,)), step) for d, step in zip(ds, decl.steps))
        assert kind.deferred() == ()
        return
    runs = [({}, kind, decl)]
    if decl.belt_links:  # the belt's direction is the kernel's: each sign's own sweep
        part = decl.belt_links[0][4]
        assert kind.deferred() == decl.belt_links
        runs = [({part: sign}, kind.signed({part: sign}), decl.resolve({part: sign})) for sign in (1, -1)]
    else:
        assert kind.deferred() == ()
    for signs, k, sweep in runs:
        span = lift_span(train, lifts, over, signs, None)
        for t, step in zip(sweep.ts, sweep.steps):
            assert _same(k.moves((t * span,)), step), (label, signs, t)
            assert _same(k.moves((t * span,)), sweep.between(t))
        if over is None:  # the coordinate is the default sweep's
            [c] = Mech(rig, [k]).coordinates
            assert (c.lo, c.hi) == tuple(sorted((0.0, span)))

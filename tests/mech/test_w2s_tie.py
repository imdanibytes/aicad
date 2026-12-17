"""`mech.tie` (one motion state, W2 spec §2.1-2.2): a tie's record on both motions, its refusals, the built value and
range a tied motion takes from its driver, and `Mech` closed over ties: free coordinates only, each kind's own value
through a chain of ties, the label of the free ones, and the poses of a tied swing following a slide or a linkage.
Recorded rigs, no OCCT build."""
import pytest

from aicad import deg, mm
from aicad.checks import Rotate, Shift
from aicad.kits import mech
from aicad.kits.mech import GearError, TieError
from aicad.mechanism import Mech, MechanismError
from tests.mech import cam_rig as R
from tests.mech.test_linkage import FourBar
from tests.mech.test_slide import Glide
from tests.mech.test_swing import PenLift


@pytest.fixture
def glide():
    return Glide().record()


@pytest.fixture
def pens():
    return PenLift().record(), PenLift().record(), PenLift().record()


@pytest.fixture
def four():
    return FourBar().record()


def swing(pen, range=None, **kw):
    return mech.Swing(pen.horn, about=pen.servo.shaft, range=range, rides=[pen.servo], **kw)


def by_part(moved) -> dict:
    return {id(u): m for u, m in moved.moves}


# --- the record ----------------------------------------------------------------------------------------------------


def test_a_tie_is_recorded_on_both_and_sets_the_driven_state(glide, pens):
    slide, w = glide.slide(), swing(pens[0])
    t = mech.tie(w, to=slide, ratio=0.5, phase=10 * deg)
    assert isinstance(t, mech.MotionTie) and slide.ties == [t] and w.tie is t and slide.tie is None and w.ties == []
    assert (t.driven, t.driver, t.ratio, t.phase) == (w, slide, 0.5, 10.0)
    # its range and build angle are the slide's 0 to 60mm, built at 0, through the tie
    assert (w.lo, w.hi, w.at, w.at_value) == (10.0, 40.0, 10.0, None)
    assert t.text() == "horn at 0.5x + 10deg"


def test_a_negative_ratio_maps_the_range_low_to_high(four, pens):
    w = swing(pens[0])
    mech.tie(w, to=four.lk, ratio=-2)  # the crank's -20 to 40deg
    assert (w.lo, w.hi, w.at) == (-80.0, 40.0, 0.0)


def test_a_tied_slide_keeps_its_range_and_takes_its_build_value(glide, pens):
    a = swing(pens[0], range=(0 * deg, 30 * deg))
    slide = glide.slide()
    mech.tie(slide, to=a, ratio=2, phase=0 * mm)  # mm per deg: 0 to 60mm
    assert (slide.lo, slide.hi, slide.at) == (0.0, 60.0, 0.0)


def test_a_tie_down_a_chain_composes_and_a_later_root_tie_sets_the_whole_family(glide, pens):
    slide = glide.slide()
    a, b = swing(pens[0]), swing(pens[1])
    mech.tie(b, to=a, ratio=2, phase=5 * deg)  # a has no range yet: b waits for it
    assert b.lo is None and b.at is None
    mech.tie(a, to=slide, ratio=0.5)  # mm to deg: a runs 0 to 30deg, b = 2a + 5
    assert (a.lo, a.hi, a.at) == (0.0, 30.0, 0.0)
    assert (b.lo, b.hi, b.at) == (5.0, 65.0, 5.0)


# --- refusals --------------------------------------------------------------------------------------------------------


def refused(words, fn, error=TieError):
    with pytest.raises(error) as exc:
        fn()
    assert words in exc.value.message, exc.value.message
    return exc.value


def test_the_refusals(glide, pens, four):
    slide, a, b = glide.slide(), swing(pens[0]), swing(pens[1], range=(0 * deg, 30 * deg))
    err = refused("tied to itself", lambda: mech.tie(b, to=b))
    assert err.code == "bad-tie"
    refused("give the ratio across the units", lambda: mech.tie(a, to=slide))
    refused("a plain number other than 0", lambda: mech.tie(a, to=b, ratio=0))
    refused("a plain number other than 0", lambda: mech.tie(a, to=b, ratio=True))
    refused("in horn's unit, an angle", lambda: mech.tie(a, to=b, phase=5 * mm))
    refused("or 0, got", lambda: mech.tie(a, to=b, phase=5))
    mech.tie(a, to=b, ratio=2)
    refused("tied already, to horn", lambda: mech.tie(a, to=four.lk))
    refused("would close a loop", lambda: mech.tie(b, to=a))


def test_motions_that_keep_their_own_proofs_are_refused(pens):
    a = swing(pens[0], range=(0 * deg, 30 * deg))
    spin = mech.Spin(pens[1].horn, about=pens[1].servo.shaft)
    refused("keeps its own proof", lambda: mech.tie(spin, to=a))
    refused("keeps its own proof", lambda: mech.tie(a, to=spin))
    follower = mech.Follower(pens[0].collar, along="+z", rides_on=a)
    refused("tie its swing", lambda: mech.tie(follower, to=a))
    refused("a posed motion", lambda: mech.tie(a, to=pens[1].horn))


def test_a_slide_tied_past_its_rails_is_refused(glide, pens):
    a = swing(pens[0], range=(0 * deg, 30 * deg))
    slide = glide.slide()
    refused("past its own range 0 to 60mm", lambda: mech.tie(slide, to=a, ratio=3))
    assert slide.tie is None and a.ties == [] and slide.at == 0.0  # refused before anything is set


def test_a_given_at_must_be_where_the_tie_builds_it(pens):
    a = swing(pens[0], range=(0 * deg, 30 * deg))
    b = swing(pens[1], at=20 * deg)
    refused("leave at= out", lambda: mech.tie(b, to=a))
    mech.tie(b, to=a, phase=20 * deg)
    assert b.at == 20.0


def test_a_tie_after_a_check_read_either_motion_is_refused(pens):
    a, b = swing(pens[0], range=(0 * deg, 30 * deg)), swing(pens[1])
    Mech(pens[0], [a])  # a check reads it
    refused("read by a check already", lambda: mech.tie(b, to=a))


def test_a_tie_moving_a_placed_linkage_is_refused():
    lead, follow = FourBar().record(), FourBar().record()  # each placed at crank 0
    refused("make the tie before crank.place()", lambda: mech.tie(follow.lk, to=lead.lk, phase=10 * deg))
    mech.tie(follow.lk, to=lead.lk, ratio=0.5)  # built at 0 still: allowed
    assert (follow.lk.lo, follow.lk.hi, follow.lk.at) == (-10.0, 20.0, 0.0)


def test_cam_drives_tie_to_a_crank():
    timed = R.Timed().record()  # its cams tied to its crank at 0.5x + 90deg (T2: no by=, ratio= or timing=)
    cams, cycle = timed.cams, timed.cycle
    assert cams.tie.driver is cycle and cycle.ties == [cams.tie]
    assert (cams.lo, cams.hi, cams.at) == (90.0, 450.0, 90.0)  # the crank's 0 to 720deg mapped, built at crank 0
    assert cams.tie.value(720.0) == 450.0 and cams.drive_ratio() == 0.5
    rig = R.Rig().record()
    refused("is tied already", lambda: mech.tie(cams, to=rig.cams))
    mech.tie(rig.cams, to=cycle, ratio=0.5)  # built at 0, as placed
    assert (rig.cams.lo, rig.cams.hi) == (cycle.lo * 0.5, cycle.hi * 0.5)


def test_an_untied_swing_of_no_range_is_refused_where_it_is_used(pens):
    a = swing(pens[0])
    assert repr(a) == "Swing(horn, range=None)"
    refused("range=None, which is for a swing tied", lambda: a.kinematics(), GearError)
    refused("range=None, which is for a swing tied", lambda: a.to(10 * deg), GearError)


# --- the state ------------------------------------------------------------------------------------------------------


def test_mech_closes_over_ties_and_keeps_the_free_coordinates(glide, pens):
    slide, a, b = glide.slide(), swing(pens[0]), swing(pens[1])
    mech.tie(a, to=slide, ratio=0.5, phase=10 * deg)
    mech.tie(b, to=a, ratio=-1, phase=90 * deg)
    for given in ([slide], [a], [b], [b, slide]):
        m = Mech(glide, given)
        assert {id(k.motion) for k in m.kinds} == {id(slide), id(a), id(b)} and len(m.kinds) == 3
        assert m.kinds[0].motion is given[0]  # the given first
        assert [c.name for c in m.coordinates] == ["carriage"] and m.built == (0.0,)
    m = Mech(glide, [slide])
    assert m.values((20.0,)) == ((20.0,), (20.0,), (70.0,))  # a = 0.5 * 20 + 10; b = 90 - a
    assert [m.free_of(i) for i in range(3)] == [0, 0, 0] and m.family(0) == (0, 1, 2)
    assert m.label((20.0,)) == "carriage at 20mm"
    assert m.ties_text() == "with horn at 0.5x + 10deg, horn at -1x + 90deg"
    assert all(b.coordinate == 0 for b in m.bodies) and [b.dependent for b in m.bodies] == [False, True, True]
    with pytest.raises(MechanismError, match="expected 1 coordinate values"):
        m.moves((1.0, 2.0))


def test_free_coordinates_of_two_families(glide, pens):
    slide, a, b = glide.slide(), swing(pens[0], range=(0 * deg, 30 * deg)), swing(pens[1])
    mech.tie(b, to=a, ratio=2)
    m = Mech(glide, [slide, b])
    assert [c.name for c in m.coordinates] == ["carriage", "horn"]
    assert [k.motion for k in m.kinds] == [slide, b, a]
    assert [m.free_of(i) for i in range(3)] == [0, 1, 1] and m.family(1) == (1, 2)
    assert m.values((5.0, 10.0)) == ((5.0,), (20.0,), (10.0,))
    assert m.label((5.0, 10.0)) == "carriage at 5mm, horn at 10deg"  # the free ones only
    assert len(m.poses(steps=2)) == 6  # each free coordinate's line, both ends


def test_a_tied_swing_follows_a_slide(glide, pens):
    slide, w = glide.slide(), swing(pens[0])
    mech.tie(w, to=slide, ratio=0.5, phase=10 * deg)
    m = Mech(glide, [slide])
    for pose in m.poses(steps=3):
        (q,) = pose.q
        moved = by_part(pose.moved)
        assert moved[id(pens[0].horn)] == w.rotate(0.5 * q + 10)  # the horn turned where the tie puts it
        assert moved[id(glide.carriage)] == slide.shift(q)
        assert pose.label == f"carriage at {q:g}mm"
    assert by_part(m.moves((60.0,)))[id(pens[0].horn)] == Rotate(pens[0].servo.shaft, 30.0)


def test_a_tied_swing_follows_a_linkage(four, pens):
    w = swing(pens[0])
    mech.tie(w, to=four.lk, ratio=8 / 9)
    m = Mech(four, [w])
    assert [c.name for c in m.coordinates] == ["crank"]
    moved = by_part(m.moves((36.0,)))
    assert moved[id(pens[0].horn)] == w.rotate(8 / 9 * 36.0)
    assert moved[id(four.coupler)] == four.lk.planar(four.coupler, 36.0)


def test_to_moves_the_whole_family(glide, pens):
    slide, w = glide.slide(), swing(pens[0])
    mech.tie(w, to=slide, ratio=0.5)
    moved = by_part(slide.to(30 * mm))
    assert moved[id(glide.carriage)] == Shift((0.0, 0.0, 30.0), frame=glide)
    assert moved[id(pens[0].horn)] == w.rotate(15.0)
    back = by_part(w.to(15 * deg))  # from the tied end: its root put where it goes
    assert back[id(glide.carriage)] == slide.shift(30.0)
    assert slide.to(30 * mm).label == "carriage at 30mm"


def test_a_tied_family_is_not_swept_yet(glide, pens):
    slide, w = glide.slide(), swing(pens[0])
    mech.tie(w, to=slide, ratio=0.5)
    with pytest.raises(MechanismError, match="a tied family is not swept yet"):
        Mech(glide, [slide]).sweep()


def test_untied_mechanisms_are_as_before(glide):
    slide = glide.slide()
    m = Mech(glide, [slide])
    assert m.tied == () and m.ties_text() == "" and m.values((3.0,)) == ((3.0,),)
    assert m.grid_values(0, 2) == (0.0, 30.0, 60.0)
    assert m.moves((3.0,)).label == slide.to(3 * mm).label

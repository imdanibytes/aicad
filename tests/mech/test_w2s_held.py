"""Held bodies derived at each pose (one motion state, W2 spec §2.4, issues #52.1 and #63.2): every sweep re-solves
the belts, cables and `mech.SpringBetween` members its moving holders carry and sweeps them against all but what they
sit on, whatever its kind (a linkage's and a cam drive's too, which listed none); `render --animate` draws each frame's
held bodies re-solved at its pose.

- `BeltCrank`: a four-bar whose input link is a GT2 pulley turning inside a closed belt round a still idler: the
  pulley spins in place under its belt, which sits on it (drawn as built, the pulley ran through it).
- `SprungTappet`: a one-lobe cam pressing a tappet down 8mm along -z (full lift at 0deg, built at 180deg on the base
  circle), an arm on the tappet holding a compression spring across to a still wall 40mm along +y: the spring
  lengthens and tilts with the lift; `stud` a 1mm cube in its way at full lift (clear of it as built: 1.2mm)."""
import math

import pytest

from aicad import Assembly, Box, Cylinder, Datum, Part, build, deg, mm
from aicad.kits import mech
from aicad.kits.mech import Idler, Pulley
from tests.mech import cam_rig as R
from tests.mech.test_linkage import link


def _turns(rig):
    (sweep,) = build(rig, level="heavy", only=["turns"]).checks
    return sweep


# --- a belt on a pulley a linkage turns ------------------------------------------------------------------------------


class BeltCrank(Assembly):
    """`test_linkage.FourBar`'s links (above the belt's plane), its input link a 20-tooth pulley at the origin with a
    closed belt to a still idler 100mm along +x (`test_belt_motion`'s loop)."""

    def build(self):
        self.ground = link((0, 0), (200, 0), 42)
        self.pulley = Pulley(20)
        self.coupler = link((40, 80), (190, 110), 30)
        self.output = link((200, 0), (190, 110), 36)
        self.idler = Idler(20).at(100 * mm, 0 * mm, 5.75 * mm)
        self.belt = mech.Belt([(self.pulley, "ccw"), (self.idler, "ccw")], closed=True)
        self.lk = mech.Linkage(self.ground, [
            mech.LinkPin("a", self.ground, (0, 0), self.pulley, (0, 0)),
            mech.LinkPin("c", self.pulley, (40, 80), self.coupler, (40, 80)),
            mech.LinkPin("d", self.coupler, (190, 110), self.output, (190, 110)),
            mech.LinkPin("b", self.output, (200, 0), self.ground, (200, 0))],
            drive="a", range=(-20 * deg, 40 * deg), at=0 * deg, name="crank")
        self.lk.place()
        self.port("crank", self.lk)

    def checks(self):
        yield mech.turns_ok(self, self.lk)


def test_a_belt_on_a_pulley_a_linkage_turns_rides_it():
    sweep = _turns(BeltCrank())
    assert sweep.passed, sweep.message
    rig = BeltCrank().record()
    decl = mech.turns_ok(rig, rig.lk)
    assert decl.belts == (rig.belt,) and decl.planar is not None
    assert not any(rig.pulley in p and rig.belt in p for p in decl.pairs)  # it sits on its wraps
    assert any(rig.belt in p and rig.coupler in p for p in decl.pairs)  # and is swept against the rest


# --- a spring under a cam's follower ---------------------------------------------------------------------------------


class Tappet(Part):
    """A cup (r 15, z -20 to 0, its face on top) and an arm along +y (y 5 to 45, z -24 to -18, into the cup), a frame
    on the arm's underside at y 40 where the spring hooks."""

    def build(self):
        self.cup = Cylinder(15 * mm, 20 * mm).at(0 * mm, 0 * mm, -20 * mm)
        self.arm = Box(10 * mm, 40 * mm, 6 * mm).at(0 * mm, 25 * mm, -24 * mm)
        self.port("face", self.cup.top)
        self.hook_frame = Datum.frame(at=(0 * mm, 40 * mm, -24 * mm), normal="-z")
        self.port("hook", self.hook_frame)


class Lifter(Assembly):
    def build(self):
        self.tappet = Tappet()
        self.port("face", self.tappet.face)


class Seat(Part):
    """A still wall (y 80 to 84, z 33 to 53), the spring's seat frame on its face at (27, 80, 43): across from the hook
    (the lifter stands at x 27, its face at z 62.8 on the base circle, so the hook at (27, 40, 38.8) as built, and
    7.8mm lower at full lift: the lobe's 8mm less the 0.2mm lash)."""

    def build(self):
        self.wall = Box(30 * mm, 4 * mm, 20 * mm).at(27 * mm, 82 * mm, 33 * mm)
        self.seat_frame = Datum.frame(at=(27 * mm, 80 * mm, 43 * mm), normal="-y")
        self.port("seat", self.seat_frame)


class Stud(Part):
    def build(self):
        self.body = Box(1 * mm, 1 * mm, 1 * mm).at(0 * mm, 0 * mm, -0.5 * mm)


SPRING = mech.CompressionSpring(1 * mm, 8 * mm, 6, 45 * mm, material="music_wire")  # 9mm outside: r 4.5


class SprungTappet(Assembly):
    stud = False
    angle = 180 * deg

    def build(self):
        self.camshaft = mech.Camshaft(R.ONE_LOBE, d=20 * mm, length=45 * mm)
        self.lifter = Lifter()
        self.seat = Seat()
        if self.stud:  # on the spring's line at full lift, 7mm along from the hook
            self.pin = Stud().at(27 * mm, 47 * mm, 32.94 * mm)
        self.cams = mech.CamDrive(self.camshaft, [
            mech.CamFollower(self.lifter, 0, along="-z", lash=R.LASH * mm, face=30 * mm, spring=R.SPRING,
                             installed=37 * mm)], axis="+x", origin=(0, 0, R.AXIS_Z), range=(0 * deg, 360 * deg),
            at=self.angle, name="cams")
        self.cams.place()
        self.spring = mech.SpringBetween(SPRING, self.lifter.tappet.hook, self.seat.seat)
        self.port("cams", self.cams)

    def checks(self):
        yield mech.turns_ok(self, self.cams)


def test_a_spring_under_a_follower_is_re_solved_at_each_pose():
    sweep = _turns(SprungTappet())
    assert sweep.passed, sweep.message
    rig = SprungTappet().record()
    assert mech.turns_ok(rig, rig.cams).belts == (rig.spring,)


def test_a_part_in_the_compressed_springs_way_is_met():
    sweep = _turns(type("Studded", (SprungTappet,), {"stud": True})())
    assert not sweep.passed and "spring" in sweep.message and "pin" in sweep.message, sweep.message
    at = float(sweep.message.split("cams at ", 1)[1].split("deg", 1)[0])
    assert at < 60 or at > 300  # near full lift (0 and 360deg), never as built (180)


def test_as_built_the_stud_is_clear_of_the_spring():
    from aicad.kernel.member_body import state_at

    node = build(type("Studded", (SprungTappet,), {"stud": True})()).built
    state = state_at(node, node.part.spring)
    [rod] = state.shape
    a, b = (tuple(rod.start), tuple(rod.end))
    p = (27.0, 47.0, 32.94)
    ab = tuple(y - x for x, y in zip(a, b))
    s = sum((q - x) * d for q, x, d in zip(p, a, ab)) / sum(d * d for d in ab)
    off = math.dist(p, tuple(x + s * d for x, d in zip(a, ab)))
    assert off - rod.radius > 1.0  # the stud's half-diagonal is 0.87mm


class Guide(Part):
    """A still block on the spring's line between hook and seat (y 55 to 65, 10mm square about z 41): wider than the
    spring's 7mm bore, so the spring runs through it at every pose."""

    def build(self):
        self.body = Box(10 * mm, 10 * mm, 10 * mm).at(27 * mm, 60 * mm, 36 * mm)


class Guided(SprungTappet):
    """The tappet's follower rides in `guide` (declared its ride, as an engine's valve rides its guide): the ride
    forgives the follower's own moving parts against it, never the spring its tappet holds."""

    def build(self):
        self.guide = Guide()
        self.camshaft = mech.Camshaft(R.ONE_LOBE, d=20 * mm, length=45 * mm)
        self.lifter = Lifter()
        self.seat = Seat()
        self.cams = mech.CamDrive(self.camshaft, [
            mech.CamFollower(self.lifter, 0, along="-z", lash=R.LASH * mm, face=30 * mm, spring=R.SPRING,
                             installed=37 * mm, rides=[self.guide])], axis="+x", origin=(0, 0, R.AXIS_Z),
            range=(0 * deg, 360 * deg), at=self.angle, name="cams")
        self.cams.place()
        self.spring = mech.SpringBetween(SPRING, self.lifter.tappet.hook, self.seat.seat)
        self.port("cams", self.cams)


def test_a_spring_is_swept_against_its_followers_ride():
    """Fix batch 2: every kind's rides were pooled and left out of every held body's pairs, so the spring was never
    swept against the guide its follower rides in (the engine's valve springs against their guides, #90)."""
    rig = Guided().record()
    decl = mech.turns_ok(rig, rig.cams)
    assert any(rig.spring in p and rig.guide in p for p in decl.pairs)
    assert not any(rig.lifter.tappet in p and rig.guide in p for p in decl.pairs)  # the follower rides it
    sweep = _turns(Guided())
    assert not sweep.passed and "spring" in sweep.message and "guide" in sweep.message, sweep.message


class Wheel(Part):
    """A small disc turning about +x, far from the cams (x -100), its axis frame at its centre."""

    def build(self):
        self.disc = Cylinder(10 * mm, 4 * mm).at(-100 * mm, 0 * mm, 0 * mm, axis="+x")
        self.axis_frame = Datum.frame(at=(-100 * mm, 0 * mm, 0 * mm), normal="+x")
        self.port("axis", self.axis_frame)


class TiedGuide(Guided):
    """`Guided`'s cams tied to a wheel's swing (one tied family) that names the guide as its own ride (`rides=`): a
    ride of another kind of the family than the one moving the spring's holder."""

    def build(self):
        self.guide = Guide()
        self.wheel = Wheel()
        self.swing = mech.Swing(self.wheel, about=self.wheel.axis, range=(0 * deg, 360 * deg), at=0 * deg,
                                rides=[self.guide])
        self.camshaft = mech.Camshaft(R.ONE_LOBE, d=20 * mm, length=45 * mm)
        self.lifter = Lifter()
        self.seat = Seat()
        self.cams = mech.CamDrive(self.camshaft, [
            mech.CamFollower(self.lifter, 0, along="-z", lash=R.LASH * mm, face=30 * mm, spring=R.SPRING,
                             installed=37 * mm)], axis="+x", origin=(0, 0, R.AXIS_Z), name="cams")
        mech.tie(self.cams, to=self.swing, ratio=1, phase=180 * deg)
        self.cams.place()
        self.spring = mech.SpringBetween(SPRING, self.lifter.tappet.hook, self.seat.seat)
        self.port("cams", self.cams)


def test_a_held_body_is_swept_against_another_kinds_rides():
    """Fix batch 2: each kind's rides were pooled and left out of every held body's pairs, so a spring the cam's
    follower holds was never swept against what a swing tied to the cam rides on (the engine: the cam belt and the
    valve springs against the gerotor's and the water pump's housings, plates and the crank's pump rotor). A ride is
    never swept against its own kind's moving parts, and only those."""
    rig = TiedGuide().record()
    decl = mech.turns_ok(rig, rig.cams)
    assert any(rig.spring in p and rig.guide in p for p in decl.pairs)
    assert not any(rig.wheel in p and rig.guide in p for p in decl.pairs)  # the swing's own part rides it
    sweep = _turns(TiedGuide())
    assert not sweep.passed and "spring" in sweep.message and "guide" in sweep.message, sweep.message


# --- animation ------------------------------------------------------------------------------------------------------


def test_animation_frames_draw_the_spring_at_each_poses_length():
    from aicad.kernel.animate import frame_bodies
    from aicad.kernel.common import bnd_box
    from aicad.kernel.faces import volume
    from aicad.kernel.units import rel

    node = build(SprungTappet()).built
    motion = node.part.cams
    low, lengths = [], []
    for t in (0.0, 0.5):  # the cam at 0deg (full lift) and 180deg (the base circle, as built)
        bodies = frame_bodies(node, [motion], t)
        [spring] = [b for n, b in bodies if rel(node, n.part) == "spring"]
        low.append(bnd_box(spring.shape).CornerMin().Z())
        lengths.append(volume(spring.shape) / (math.pi * (4.5 ** 2 - 3.5 ** 2)))  # a tube, 7 to 9mm across (#90)
    assert low[1] - low[0] == pytest.approx(7.8, abs=0.5), low  # its hooked end 7.8mm lower at full lift
    want = [math.hypot(40.0, 43.0 - z) for z in (31.0, 38.8)]  # the hook at y 40, the seat at (y 80, z 43)
    assert lengths == pytest.approx(want, abs=0.01), (lengths, want)
    [built] = [b for n, b in node.bodies() if rel(node, n.part) == "spring"]
    assert bnd_box(built.shape).CornerMin().Z() == pytest.approx(low[1], abs=1e-6)  # as built at 180deg


def test_a_belt_whose_pulley_only_spins_is_its_band_as_built():
    """A wrap turned about its own axis leaves its belt where it is built (`BeltBody.kept`): one band at every step,
    never re-solved turned (a plane a rounding off would refuse it)."""
    from aicad.kernel.measure import _step_moves
    from aicad.kernel.measure.sweep_bands import _Bands

    node = build(BeltCrank()).built
    rig = node.part
    decl = mech.turns_ok(rig, rig.lk)
    bands = _Bands(node, decl)
    placed = []
    for k, (_, motions) in enumerate(decl.steps):
        moves = _step_moves(node, decl, motions)
        assert moves.get("pulley") is not None and bands.kept("belt", moves)
        placed.append(bands.placed("belt", moves, ("step", k)))
    assert all(u is placed[0][0] and t is None for u, t in placed)
    moved = {**moves, "idler": moves.get("pulley")}  # a wrap off its place: re-solved
    assert not bands.kept("belt", moved)

"""Pairs and trains proved over their motion (G2a Task 9, spec §3.4): turns(a, b, mesh) moves the evaluated solids
rigidly (each in its own frame, Spin) over one mesh period (a tooth, a rack's pitch, a worm's lead); a Train chains
pairs through shared shafts: its ratio, each member's motion and Pose, and turns over the whole train. The worm pair
and the rack pair pass turns; a misphased member fails gear-interference."""
import math

import pytest

from aicad import Angle, Assembly, Length, build, deg, mm
from aicad.checks import RigidSweep, Spin
from aicad.kernel.measure import sweep_samples
from aicad.kits import mech
from aicad.kits.mech import GearError
from tests.mech.gears import Gear

A, B = mech.GearSpec(20, 1.5 * mm), mech.GearSpec(30, 1.5 * mm)
SPUR = mech.Mesh(A, B)
DRIVE = mech.WormPair(module=1.5 * mm, starts=1, wheel_teeth=30, worm_d=14 * mm)
PINION = mech.GearSpec(24, 1.5 * mm)
RACK = mech.Mesh(PINION, mech.RackSpec.of(PINION))


class Spur(Assembly):
    misphase: Angle = 0 * deg

    def build(self):
        self.a = Gear(spec=A).at(0 * mm, 0 * mm)
        p = SPUR.pose_b()
        self.b = Gear(spec=B).at(p.u, p.v, p.n, turn=p.turn + self.misphase)

    def checks(self):
        yield mech.turns(self.a, self.b, SPUR)


def test_a_spur_pair_turns_over_one_tooth():
    result = build(Spur())
    [check] = [c for c in result.checks if c.name == "turns(a, b)"]
    assert check.status == "pass", check.message
    sweep = next(d for d in result.built.part.checks() if isinstance(d, RigidSweep))
    assert [label for label, _ in sweep.steps] == [f"a +{k * 18 / 5:g}deg" for k in range(5)]  # 360/20 over 5
    unit, motion = sweep.steps[1][1][1]
    assert unit is result.built.part.b and motion.turn == pytest.approx(-18 / 5 * 20 / 30) and motion.shift == (0, 0, 0)


def test_a_misphased_pair_fails_gear_interference():
    [check] = [c for c in build(Spur(misphase=6 * deg)).checks if c.name == "turns(a, b)"]
    assert check.status == "fail" and check.code == "gear-interference" and check.message.startswith("at a +0deg")


def test_a_spin_is_the_planar_motion_for_a_gear_at_its_pose():
    result = build(Spur())
    node, part = result.built, result.built.part
    spun = RigidSweep(steps=(("s", ((part.a, Spin(turn=5.0)), (part.b, Spin(turn=-5.0 * 20 / 30)))),),
                      pairs=((part.a, part.b),))
    pose0, pose1 = SPUR.pose_b(angle_a=0 * deg), SPUR.pose_b(angle_a=5 * deg)
    planar = RigidSweep(steps=(("p", ((part.a, (5.0, 0.0, 0.0)), (part.b, mech.planar_motion(pose0, pose1)))),),
                        pairs=((part.a, part.b),))
    assert sweep_samples(node, spun)[0].distance == pytest.approx(sweep_samples(node, planar)[0].distance, abs=1e-9)


class Drive(Assembly):
    def build(self):
        self.axis = DRIVE.worm_frame()
        self.worm = mech.Worm(DRIVE, 30 * mm).on(self.axis)
        self.wheel = mech.WormWheel(DRIVE, 8 * mm).at(DRIVE.pose_wheel())

    def checks(self):
        yield mech.turns(self.worm, self.wheel, DRIVE, steps=6)


def test_the_worm_pair_turns_over_one_lead():
    """Spec §7.3: the worm pair passes turns over its period."""
    [check] = [c for c in build(Drive()).checks if c.name == "turns(worm, wheel)"]
    assert check.status == "pass", check.message
    assert "6 steps, worm +0deg to worm +300deg" in check.message


PHI = -90 * deg - math.degrees(30 / 18) * deg


class RackDrive(Assembly):
    def build(self):
        self.pinion = mech.SpurGear(PINION, 8 * mm).at(0 * mm, 0 * mm, 0 * mm, turn=PHI)
        self.rack = mech.Rack(PINION, 60 * mm, 10 * mm).at(RACK.pose_b(angle_a=PHI, at=-90 * deg))

    def checks(self):
        yield mech.turns(self.pinion, self.rack, RACK)


def test_the_rack_pair_turns_over_one_pitch():
    """Spec §7.3: the rack pair passes turns over its period."""
    [check] = [c for c in build(RackDrive()).checks if c.name == "turns(pinion, rack)"]
    assert check.status == "pass", check.message


PINION0 = mech.GearSpec(24, 1.5 * mm, backlash=0 * mm)
RACK0 = mech.Mesh(PINION0, mech.RackSpec.of(PINION0))


class TightRack(Assembly):
    """A zero-backlash rack pair, the contact 30mm along the rack from its origin (Task 8's false fail: the slack
    shifted along the line between the origins, which runs mostly along the rack); `slip` misplaces the rack along
    its travel."""

    slip: Length = 0 * mm

    def build(self):
        self.pinion = mech.SpurGear(PINION0, 8 * mm).at(0 * mm, 0 * mm, 0 * mm, turn=PHI)
        p = RACK0.pose_b(angle_a=PHI, at=-90 * deg)
        self.rack = mech.Rack(PINION0, 60 * mm, 10 * mm).at(p.u + self.slip, p.v, p.n, turn=p.turn)

    def checks(self):
        yield mech.meshes(self.pinion, self.rack, RACK0)
        yield mech.turns(self.pinion, self.rack, RACK0)


def test_a_zero_backlash_rack_pair_passes_its_slack_along_the_pitch_line_normal():
    checks = {c.name: c for c in build(TightRack()).checks}
    for name in ("meshes(pinion, rack)", "turns(pinion, rack)"):
        assert checks[name].status == "pass", checks[name].message
    assert checks["turns(pinion, rack)"].message.startswith("touching within the 0.02mm slack")


def test_a_misplaced_zero_backlash_rack_still_fails():
    checks = {c.name: c for c in build(TightRack(slip=0.3 * mm)).checks}
    assert checks["meshes(pinion, rack)"].status == "fail" and checks["meshes(pinion, rack)"].code == "gear-mesh-gap"
    turns = checks["turns(pinion, rack)"]
    assert turns.status == "fail" and turns.code == "gear-interference", turns.message


class Slide(Assembly):
    """The probe's drive: the worm turns the wheel, the pinion rides the wheel's shaft 6mm up, the rack below: its
    origin at x = travel − length/2, so the pinion meets it length/2 − travel along (its middle at travel 0)."""

    travel: Length = 0 * mm
    rack_length: Length = 80 * mm

    def build(self):
        self.worm_axis = DRIVE.worm_frame()
        self.worm = mech.Worm(DRIVE, 30 * mm)
        self.wheel = mech.WormWheel(DRIVE, 8 * mm)
        self.pinion = mech.SpurGear(PINION, 8 * mm)
        self.rack = mech.Rack(PINION, self.rack_length, 10 * mm)
        train = self.train()
        # the rack's motion counts from the input's 0, where the pinion's phase already has the rack's origin
        # 18mm x 96deg = 30.16mm along: its origin goes to x = travel - length/2 from there
        start = train.poses(0 * deg)[self.rack].u
        poses = train.poses(train.input_for(self.rack, self.travel - self.rack_length / 2 - start))
        self.worm.on(self.worm_axis, turn=poses[self.worm].turn)
        self.wheel.at(poses[self.wheel])
        self.pinion.at(poses[self.pinion])
        self.rack.at(poses[self.rack])

    def train(self):
        return mech.Train([(DRIVE, self.worm, self.wheel), (RACK, self.pinion, self.rack, -90 * deg)],
                          same_shaft=[(self.wheel, self.pinion, 6 * mm)])

    def checks(self):
        yield mech.meshes(self.worm, self.wheel, DRIVE)
        yield mech.meshes(self.pinion, self.rack, RACK)  # in mesh, so a pass of turns is not a rack out of reach
        yield mech.turns(self, self.train())


def _slide():
    return build(Slide()).built.part


def test_a_trains_numbers():
    s = _slide()
    t = s.train()
    assert t.input is s.worm and t.members == (s.worm, s.wheel, s.pinion, s.rack)
    # mm of rack per worm turn: a right-hand worm turns its wheel back, so the rack runs toward -x
    assert t.ratio.value == pytest.approx(-math.pi * 1.5 * 24 / 30, rel=1e-12)
    assert t.per_turn(s.rack, of=s.wheel).value == pytest.approx(113.097336, abs=1e-6)  # spec §3.4: 113mm
    assert t.per_turn(s.wheel) == pytest.approx(-1 / 30)  # a right-hand worm turns its wheel back
    assert t.motion(s.pinion, 30 * 360 * deg).value == pytest.approx(-360.0)
    assert t.input_for(s.rack, t.ratio).value == pytest.approx(360.0)
    poses = t.poses(0 * deg)
    assert poses[s.pinion].n == 6 * mm and poses[s.pinion].turn == poses[s.wheel].turn
    assert poses[s.rack].v.value == pytest.approx(-18.0) and poses[s.rack].n == 6 * mm


def test_a_trains_poses_follow_its_motion_past_a_whole_turn():
    """A rack's place reads its pinion's whole turn, not one reduced mod 360deg: 150mm of travel is 1.33 wheel
    turns."""
    s = _slide()
    t = s.train()
    i = t.input_for(s.rack, -150 * mm)
    p0, p1 = t.poses(0 * deg), t.poses(i)
    assert (p1[s.rack].u - p0[s.rack].u).value == pytest.approx(-150.0, abs=1e-9)
    assert (p1[s.wheel].turn - p0[s.wheel].turn).value == pytest.approx(t.motion(s.wheel, i).value, abs=1e-9)
    assert p1[s.worm].turn == i


def test_a_gear_train_of_one_pair():
    s = build(Spur()).built.part
    t = mech.Train([(SPUR, s.a, s.b)])
    assert t.ratio == pytest.approx(-20 / 30) and t.period == 18 * deg
    pose = t.poses(5 * deg)[s.b]
    want = SPUR.pose_b(angle_a=5 * deg)
    assert (pose.u, pose.v) == (want.u, want.v) and pose.turn.value % 360 == pytest.approx(want.turn.value)


@pytest.mark.parametrize("travel", [0 * mm, 17 * mm])
def test_a_built_train_turns_at_any_travel(travel):
    checks = [c for c in build(Slide(travel=travel)).checks if c.name.startswith(("turns(", "meshes("))]
    assert [c.name for c in checks] == ["meshes(worm, wheel)", "meshes(pinion, rack)",
                                        "turns(worm, wheel, pinion, rack)"]
    assert all(c.status == "pass" for c in checks), [c.message for c in checks]


STROKE = 150 * mm  # the probe's travel


class Stroke(Slide):
    """The probe's slide over its whole stroke: a 200mm rack, its contact from 25mm to 175mm along it, the worm
    turned 39.8 times (14324deg) in 25 steps, each 573deg: a worm lead (360deg) and a pinion tooth (450deg of
    worm) are sampled at many phases."""

    def checks(self):
        t = self.train()
        yield mech.meshes(self.pinion, self.rack, RACK)
        yield mech.turns(self, t, over=t.input_for(self.rack, -STROKE), steps=25)


def test_the_probes_train_turns_over_its_150mm_stroke():
    result = build(Stroke(travel=75 * mm, rack_length=200 * mm))
    checks = {c.name: c for c in result.checks}
    assert checks["meshes(pinion, rack)"].status == "pass", checks["meshes(pinion, rack)"].message
    check = checks["turns(worm, wheel, pinion, rack)"]
    assert check.status == "pass", check.message
    assert "25 steps, worm +0deg to worm +13751" in check.message  # 24 x 14324deg / 25


def test_a_train_refuses_what_it_cannot_reach():
    s = _slide()
    with pytest.raises(GearError) as exc:
        mech.Train([(DRIVE, s.worm, s.wheel), (RACK, s.pinion, s.rack)])
    assert "pinion is reached from no link of the input worm" in exc.value.message
    with pytest.raises(GearError) as exc:
        mech.Train([(RACK, s.pinion, s.rack), (SPUR, s.rack, s.wheel)])
    assert "a rack drives nothing" in exc.value.message


def test_turns_without_a_mesh_names_the_call():
    s = build(Spur()).built.part
    with pytest.raises(Exception) as exc:
        mech.turns(s.a, s.b)
    assert getattr(exc.value, "code", None) == "bad-check-args"
    assert "mech.turns(self.a, self.b, mesh)" in exc.value.message


def test_turns_of_a_planetary_needs_its_gears():
    s = build(Spur()).built.part
    gb = mech.Planetary(sun=12, planet=15, ring=42, module=1.5 * mm, planets=3)
    with pytest.raises(Exception) as exc:
        mech.turns(s, gb)
    assert getattr(exc.value, "code", None) == "bad-check-args"
    assert "give sun=, planets= and ring=" in exc.value.message

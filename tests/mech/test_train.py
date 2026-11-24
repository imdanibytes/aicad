"""Pairs and trains proved over their motion (G2a Task 9, spec §3.4): turns(a, b, mesh) moves the evaluated solids
rigidly (each in its own frame, Spin) over one mesh period (a tooth, a rack's pitch, a worm's lead); a Train chains
pairs through shared shafts: its ratio, each member's motion and Pose, and turns over the whole train. The worm pair
and the rack pair pass turns; a misphased member fails gear-interference."""
import math

import pytest

from aicad import Angle, Assembly, Datum, Extrude, Length, Part, Sketch, build, deg, joint, mm
from aicad.checks import RigidSweep, Spin
from aicad.kernel.measure import sweep_samples
from aicad.kits import mech
from aicad.kits.mech import GearError
from tests.mech.gears import Gear
from tests.helpers import swept_in_full

build = swept_in_full(build)  # check levels: these tests mean the certified sweep (the exact pose a part first meets)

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
        yield mech.turns_ok(self.a, self.b, SPUR)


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
        yield mech.turns_ok(self.worm, self.wheel, DRIVE, steps=6)


def test_the_worm_pair_turns_over_one_lead():
    """Spec §7.3: the worm pair passes turns over its period."""
    [check] = [c for c in build(Drive()).checks if c.name == "turns(worm, wheel)"]
    assert check.status == "pass", check.message
    assert "6 steps, worm +0deg to worm +300deg" in check.message


class WrongHand(Drive):
    """The right-hand drive, built and placed right, swept as a left hand: the wheel turned the wrong way."""

    def checks(self):
        yield mech.turns_ok(self.worm, self.wheel, mech.WormPair(1.5 * mm, 1, 30, 14 * mm, hand="left"), steps=6)


def test_a_pair_swept_the_wrong_way_fails_from_its_motion():
    """Placed right, so step 0 is clear: only the motion binds."""
    [check] = [c for c in build(WrongHand()).checks if c.name == "turns(worm, wheel)"]
    assert check.status == "fail" and check.code == "gear-interference"
    assert check.message.startswith("at worm +60deg"), check.message


class FarDrive(Drive):
    """The wheel 40mm from the worm's axis, not 29.5mm: nothing touches, nothing meshes."""

    def build(self):
        self.axis = DRIVE.worm_frame()
        self.worm = mech.Worm(DRIVE, 30 * mm).on(self.axis)
        p = DRIVE.pose_wheel()
        self.wheel = mech.WormWheel(DRIVE, 8 * mm).at(p.u - 10.5 * mm, p.v, p.n, turn=p.turn)


def test_a_pair_out_of_mesh_fails_turns():
    [check] = [c for c in build(FarDrive()).checks if c.name == "turns(worm, wheel)"]
    assert check.status == "fail" and check.code == "gear-mesh-gap", check.message
    assert check.message.startswith("at worm +0deg, far_drive.worm and far_drive.wheel are 7.7")
    assert "out of mesh" in check.message


PHI = -90 * deg - math.degrees(30 / 18) * deg


class RackDrive(Assembly):
    def build(self):
        self.pinion = mech.SpurGear(PINION, 8 * mm).at(0 * mm, 0 * mm, 0 * mm, turn=PHI)
        self.rack = mech.Rack(PINION, 60 * mm, 10 * mm).at(RACK.pose_b(angle_a=PHI, at=-90 * deg))

    def checks(self):
        yield mech.turns_ok(self.pinion, self.rack, RACK)


def test_the_rack_pair_turns_over_one_pitch():
    """Spec §7.3: the rack pair passes turns over its period."""
    [check] = [c for c in build(RackDrive()).checks if c.name == "turns(pinion, rack)"]
    assert check.status == "pass", check.message
    assert "5 steps, pinion +0deg (rack +0mm) to pinion +12deg (rack +3.77mm)" in check.message


class BackRack(RackDrive):
    def checks(self):
        yield mech.turns_ok(self.pinion, self.rack, RACK, over=-15 * deg)


def test_a_negative_over_sweeps_the_other_way():
    [check] = [c for c in build(BackRack()).checks if c.name == "turns(pinion, rack)"]
    assert check.status == "pass", check.message
    # G2a Task 10 fix round 1: a given over is sampled at its end too (6 samples to -15deg)
    assert "6 steps, pinion +0deg (rack +0mm) to pinion -15deg (rack -4.712mm)" in check.message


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
        yield mech.meshes_ok(self.pinion, self.rack, RACK0)
        yield mech.turns_ok(self.pinion, self.rack, RACK0)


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
    drive: mech.WormPair = DRIVE

    def build(self):
        self.worm_axis = self.drive.worm_frame()
        self.worm = mech.Worm(self.drive, 30 * mm)
        self.wheel = mech.WormWheel(self.drive, 8 * mm)
        self.pinion = mech.SpurGear(PINION, 8 * mm)
        self.rack = mech.Rack(PINION, self.rack_length, 10 * mm)
        train = self.train()
        poses = train.poses(train.input_at(self.rack, self.travel - self.rack_length / 2))
        self.worm.on(self.worm_axis, turn=poses[self.worm].turn)
        self.wheel.at(poses[self.wheel])
        self.pinion.at(poses[self.pinion])
        self.rack.at(poses[self.rack])

    def train(self):
        return mech.Train([(self.drive, self.worm, self.wheel), (RACK, self.pinion, self.rack, -90 * deg)],
                          same_shaft=[(self.wheel, self.pinion, 6 * mm)])

    def checks(self):
        yield mech.meshes_ok(self.worm, self.wheel, self.drive)
        yield mech.meshes_ok(self.pinion, self.rack, RACK)  # in mesh, so a pass of turns is not a rack out of reach
        yield mech.turns_ok(self, self.train())


@pytest.fixture(scope="module")
def built_slide():
    """One built slide, shared by the tests that read its recorded parts or its checks (a Train is pure: G2a final
    review M2)."""
    return build(Slide())


@pytest.fixture(scope="module")
def slide(built_slide):
    return built_slide.built.part


@pytest.fixture(scope="module")
def spur():
    return build(Spur()).built.part


def test_a_trains_numbers(slide):
    s = slide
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
    # input 0 already has the rack's origin 18mm x (6 + 90)deg along (the wheel's phase, at=-90deg): input_at
    # reads positions as poses gives them, input_for and motion are changes
    assert poses[s.rack].u.value == pytest.approx(18 * math.radians(96))
    assert t.poses(t.input_at(s.rack, 12 * mm))[s.rack].u.value == pytest.approx(12.0, abs=1e-9)
    assert t.poses(t.input_at(s.wheel, 100 * deg))[s.wheel].turn.value == pytest.approx(100.0, abs=1e-9)
    assert t.input_at(s.worm, 30 * deg) == 30 * deg


def test_a_trains_default_period_is_its_longest_link(slide):
    """A worm's lead is 360deg of input, a pinion's tooth on the rack 15deg x 30 = 450deg: the default covers both."""
    s = slide
    assert s.train().period.value == pytest.approx(450.0)
    sweep = mech.turns_ok(s, s.train())
    assert sweep.steps[-1][0] == "worm +360deg (rack -3.77mm)"


def test_a_trains_poses_follow_its_motion_past_a_whole_turn(slide):
    """A rack's place reads its pinion's whole turn, not one reduced mod 360deg: 150mm of travel is 1.33 wheel
    turns."""
    s = slide
    t = s.train()
    i = t.input_for(s.rack, -150 * mm)
    p0, p1 = t.poses(0 * deg), t.poses(i)
    assert (p1[s.rack].u - p0[s.rack].u).value == pytest.approx(-150.0, abs=1e-9)
    assert (p1[s.wheel].turn - p0[s.wheel].turn).value == pytest.approx(t.motion(s.wheel, i).value, abs=1e-9)
    assert p1[s.worm].turn == i


def test_a_gear_train_of_one_pair(spur):
    s = spur
    t = mech.Train([(SPUR, s.a, s.b)])
    assert t.ratio == pytest.approx(-20 / 30) and t.period == 18 * deg
    pose = t.poses(5 * deg)[s.b]
    want = SPUR.pose_b(angle_a=5 * deg)
    assert (pose.u, pose.v) == (want.u, want.v) and pose.turn.value % 360 == pytest.approx(want.turn.value)


LEFT2 = mech.WormPair(module=1.5 * mm, starts=2, wheel_teeth=30, worm_d=14 * mm, hand="left")


def test_a_left_hand_two_start_train():
    """A left-hand worm turns its wheel forward, two starts twice as far: the rack runs +x, 7.54mm per worm turn."""
    result = build(Slide(drive=LEFT2))
    s = result.built.part
    t = s.train()
    assert t.per_turn(s.wheel) == pytest.approx(2 / 30)
    assert t.ratio.value == pytest.approx(2 * math.pi * 1.5 * 24 / 30, rel=1e-12)
    checks = [c for c in result.checks if c.name.startswith(("turns(", "meshes("))]
    assert len(checks) == 3 and all(c.status == "pass" for c in checks), [c.message for c in checks]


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
    worm) are sampled at many phases. The rack passes the worm and the wheel too (`also`)."""

    def checks(self):
        t = self.train()
        yield mech.meshes_ok(self.pinion, self.rack, RACK)
        yield mech.turns_ok(self, t, over=t.input_for(self.rack, -STROKE), steps=25,
                         also=[(self.worm, self.rack), (self.wheel, self.rack)])


def test_the_probes_train_turns_over_its_150mm_stroke():
    result = build(Stroke(travel=75 * mm, rack_length=200 * mm))
    checks = {c.name: c for c in result.checks}
    assert checks["meshes(pinion, rack)"].status == "pass", checks["meshes(pinion, rack)"].message
    check = checks["turns(worm, wheel, pinion, rack)"]
    assert check.status == "pass", check.message
    # G2a Task 10 fix round 1: a given over is sampled at its end too, 26 samples to the stroke's far end
    assert "26 steps, worm +0deg (rack +0mm) to worm +14323.9deg (rack -150mm)" in check.message


def test_a_stroke_longer_than_its_rack_fails_where_it_runs_off():
    """A 100mm rack, its contact from 25mm along: the pinion leaves it near 75mm of travel, not at the start."""
    result = build(Stroke(travel=25 * mm, rack_length=100 * mm))
    check = next(c for c in result.checks if c.name == "turns(worm, wheel, pinion, rack)")
    assert check.status == "fail" and check.code == "gear-mesh-gap", check.message
    assert "stroke.pinion and stroke.rack are" in check.message and "out of mesh" in check.message
    travel = float(check.message.split("(rack ")[1].split("mm)")[0])
    assert -90 < travel < -66, check.message  # the contact past 91mm along a 100mm rack


def test_a_train_refuses_what_it_cannot_reach(slide):
    s = slide
    with pytest.raises(GearError) as exc:
        mech.Train([(DRIVE, s.worm, s.wheel), (RACK, s.pinion, s.rack)])
    assert "pinion is reached from no link of the input worm" in exc.value.message
    with pytest.raises(GearError) as exc:
        mech.Train([(RACK, s.pinion, s.rack), (SPUR, s.rack, s.wheel)])
    assert "a rack drives nothing" in exc.value.message


def test_turns_without_a_mesh_names_the_call(spur):
    s = spur
    with pytest.raises(Exception) as exc:
        mech.turns_ok(s.a, s.b)
    assert getattr(exc.value, "code", None) == "bad-check-args"
    assert "mech.turns_ok(self.a, self.b, mesh)" in exc.value.message


def test_turns_refuses_arguments_that_do_not_apply(spur):
    s = spur
    train = mech.Train([(SPUR, s.a, s.b)])
    for call, words in ((lambda: mech.turns_ok(s.a, s.b, SPUR, crank=5 * deg), "crank"),
                        (lambda: mech.turns_ok(s.a, s.b, SPUR, also=[(s.a, s.b)]), "also"),
                        (lambda: mech.turns_ok(s, train, SPUR), "mesh"),
                        (lambda: mech.turns_ok(s, train, crank=5 * deg), "crank"),
                        (lambda: mech.turns_ok(s.a, s.b, SPUR, over=0 * deg), "turns over")):
        with pytest.raises(Exception) as exc:
            call()
        assert getattr(exc.value, "code", None) == "bad-check-args" and words in exc.value.message, exc.value.message


def test_a_train_sweeps_extra_pairs_it_is_given(slide):
    s = slide
    sweep = mech.turns_ok(s, s.train(), also=[(s.worm, s.rack)])
    assert sweep.pairs == ((s.worm, s.wheel), (s.pinion, s.rack), (s.worm, s.rack))


def test_poses_refuses_a_worm_driven_through_a_shaft(slide):
    s = slide
    t = mech.Train([(SPUR, s.pinion, s.wheel), (DRIVE, s.worm, s.rack)], same_shaft=[(s.wheel, s.worm)])
    with pytest.raises(GearError) as exc:
        t.poses(0 * deg)
    assert "make the worm the train's input" in exc.value.message


def test_turns_of_a_planetary_needs_its_gears(spur):
    s = spur
    gb = mech.Planetary(sun=12, planet=15, ring=42, module=1.5 * mm, planets=3)
    with pytest.raises(Exception) as exc:
        mech.turns_ok(s, gb)
    assert getattr(exc.value, "code", None) == "bad-check-args"
    assert "give sun=, planets= and ring=" in exc.value.message


# --- G2a Task 10 fix round 1: a given over samples its end; parts carried by a member -----------------------------


def test_a_given_over_is_sampled_at_both_ends(spur, slide):
    s = spur
    sweep = mech.turns_ok(s.a, s.b, SPUR, over=9 * deg, steps=3)
    assert [label for label, _ in sweep.steps] == ["a +0deg", "a +3deg", "a +6deg", "a +9deg"]
    period = mech.turns_ok(s.a, s.b, SPUR, steps=3)  # one period repeats: its end is its start, not sampled twice
    assert [label for label, _ in period.steps] == ["a +0deg", "a +6deg", "a +12deg"]
    t = slide.train()
    sl = t.links[-1].b.owner
    stroke = mech.turns_ok(sl, t, over=t.input_for(sl.rack, 20 * mm), steps=4)
    assert len(stroke.steps) == 5 and stroke.steps[-1][0].endswith("(rack +20mm)"), stroke.steps[-1][0]


class Carriage(Part):
    """A block under the rack, on its back port: x 0 to 60mm along the rack, 12mm below it."""

    def build(self):
        self.body = Extrude(Sketch.rect(60 * mm, 12 * mm).at(30 * mm, -6 * mm), 8 * mm)
        self.top = Datum.frame(normal="+y")
        self.port("mount", self.top)


class Stop(Part):
    """A fixed block in the carriage's path."""

    def build(self):
        self.body = Extrude(Sketch.rect(10 * mm, 12 * mm), 8 * mm)


class Carried(Slide):
    """The slide with a carriage on the rack's back (carried) and a stop `gap` past the carriage's far end, the
    stroke `stroke` of rack travel toward +x."""

    gap: Length = 5 * mm
    stroke: Length = 10 * mm
    carry = True  # the train carries the carriage

    def build(self):
        self.worm_axis = self.drive.worm_frame()
        self.worm = mech.Worm(self.drive, 30 * mm)
        self.wheel = mech.WormWheel(self.drive, 8 * mm)
        self.pinion = mech.SpurGear(PINION, 8 * mm)
        self.rack = mech.Rack(PINION, self.rack_length, 10 * mm)
        self.carriage = Carriage()
        joint(self.rack.back, self.carriage.mount, offset=(10 * mm, 0 * mm, 0 * mm))
        train = self.train()
        poses = train.poses(train.input_at(self.rack, self.travel - self.rack_length / 2))
        self.worm.on(self.worm_axis, turn=poses[self.worm].turn)
        self.wheel.at(poses[self.wheel])
        self.pinion.at(poses[self.pinion])
        rack = poses[self.rack]
        self.rack.at(rack)
        self.stop = Stop().at(rack.u + 70 * mm + self.gap + 5 * mm, rack.v - 8.5 * mm - 6 * mm, rack.n)

    def train(self):
        return mech.Train([(self.drive, self.worm, self.wheel), (RACK, self.pinion, self.rack, -90 * deg)],
                          same_shaft=[(self.wheel, self.pinion, 6 * mm)],
                          carried=[(self.carriage, self.rack)] if self.carry else [])

    def checks(self):
        t = self.train()
        yield mech.turns_ok(self, t, over=t.input_for(self.rack, self.stroke), steps=4,
                         also=[(self.carriage, self.stop)])


class Loose(Carried):
    """The carriage not carried: its train names no carried part."""

    carry = False

    def checks(self):
        return iter(())


def _stroke(**kw):
    result = build(Carried(**kw))
    return next(c for c in result.checks if c.name.startswith("turns("))


def test_a_carried_part_moves_with_its_member():
    """The carriage, jointed to the rack's back and carried, runs into a stop 5mm past it within a 10mm stroke, and
    clears it within 3mm: it moves with the rack, not standing where it was placed."""
    hit = _stroke()
    assert hit.status == "fail" and hit.code == "gear-interference", hit.message
    assert "carried.carriage and carried.stop touch or overlap" in hit.message
    clear = _stroke(stroke=3 * mm)
    assert clear.status == "pass", clear.message


def test_also_refuses_a_pair_of_still_parts_naming_carried():
    s = build(Loose()).built.part
    with pytest.raises(Exception) as exc:
        mech.turns_ok(s, s.train(), also=[(s.carriage, s.stop)])
    assert getattr(exc.value, "code", None) == "bad-check-args"
    assert "neither carriage nor stop moves with the train" in exc.value.message
    assert "carried=[(self.carriage, self.rack)]" in exc.value.message


def test_a_train_refuses_what_it_cannot_carry():
    s = build(Carried()).built.part
    links = [(DRIVE, s.worm, s.wheel), (RACK, s.pinion, s.rack, -90 * deg)]
    shafts = [(s.wheel, s.pinion, 6 * mm)]
    for carried, words in (([(s.carriage, s.stop)], "stop is not a member of the train"),
                           ([(s.pinion, s.rack)], "pinion is a member of the train already"),
                           ([(s.carriage, s.rack), (s.carriage, s.wheel)], "give it one carrier"),
                           ([s.carriage], "a carried item is (part, member)"),
                           (s.carriage, "a list of (part, member)")):
        with pytest.raises(GearError) as exc:
            mech.Train(links, same_shaft=shafts, carried=carried)
        assert words in exc.value.message, exc.value.message


def test_a_racks_own_checks_are_at_the_line_that_made_it(built_slide):
    result = built_slide
    lines = [c for c in result.checks if c.name.startswith("rack m1.5mm")]
    assert lines and all(c.source.endswith("test_train.py:" + str(_RACK_LINE)) for c in lines), \
        [c.source for c in lines]


_RACK_LINE = next(i for i, line in enumerate(open(__file__, encoding="utf-8"), 1)
                  if "self.rack = mech.Rack(PINION, self.rack_length, 10 * mm)" in line)


# --- G2a final review I1: a pair's members the wrong way round are refused at the line, naming the order ---------


def test_turns_and_meshes_refuse_a_rack_given_first(slide):
    s = slide
    for call, words in ((lambda: mech.turns_ok(s.rack, s.pinion, RACK), "mech.turns_ok(self.pinion, self.rack, mesh)"),
                        (lambda: mech.meshes_ok(s.rack, s.pinion, RACK), "mech.meshes_ok(self.pinion, self.rack, mesh)")):
        with pytest.raises(Exception) as exc:
            call()
        assert getattr(exc.value, "code", None) == "bad-check-args", exc.value
        assert "a rack pair is Mesh(pinion, rack): the pinion first" in exc.value.message and words in \
            exc.value.message, exc.value.message
        assert exc.value.source.endswith(f"test_train.py:{call.__code__.co_firstlineno}"), exc.value.source


def test_turns_and_meshes_refuse_a_wheel_given_before_its_worm(slide):
    s = slide
    for call, words in ((lambda: mech.turns_ok(s.wheel, s.worm, DRIVE), "mech.turns_ok(self.worm, self.wheel, mesh)"),
                        (lambda: mech.meshes_ok(s.wheel, s.worm, DRIVE), "mech.meshes_ok(self.worm, self.wheel, mesh)"),
                        (lambda: mech.turns_ok(s.pinion, s.worm, DRIVE), "the worm first")):
        with pytest.raises(Exception) as exc:
            call()
        assert getattr(exc.value, "code", None) == "bad-check-args", exc.value
        assert "the worm first" in exc.value.message and words in exc.value.message, exc.value.message


def test_turns_refuses_a_gear_pair_given_the_wrong_way_round(spur):
    with pytest.raises(Exception) as exc:
        mech.turns_ok(spur.b, spur.a, SPUR)
    assert getattr(exc.value, "code", None) == "bad-check-args"
    assert "its a (" in exc.value.message and "mech.turns_ok(self.a, self.b, mesh)" in exc.value.message
    assert mech.turns_ok(spur.a, spur.b, SPUR).pairs == ((spur.a, spur.b),)  # the right way round still declares


def test_a_train_refuses_a_link_the_wrong_way_round(slide):
    s = slide
    for links, words in (([(DRIVE, s.worm, s.wheel), (RACK, s.rack, s.pinion, -90 * deg)],
                          "the pinion first, (rack, self.pinion, self.rack, at)"),
                         ([(DRIVE, s.wheel, s.worm)], "the worm first, (drive, self.worm, self.wheel)")):
        with pytest.raises(GearError) as exc:
            mech.Train(links, same_shaft=[(s.wheel, s.pinion, 6 * mm)])
        assert words in exc.value.message, exc.value.message


# --- G2a final fixes P6: a pair whose moved boxes never come near is not measured (the after-probe's stuck point 15)


class FarStop(Carried):
    """The carried slide, its carriage swept to 0.5mm from the stop, and a second stop 200mm past the first: the
    carriage never comes within 1mm of it."""

    stroke: Length = 3 * mm
    gap: Length = 3.5 * mm

    def build(self):
        super().build()
        rack = self.train().poses(self.train().input_at(self.rack, self.travel - self.rack_length / 2))[self.rack]
        self.far = Stop().at(rack.u + 270 * mm, rack.v - 14.5 * mm, rack.n)

    def checks(self):
        t = self.train()
        yield mech.turns_ok(self, t, over=t.input_for(self.rack, self.stroke), steps=4,
                         also=[(self.carriage, self.stop), (self.carriage, self.far)])


def test_turns_skips_a_pair_whose_boxes_never_come_near_and_says_so():
    result = build(FarStop())
    check = next(c for c in result.checks if c.name.startswith("turns("))
    assert check.status == "pass", check.message
    assert check.message.endswith("; 1 of 4 pairs skipped, their moved boxes more than 1mm apart at every step"), \
        check.message
    node = result.built
    skipped: list = []
    sweep = next(d for d in node.part.checks() if isinstance(d, RigidSweep))
    samples = sweep_samples(node, sweep, skipped, prune=True)
    assert skipped == [("far_stop.carriage", "far_stop.far")]
    assert {(s.a, s.b) for s in samples} == {("far_stop.worm", "far_stop.wheel"), ("far_stop.pinion", "far_stop.rack"),
                                              ("far_stop.carriage", "far_stop.stop")}  # the near stop is measured
    assert len(sweep_samples(node, sweep)) == 5 * 4  # unpruned, every sample of every pair is read


# --- G2a final fixes P3: a touch the sweep reads is confirmed by a second, independent reading before it fails -----


def _glitch(monkeypatch, calls_wrong=3, by_classifier=True):
    """The sweep's distance of the carriage and the near stop reads 0 (touching) at its first sample and the two
    shifts of its slack (`calls_wrong` readings), as OpenCascade's did for the after-probe's screw and base
    (OCCT-045): by the containment classifier (`held`), or, `by_classifier=False`, as the faces' own distance;
    every other reading is the kernel's own."""
    from aicad.kernel import measure

    real, calls = measure._Unit.distance, []

    def distance(self, other, mine=None, theirs=None, axis=None, held=None):
        value, pairs = real(self, other, mine, theirs, axis, held)
        if (self.built.part.name, other.built.part.name) == ("carriage", "stop"):
            calls.append(value)
            if len(calls) <= calls_wrong:
                if by_classifier and held is not None:
                    held.append(True)
                return 0.0, pairs
        return value, pairs

    monkeypatch.setattr(measure._Unit, "distance", distance)


def test_a_touch_the_whole_solids_refute_is_taken_as_apart_and_said(monkeypatch):
    _glitch(monkeypatch)
    check = next(c for c in build(FarStop()).checks if c.name.startswith("turns("))
    assert check.status == "pass", check.message
    assert ("the sweep read far_stop.carriage and far_stop.stop touching, but the whole solids measure "
            in check.message and "OpenCascade's error in the first reading (OCCT-045), taken as apart"
            in check.message), check.message


def test_a_touch_no_second_reading_can_refute_still_fails(monkeypatch):
    from aicad.kernel import measure

    _glitch(monkeypatch)
    monkeypatch.setattr(measure.sweep, "_second_reading", lambda *args: None)  # OCCT cannot say: the first reading stands
    check = next(c for c in build(FarStop()).checks if c.name.startswith("turns("))
    assert check.status == "fail" and check.code == "gear-interference", check.message
    assert "far_stop.carriage and far_stop.stop touch or overlap" in check.message


def test_a_touch_the_faces_distance_found_is_not_read_again(monkeypatch):
    """Re-review RR-m1: only the classifier's touch (OCCT-045's path) is confirmed; the faces' own stands."""
    from aicad.kernel import measure

    _glitch(monkeypatch, by_classifier=False)
    second = []
    real = measure._second_reading
    monkeypatch.setattr(measure.sweep, "_second_reading", lambda *args: second.append(1) or real(*args))
    check = next(c for c in build(FarStop()).checks if c.name.startswith("turns("))
    assert check.status == "fail" and check.code == "gear-interference", check.message
    assert not second


class Block(Part):
    def build(self):
        from aicad import Box

        self.body = Box(4 * mm, 4 * mm, 4 * mm)


class Handled(Spur):
    """The spur pair, a handle carried on gear a, and a still flange the handle runs into (the orrery probe's handle
    touching a flange)."""

    def build(self):
        super().build()
        self.handle = Block().at(0 * mm, 0 * mm, 7 * mm)
        self.flange = Block().at(0 * mm, 2 * mm, 9 * mm)

    def checks(self):
        train = mech.Train([(SPUR, self.a, self.b)], carried=[(self.handle, self.a)])
        yield mech.turns_ok(self, train, also=[(self.handle, self.flange)], name="turns")


def test_a_handle_touching_a_still_part_is_not_told_to_place_the_train():
    """The orrery probe: a handle touching a flange failed with "the train binds as it turns: place every member at
    train.poses(input)[member]", advice for a train member, not a handle. Neither is a member here: a plain message."""
    [c] = [c for c in build(Handled()).checks if c.name == "turns"]
    assert c.status == "fail" and "handle and " in c.message and "flange touch or overlap" in c.message, c.message
    assert "binds" not in c.message and "train.poses" not in c.message, c.message
    assert "move one clear of the other" in c.message[:200], c.message


def test_two_members_touching_still_get_the_trains_advice():
    """The train's own pair, misphased: the binding advice is for them."""

    class Misphased(Spur):
        def checks(self):
            yield mech.turns_ok(self, mech.Train([(SPUR, self.a, self.b)]), name="turns")

    [c] = [c for c in build(Misphased(misphase=6 * deg)).checks if c.name == "turns"]
    assert c.status == "fail" and "the train binds as it turns" in c.message, c.message

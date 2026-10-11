"""belt_ok, drives, sag and lifts through exports (A1 spec §4): each measured in the sub-assembly holding the motion
(its axes, its supports), turned 90deg in a holder, reads as it does when the sub-assembly checks itself, and is
reported at the holder."""
import pytest

from aicad import Assembly, N, build, deg, g, kg, mm
from aicad.kits import mech
from tests.mech.test_belt_motion import Axis as BeltAxis
from tests.mech.test_sizing import Lift, RailedAxis, Rail

ACCEL = RailedAxis.accel


class Exported(RailedAxis):
    """The railed axis exporting its motor, belt and drive train; its own drives check kept."""

    def build(self):
        super().build()
        self.drive = self.train()
        for name in ("motor", "belt", "drive"):
            self.port(name, getattr(self, name))


class Holder(Assembly):
    def build(self):
        self.axis = Exported().at(0 * mm, 0 * mm, 0 * mm, turn=90 * deg)

    def checks(self):
        yield mech.drives(self.axis.motor, self.axis.drive, accel=ACCEL, speed=RailedAxis.speed, friction=1.2 * N)


def test_drives_through_an_exported_train_reads_as_the_axis_itself():
    checks = build(Holder()).checks
    [mine] = [c for c in checks if c.path == "holder" and c.name.startswith("drives")]
    [theirs] = [c for c in checks if c.path == "holder.axis" and c.name.startswith("drives")]
    assert mine.status == theirs.status == "pass", (mine.message, theirs.message)
    assert mine.name == "drives(axis.motor)" and mine.message == theirs.message
    assert mine.measured.value == pytest.approx(theirs.measured.value, rel=1e-12)


class ExportedRail(Rail):
    def build(self):
        super().build()
        self.port("rod", self.rod)


class ExportedLift(Lift):
    def build(self):
        super().build()
        self.port("servo", self.servo)


def test_sag_through_an_exported_rod_reads_its_span_from_the_rails_blocks():
    class Rails(Assembly):
        def build(self):
            self.rail = ExportedRail().at(0 * mm, 0 * mm, 50 * mm, turn=90 * deg)

        def checks(self):
            yield mech.sag(self.rail.rod, 1.0197 * kg, share=2, name="mine")

    checks = build(Rails()).checks
    [mine] = [c for c in checks if c.name == "mine"]
    [theirs] = [c for c in checks if c.name == "from its supports"]
    assert mine.path == "rails" and mine.message == theirs.message, mine.message
    assert next(i.value for i in mine.inputs if i.name == "span").value == pytest.approx(380.0, abs=0.01)


def test_lifts_through_an_exported_servo():
    class Carried(Assembly):
        def build(self):
            self.lift = ExportedLift()

        def checks(self):
            yield mech.lifts(self.lift.servo, 30 * g, arm=12 * mm, name="mine")

    checks = build(Carried()).checks
    [mine] = [c for c in checks if c.name == "mine"]
    [theirs] = [c for c in checks if c.path == "carried.lift" and c.name.startswith("lifts")]
    assert mine.status == theirs.status and mine.message == theirs.message, mine.message


def test_belt_ok_through_an_exported_belt_and_travel_reads_each_rule_as_the_axis_does():
    class Own(BeltAxis):
        def checks(self):
            yield from mech.belt_ok(self.belt, slide=self.slide())

    class Exporting(BeltAxis):
        def build(self):
            super().build()
            self.port("travel", self.slide())
            self.port("belt", self.belt)

    class Holder2(Assembly):
        def build(self):
            self.axis = Exporting().at(50 * mm, 20 * mm, 0 * mm, turn=90 * deg)

        def checks(self):
            yield from mech.belt_ok(self.axis.belt, slide=self.axis.travel)

    own = {c.name.split(": ")[1]: c for c in build(Own()).checks if c.name.startswith("belt_ok")}
    mine = {c.name.split(": ")[1]: c for c in build(Holder2()).checks if c.path == "holder2"}
    assert sorted(own) == sorted(mine) and len(mine) == 11
    for rule, c in mine.items():
        assert c.name == f"belt_ok(axis.belt): {rule}"
        assert (c.status, c.warns, str(c.measured)) == (own[rule].status, own[rule].warns, str(own[rule].measured)), \
            (rule, c.message, own[rule].message)


def test_lifts_through_an_exported_follower_moves_its_swing_to_the_low_end():
    """Task 4's carry-over: lifts' servo-preload probe moves the swing to its lowest, keyed by path. A pen lift built
    with its horn at 20deg, its range 0 to 30deg: at 0deg the collar sits clear on its stop, so no warning; were the
    horn's move missed, the collar would rest on the horn as built. Its servo and follower exported and the unit
    turned 90deg in a carriage, the carriage's check reads as the unit's own."""
    from aicad.parts import Servo, ServoHorn
    from tests.mech.test_swing import Collar, PenLift

    class Raised(PenLift):
        def build(self):
            self.servo = Servo("SG90").at(0 * mm, 0 * mm, 0 * mm, axis="+x")
            self.horn = ServoHorn("SG90", "single").at(30.3 * mm, 0 * mm, 0 * mm, axis="+x", turn=20 * deg)
            self.collar = Collar()
            self.pen = mech.Follower(self.collar, along="+z", rides_on=self.lift())
            self.port("servo", self.servo)
            self.port("pen", self.pen)

        def lift(self):
            return mech.Swing(self.horn, about=self.servo.shaft, range=(0 * deg, 30 * deg), at=20 * deg,
                              rides=[self.servo])

        def checks(self):
            yield mech.lifts(self.servo, self.pen)

    class Carriage(Assembly):
        def build(self):
            self.unit = Raised().at(10 * mm, 0 * mm, 5 * mm, turn=90 * deg)

        def checks(self):
            yield mech.lifts(self.unit.servo, self.unit.pen, name="mine")

    checks = build(Carriage()).checks
    [mine] = [c for c in checks if c.name == "mine"]
    [theirs] = [c for c in checks if c.path == "carriage.unit" and c.name.startswith("lifts")]
    assert (theirs.status, theirs.warns) == ("pass", None) and "rests on" not in theirs.message, theirs.message
    assert mine.path == "carriage" and (mine.status, mine.warns, mine.message) == \
        (theirs.status, theirs.warns, theirs.message), mine.message

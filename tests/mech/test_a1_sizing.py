"""belt_ok, drives, sag and lifts through exports (A1 spec §4): each measured in the sub-assembly holding the motion
(its axes, its supports), turned 90deg in a holder, reads as it does when the sub-assembly checks itself, and is
reported at the holder."""
import pytest

from aicad import Assembly, N, build, deg, g, kg, mm
from aicad.kits import mech
from aicad.kits.mech import Idler, LinearBearing, Nema, Pulley, Rod, Servo, ServoHorn
from tests.mech.test_belt_motion import Axis as BeltAxis
from tests.mech.test_sizing import R, Axis, Gantry, Lift, RailedAxis, Rail
from tests.mech.test_swing import Collar, PenLift

ACCEL = RailedAxis.accel


class ExportingAxis(RailedAxis):
    """The railed axis exporting its motor, belt and drive train; its own drives check kept."""

    def build(self):
        super().build()
        self.drive = self.train()
        for name in ("motor", "belt", "drive"):
            self.port(name, getattr(self, name))


class Holder(Assembly):
    def build(self):
        self.axis = ExportingAxis().at(0 * mm, 0 * mm, 0 * mm, turn=90 * deg)

    def checks(self):
        yield mech.drives_ok(self.axis.motor, self.axis.drive, accel=ACCEL, speed=RailedAxis.speed, friction=1.2 * N)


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
            yield mech.sag_ok(self.rail.rod, 1.0197 * kg, share=2, name="mine")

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
            yield mech.lifts_ok(self.lift.servo, 30 * g, arm=12 * mm, name="mine")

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


class Raised(PenLift):
    """`test_swing`'s pen lift with its horn built at 20deg, its range 0 to 30deg: at 0deg the collar sits clear on
    its stop, so no warning; were the horn's move to 0deg missed, the collar would rest on the horn as built. Its
    servo and follower exported."""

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
        yield mech.lifts_ok(self.servo, self.pen)


def test_lifts_through_an_exported_follower_moves_its_swing_to_the_low_end():
    """Task 4's carry-over: lifts' servo-preload probe moves the swing to its lowest, keyed by path. `Raised` turned
    90deg in a carriage: the carriage's check reads as the unit's own."""

    class Carriage(Assembly):
        def build(self):
            self.unit = Raised().at(10 * mm, 0 * mm, 5 * mm, turn=90 * deg)

        def checks(self):
            yield mech.lifts_ok(self.unit.servo, self.unit.pen, name="mine")

    checks = build(Carriage()).checks
    [mine] = [c for c in checks if c.name == "mine"]
    [theirs] = [c for c in checks if c.path == "carriage.unit" and c.name.startswith("lifts")]
    assert (theirs.status, theirs.warns) == ("pass", None) and "rests on" not in theirs.message, theirs.message
    assert mine.path == "carriage" and (mine.status, mine.warns, mine.message) == \
        (theirs.status, theirs.warns, theirs.message), mine.message


# Task 5 fix: measured in the assembly holding the motion. A motor, servo or rod exported from deeper is reached from
# there through its export; a motion deeper than the named part is measured in the assembly holding both.


class Mount(Assembly):
    """A motor mount exporting its NEMA 17."""

    def build(self):
        self.motor = Nema(17, 40 * mm)
        self.port("motor", self.motor)


def _band(a):
    """`test_sizing.Axis`'s pulley, idler, gantry and belt, its motor left to the caller."""
    a.pulley = Pulley(20)
    a.idler = Idler(20).at(300 * mm, 0 * mm, 5.75 * mm)
    a.gantry = type("G", (Gantry,), {"depth": a.gantry_depth})()
    a.belt = mech.Belt([(a.pulley, "ccw"), (a.idler, "ccw")], ends=(a.gantry.clamp_a, a.gantry.clamp_b))


def _rails(a):
    """`test_sizing.RailedAxis`'s two rods and four LM8UU."""
    from aicad import Pose

    y0 = R * mm + 30 * mm
    a.rods = Rod(8 * mm, length=400 * mm).at_each([Pose(-50 * mm, y0 + dy, 30 * mm) for dy in (-20 * mm, 20 * mm)])
    a.bushes = LinearBearing("LM8UU").at_each([Pose(x, y0 + dy, 30 * mm) for x in (110 * mm, 166 * mm)
                                               for dy in (-20 * mm, 20 * mm)])


def _drives(result, path):
    return next(c for c in result.checks if c.path == path and c.name.startswith("drives"))


def test_drives_of_a_motor_exported_from_its_mount_is_measured_in_the_axis():
    """The motor in its own mount, where `test_sizing.Axis` places it: the axis' drives reads as with its own motor."""

    class Mounted(Axis):
        def build(self):
            self.mount = Mount().at(0 * mm, 0 * mm, -10 * mm, axis="-z")
            _band(self)

        def checks(self):
            yield mech.drives_ok(self.mount.motor, self.train(), accel=self.accel, speed=self.speed,
                              friction=self.friction)

    mine, theirs = _drives(build(Mounted()), "mounted"), _drives(build(Axis()), "axis")
    assert mine.status == theirs.status == "pass", mine.message
    assert mine.name == "drives(mount.motor)" and mine.message == theirs.message, mine.message


def test_drives_of_a_holders_motor_through_an_exported_train_is_measured_in_the_holder():
    """The motor the holder's own, the railed axis (turned 90deg) exporting its train: the gantry and its bushings
    move below the holder, in the axis' axes; it reads as the axis with its own motor."""

    class Belted(RailedAxis):
        def build(self):
            _band(self)
            _rails(self)
            self.drive = self.train()
            self.port("drive", self.drive)

        def checks(self):
            return ()

    class Driven(Assembly):
        def build(self):
            self.motor = Nema(17, 40 * mm).at(0 * mm, 0 * mm, -10 * mm, axis="-z")
            self.axis = Belted().at(0 * mm, 0 * mm, 0 * mm, turn=90 * deg)

        def checks(self):
            yield mech.drives_ok(self.motor, self.axis.drive, accel=ACCEL, speed=RailedAxis.speed, friction=1.2 * N)

    mine, theirs = _drives(build(Driven()), "driven"), _drives(build(RailedAxis()), "railed_axis")
    assert mine.status == theirs.status == "pass", mine.message
    assert "racking" in mine.message and mine.message == theirs.message, mine.message


class ServoMount(Assembly):
    """A servo mount exporting its SG90."""

    def build(self):
        self.servo = Servo("SG90")
        self.port("servo", self.servo)


def test_lifts_of_a_servo_exported_from_its_mount_is_measured_with_its_swing():
    """`Raised` with its servo in a mount: its swing and follower are the unit's, so lifts is measured there and
    reads as `Raised`'s (both built as `unit`)."""

    class Mounted(Raised):
        def build(self):
            self.mount = ServoMount().at(0 * mm, 0 * mm, 0 * mm, axis="+x")
            self.horn = ServoHorn("SG90", "single").at(30.3 * mm, 0 * mm, 0 * mm, axis="+x", turn=20 * deg)
            self.collar = Collar()
            self.pen = mech.Follower(self.collar, along="+z", rides_on=mech.Swing(
                self.horn, about=self.mount.servo.shaft, range=(0 * deg, 30 * deg), at=20 * deg, rides=[self.mount]))

        def checks(self):
            yield mech.lifts_ok(self.mount.servo, self.pen)

    [mine] = [c for c in build(type("Unit", (Mounted,), {})()).checks if c.name.startswith("lifts")]
    [theirs] = [c for c in build(type("Unit", (Raised,), {})()).checks if c.name.startswith("lifts")]
    assert (mine.status, mine.warns) == ("pass", None) and mine.name == "lifts(mount.servo)", mine.message
    assert mine.message == theirs.message, mine.message


def test_lifts_of_a_holders_servo_moves_the_swing_below_it_by_path():
    """The servo the carriage's own, the horn, its swing (about the horn's hub) and the pen a head's: lifts is
    measured in the carriage, the horn's move keyed `head.horn`. At the swing's lowest (the hub's -20deg: the arm
    raised 20deg) the collar rests on the horn, as `test_swing`'s held horn; were that move missed, the horn would
    stay flat as built and the collar clear."""

    class Head(Assembly):
        def build(self):
            self.horn = ServoHorn("SG90", "single").at(30.3 * mm, 0 * mm, 0 * mm, axis="+x")
            self.collar = Collar()
            swing = mech.Swing(self.horn, about=self.horn.hub, range=(-20 * deg, 0 * deg), at=0 * deg)
            self.pen = mech.Follower(self.collar, along="+z", rides_on=swing)
            self.port("pen", self.pen)

    class Carriage(Assembly):
        def build(self):
            self.servo = Servo("SG90").at(0 * mm, 0 * mm, 0 * mm, axis="+x")
            self.head = Head()

        def checks(self):
            yield mech.lifts_ok(self.servo, self.head.pen)

    [c] = [c for c in build(Carriage()).checks if c.name.startswith("lifts")]
    assert c.path == "carriage" and (c.status, c.warns) == ("pass", "servo-preload"), c.message
    assert "carriage.head.collar rests on carriage.head.horn" in c.message, c.message


def test_sag_of_a_rail_units_rod_under_the_holders_slide_reads_the_rails_blocks():
    """The rod in a rail unit (turned 90deg), the load the holder's slide: measured in the holder, its span still
    from the rail's own blocks; it reads as the same load given as the slide's part."""

    class Bed(Assembly):
        def build(self):
            self.rail = ExportedRail().at(0 * mm, 0 * mm, 50 * mm, turn=90 * deg)
            self.car = Gantry()
            self.travel = mech.Slide(self.car, along="+y", range=(0 * mm, 100 * mm))

        def checks(self):
            yield mech.sag_ok(self.rail.rod, self.travel, share=2, name="slide")
            yield mech.sag_ok(self.rail.rod, [self.car], share=2, name="parts")

    checks = {c.name: c for c in build(Bed()).checks if c.name in ("slide", "parts")}
    mine, theirs = checks["slide"], checks["parts"]
    assert mine.path == "bed" and mine.message == theirs.message, mine.message
    inputs = {i.name: i for i in mine.inputs}
    assert inputs["span"].value.value == pytest.approx(380.0, abs=0.01) and inputs["load"].source == "bed.car"


# A1 batch fixes: a raw unexported motion refused (T5); a list of part ports as a load; a carriage deeper than the
# belt; a drives' belt and pulley outside the motor's and slide's assembly.


class Closed(RailedAxis):
    """The railed axis exporting its motor only: its train is made by its method, its travel kept but not exported."""

    def build(self):
        super().build()
        self.travel = mech.Slide(self.gantry, along="+x", range=(0 * mm, 100 * mm))
        self.port("motor", self.motor)


def _fails(holder_checks):
    class H(Assembly):
        def build(self):
            self.axis = Closed()

        checks = holder_checks

    [c] = [c for c in build(H()).checks if c.path == "h"]
    assert c.status == "fail" and c.code == "encapsulation", c.message
    assert c.message.endswith("(aicad help addressing)"), c.message
    return c.message


def test_a_raw_train_of_a_sub_assembly_is_refused():
    def checks(self):
        yield mech.drives_ok(self.axis.motor, self.axis.train(), accel=ACCEL, speed=RailedAxis.speed, friction=1.2 * N)

    message = _fails(checks)
    assert "made inside h.axis" in message and 'self.port("drive", self.drive)), forwarded' in message, message
    assert "then name it self.axis.drive" in message, message


def test_an_unexported_slide_named_in_sag_is_refused_naming_its_export():
    def checks(self):
        yield mech.sag_ok(self.axis.rods[0], self.axis.travel, share=2)

    message = _fails(checks)
    assert 'add self.port("travel", self.travel) in Closed.build(), and name it self.axis.travel' in message, message


def test_an_unexported_follower_named_in_lifts_is_refused():
    class Quiet(Raised):
        def build(self):
            super().build()
            del self._ports["pen"]

    class Carriage(Assembly):
        def build(self):
            self.unit = Quiet()

        def checks(self):
            yield mech.lifts_ok(self.unit.servo, self.unit.pen)

    [c] = [c for c in build(Carriage()).checks if c.path == "carriage"]
    assert c.status == "fail" and c.code == "encapsulation", c.message
    assert 'add self.port("follower", self.pen) in Quiet.build(), and name it self.unit.follower' in c.message, \
        c.message


def test_sag_under_a_list_of_part_ports_reads_as_the_parts():
    class Cart(Assembly):
        def build(self):
            self.car = Gantry()
            self.port("cart", self.car)

    class Bed(Assembly):
        def build(self):
            self.rail = ExportedRail().at(0 * mm, 0 * mm, 50 * mm, turn=90 * deg)
            self.unit = Cart()

        def checks(self):
            yield mech.sag_ok(self.rail.rod, [self.unit.cart], share=2, name="ports")
            yield mech.sag_ok(self.rail.rod, [self.unit.car], share=2, name="parts")

    checks = {c.name: c for c in build(Bed()).checks if c.name in ("ports", "parts")}
    assert checks["ports"].status == checks["parts"].status, checks["ports"].message
    assert checks["ports"].message == checks["parts"].message, checks["ports"].message


def test_belt_ok_with_the_carriage_deeper_than_the_belt_reads_as_the_axis():
    """The belt and its pulleys the holder's, the carriage and its slide a cart's (exported): each rule reads as
    G2b's belt axis does."""
    from tests.mech.test_belt_motion import Carriage as BeltCarriage

    class Own(BeltAxis):
        def checks(self):
            yield from mech.belt_ok(self.belt, slide=self.slide())

    class Cart(Assembly):
        def build(self):
            self.car = BeltCarriage()
            self.travel = mech.Slide(self.car, along="+x", range=(0 * mm, 100 * mm))
            self.port("car", self.car)
            self.port("travel", self.travel)

    class Holder(Assembly):
        def build(self):
            self.pulley = Pulley(20)
            self.idler = Idler(20).at(300 * mm, 0 * mm, 5.75 * mm)
            self.cart = Cart()
            self.belt = mech.Belt([(self.pulley, "ccw"), (self.idler, "ccw")],
                                  ends=(self.cart.car.clamp_a, self.cart.car.clamp_b))

        def checks(self):
            yield from mech.belt_ok(self.belt, slide=self.cart.travel)

    own = {c.name.split(": ")[1]: c for c in build(Own()).checks if c.name.startswith("belt_ok")}
    mine = {c.name.split(": ")[1]: c for c in build(Holder()).checks if c.path == "holder"}
    assert sorted(own) == sorted(mine) and len(mine) == 11
    for rule, c in mine.items():
        assert (c.status, c.warns, str(c.measured)) == (own[rule].status, own[rule].warns, str(own[rule].measured)), \
            (rule, c.message, own[rule].message)


def test_drives_with_its_belt_outside_the_motors_and_slides_unit_is_measured_where_the_belt_is():
    """The motor, gantry and slide a unit's (exported), the pulley, idler and belt the holder's, as `test_sizing.Axis`
    lays them out: drives via the belt reads as the axis' own via its belt."""

    class Via(Axis):
        def checks(self):
            slide = mech.Slide(self.gantry, along="+x", range=(0 * mm, 100 * mm))
            yield mech.drives_ok(self.motor, slide, via=self.belt, accel=self.accel, speed=self.speed,
                              friction=self.friction)

    class Unit(Assembly):
        def build(self):
            self.motor = Nema(17, 40 * mm).at(0 * mm, 0 * mm, -10 * mm, axis="-z")
            self.gantry = Gantry()
            self.travel = mech.Slide(self.gantry, along="+x", range=(0 * mm, 100 * mm))
            for name in ("motor", "gantry", "travel"):
                self.port(name, getattr(self, name))

    class Holder(Assembly):
        def build(self):
            self.unit = Unit()
            self.pulley = Pulley(20)
            self.idler = Idler(20).at(300 * mm, 0 * mm, 5.75 * mm)
            self.belt = mech.Belt([(self.pulley, "ccw"), (self.idler, "ccw")],
                                  ends=(self.unit.gantry.clamp_a, self.unit.gantry.clamp_b))

        def checks(self):
            yield mech.drives_ok(self.unit.motor, self.unit.travel, via=self.belt, accel=Axis.accel, speed=Axis.speed,
                              friction=Axis.friction)

    mine, theirs = _drives(build(Holder()), "holder"), _drives(build(Via()), "via")
    assert mine.status == theirs.status == "pass", (mine.message, theirs.message)
    assert mine.message == theirs.message, mine.message

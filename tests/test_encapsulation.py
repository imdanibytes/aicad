"""Encapsulation through every check (A1 final review I1): a part or a motion a check names below a direct child is
refused unless exported, naming the port to add, by each route that read one without its export (a gear pair and a
planetary from a parent, turns' also=, reach at= a motion's position or a parent's Slide, drives via= a belt, sag and
lifts loaded with parts, a parent's Swing about a grandchild's port); each route's exported form still passes."""
from aicad import Assembly, Box, Moved, N, Part, Shift, build, deg, mm, reach
from aicad.access import any_of
from aicad.kits import mech
from aicad.kits.mech import Servo
from tests.mech.gears import Gear
from tests.mech.test_turns_through_exports import Bed, Hinge, Lid, Unit
from tests.mech.test_sizing import RailedAxis, Rail as SagRail
from tests.mech.test_turns import GB, TIGHT, Train as Planetary
from tests.reach.test_reach_positions_and_holes import Block, Roof


def _check(assembly, name):
    root = build(assembly)
    [c] = [c for c in root.checks if c.path == root.built.part.path and c.name == name]
    return c


def _refused(c, port: str, where: str):
    assert c.status == "fail" and c.code == "encapsulation", (c.status, c.code, c.message)
    assert f"{port} in {where}.build()" in c.message and "(aicad help addressing)" in c.message, c.message


def _passes(c):
    assert c.status == "pass", (c.code, c.message)


# --- a gear pair from a parent (master refused it: not a direct child) ------------------------------------------


class GearUnit(Assembly):
    def build(self):
        self.a = Gear(spec=TIGHT.a).at(0 * mm, 0 * mm)
        self.b = Gear(spec=TIGHT.b).at(TIGHT.pose_b())


class GearsOut(GearUnit):
    def build(self):
        super().build()
        self.port("a", self.a)
        self.port("b", self.b)


def _pair(unit):
    class Box_(Assembly):
        def build(self):
            self.g = unit().at(10 * mm, 0 * mm, 0 * mm, turn=30 * deg)

        def checks(self):
            yield mech.turns_ok(self.g.a, self.g.b, TIGHT, name="pair")

    return _check(Box_(), "pair")


def test_a_gear_pair_named_from_a_parent_is_refused_unless_exported():
    _refused(_pair(GearUnit), 'add self.port("a", self.a)', "GearUnit")
    _passes(_pair(GearsOut))


# --- a planetary from a parent ------------------------------------------------------------------------------------


class PlanetsOut(Planetary):
    def build(self):
        super().build()
        for name in ("sun", "planets", "ring"):
            self.port(name, getattr(self, name))


def _planetary(unit):
    class Box_(Assembly):
        def build(self):
            self.t = unit(crank=2 * deg)

        def checks(self):
            yield mech.turns_ok(self, GB, sun=self.t.sun, planets=self.t.planets, ring=self.t.ring, crank=2 * deg,
                             steps=2, name="planet")

    return _check(Box_(), "planet")


def test_a_planetary_named_from_a_parent_is_refused_unless_exported():
    _refused(_planetary(Planetary), 'add self.port("sun", self.sun)', "Train")
    _passes(_planetary(PlanetsOut))


# --- turns(..., also=): a pair's parts are named -------------------------------------------------------------------


class RailOut(Bed):
    def build(self):
        super().build()
        self.port("rail", self.rail)


def _also(bed):
    class Box_(Assembly):
        def build(self):
            self.x = Unit().at(0 * mm, 0 * mm, 40 * mm)
            self.y = bed().at(0 * mm, -60 * mm, 0 * mm, turn=90 * deg)

        def checks(self):
            yield mech.turns_ok(self, self.x.travel, also=[(self.x.car, self.y.rail)], name="also")

    return _check(Box_(), "also")


def test_an_also_pair_named_from_a_parent_is_refused_unless_exported():
    _refused(_also(Bed), 'add self.port("rail", self.rail)', "Unit")  # Bed builds in Unit.build()
    _passes(_also(RailOut))


# --- reach at=: the motion a position comes from is exported, as turns' is; a hand-made Moved's parts are named ----


class Hidden(Assembly):
    """A block under a sliding cover that only exports the block."""

    def build(self):
        self.block = Block()
        self.cover = Roof()
        self.lid = mech.Slide(self.cover, along="+x", range=(0 * mm, 60 * mm))
        self.port("block", self.block)


class LidOut(Hidden):
    def build(self):
        super().build()
        self.port("travel", self.lid)


def _reach(box, at):
    class Box_(Assembly):
        def build(self):
            self.box = box()

        def checks(self):
            yield reach(self.box.block.holes, at=at(self), name="r")

    return _check(Box_(), "r")


def test_reach_at_a_position_of_an_unexported_motion_is_refused():
    _refused(_reach(Hidden, lambda s: s.box.lid.to(60 * mm)), 'add self.port("travel", self.lid)', "Hidden")
    _refused(_reach(Hidden, lambda s: any_of([s.box.lid.to(0 * mm), s.box.lid.to(60 * mm)])),
             'add self.port("travel", self.lid)', "Hidden")
    c = _reach(Hidden, lambda s: s.box.lid.to(60 * mm))
    assert "box.cover is inside box, which does not export this motion" in c.message, c.message
    _passes(_reach(LidOut, lambda s: s.box.travel.to(60 * mm)))
    _passes(_reach(LidOut, lambda s: any_of([s.box.travel.to(0 * mm), s.box.travel.to(60 * mm)])))


def test_reach_at_a_parents_slide_on_an_unexported_part_is_refused_as_turns_refuses_it():
    def parents(s):
        return mech.Slide(s.box.cover, along="+x", range=(0 * mm, 60 * mm)).to(60 * mm)

    c = _reach(Hidden, parents)
    assert c.status == "fail" and c.code == "encapsulation", c.message
    assert 'self.port("travel", self.travel)' in c.message and "Hidden.build()" in c.message, c.message


def test_reach_at_a_hand_made_position_names_its_parts():
    def by_hand(s):
        return Moved("cover off", ((s.box.cover, Shift((60.0, 0.0, 0.0))),))

    _refused(_reach(Hidden, by_hand), 'add self.port("cover", self.cover)', "Hidden")


# --- drives via= a belt the axis does not export ----------------------------------------------------------------


class SomeExports(RailedAxis):
    def build(self):
        super().build()
        self.drive = self.train()
        self.port("motor", self.motor)
        self.port("travel", self.drive.slide(self.gantry))


class BeltOut(SomeExports):
    def build(self):
        super().build()
        self.port("belt", self.belt)


def _drives(axis):
    class Box_(Assembly):
        def build(self):
            self.axis = axis()

        def checks(self):
            yield mech.drives_ok(self.axis.motor, self.axis.travel, via=self.axis.belt, accel=RailedAxis.accel,
                              speed=RailedAxis.speed, friction=1.2 * N, name="via")

    return _check(Box_(), "via")


def test_drives_via_an_unexported_belt_is_refused():
    _refused(_drives(SomeExports), 'add self.port("belt", self.belt)', "SomeExports")
    _passes(_drives(BeltOut))


# --- sag and lifts loaded with parts ------------------------------------------------------------------------------


class RodOnly(SagRail):
    def build(self):
        super().build()
        self.port("rod", self.rod)


class RodAndBlock(RodOnly):
    def build(self):
        super().build()
        self.port("a", self.a)


def _sag(rail):
    class Box_(Assembly):
        def build(self):
            self.rail = rail()

        def checks(self):
            yield mech.sag_ok(self.rail.rod, [self.rail.a], share=2, name="sag-load")

    return _check(Box_(), "sag-load")


def test_sag_loaded_with_an_unexported_part_is_refused():
    _refused(_sag(RodOnly), 'add self.port("a", self.a)', "RodOnly")
    _passes(_sag(RodAndBlock))


class Payload(Part):
    material = "steel"
    process = "none"

    def build(self):
        self.body = Box(10 * mm, 10 * mm, 2 * mm).at(0 * mm, 40 * mm, 0 * mm)  # 1.57g of steel


class ServoOnly(Assembly):
    def build(self):
        self.servo = Servo("SG90")
        self.payload = Payload()
        self.port("servo", self.servo)


class ServoAndPayload(ServoOnly):
    def build(self):
        super().build()
        self.port("payload", self.payload)


def _lifts(unit):
    class Box_(Assembly):
        def build(self):
            self.unit = unit()

        def checks(self):
            yield mech.lifts_ok(self.unit.servo, [self.unit.payload], arm=12 * mm, name="lift")

    return _check(Box_(), "lift")


def test_lifts_loaded_with_an_unexported_part_is_refused():
    _refused(_lifts(ServoOnly), 'add self.port("payload", self.payload)', "ServoOnly")
    _passes(_lifts(ServoAndPayload))


# --- a swing of the parent's own about a grandchild's port (its axis read where the grandchild is) -----------------


class HingeBox(Assembly):
    def build(self):
        self.hinge = Hinge()


class HingeOut(HingeBox):
    def build(self):
        super().build()
        self.port("hinge", self.hinge)


def _swing(box, check):
    class Box_(Assembly):
        def build(self):
            self.box = box()
            self.block = Block()
            self.cover = Lid()  # its roof 10mm over the block's pilot, swung away about the hinge's axis
            self.lift = mech.Swing(self.cover, about=self.box.hinge.axis, range=(0 * deg, 90 * deg))

        def checks(self):
            yield check(self)

    return _check(Box_(), "s")


def test_a_parents_swing_about_an_unexported_parts_port_is_refused():
    def turns(s):
        return mech.turns_ok(s, s.lift, name="s")

    def reached(s):
        return reach(s.block.holes, at=s.lift.to(90 * deg), name="s")

    for check in (turns, reached):
        _refused(_swing(HingeBox, check), 'add self.port("hinge", self.hinge)', "HingeBox")
        _passes(_swing(HingeOut, check))


def test_a_forwarded_exports_advice_names_a_port_free_at_its_level():
    """Batch 10 (fuzz B13): the advice forwarded a hidden slide a level up as `travel`, which the wrapper already
    exported (its stroke): followed, it was duplicate-name, and `name it self.x.travel` was the other slide. The
    wrapper's free name is `inner_travel`; following the advice passes."""
    class Pad(Part):
        def build(self):
            self.body = Box(10 * mm, 10 * mm, 4 * mm)

    def rig(exported: bool):
        class Axis(Assembly):
            def build(self):
                self.rail = Pad()
                self.car = Pad().at(0 * mm, 0 * mm, 10 * mm)
                self.slide = mech.Slide(self.car, along="+x", range=(0 * mm, 20 * mm))
                self.hidden = mech.Slide(self.rail, along="+z", range=(0 * mm, 2 * mm))
                self.port("stroke", self.slide)
                if exported:
                    self.port("travel", self.hidden)

        class Wrap(Assembly):
            def build(self):
                self.inner = Axis()
                self.port("travel", self.inner.stroke)
                if exported:
                    self.port("inner_travel", self.inner.travel)

        class Rig(Assembly):
            def build(self):
                self.x = Wrap()

            def checks(self):
                yield mech.turns_ok(self, self.x.inner_travel if exported else self.x.inner.hidden, name="t")

        return Rig()

    c = _check(rig(False), "t")
    _refused(c, 'self.port("travel", self.hidden)', "Axis")
    _refused(c, 'self.port("inner_travel", self.inner.travel)', "Wrap")
    assert "name it self.x.inner_travel" in c.message, c.message
    _passes(_check(rig(True), "t"))

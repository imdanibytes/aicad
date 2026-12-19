"""M2c Task 6 fix round 1: a child's parameter passed where a joint or
`.on()` wants a port. Ports and parameters share one namespace (a port
named like a parameter is `duplicate-name`), so `self.tray.floor` in an
assembly is always the parameter; the message says so, by name."""
import pytest

from aicad import Assembly, Extrude, Length, Part, Sketch, joint, mm
from aicad.core.part import DuplicateNameError, ModelError


class Tray(Part):
    floor: Length = 3 * mm

    def build(self):
        self.body = Extrude(Sketch.rect(50 * mm, 50 * mm), self.floor)
        self.port("seat", self.body.end)


class Pot(Part):
    def build(self):
        self.body = Extrude(Sketch.circle(5 * mm), 10 * mm)
        self.port("foot", self.body.start)


NOTE = "tray.floor is a parameter of tray, not a face or port; ports and parameters share one namespace"


def test_a_port_named_like_a_parameter_is_refused():
    class Bad(Tray):
        def build(self):
            super().build()
            self.port("floor", self.body.end)

    with pytest.raises(DuplicateNameError, match="'floor' is already a parameter"):
        Bad().record()


def test_a_port_named_like_a_method_is_refused():
    """The orrery probe: a sub-assembly's `def relay(self)` and its `self.port("relay", ...)`: the parent's
    `self.arm.relay` read the method, and its check crashed with `AttributeError: 'function' object has no attribute
    'motion'`. Ports, parameters and methods share one namespace: the same `duplicate-name` as a parameter's."""

    class Arm(Tray):
        def relay(self):
            return self.body.end

        def build(self):
            super().build()
            self.port("relay", self.relay())

    with pytest.raises(DuplicateNameError) as info:
        Arm().record()
    message = info.value.message
    assert message.startswith("'relay' is already a method of Arm; ports and methods share one namespace"), message
    assert "make_relay" in message[:200], message


def test_a_joint_on_a_childs_parameter_names_it():
    class Set(Assembly):
        def build(self):
            self.tray = Tray()
            self.pot = Pot()
            joint(self.tray.floor, self.pot.foot)

    with pytest.raises(ModelError) as info:
        Set().record()
    assert info.value.code == "bad-joint"
    assert str(info.value).endswith("joint() takes ports or datums, got 3mm: " + NOTE)
    assert "Quantity(" not in str(info.value)


def test_an_on_of_a_childs_parameter_names_it_with_its_override():
    class Set(Assembly):
        def build(self):
            self.tray = Tray(floor=4 * mm)
            self.pot = Pot().on(self.tray.floor)

    with pytest.raises(ModelError) as info:
        Set().record()
    assert info.value.code == "bad-feature-args"
    assert str(info.value).endswith("got 4mm: " + NOTE)


def test_an_untraced_quantity_is_x():
    class Set(Assembly):
        def build(self):
            self.tray = Tray()
            self.pot = Pot()
            joint(5 * mm, self.pot.foot)

    with pytest.raises(ModelError) as info:
        Set().record()
    assert str(info.value).endswith("got 5mm (a length, not a face or port)")


def test_two_copies_of_a_part_name_both_parameters():
    class Set(Assembly):
        def build(self):
            self.a = Tray()
            self.b = Tray()
            self.pot = Pot()
            joint(self.b.floor, self.pot.foot)

    with pytest.raises(ModelError) as info:
        Set().record()
    assert ": a.floor or b.floor are parameters" in str(info.value)


THREE = 3 * mm


def test_params_sharing_a_default_constant_are_all_listed():
    class Pair(Part):
        thick: Length = THREE
        floor: Length = THREE

        def build(self):
            self.body = Extrude(Sketch.rect(50 * mm, 50 * mm), self.floor)

    class Set(Assembly):
        def build(self):
            self.pair = Pair()
            self.pot = Pot()
            joint(self.pair.floor, self.pot.foot)

    with pytest.raises(ModelError) as info:
        Set().record()
    msg = str(info.value)
    assert "pair.thick or pair.floor" in msg or "pair.floor or pair.thick" in msg

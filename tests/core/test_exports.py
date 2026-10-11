"""Exports (A1 spec §2, §9.1): a part port and a motion port, each re-exported a level at a time; what an export
stands for; the refusals, each naming the port to add."""
import pytest

from aicad import Assembly, Box, Part, build, joint, mm
from aicad.checks import check_part
from aicad.core.graph import EncapsulationError, ModelError
from aicad.core.part import DuplicateNameError, export_gap, export_hint, export_target, port_origin
from aicad.kits import mech
from aicad.profile import Profile


class Block(Part):
    def build(self):
        self.body = Box(10 * mm, 10 * mm, 10 * mm)
        self.port("top", self.body.top)


class Head(Assembly):
    """A pen on a lift, and a frame it does not export."""

    def build(self):
        self.pen = Block()
        self.frame = Block().at(0 * mm, 30 * mm, 0 * mm)
        self.lift = mech.Slide(self.pen, along="+z", range=(0 * mm, 5 * mm))
        self.port("pen", self.pen)
        self.port("lift", self.lift)


class Gantry(Assembly):
    """Re-exports its head's pen and lift a level up."""

    def build(self):
        self.head = Head().at(0 * mm, 0 * mm, 20 * mm)
        self.port("pen", self.head.pen)
        self.port("lift", self.head.lift)


class Machine(Assembly):
    def build(self):
        self.gantry = Gantry().at(100 * mm, 0 * mm, 0 * mm)


def _machine() -> Machine:
    return Machine().record()


def test_a_part_port_exports_a_child_under_its_own_name():
    head = Head().record()
    port = head.ports["pen"]
    assert port.kind == "part" and export_target(port) is head.pen
    assert head.pen is head.__dict__["pen"]  # self.head.pen is still the part itself


def test_a_part_port_re_exported_a_level_up_stands_for_the_part():
    m = _machine()
    pen = m.gantry.pen  # the gantry has no child "pen": its port
    assert pen.kind == "part" and pen.via is m.gantry.head.ports["pen"]
    assert export_target(pen) is m.gantry.head.pen and port_origin(pen) is m.gantry.head.ports["pen"]
    assert pen.top is m.gantry.head.pen.top  # what the part has, through its export
    assert check_part(pen, "x", None) is m.gantry.head.pen


def test_a_motion_port_re_exported_a_level_up_stands_for_the_motion():
    m = _machine()
    lift = m.gantry.ports["lift"]
    assert lift.kind == "motion" and export_target(lift) is m.gantry.head.lift
    moved = m.gantry.lift.to(2 * mm)  # the motion's own .to(), through its export
    assert moved.label == "pen at 2mm" and [u for u, _ in moved.moves] == [m.gantry.head.pen]


def test_an_unexported_grandchild_names_every_export_missing():
    m = _machine()
    missing = export_gap(m, m.gantry.head.frame)
    assert [(level.path, call) for level, call in missing] == [
        ("machine.gantry.head", 'self.port("frame", self.frame)'),
        ("machine.gantry", 'self.port("frame", self.head.frame)')]
    assert export_hint(missing) == ('add self.port("frame", self.frame) in Head.build(), and '
                                    'self.port("frame", self.head.frame) in Gantry.build()')
    assert export_gap(m, m.gantry.head.pen) == []  # exported all the way
    assert export_gap(m.gantry, m.gantry.head) == []  # a direct child


def test_re_exporting_an_unexported_part_is_refused_naming_the_port():
    class Leaky(Assembly):
        def build(self):
            self.head = Head()
            self.port("frame", self.head.frame)

    with pytest.raises(EncapsulationError) as err:
        Leaky().record()
    assert 'add self.port("frame", self.frame) in Head.build()' in err.value.message
    assert err.value.message.endswith("(aicad help addressing)")


def test_a_motion_port_of_another_assemblys_parts_is_refused():
    class Reaching(Assembly):
        def build(self):
            self.head = Head()
            self.slide = mech.Slide(self.head.frame, along="+x", range=(0 * mm, 5 * mm))
            self.port("slide", self.slide)

    with pytest.raises(ModelError) as err:
        Reaching().record()
    assert err.value.code == "bad-port" and "a motion of this assembly's own children" in err.value.message


def test_an_export_takes_no_face_hardware_or_load():
    class Loaded(Assembly):
        def build(self):
            self.pen = Block()
            self.port("pen", self.pen, load="down")

    with pytest.raises(ModelError) as err:
        Loaded().record()
    assert err.value.code == "bad-port" and "for the parent's checks only" in err.value.message


def test_a_part_port_shares_a_name_with_its_own_child_only():
    class Clash(Assembly):
        def build(self):
            self.pen = Block()
            self.other = Block()
            self.port("pen", self.other)

    with pytest.raises(DuplicateNameError):
        Clash().record()


def test_a_part_not_below_is_refused():
    class Stray(Assembly):
        def build(self):
            self.port("mount", Block())

    with pytest.raises(ModelError) as err:
        Stray().record()
    assert err.value.code == "bad-port" and "which is not below stray" in err.value.message


def test_joint_refuses_an_export():
    class Joined(Assembly):
        def build(self):
            self.gantry = Gantry()
            self.cap = Block()
            joint(self.gantry.pen, self.cap.top)

    with pytest.raises(ModelError) as err:
        Joined().record()
    assert err.value.code == "bad-joint" and "is a part port, an export for checks" in err.value.message


def test_an_export_is_never_an_unused_port():
    result = build(Machine(), Profile(process="fdm", material="petg"))
    assert not [d for d in result.diagnostics if d.code == "unused-port" and d.path.endswith((".pen", ".lift"))]

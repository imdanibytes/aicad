"""Nested assemblies: port forwarding, and mating to a parent's own port.
Object-graph level only (no geometry) — see tests/kernel/test_assemblies_eval.py
for the evaluated placements."""
import pytest

from aicad.core.features import Box
from aicad.core.graph import EncapsulationError, ModelError
from aicad.core.part import Part
from aicad.core.part_joints import mate
from aicad.core.units import mm


class Pin(Part):
    def build(self):
        self.body = Box(4 * mm, 4 * mm, 10 * mm)
        self.port("tip", self.body.top)
        self.port("base", self.body.bottom)


class Lid(Part):
    def build(self):
        self.body = Box(40 * mm, 20 * mm, 3 * mm)
        self.pin = Pin()
        self.port("mount", self.body.top)
        self.port("hinge", self.body.back)
        mate(self.mount, self.pin.base)


class Case(Part):
    def build(self):
        self.body = Box(50 * mm, 30 * mm, 10 * mm)
        self.lid = Lid()
        self.port("rim", self.body.top)
        self.port("lid_hinge", self.lid.hinge)
        mate(self.rim, self.lid_hinge)


def test_forwarded_port_str_and_ref_are_correct():
    case = Case().record()
    forwarded = case.lid_hinge
    hinge = case.lid.hinge
    assert str(forwarded) == "case.lid_hinge"
    assert forwarded.owner is case
    assert forwarded.ref is hinge.ref
    assert forwarded.via is hinge


def test_forwarding_a_grandchild_port_directly_is_an_error():
    class Bad(Part):
        def build(self):
            self.lid = Lid()
            self.port("pin_tip", self.lid.pin.tip)

    with pytest.raises(
        EncapsulationError,
        match=r"bad\.pin_tip uses bad\.lid\.pin\.tip, which is internal to bad\.lid\.pin",
    ):
        Bad().record()


def test_a_child_can_only_be_placed_once_with_mixed_ports():
    class Twice(Part):
        def build(self):
            self.body = Box(10 * mm, 10 * mm, 10 * mm)
            self.a = Pin()
            self.port("top", self.body.top)
            mate(self.top, self.a.base)
            mate(self.top, self.a.base)

    with pytest.raises(ModelError, match="already placed by another mate"):
        Twice().record()


def test_mating_via_a_forwarded_own_port_to_the_same_child_is_self_mate():
    class Loop(Part):
        def build(self):
            self.body = Box(10 * mm, 10 * mm, 10 * mm)
            self.a = Pin()
            self.port("also_a", self.a.tip)
            mate(self.also_a, self.a.base)

    with pytest.raises(ModelError, match=r"cannot mate loop\.a to itself"):
        Loop().record()


def test_mate_still_requires_ports_of_self_or_its_children():
    class Bad(Part):
        def build(self):
            self.left = Pin()
            self.right = Pin()
            mate(self.left.body.top, self.right.tip)

    with pytest.raises(ModelError, match=r"mate\(\) takes ports"):
        Bad().record()


def test_own_native_port_cannot_be_the_moving_part():
    """`moving` must belong to a direct child (`moved_child` returning
    `None` means the port is the recording part's own, native port — its
    own body, which never moves)."""

    class Bad(Part):
        def build(self):
            self.body = Box(10 * mm, 10 * mm, 10 * mm)
            self.a = Pin()
            self.port("top", self.body.top)
            mate(self.a.tip, self.top)

    with pytest.raises(EncapsulationError, match=r"mate\(\) needs moving to be a port of one of bad's children, got bad\.top"):
        Bad().record()

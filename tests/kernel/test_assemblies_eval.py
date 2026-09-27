"""Evaluating nested assemblies: port forwarding, and mating a child to the
parent's own body."""
import pytest

from aicad.core.features import Box
from aicad.core.graph import ModelError
from aicad.core.part import Part, mate
from aicad.core.units import mm
from aicad.kernel.evaluate import evaluate
from aicad.kernel.faces import centroid, plane_normal


def one(built, ref):
    return built.faces(ref).one().face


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
    """The worked example: a Case (its own body) has a child Lid whose
    `hinge` port is forwarded as `lid_hinge`; a grandchild Pin sits inside
    Lid, mated to Lid's own `mount` port."""

    def build(self):
        self.body = Box(50 * mm, 30 * mm, 10 * mm)
        self.lid = Lid()
        self.port("rim", self.body.top)
        self.port("lid_hinge", self.lid.hinge)
        mate(self.rim, self.lid_hinge)


def test_mate_onto_parents_own_port_places_child_flush():
    case = Case().record()
    built = evaluate(case)
    rim = one(built, case.rim.ref)
    hinge = one(built, case.lid_hinge.ref)
    assert centroid(hinge) == pytest.approx(centroid(rim))
    assert plane_normal(hinge) == pytest.approx(tuple(-n for n in plane_normal(rim)))


def test_forwarded_port_as_moving_moves_whole_subtree():
    case = Case().record()
    built = evaluate(case)
    lid_built = built.children["lid"]
    pin_built = lid_built.children["pin"]
    mount = one(lid_built, case.lid.mount.ref)
    pin_base = one(pin_built, case.lid.pin.base.ref)
    # The pin was mated to the lid's mount port before the case ever moved
    # the lid; it must still be flush after the whole subtree is moved.
    assert centroid(pin_base) == pytest.approx(centroid(mount), abs=1e-6)


class Plate(Part):
    def build(self):
        self.base = Box(40 * mm, 20 * mm, 3 * mm)
        self.port("bottom", self.base.bottom)
        self.port("top", self.base.top)


def test_parent_anchored_mate_declared_after_its_dependent_still_orders_correctly():
    class Deck(Part):
        def build(self):
            self.body = Box(60 * mm, 30 * mm, 5 * mm)
            self.a, self.b = Plate(), Plate()
            mate(self.a.top, self.b.bottom)  # declared before the mate it depends on
            self.port("shelf", self.body.top)
            mate(self.shelf, self.a.bottom)

    d = Deck().record()
    built = evaluate(d)
    shelf = one(built, d.shelf.ref)
    a_bottom = one(built, d.a.bottom.ref)
    a_top = one(built, d.a.top.ref)
    b_bottom = one(built, d.b.bottom.ref)
    assert centroid(a_bottom) == pytest.approx(centroid(shelf))
    assert centroid(b_bottom) == pytest.approx(centroid(a_top))


def test_mate_cycle_is_a_model_error_with_mixed_parent_and_child_ports():
    class Loop(Part):
        def build(self):
            self.body = Box(10 * mm, 10 * mm, 10 * mm)
            self.a, self.b, self.c = Plate(), Plate(), Plate()
            self.port("deck", self.body.top)
            mate(self.deck, self.c.bottom)  # parent-anchored, unrelated to the cycle
            mate(self.a.top, self.b.bottom)
            mate(self.b.top, self.a.bottom)

    with pytest.raises(ModelError, match=r"loop: mate cycle: loop\.b -> loop\.a -> loop\.b"):
        evaluate(Loop())

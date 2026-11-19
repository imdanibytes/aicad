"""Evaluating nested assemblies: port forwarding, and mating a child to the
parent's own body."""
import pytest

from aicad.core.features import Box, Shell
from aicad.core.graph import ModelError
from aicad.core.part import Part
from aicad.core.part_joints import mate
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

    with pytest.raises(ModelError, match=r"loop: joint cycle: loop\.b -> loop\.a -> loop\.b"):
        evaluate(Loop())


def test_sub_assembly_forwards_its_own_childs_port():
    """The brief's intended worked example: `Flap` forwards its own child
    `Peg`'s `hinge` port as `lid_hinge` (owner is `Flap`, not `Peg`'s
    grandparent), and `Enclosure` mates onto that forwarded port directly —
    `moving` is then a port of a *direct* child (`Flap`), forwarded one hop
    from `Flap`'s own child."""

    class Peg(Part):
        def build(self):
            self.body = Box(4 * mm, 4 * mm, 10 * mm)
            self.port("base", self.body.bottom)
            self.port("hinge", self.body.top)

    class Flap(Part):
        def build(self):
            self.body = Box(40 * mm, 20 * mm, 3 * mm)
            self.pin = Peg()
            self.port("mount", self.body.top)
            mate(self.mount, self.pin.base)
            self.port("lid_hinge", self.pin.hinge)  # Flap forwards its own child's port

    class Enclosure(Part):
        def build(self):
            self.body = Box(50 * mm, 30 * mm, 10 * mm)
            self.lid = Flap()
            self.port("rim", self.body.top)
            mate(self.rim, self.lid.lid_hinge)  # moving = a direct child's forwarded port

    e = Enclosure().record()
    built = evaluate(e)

    rim = one(built, e.rim.ref)
    hinge = one(built, e.lid.lid_hinge.ref)
    assert centroid(hinge) == pytest.approx(centroid(rim))
    assert plane_normal(hinge) == pytest.approx(tuple(-n for n in plane_normal(rim)))

    lid_built = built.children["lid"]
    pin_built = lid_built.children["pin"]
    mount = one(lid_built, e.lid.mount.ref)
    pin_base = one(pin_built, e.lid.pin.base.ref)
    assert centroid(pin_base) == pytest.approx(centroid(mount), abs=1e-6)


def test_parents_own_forwarded_port_used_as_anchor():
    """`Assembly`'s `hinge_fwd` forwards `Lid`'s `hinge` port (a direct
    child's own, unforwarded port) and is used as the *anchor*; `moving` is
    a plain native port of another direct child, `Cap`."""

    class Cap(Part):
        def build(self):
            self.body = Box(6 * mm, 6 * mm, 6 * mm)
            self.port("bottom", self.body.bottom)

    class Assembly(Part):
        def build(self):
            self.body = Box(50 * mm, 30 * mm, 10 * mm)
            self.lid = Lid()
            self.cap = Cap()
            self.port("hinge_fwd", self.lid.hinge)
            mate(self.hinge_fwd, self.cap.bottom)

    a = Assembly().record()
    built = evaluate(a)
    hinge = one(built, a.hinge_fwd.ref)
    cap_bottom = one(built.children["cap"], a.cap.bottom.ref)
    assert centroid(cap_bottom) == pytest.approx(centroid(hinge))
    assert plane_normal(cap_bottom) == pytest.approx(tuple(-n for n in plane_normal(hinge)))


def test_two_level_forwarding_in_one_call():
    """`Enclosure` forwards `Flap`'s `pin_hinge`, which is itself already a
    forward of `Flap`'s own child `Peg`'s `hinge` port — forwarding an
    already-forwarded port in one `self.port()` call."""

    class Peg(Part):
        def build(self):
            self.body = Box(4 * mm, 4 * mm, 10 * mm)
            self.port("hinge", self.body.top)

    class Flap(Part):
        def build(self):
            self.body = Box(40 * mm, 20 * mm, 3 * mm)
            self.pin = Peg()
            self.port("pin_hinge", self.pin.hinge)  # one-level forward

    class Enclosure(Part):
        def build(self):
            self.body = Box(50 * mm, 30 * mm, 10 * mm)
            self.lid = Flap()
            self.port("rim", self.body.top)
            self.port("lid_hinge", self.lid.pin_hinge)  # two-level forward in one call
            mate(self.rim, self.lid_hinge)

    e = Enclosure().record()
    forwarded = e.lid_hinge
    original = e.lid.pin.hinge
    assert str(forwarded) == "enclosure.lid_hinge"
    assert forwarded.ref is original.ref
    assert forwarded.via is e.lid.pin_hinge

    built = evaluate(e)
    rim = one(built, e.rim.ref)
    hinge = one(built, e.lid_hinge.ref)
    assert centroid(hinge) == pytest.approx(centroid(rim))
    assert plane_normal(hinge) == pytest.approx(tuple(-n for n in plane_normal(rim)))


# --- mate reference errors name the port (final review item 9) ---------------------------------


class Hollow(Part):
    """A shelled box whose `rim` port wrongly names the consumed `body.top`."""

    def build(self):
        self.body = Box(30 * mm, 30 * mm, 10 * mm)
        self.cavity = Shell(self.body.top, 2 * mm)
        self.port("rim", self.body.top)  # marker: stale-port


class Closed(Part):
    def build(self):
        self.hollow = Hollow()
        self.lid = Lid()
        mate(self.hollow.rim, self.lid.mount)


def test_a_mate_reference_error_names_the_port_and_its_source():
    from aicad.refs.faceset import ReferenceCardinalityError

    with pytest.raises(ReferenceCardinalityError) as exc:
        evaluate(Closed())
    err = exc.value
    assert err.path == "closed.hollow.rim"
    assert str(err) == (
        "closed.hollow.rim: closed.hollow.body.top: expected 1 face, got 0 (consumed by 'closed.hollow.cavity')"
    )
    line = next(i for i, text in enumerate(open(__file__), 1) if "marker: stale-port" in text)
    assert err.source == f"{__file__}:{line}"


def test_a_curved_mate_port_names_the_port():
    from aicad.core.features import Cylinder
    from aicad.kernel.tagged import KernelOpError

    class Rod(Part):
        def build(self):
            self.body = Cylinder(2 * mm, 10 * mm)
            self.port("side", self.body.side)
            self.port("end", self.body.top)

    class Pair(Part):
        def build(self):
            self.a, self.b = Rod(), Rod()
            mate(self.a.side, self.b.end)

    with pytest.raises(KernelOpError) as exc:
        evaluate(Pair())
    assert str(exc.value) == "pair.a.side: pair.a.body.side is curved; this needs a flat face"

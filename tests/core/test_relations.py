"""Relations as data (W1, relations spec §3): `relate()` and a joint's `kind=` record what two parts are to each other,
`Part.relations` lists them, and the refusals are `bad-relation`; the any-depth resolver `below`/`holder_child`; the
relations section of a kit (`Kit(relation_kinds=...)`). The recording side only: the kernel reads them later."""
import dataclasses

import pytest

import aicad
from aicad import Assembly, Box, Cylinder, Datum, Holes, Part, attach, joint, mm, relate
from aicad.core.graph import ModelError
from aicad.core.relations import CORE, KINDS, FREE, Relation, RelationKind, below, end_part, holder_child
from aicad.kit import Kit, KitError, registered

CORNERS = [(-8 * mm, -8 * mm), (8 * mm, -8 * mm), (-8 * mm, 8 * mm), (8 * mm, 8 * mm)]


class Block(Part):
    def build(self):
        self.body = Box(30 * mm, 30 * mm, 10 * mm)
        self.bosses = Cylinder(3 * mm, 2 * mm).on(self.body.top).at_each(CORNERS)
        self.taps = Holes(3 * mm, 6 * mm).through(self.bosses.top)
        self.port("top", self.body.top)


class Pin(Part):
    def build(self):
        self.body = Cylinder(1.5 * mm, 10 * mm)
        self.port("bottom", self.body.bottom)


class Sub(Assembly):
    def build(self):
        self.block = Block()
        self.port("block", self.block)


class Deep(Assembly):
    """Two levels: the block is at depth 2 below `Deep`'s owner."""

    def build(self):
        self.sub = Sub()
        self.port("block", self.sub.block)


def _assembly(build):
    return type("Subject", (Assembly,), {"build": build})()


def _refused(build) -> ModelError:
    with pytest.raises(ModelError) as info:
        _assembly(build).record()
    assert info.value.code == "bad-relation", info.value
    return info.value


# --- the registry ---------------------------------------------------------------------------------------------------


def test_the_core_kinds():
    assert list(CORE) == ["rests", "turns", "slides", "press", "thread", "seal", "bonded"]
    assert {k.name for k in CORE.values() if k.joined} == {"press", "thread", "bonded"}
    assert {k.name for k in CORE.values() if not k.takes_fit} == {"rests", "seal", "bonded"}
    assert {k.name for k in CORE.values() if k.explains_overlap} == {"press", "thread", "seal"}
    assert CORE["rests"].free == "lift" and CORE["thread"].free == "screw" and CORE["turns"].free == "turn"
    assert all(k.free in FREE and k.help for k in CORE.values())


def test_a_kit_adds_a_kind_and_takes_it_away():
    snap = RelationKind("snap-fit", "none", False, True, False, "clipped together: a snap's hook over its catch")
    with registered(Kit(name="snaps", module="tests.snaps", relation_kinds=(snap,))):
        assert KINDS["snap-fit"] is snap and list(KINDS)[:7] == list(CORE)

        def build(self):
            self.block = Block()
            self.pin = Pin().at(0 * mm, 0 * mm, 10 * mm)
            relate(self.pin, self.block, "snap-fit")

        assert _assembly(build).relations[0].kind == "snap-fit"
    assert "snap-fit" not in KINDS


def test_a_kit_kind_that_is_the_cores_or_malformed_is_refused():
    with pytest.raises(KitError, match="the core's"):
        with registered(Kit(name="presses", module="tests.presses", relation_kinds=(CORE["press"],))):
            pass
    bad = RelationKind("hinge", "swing", False, False, False, "a hinge")
    with pytest.raises(KitError, match="free is one of"):
        Kit(name="hinges", module="tests.hinges", relation_kinds=(bad,))
    with pytest.raises(KitError, match="declared twice"):
        ok = dataclasses.replace(bad, free="turn")
        Kit(name="hinges", module="tests.hinges", relation_kinds=(ok, ok))


# --- relate() -------------------------------------------------------------------------------------------------------


def test_relate_records_on_the_assembly_in_order():
    def build(self):
        self.block = Block()
        self.pin = Pin().at(8 * mm, 8 * mm, 10 * mm)
        self.cap = Pin().at(0 * mm, 0 * mm, 10 * mm)
        relate(self.pin, self.block.taps[3], "press", fit="H7/p6")
        relate(self.cap.body.bottom, self.block.top, "rests")

    a = _assembly(build)
    first, second = a.relations
    assert isinstance(first, Relation) and first.kind == "press" and first.fit == "H7/p6"
    assert first.a is a.pin and first.b == a.block.taps[3] and not first.found
    assert first._how == "relate()" and first._source.endswith(f"test_relations.py:{build.__code__.co_firstlineno + 4}")
    assert second.kind == "rests" and second.a.node is a.cap.body and second.a.role == "bottom"
    assert second.b is a.block.ports["top"]
    assert aicad.relate is relate and aicad.Relation is Relation


def test_joint_and_attach_take_a_kind_and_are_relations_before_relate_calls():
    def build(self):
        self.block = Block()
        self.pin = Pin()
        self.cap = Pin()
        relate(self.cap, self.block, "bonded")
        joint(self.block.top, self.pin.bottom, kind="press", fit=0.02 * mm)
        attach(self.cap.bottom, to=self.pin.bottom, kind="rests")

    a = _assembly(build)
    plain = [j for j in a.joints if j.kind is None]
    assert not plain and [r.kind for r in a.relations] == ["press", "rests", "bonded"]
    press = a.joints[0].relation
    assert press.a is a.block.ports["top"] and press.b is a.pin.ports["bottom"]  # its ports: the faces survive
    assert end_part(press.a) is a.block and end_part(press.b) is a.pin
    assert press.fit == 0.02 * mm and press._how == "joint()"
    assert a.joints[0].relation is press  # made once
    assert a.joints[1].relation._how == "attach()"


def test_a_joint_without_a_kind_is_a_placement_only():
    def build(self):
        self.block = Block()
        self.pin = Pin()
        joint(self.block.top, self.pin.bottom)

    a = _assembly(build)
    assert a.joints[0].kind is None and a.joints[0].relation is None and a.relations == []


def test_ends_at_depth_two_and_pattern_instances():
    def build(self):
        self.deep = Deep()
        self.pins = Pin().at_each([(x, y) for x, y in CORNERS])
        relate(self.pins[2], self.deep.block.taps[2], "press")
        relate(self.pins[0], self.deep.block, "rests")

    a = _assembly(build)
    block = a.deep.sub.block
    one, two = a.relations
    assert one.a is a.pins[2] and one.b.feature is block.taps
    assert two.b is block
    assert below(a, block) and holder_child(a, block) is a.deep and holder_child(a.deep, block) is a.deep.sub
    assert holder_child(a, a.pins[1]) is a.pins[1] and below(a, a.pins[1])
    assert not below(block, a) and not below(a, a) and holder_child(a.deep, a.pins[0]) is None


# --- refusals -------------------------------------------------------------------------------------------------------


def test_an_unknown_kind_names_the_registered_ones():
    def build(self):
        self.block = Block()
        self.pin = Pin()
        relate(self.pin, self.block, "glued")

    message = str(_refused(build))
    assert "glued" in message and all(k in message for k in CORE)


def test_both_ends_of_one_part():
    def build(self):
        self.block = Block()
        relate(self.block.taps[0], self.block.top, "rests")

    assert "both ends are on" in str(_refused(build))


def test_an_end_not_below_the_assembly():
    outside = Pin()

    def build(self):
        self.block = Block()
        relate(outside, self.block, "rests")

    assert "not one" in str(_refused(build))

    def build_own(self):
        self.block = Block()
        self.level = Datum.offset(self.block.top, 5 * mm)
        relate(self.level, self.block, "rests")

    assert "not one" in str(_refused(build_own))


def test_an_end_that_is_no_part_feature_face_or_port():
    def build(self):
        self.block = Block()
        relate(5 * mm, self.block, "rests")

    assert "relates parts, features" in str(_refused(build))

    def build_pattern(self):
        self.block = Block()
        self.pins = Pin().at_each(CORNERS)
        relate(self.pins, self.block, "press")

    assert "part pattern" in str(_refused(build_pattern))


@pytest.mark.parametrize("kind", ["rests", "seal", "bonded"])
def test_a_fit_on_a_kind_that_takes_none(kind):
    def build(self):
        self.block = Block()
        self.pin = Pin()
        relate(self.pin, self.block, kind, fit="H7/g6")

    assert "takes no fit" in str(_refused(build))


@pytest.mark.parametrize("given", [{"play": 0.1 * mm}, {"keep": True}])
def test_play_and_keep_are_not_read_yet(given):
    def build(self):
        self.block = Block()
        self.pin = Pin()
        relate(self.pin, self.block, "rests", **given)

    assert "not read yet: the working-contact checks will read it" in str(_refused(build))


def test_a_pair_related_twice():
    def build_two_kinds(self):
        self.block = Block()
        self.pin = Pin()
        relate(self.pin, self.block, "rests")
        relate(self.block.taps[0], self.pin, "press")

    assert "already related as rests" in str(_refused(build_two_kinds))

    def build_same(self):
        self.block = Block()
        self.pin = Pin()
        relate(self.pin, self.block.taps[1], "press")
        relate(self.block.taps[1], self.pin, "press")

    assert "again" in str(_refused(build_same))

    def build_same_face(self):
        self.block = Block()
        self.pin = Pin()
        relate(self.pin.body.bottom, self.block.top, "rests")
        relate(self.block.top, self.pin.body.bottom, "rests")

    assert "again" in str(_refused(build_same_face))

    def build_joint_then_relate(self):
        self.block = Block()
        self.pin = Pin()
        joint(self.block.top, self.pin.bottom, kind="press")
        relate(self.pin, self.block, "rests")

    assert "already related as press" in str(_refused(build_joint_then_relate))


def test_a_pair_meets_in_two_ways_at_two_places():
    """A pin's end rests on the block and its side slides in a hole: two contacts of one pair, each between features."""
    def build(self):
        self.block = Block()
        self.pin = Pin()
        relate(self.pin.body.bottom, self.block.top, "rests")
        relate(self.pin.body.side, self.block.taps[0], "slides")

    assert [r.kind for r in _assembly(build).relations] == ["rests", "slides"]

    def same_place(self):
        self.block = Block()
        self.pin = Pin()
        relate(self.pin.body.bottom, self.block.top, "rests")
        relate(self.pin.body.bottom, self.block.top, "press")

    assert "already related as rests" in str(_refused(same_place))


def test_one_kind_at_two_ends_of_one_pair_is_kept():
    def build(self):
        self.block = Block()
        self.pin = Pin()
        relate(self.pin, self.block.taps[0], "turns")
        relate(self.pin, self.block.taps[1], "turns")

    assert len(_assembly(build).relations) == 2


def test_relate_outside_an_assemblys_build():
    with pytest.raises(ModelError) as info:
        relate(Pin(), Block(), "rests")
    assert info.value.code == "bad-relation"

    class Plain(Part):
        def build(self):
            self.body = Box(1 * mm, 1 * mm, 1 * mm)
            relate(self.body, self.body, "rests")

    with pytest.raises(ModelError) as info:
        Plain().record()
    assert info.value.code == "bad-relation" and "Assembly's build()" in str(info.value)


def test_a_joints_kind_is_checked_as_relates():
    def build_unknown(self):
        self.block = Block()
        self.pin = Pin()
        joint(self.block.top, self.pin.bottom, kind="welded")

    assert "joint() kind='welded' is no relation kind" in str(_refused(build_unknown))

    def build_fit(self):
        self.block = Block()
        self.pin = Pin()
        attach(self.pin.bottom, to=self.block.top, kind="rests", fit="H7/g6")

    assert "attach() kind=\"rests\" takes no fit" in str(_refused(build_fit))

    def build_fit_alone(self):
        self.block = Block()
        self.pin = Pin()
        joint(self.block.top, self.pin.bottom, fit="H7/g6")

    assert "give its kind=" in str(_refused(build_fit_alone))


def test_relations_are_kept_through_a_rerecord():
    def build(self):
        self.block = Block()
        self.pin = Pin()
        relate(self.pin, self.block, "rests")

    a = _assembly(build)
    assert len(a.relations) == 1
    a._reset()
    a.record()
    assert len(a.relations) == 1


def test_a_kits_relation_finders_are_names_or_callables():
    def finder(built):
        return []

    assert Kit(name="finds", module=__name__, relation_finders=("aicad.kits.mech.kernel.shell_relations:find",
                                                                finder)).relation_finders[1] is finder
    for bad in (("not a name",), ["a.b:c"], (3,)):
        with pytest.raises(KitError, match="relation"):
            Kit(name="finds", module=__name__, relation_finders=bad)

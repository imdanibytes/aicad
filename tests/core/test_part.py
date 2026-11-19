import sys
from typing import TYPE_CHECKING

import pytest

from aicad.core.features import Box, Fillet, Holes, Shell
from aicad.core.graph import EncapsulationError, ModelError
from aicad.core.part import DuplicateNameError, ParamError, Part
from aicad.core.part_joints import mate
from aicad.core.units import Length, UnitError, deg, mm
from aicad.refs.tags import Tag

if TYPE_CHECKING:
    from decimal import Decimal  # never imported at runtime: evaluating it fails


class Plate(Part):
    width: Length = 40 * mm
    thick: Length = 3 * mm

    def build(self):
        self.base = Box(self.width, 20 * mm, self.thick)
        self.mount = Holes(3.4 * mm, at=[(-10 * mm, 0 * mm), (10 * mm, 0 * mm)]).through(self.base.top)
        self.port("bottom", self.base.bottom)


def test_params_have_defaults_and_overrides():
    assert Plate().params() == {"width": 40 * mm, "thick": 3 * mm}
    assert Plate(width=60 * mm).width == 60 * mm


def test_unknown_param_lists_valid_ones():
    with pytest.raises(ParamError, match=r"unknown parameter\(s\) \['wdth'\] \(parameters: thick, width\)"):
        Plate(wdth=1 * mm)


def test_param_needs_units():
    with pytest.raises(UnitError, match="Plate.width: expected a length"):
        Plate(width=60)


def test_features_are_named_by_attribute_in_timeline_order():
    plate = Plate()
    assert [f.path for f in plate.features] == ["plate.base", "plate.mount"]


def test_refs_carry_node_identity_and_display_as_paths():
    plate = Plate().record()
    ref = plate.base.top
    assert ref.tag == Tag(plate.base, "top")
    assert str(ref) == "plate.base.top"


def test_unknown_face_role_lists_valid_roles():
    plate = Plate().record()
    with pytest.raises(AttributeError, match=r"has no face 'tpo' \(faces: top, bottom"):
        plate.base.tpo


def test_derived_refs_render_with_sources():
    class Cup(Part):
        def build(self):
            self.body = Box(30 * mm, 30 * mm, 20 * mm)
            self.hollow = Shell(self.body.top, 2 * mm)
            self.round = Fillet(1 * mm, edges_between=(self.body.front, self.body.left))

    cup = Cup().record()
    assert str(cup.hollow.inner(cup.body.bottom)) == "cup.hollow.inner[cup.body.bottom]"
    assert str(cup.round.between(cup.body.left, cup.body.front)) == "cup.round.face[cup.body.front, cup.body.left]"


def test_reassigning_a_name_is_an_error():
    class Twice(Part):
        def build(self):
            self.a = Box(1 * mm, 1 * mm, 1 * mm)
            self.a = Box(2 * mm, 2 * mm, 2 * mm)

    with pytest.raises(DuplicateNameError, match="'a' is already defined"):
        Twice().record()


def test_using_an_unassigned_feature_is_an_error():
    class Loose(Part):
        def build(self):
            tmp = Box(1 * mm, 1 * mm, 1 * mm)
            self.b = Box(1 * mm, 1 * mm, 1 * mm).on(tmp.top)

    with pytest.raises(ModelError, match="assign that feature to self.<name> first"):
        Loose().record()


class Shelf(Part):
    def build(self):
        self.left = Plate()
        self.right = Plate(width=30 * mm)
        mate(self.left.bottom, self.right.bottom)


def test_children_and_mates_are_recorded():
    shelf = Shelf()
    assert list(shelf.children) == ["left", "right"]
    (m,) = shelf.mates
    assert (str(m.anchor), str(m.moving)) == ("shelf.left.bottom", "shelf.right.bottom")


def test_parent_cannot_use_child_internals():
    class Peek(Part):
        def build(self):
            self.left = Plate()
            self.cap = Box(5 * mm, 5 * mm, 5 * mm).on(self.left.base.top)

    with pytest.raises(EncapsulationError, match=r"internal to peek.left; use one of its ports \(bottom\)"):
        Peek().record()


def test_mate_requires_child_ports():
    class Bad(Part):
        def build(self):
            self.left = Plate()
            self.right = Plate()
            mate(self.left.base.top, self.right.bottom)

    with pytest.raises(ModelError, match="mate\\(\\) takes ports"):
        Bad().record()


def test_a_child_can_only_be_placed_once():
    class Twice(Part):
        def build(self):
            self.a, self.b, self.c = Plate(), Plate(), Plate()
            mate(self.a.bottom, self.c.bottom)
            mate(self.b.bottom, self.c.bottom)

    with pytest.raises(ModelError, match="already placed by another mate"):
        Twice().record()


def test_mate_outside_build_is_an_error():
    with pytest.raises(ModelError, match="only be called inside build"):
        mate(Plate().bottom, Plate().bottom)


class HalfBuilt(Part):
    def build(self):
        self.base = Box(10 * mm, 10 * mm, 10 * mm)
        self.bad = Box(10, 10 * mm, 10 * mm)  # bare number: UnitError


def test_failed_build_keeps_failing_on_every_access():
    part = HalfBuilt()
    with pytest.raises(UnitError):
        part.features
    with pytest.raises(UnitError):
        part.features
    with pytest.raises(UnitError):
        part.base


def test_encapsulation_cannot_be_bypassed_after_assignment():
    class Sneaky(Part):
        def build(self):
            self.left = Plate()
            self.cap = Box(5 * mm, 5 * mm, 5 * mm)
            self.cap.on(self.left.base.top)

    with pytest.raises(EncapsulationError, match=r"sneaky.cap uses sneaky.left.base.top, which is internal"):
        Sneaky().record()


def test_feature_cannot_use_a_later_feature():
    class Backwards(Part):
        def build(self):
            self.a = Box(5 * mm, 5 * mm, 5 * mm)
            self.b = Box(5 * mm, 5 * mm, 5 * mm)
            self.a.on(self.b.top)

    with pytest.raises(ModelError, match=r"backwards.a uses backwards.b.top, which is not earlier in the timeline"):
        Backwards().record()


def test_mating_a_part_to_itself_is_an_error():
    class Self(Part):
        def build(self):
            self.a = Plate()
            mate(self.a.bottom, self.a.bottom)

    with pytest.raises(ModelError, match="cannot mate self.a to itself"):
        Self().record()


def test_params_survive_future_annotations():
    from tests.core.future_parts import Hinge

    assert Hinge().params() == {"width": 40 * mm, "swing": 90 * deg}
    assert Hinge(width=50 * mm).width == 50 * mm
    with pytest.raises(UnitError, match="Hinge.swing: expected an angle"):
        Hinge(swing=5 * mm)


def test_params_fall_back_to_names_when_annotations_do_not_evaluate():
    from tests.core.future_parts import Tagged

    assert Tagged().params() == {"width": 40 * mm}


@pytest.mark.skipif(sys.version_info < (3, 14), reason="lazy annotations (annotationlib) are Python 3.14+")
def test_type_checking_only_annotation_without_future_import():
    """Without `from __future__ import annotations`, 3.14 evaluates class
    annotations lazily: a name imported only under TYPE_CHECKING must not
    break the class. Parameters still come from the Length/Angle markers."""

    from aicad.catalog import M3, Bolt

    class Noted(Part):
        width: Length = 40 * mm
        bolt: Bolt = M3  # resolvable: still evaluates to the class, so still a hardware param
        note: Decimal = None  # noqa: F821 - only imported under TYPE_CHECKING

        def build(self):
            self.leaf = Box(self.width, 10 * mm, 2 * mm)

    assert Noted().params() == {"width": 40 * mm, "bolt": M3}
    assert Noted(width=50 * mm).width == 50 * mm


# --- features held in a container ----------------------------------------------------------------------

_CONTAINER_HINT = "assign each feature to its own attribute (self.fillet1 = …), or use a pattern (.at_each) for repeats"


def _test_line(fn, offset: int) -> str:
    return f"test_part.py:{fn.__code__.co_firstlineno + offset}"


def test_a_list_of_features_is_refused_naming_the_line():
    """A list silently recorded nothing (the part lacked the features):
    it is a `bad-feature-args` error at the assignment."""

    class Listed(Part):
        def build(self):
            self.base = Box(20 * mm, 20 * mm, 5 * mm)
            self.rounds = [Fillet(1 * mm, edges_of=self.base.top), Fillet(1 * mm, edges_of=self.base.bottom)]

    with pytest.raises(ModelError) as info:
        Listed().record()
    err = info.value
    assert err.code == "bad-feature-args"
    assert _CONTAINER_HINT in str(err)
    assert "listed.rounds" in str(err) and "list" in str(err)
    assert err.source.endswith(_test_line(Listed.build, 2))


def test_a_tuple_of_fillets_is_refused():
    class Tupled(Part):
        def build(self):
            self.base = Box(20 * mm, 20 * mm, 5 * mm)
            self.rounds = (Fillet(1 * mm, edges_of=self.base.top), Fillet(1 * mm, edges_of=self.base.bottom))

    with pytest.raises(ModelError, match="tuple") as info:
        Tupled().record()
    assert info.value.code == "bad-feature-args"
    assert info.value.source.endswith(_test_line(Tupled.build, 2))


def test_a_dict_of_parts_is_refused():
    class Rack(Part):
        def build(self):
            self.plates = {"left": Plate(), "right": Plate(width=30 * mm)}

    with pytest.raises(ModelError, match="dict") as info:
        Rack().record()
    assert info.value.code == "bad-feature-args"
    assert _CONTAINER_HINT in str(info.value)
    assert info.value.source.endswith(_test_line(Rack.build, 1))


def test_a_nested_container_of_datums_is_refused():
    from aicad.core.datums import Datum

    class Nested(Part):
        def build(self):
            self.base = Box(20 * mm, 20 * mm, 5 * mm)
            self.planes = [[Datum.offset(self.base.top, 2 * mm)]]

    with pytest.raises(ModelError, match="bad-feature-args|assign each feature") as info:
        Nested().record()
    assert info.value.code == "bad-feature-args"


def test_plain_data_lists_still_work():
    class Data(Part):
        def build(self):
            self.spots = [(-5 * mm, 0 * mm), (5 * mm, 0 * mm)]
            self.weights = [1.0, 2.5]
            self.sizes = {"a": 3 * mm}
            self.base = Box(20 * mm, 20 * mm, 5 * mm)

    part = Data().record()
    assert part.spots == [(-5 * mm, 0 * mm), (5 * mm, 0 * mm)]
    assert part.weights == [1.0, 2.5]
    assert [f.path for f in part.features] == ["data.base"]
    part2 = Data()
    part2.extra = [1 * mm, 2 * mm]  # external plain data is still external state
    assert part2._external["extra"] == [1 * mm, 2 * mm]


def test_a_container_of_assigned_nodes_is_a_plain_reference():
    """Only an unassigned node in a container is lost; nodes already
    assigned (a tuple of this part's features, or of a sibling handed to a
    child as external state) are references, and stay allowed."""

    class Refs(Part):
        def build(self):
            self.base = Box(20 * mm, 20 * mm, 5 * mm)
            self.round = Fillet(1 * mm, edges_of=self.base.top)
            self.edged = (self.base, self.round)

    part = Refs().record()
    assert [f.path for f in part.features] == ["refs.base", "refs.round"]
    assert part.edged == (part.base, part.round)

    class Pair(Part):
        def build(self):
            self.a = Plate()
            self.b = Plate()
            self.b.others = (self.a,)

    pair = Pair().record()
    assert pair.b.others == (pair.a,)


# --- every node build() makes must be assigned (review I2) ----------------------------------------------

_UNASSIGNED_HINT = "assign it (self.<name> = ...), or use a pattern (.at_each) for repeats"


class _Holder:
    def __init__(self, feature):
        self.feature = feature


def _refused_at(cls, line: int) -> ModelError:
    with pytest.raises(ModelError) as info:
        cls().record()
    err = info.value
    assert err.code == "bad-feature-args", err
    assert "never assigned" in str(err) and _UNASSIGNED_HINT in str(err), err
    assert err.source.endswith(_test_line(cls.build, line)), err.source
    return err


def test_a_feature_appended_to_a_list_after_assignment_is_refused():
    class Appended(Part):
        def build(self):
            self.base = Box(20 * mm, 20 * mm, 5 * mm)
            self.rounds = []
            self.rounds.append(Fillet(1 * mm, edges_of=self.base.top))

    err = _refused_at(Appended, 3)
    assert "the list self.rounds" in str(err)


def test_a_feature_from_a_generator_is_refused():
    class Generated(Part):
        def build(self):
            self.base = Box(20 * mm, 20 * mm, 5 * mm)
            self.rounds = (Fillet(1 * mm, edges_of=self.base.top) for _ in range(1))
            list(self.rounds)

    _refused_at(Generated, 2)


def test_a_feature_as_a_dict_key_is_refused():
    class Keyed(Part):
        def build(self):
            self.base = Box(20 * mm, 20 * mm, 5 * mm)
            self.rounds = {Fillet(1 * mm, edges_of=self.base.top): "top"}

    _refused_at(Keyed, 2)


def test_a_feature_in_a_custom_object_is_refused():
    class Held(Part):
        def build(self):
            self.base = Box(20 * mm, 20 * mm, 5 * mm)
            self.holder = _Holder(Fillet(1 * mm, edges_of=self.base.top))

    _refused_at(Held, 2)


def test_a_feature_in_a_local_list_is_refused():
    class Local(Part):
        def build(self):
            self.base = Box(20 * mm, 20 * mm, 5 * mm)
            rounds = [Fillet(1 * mm, edges_of=self.base.top)]  # noqa: F841

    _refused_at(Local, 2)


def test_bare_feature_statements_are_refused_naming_each():
    class Bare(Part):
        def build(self):
            self.base = Box(20 * mm, 20 * mm, 5 * mm)
            Fillet(1 * mm, edges_of=self.base.top)
            Fillet(1 * mm, edges_of=self.base.bottom)

    err = _refused_at(Bare, 2)
    assert f"1 more never assigned, made at line {Bare.build.__code__.co_firstlineno + 3}" in str(err)


def test_an_unassigned_datum_or_part_is_refused():
    from aicad.core.datums import Datum

    class Planes(Part):
        def build(self):
            self.base = Box(20 * mm, 20 * mm, 5 * mm)
            Datum.offset(self.base.top, 2 * mm)

    assert "a datum" in str(_refused_at(Planes, 2))

    class Rack(Part):
        def build(self):
            self.left = Plate()
            Plate(width=30 * mm)

    assert "a Plate part" in str(_refused_at(Rack, 2))


def test_nodes_made_in_helpers_patterns_and_children_are_not_refused():
    """What build() makes and then assigns, directly or through a helper,
    or consumes (a part pattern's prototype), is recorded, as is what a
    child's own build() makes."""

    def rounded(base):
        return Fillet(1 * mm, edges_of=base.top)

    class Post(Part):
        def build(self):
            self.stock = Box(4 * mm, 4 * mm, 20 * mm)

    class Uses(Part):
        def build(self):
            self.base = Box(20 * mm, 20 * mm, 5 * mm)
            self.round = rounded(self.base)
            self.plate = Plate()
            self.posts = Post().at_each([(0 * mm, 0 * mm), (10 * mm, 0 * mm)])
            self.plate.others = (self.base,)
            self.plate.features  # the child records inside this build()

    part = Uses().record()
    assert [f.path for f in part.features] == ["uses.base", "uses.round"]
    assert set(part.children) == {"plate", "posts[0]", "posts[1]"}


def test_a_root_part_in_a_container_is_a_reference():
    """M5: a root's `_owner` is None, yet it is no lost node."""

    class Root(Part):
        def build(self):
            self.plate = Plate()
            self.plate.others = (self,)

    root = Root().record()
    assert root.plate.others == (root,)

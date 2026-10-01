"""M2c Task 2: the never-assigned message (private attributes, plain wording)
and nodes whose constructor raised."""
import pytest

from aicad.core.features import Box, Fillet
from aicad.core.graph import ModelError
from aicad.core.part import Part
from aicad.core.units import mm
from aicad.errors import AicadError

PLAIN = (
    "a Fillet made here is never assigned to self.<name>, so the part does not record it: assign it "
    "(self.<name> = ...), or use a pattern (.at_each) for repeats; a node made only to be thrown away "
    "should not be made in build()"
)


def _line(cls, offset: int) -> str:
    return f"test_m2c_unassigned.py:{cls.build.__code__.co_firstlineno + offset}"


def _refused(cls) -> ModelError:
    with pytest.raises(ModelError) as info:
        cls().record()
    assert info.value.code == "bad-feature-args", info.value
    return info.value


def test_a_fillet_in_a_private_attribute_says_so():
    class Priv(Part):
        def build(self):
            self.body = Box(20 * mm, 20 * mm, 5 * mm)
            self._round = Fillet(1 * mm, edges_of=self.body.top)

    err = _refused(Priv)
    assert err.source.endswith(_line(Priv, 2)), err.source
    assert "held in self._round, a private attribute" in str(err)
    assert "name it self.round" in str(err)
    assert str(err).split(": ", 1)[1].startswith("a Fillet made here is held in self._round, a private attribute, "
                                                 "which records nothing: features, datums and parts are named by "
                                                 "public attributes; name it self.round")


def test_a_container_in_a_private_attribute_names_the_container():
    class PrivList(Part):
        def build(self):
            self.body = Box(20 * mm, 20 * mm, 5 * mm)
            self._rounds = [Fillet(1 * mm, edges_of=self.body.top)]

    err = _refused(PrivList)
    assert err.source.endswith(_line(PrivList, 2)), err.source
    assert "held in the list self._rounds, a private attribute" in str(err)
    assert "name it self.rounds" in str(err)


def test_a_bare_fillet_reads_the_plain_wording_with_the_others_suffix():
    class Bare(Part):
        def build(self):
            self.body = Box(20 * mm, 20 * mm, 5 * mm)
            Fillet(1 * mm, edges_of=self.body.top)
            Fillet(1 * mm, edges_of=self.body.bottom)

    err = _refused(Bare)
    line = Bare.build.__code__.co_firstlineno + 3
    assert str(err).split(": ", 1)[1] == f"{PLAIN} (1 more never assigned, made at line {line})"


def test_a_lone_bare_fillet_has_no_suffix():
    class Lone(Part):
        def build(self):
            self.body = Box(20 * mm, 20 * mm, 5 * mm)
            Fillet(1 * mm, edges_of=self.body.top)

    assert str(_refused(Lone)).split(": ", 1)[1] == PLAIN


def test_a_public_container_keeps_its_clause():
    class Pub(Part):
        def build(self):
            self.body = Box(20 * mm, 20 * mm, 5 * mm)
            self.rounds = []
            self.rounds.append(Fillet(1 * mm, edges_of=self.body.top))

    assert "(holding it in the list self.rounds records nothing)" in str(_refused(Pub))


def test_aicads_own_private_attributes_never_appear():
    class Plain(Part):
        def build(self):
            self.body = Box(20 * mm, 20 * mm, 5 * mm)
            Box(5 * mm, 5 * mm, 5 * mm)

    err = _refused(Plain)
    assert "private attribute" not in str(err)
    assert "never assigned to self.<name>" in str(err)
    assert "a Box made here" in str(err)


def test_a_caught_feature_constructor_error_is_not_reported():
    class Caught(Part):
        def build(self):
            self.body = Box(20 * mm, 20 * mm, 5 * mm)
            try:
                Fillet(-1 * mm, edges_of=self.body.top)
            except AicadError:
                pass

    Caught().record()


def test_a_child_part_whose_init_raised_and_was_caught_is_not_reported():
    class Child(Part):
        def __init__(self, **kw):
            super().__init__(**kw)
            raise ValueError("no")

        def build(self):
            self.body = Box(5 * mm, 5 * mm, 5 * mm)

    class Parent(Part):
        def build(self):
            self.body = Box(20 * mm, 20 * mm, 5 * mm)
            try:
                Child()
            except ValueError:
                pass

    Parent().record()


def test_a_child_part_that_constructs_fine_but_is_never_assigned_is_still_reported():
    class Child(Part):
        def __init__(self, **kw):
            super().__init__(**kw)

        def build(self):
            self.body = Box(5 * mm, 5 * mm, 5 * mm)

    class Parent(Part):
        def build(self):
            self.body = Box(20 * mm, 20 * mm, 5 * mm)
            Child()

    assert "a Child part made here" in str(_refused(Parent))

"""Origins, directions and datums as recorded (M2a Task 2, spec §3.3): pure
Python, no geometry. Evaluation is in `tests/kernel/test_datums.py`."""
import pytest

from aicad.core.datums import Datum, DatumPattern, DatumRef, Origin, frame_refs
from aicad.core.directions import DIRECTIONS, direction, direction_name
from aicad.core.features import Box
from aicad.core.graph import EncapsulationError, ModelError, ReservedNameError
from aicad.core.part import Part
from aicad.core.units import Length, UnitError, deg, mm
from aicad.errors import UnknownRoleError

NORMAL_MESSAGE = (
    'normal must be one of "+x", "-x", "+y", "-y", "+z", "-z" or a non-zero (x, y, z), got \'up\''
)


class Bracket(Part):
    h: Length = 7 * mm

    def build(self):
        self.base = Box(30 * mm, 20 * mm, 10 * mm)
        self.level = Datum.offset(self.origin, self.h)
        self.top = Datum.offset(self.base.top, 3 * mm)
        self.side = Datum.frame(at=(0 * mm, 20 * mm, 0 * mm), normal="+y")


# --- directions -----------------------------------------------------------------------------------


def test_the_six_directions_are_unit_axes():
    assert DIRECTIONS == {
        "+x": (1.0, 0.0, 0.0), "-x": (-1.0, 0.0, 0.0), "+y": (0.0, 1.0, 0.0),
        "-y": (0.0, -1.0, 0.0), "+z": (0.0, 0.0, 1.0), "-z": (0.0, 0.0, -1.0),
    }
    for name, v in DIRECTIONS.items():
        assert direction(name, "normal", None) == v
        assert direction_name(v) == name


def test_a_tuple_direction_is_normalised():
    assert direction((0, 3, 4), "normal", None) == pytest.approx((0.0, 0.6, 0.8))
    assert direction((0.0, 0.0, -2.5), "normal", None) == (0.0, 0.0, -1.0)
    assert direction_name((0.0, 0.6, 0.8)) == "(0, 0.6, 0.8)"
    assert direction_name((0.0, 0.0, -1.0)) == "-z"


@pytest.mark.parametrize("bad", ["up", "z", "+X", (0, 0, 0), (1, 2), (1, 2, 3, 4), (True, 0, 0), ("1", 0, 0),
                                 (float("nan"), 0, 0), (float("inf"), 0, 0), None, 3, (0 * mm, 0 * mm, 1 * mm)])
def test_anything_else_is_bad_feature_args(bad):
    with pytest.raises(ModelError) as info:
        direction(bad, "normal", "f.py:3")
    assert info.value.code == "bad-feature-args"
    assert info.value.source == "f.py:3"
    assert info.value.message.startswith('normal must be one of "+x", "-x", "+y", "-y", "+z", "-z" or a non-zero')


def test_the_message_names_the_bad_value():
    with pytest.raises(ModelError) as info:
        direction("up", "normal", None)
    assert info.value.message == NORMAL_MESSAGE


# --- the origin ---------------------------------------------------------------------------------


def test_every_part_has_its_own_origin():
    part = Bracket()
    origin = part.origin
    assert isinstance(origin, Origin) and isinstance(origin, Datum)
    assert origin.path == "bracket.origin"
    assert origin.name == "origin" and origin.owner is part
    assert part.origin is origin  # made once, lazily
    assert Bracket().origin is not origin


def test_the_origin_is_never_a_feature():
    part = Bracket()
    assert part.origin not in part.features
    assert [f.name for f in part.features] == ["base", "level", "top", "side"]


def test_the_origin_of_a_child_is_under_the_child():
    class Holder(Part):
        def build(self):
            self.bracket = Bracket()

    holder = Holder()
    assert holder.bracket.origin.path == "holder.bracket.origin"


def test_assigning_origin_is_reserved():
    class Clobber(Part):
        def build(self):
            self.origin = Box(1 * mm, 1 * mm, 1 * mm)

    with pytest.raises(ReservedNameError) as info:
        Clobber().record()
    assert info.value.code == "reserved-name"
    assert info.value.message == (
        "'origin' is reserved by aicad (it is every node's own origin datum); use a different attribute, e.g. 'base'"
    )


def test_a_param_named_origin_is_reserved():
    with pytest.raises(ReservedNameError) as info:
        class Named(Part):
            origin: Length = 2 * mm

    assert info.value.code == "reserved-name"


def test_the_origin_cannot_be_reassigned_as_a_feature():
    class Alias(Part):
        def build(self):
            self.zero = self.origin

    with pytest.raises(ModelError) as info:
        Alias().record()
    assert info.value.code == "duplicate-name"


# --- datums ---------------------------------------------------------------------------------------


def test_datums_are_features_in_timeline_order():
    part = Bracket()
    level, top, side = part.level, part.top, part.side
    assert all(isinstance(d, Datum) for d in (level, top, side))
    assert part.features.index(level) < part.features.index(top) < part.features.index(side)
    assert level.path == "bracket.level"
    assert type(level).ROLES == ()


def test_a_datum_is_frozen_after_record():
    part = Bracket()
    with pytest.raises(ModelError) as info:
        part.level.h = 3.0
    assert info.value.code == "frozen-feature"


def test_offset_needs_a_length():
    class Bare(Part):
        def build(self):
            self.d = Datum.offset(self.origin, 5)

    with pytest.raises(UnitError) as info:
        Bare().record()
    assert info.value.code == "unit-mismatch"


def test_offset_may_be_zero_or_negative():
    class Signed(Part):
        def build(self):
            self.a = Datum.offset(self.origin, 0 * mm)
            self.b = Datum.offset(self.origin, -4 * mm)

    part = Signed()
    assert (part.a.h, part.b.h) == (0.0, -4.0)


def test_frame_with_a_bad_normal_is_bad_feature_args():
    class Up(Part):
        def build(self):
            self.d = Datum.frame(normal="up")

    with pytest.raises(ModelError) as info:
        Up().record()
    assert info.value.code == "bad-feature-args"
    assert info.value.message == NORMAL_MESSAGE


def test_frame_checks_units():
    with pytest.raises(UnitError):
        Datum.frame(at=(0, 0 * mm, 0 * mm))
    with pytest.raises(UnitError):
        Datum.frame(turn=90)
    with pytest.raises(ModelError) as info:
        Datum.frame(at=(0 * mm, 0 * mm))
    assert info.value.code == "bad-feature-args"


def test_frame_defaults():
    d = Datum.frame()
    assert d.ref is None and d.at == (0.0, 0.0, 0.0) and d.normal == (0.0, 0.0, 1.0) and d.turn == 0.0
    d = Datum.frame(at=(1 * mm, 2 * mm, 3 * mm), normal=(0, 0, -2), turn=30 * deg)
    assert d.at == (1.0, 2.0, 3.0) and d.normal == (0.0, 0.0, -1.0) and d.turn == 30.0


def test_a_bare_datum_cannot_be_made():
    with pytest.raises(ModelError) as info:
        Datum()
    assert info.value.code == "bad-feature-args"
    assert "Datum.offset" in info.value.message


@pytest.mark.parametrize("plane", [5 * mm, "top", None])
def test_offset_needs_a_frame_reference(plane):
    with pytest.raises(ModelError) as info:
        Datum.offset(plane, 1 * mm)
    assert info.value.code == "bad-feature-args"


# --- datum patterns -------------------------------------------------------------------------------


class Shelves(Part):
    def build(self):
        self.levels = Datum.offsets(self.origin, [100 * mm, 200 * mm, 300 * mm])


def test_offsets_is_an_indexed_pattern():
    part = Shelves()
    levels = part.levels
    assert isinstance(levels, DatumPattern) and isinstance(levels, Datum)
    assert levels.count == 3 and levels.indices() == [0, 1, 2]
    ref = levels[2]
    assert isinstance(ref, DatumRef) and ref.datum is levels and ref.index == 2
    assert str(ref) == "shelves.levels[2]"
    tail = levels[1:]
    assert isinstance(tail, list) and len(tail) == 2 and [r.index for r in tail] == [1, 2]
    assert all(isinstance(r, DatumRef) for r in tail)
    assert levels[-1].index == 2


def test_an_index_out_of_range_is_unknown_role():
    part = Shelves()
    with pytest.raises(UnknownRoleError) as info:
        part.levels[5]
    assert info.value.code == "unknown-role"
    assert "levels has 3 datums (0-2)" in info.value.message


def test_a_non_integer_index_is_bad():
    part = Shelves()
    for bad in ("a", 1.0, True):
        with pytest.raises(UnknownRoleError):
            part.levels[bad]


def test_offsets_needs_heights():
    with pytest.raises(ModelError) as info:
        Datum.offsets(Shelves().origin, [])
    assert info.value.code == "bad-feature-args"
    with pytest.raises(UnitError):
        Datum.offsets(Shelves().origin, [1 * mm, 2])


def test_offsets_of_an_empty_list_in_build():
    class Empty(Part):
        def build(self):
            self.levels = Datum.offsets(self.origin, [])

    with pytest.raises(ModelError) as info:
        Empty().record()
    assert info.value.code == "bad-feature-args"


def test_frame_refs_expands_patterns_and_slices():
    part = Shelves()
    levels = part.levels
    assert [(r.datum, r.index) for r in frame_refs(levels, "plane", None)] == [(levels, 0), (levels, 1), (levels, 2)]
    assert [(r.datum, r.index) for r in frame_refs(levels[1:], "plane", None)] == [(levels, 1), (levels, 2)]
    assert [(r.datum, r.index) for r in frame_refs(levels[0], "plane", None)] == [(levels, 0)]
    assert [(r.datum, r.index) for r in frame_refs(part.origin, "plane", None)] == [(part.origin, None)]


def test_a_datum_on_a_pattern_needs_one_level():
    class Above(Part):
        def build(self):
            self.levels = Datum.offsets(self.origin, [1 * mm, 2 * mm])
            self.ok = Datum.offset(self.levels[1], 5 * mm)
            self.bad = Datum.offset(self.levels, 5 * mm)

    with pytest.raises(ModelError) as info:
        Above().record()
    assert info.value.code == "bad-feature-args"
    assert "levels[i]" in info.value.message


# --- encapsulation and timeline -------------------------------------------------------------------


def test_a_datum_of_a_childs_face_is_encapsulation():
    class Peek(Part):
        def build(self):
            self.bracket = Bracket()
            self.d = Datum.offset(self.bracket.base.top, 1 * mm)

    with pytest.raises(EncapsulationError) as info:
        Peek().record()
    assert info.value.code == "encapsulation"
    assert "internal to peek.bracket" in info.value.message


def test_a_datum_of_a_childs_datum_or_origin_is_encapsulation():
    class PeekDatum(Part):
        def build(self):
            self.bracket = Bracket()
            self.d = Datum.offset(self.bracket.level, 1 * mm)

    class PeekOrigin(Part):
        def build(self):
            self.bracket = Bracket()
            self.d = Datum.frame(ref=self.bracket.origin)

    for cls in (PeekDatum, PeekOrigin):
        with pytest.raises(EncapsulationError):
            cls().record()


def test_a_datum_of_a_later_features_face_is_timeline_order():
    class Backwards(Part):
        def build(self):
            self.d = Datum.offset(self.origin, 1 * mm)
            self.b = Box(5 * mm, 5 * mm, 5 * mm)
            self.d.plane = self.b.top  # after assignment, as `.on()` may be

    with pytest.raises(ModelError) as info:
        Backwards().record()
    assert info.value.code == "timeline-order"
    assert "backwards.d uses backwards.b.top, which is not earlier in the timeline" in info.value.message


def test_a_datum_of_a_later_datum_is_timeline_order():
    class Backwards(Part):
        def build(self):
            self.d = Datum.offset(self.origin, 1 * mm)
            self.e = Datum.offset(self.origin, 2 * mm)
            self.d.plane = self.e

    with pytest.raises(ModelError) as info:
        Backwards().record()
    assert info.value.code == "timeline-order"


def test_inputs_are_the_face_refs_used():
    part = Bracket()
    assert [str(r) for r in part.top.inputs()] == ["bracket.base.top"]
    assert [str(r) for r in part.level.inputs()] == ["bracket.origin"]  # checked for encapsulation too
    assert part.side.inputs() == []

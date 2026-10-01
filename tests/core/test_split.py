"""`Split` as recorded (M2b Task 5, spec §3.4): pure Python, no geometry.
Evaluation is in `tests/kernel/test_split.py`."""
import pytest

from aicad import Assembly, Box, Cylinder, Datum, Part, Split, mm
from aicad.core.graph import EncapsulationError, ModelError, PieceRef, Ref
from aicad.errors import UnknownRoleError
from aicad.refs.tags import Tag


class Post(Part):
    def build(self):
        self.base = Box(40 * mm, 40 * mm, 100 * mm)
        self.levels = Datum.offsets(self.origin, [10 * mm, 20 * mm, 30 * mm, 40 * mm, 50 * mm])
        self.knee = Datum.offset(self.origin, 15 * mm)
        self.split = Split([self.base.side["+u"], self.base.side["+v"]], at=self.knee)


def _error(part_cls) -> ModelError:
    with pytest.raises(ModelError) as info:
        part_cls().record()
    return info.value


def test_split_records_its_faces_and_plane():
    p = Post().record()
    assert p.split.faces[0].tag == Tag(p.base, "side", key="+u")
    assert p.split.faces[1].tag == Tag(p.base, "side", key="+v")
    assert p.split.at.datum is p.knee
    assert [str(r) for r in p.split.inputs()] == ["post.base.right", "post.base.back", "post.knee"]


def test_one_ref_is_one_face_list():
    class One(Part):
        def build(self):
            self.base = Box(40 * mm, 40 * mm, 100 * mm)
            self.split = Split(self.base.side, at=self.origin)

    p = One().record()
    assert len(p.split.faces) == 1 and p.split.faces[0].tag == Tag(p.base, "side")


def test_at_a_datum_pattern_is_bad_feature_args():
    class Bad(Part):
        def build(self):
            self.base = Box(40 * mm, 40 * mm, 100 * mm)
            self.levels = Datum.offsets(self.origin, [10 * mm, 20 * mm, 30 * mm, 40 * mm, 50 * mm])
            self.split = Split(self.base.side["+u"], at=self.levels)

    err = _error(Bad)
    assert err.code == "bad-feature-args"
    assert "Split at= needs one plane; got 5 frames: use levels[i]" in err.message


def test_at_a_list_is_bad_feature_args():
    class Bad(Part):
        def build(self):
            self.base = Box(40 * mm, 40 * mm, 100 * mm)
            self.split = Split(self.base.side["+u"], at=[self.origin, self.base.top])

    err = _error(Bad)
    assert err.code == "bad-feature-args"
    assert "Split at= needs one plane; got 2 frames: use one of them" in err.message


def test_at_a_box_is_bad_feature_args():
    class Bad(Part):
        def build(self):
            self.base = Box(40 * mm, 40 * mm, 100 * mm)
            self.split = Split(self.base.side["+u"], at=self.base)

    err = _error(Bad)
    assert err.code == "bad-feature-args"
    assert "got a Box" in err.message


@pytest.mark.parametrize("faces", [[], "top", 3, [None]])
def test_faces_that_are_not_face_refs_are_bad_feature_args(faces):
    class Bad(Part):
        def build(self):
            self.base = Box(40 * mm, 40 * mm, 100 * mm)
            self.split = Split(faces, at=self.origin)

    assert _error(Bad).code == "bad-feature-args"


def test_a_datum_as_a_face_is_bad_feature_args():
    class Bad(Part):
        def build(self):
            self.base = Box(40 * mm, 40 * mm, 100 * mm)
            self.knee = Datum.offset(self.origin, 15 * mm)
            self.split = Split(self.knee, at=self.origin)

    assert _error(Bad).code == "bad-feature-args"


def test_a_later_features_face_is_timeline_order():
    class Backwards(Part):
        def build(self):
            self.base = Box(40 * mm, 40 * mm, 100 * mm)
            self.split = Split(self.base.side["+u"], at=self.origin)
            self.later = Box(10 * mm, 10 * mm, 10 * mm).on(self.base.top)
            self.split.faces = (self.later.side["+u"],)

    err = _error(Backwards)
    assert err.code == "timeline-order"
    assert "backwards.split uses backwards.later.right, which is not earlier in the timeline" in err.message


def test_a_later_datum_is_timeline_order():
    class Backwards(Part):
        def build(self):
            self.base = Box(40 * mm, 40 * mm, 100 * mm)
            self.split = Split(self.base.side["+u"], at=self.origin)
            self.knee = Datum.offset(self.origin, 15 * mm)
            self.split.at = self.knee

    assert _error(Backwards).code == "timeline-order"


class Leg(Part):
    def build(self):
        self.base = Box(10 * mm, 10 * mm, 10 * mm)


def test_a_childs_face_is_encapsulation():
    class Peek(Part):
        def build(self):
            self.base = Box(40 * mm, 40 * mm, 100 * mm)
            self.leg = Leg()
            self.split = Split(self.leg.base.side["+u"], at=self.origin)

    with pytest.raises(EncapsulationError) as info:
        Peek().record()
    assert info.value.code == "encapsulation"


def test_a_childs_datum_is_encapsulation():
    class Peek(Part):
        def build(self):
            self.base = Box(40 * mm, 40 * mm, 100 * mm)
            self.leg = Leg()
            self.split = Split(self.base.side["+u"], at=self.leg.origin)

    with pytest.raises(EncapsulationError):
        Peek().record()


def test_pieces_of_a_ref_are_sourced_refs():
    p = Post().record()
    piece = p.split.below(p.base.side["+u"])
    assert type(piece) is Ref
    assert piece.tag == Tag(p.split, "below", source=Tag(p.base, "side", key="+u"))
    assert piece.tag.source == p.base.side["+u"].tag
    assert str(piece) == "post.split.below[post.base.right]"
    assert p.split.above(p.base.side).tag == Tag(p.split, "above", source=Tag(p.base, "side"))


def test_every_piece_on_a_side_is_a_piece_ref_with_no_source():
    p = Post().record()
    for side in ("below", "above"):
        ref = getattr(p.split, side)
        assert isinstance(ref, PieceRef)
        assert ref.tag == Tag(p.split, side) and ref.tag.source is None
        assert str(ref) == f"post.split.{side}"


def test_a_piece_of_something_else_is_bad_feature_args():
    p = Post().record()
    with pytest.raises(ModelError) as info:
        p.split.below("side")
    assert info.value.code == "bad-feature-args"


def test_an_unknown_role_lists_below_and_above():
    p = Post().record()
    with pytest.raises(UnknownRoleError, match=r"faces: below, above"):
        p.split.top


def test_pieces_feed_later_features_as_inputs():
    class Later(Part):
        def build(self):
            self.base = Box(40 * mm, 40 * mm, 100 * mm)
            self.knee = Datum.offset(self.origin, 15 * mm)
            self.split = Split(self.base.side["+u"], at=self.knee)
            self.boss = Cylinder(2 * mm, 3 * mm).on(self.split.above(self.base.side["+u"]))

    p = Later().record()
    tags = [r.tag for r in p.boss.inputs()]
    assert Tag(p.split, "above", source=Tag(p.base, "side", key="+u")) in tags
    assert Tag(p.base, "side", key="+u") in tags


def test_an_assembly_cannot_record_a_split():
    class Kit(Assembly):
        def build(self):
            self.leg = Leg()
            self.split = Split(self.leg.base.top, at=self.origin)

    err = _error(Kit)
    assert err.code == "assembly-feature"
    assert str(err).startswith("kit.split: an Assembly has no body, so it cannot record the Split 'split'")

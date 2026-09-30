"""`Draft` as recorded (M2b Task 6, spec §3.4): pure Python, no geometry.
Evaluation is in `tests/kernel/test_draft.py`."""
import pytest

from aicad import Assembly, Box, Datum, Draft, Part, Split, deg, mm
from aicad.core.graph import ModelError, Ref
from aicad.core.units import UnitError
from aicad.errors import UnknownRoleError
from aicad.refs.tags import Tag


class Post(Part):
    def build(self):
        self.base = Box(40 * mm, 40 * mm, 100 * mm)
        self.levels = Datum.offsets(self.origin, [10 * mm, 20 * mm, 30 * mm])
        self.knee = Datum.offset(self.origin, 15 * mm)
        self.split = Split([self.base.side["+u"], self.base.side["+v"]], at=self.knee)
        self.draft = Draft(self.split.below, 2 * deg, neutral=self.knee)


def _error(part_cls):
    with pytest.raises((ModelError, UnitError)) as info:
        part_cls().record()
    return info.value


def test_draft_records_its_faces_angle_and_neutral_plane():
    p = Post().record()
    assert [r.tag for r in p.draft.face_refs] == [p.split.below.tag]
    assert p.draft.angle == 2.0
    assert p.draft.neutral.datum is p.knee
    assert [str(r) for r in p.draft.inputs()] == ["post.split.below", "post.knee"]


def test_draft_faces_is_its_one_role():
    p = Post().record()
    assert Draft.ROLES == ("faces",)
    assert isinstance(p.draft.faces, Ref) and p.draft.faces.tag == Tag(p.draft, "faces")
    assert str(p.draft.faces) == "post.draft.faces"
    with pytest.raises(UnknownRoleError, match=r"faces: faces"):
        p.draft.top


def test_a_list_of_faces():
    class Two(Part):
        def build(self):
            self.base = Box(40 * mm, 40 * mm, 100 * mm)
            self.draft = Draft([self.base.side["+u"], self.base.side["+v"]], -3 * deg, neutral=self.origin)

    p = Two().record()
    assert [f.tag for f in p.draft.face_refs] == [Tag(p.base, "side", key="+u"), Tag(p.base, "side", key="+v")]
    assert p.draft.angle == -3.0


@pytest.mark.parametrize("angle", [95 * deg, 90 * deg, -90 * deg, -120 * deg])
def test_an_angle_of_90deg_or_more_is_bad_feature_args(angle):
    class Steep(Part):
        def build(self):
            self.base = Box(40 * mm, 40 * mm, 100 * mm)
            self.draft = Draft(self.base.side["+u"], angle, neutral=self.origin)

    err = _error(Steep)
    assert err.code == "bad-feature-args"
    assert f"Draft angle must be between -90deg and 90deg, got {angle.value:g}deg" in err.message


def test_95deg_reads_as_the_brief_says():
    class Steep(Part):
        def build(self):
            self.base = Box(40 * mm, 40 * mm, 100 * mm)
            self.draft = Draft(self.base.side["+u"], 95 * deg, neutral=self.origin)

    assert "Draft angle must be between -90deg and 90deg, got 95deg" in _error(Steep).message


def test_a_length_angle_is_unit_mismatch():
    class Mm(Part):
        def build(self):
            self.base = Box(40 * mm, 40 * mm, 100 * mm)
            self.draft = Draft(self.base.side["+u"], 2 * mm, neutral=self.origin)

    err = _error(Mm)
    assert err.code == "unit-mismatch"
    assert "Draft angle" in err.message


def test_neutral_a_datum_pattern_is_bad_feature_args():
    class Bad(Post):
        def build(self):
            self.base = Box(40 * mm, 40 * mm, 100 * mm)
            self.levels = Datum.offsets(self.origin, [10 * mm, 20 * mm, 30 * mm])
            self.draft = Draft(self.base.side["+u"], 2 * deg, neutral=self.levels)

    err = _error(Bad)
    assert err.code == "bad-feature-args"
    assert "Draft neutral= needs one plane; got 3 frames: use levels[i]" in err.message


def test_neutral_a_list_is_bad_feature_args():
    class Bad(Part):
        def build(self):
            self.base = Box(40 * mm, 40 * mm, 100 * mm)
            self.draft = Draft(self.base.side["+u"], 2 * deg, neutral=[self.origin, self.base.top])

    err = _error(Bad)
    assert err.code == "bad-feature-args"
    assert "Draft neutral= needs one plane; got 2 frames: use one of them" in err.message


@pytest.mark.parametrize("faces", [[], "top", 3, [None]])
def test_faces_that_are_not_face_refs_are_bad_feature_args(faces):
    class Bad(Part):
        def build(self):
            self.base = Box(40 * mm, 40 * mm, 100 * mm)
            self.draft = Draft(faces, 2 * deg, neutral=self.origin)

    assert _error(Bad).code == "bad-feature-args"


def test_a_datum_as_a_face_is_bad_feature_args():
    class Bad(Part):
        def build(self):
            self.base = Box(40 * mm, 40 * mm, 100 * mm)
            self.knee = Datum.offset(self.origin, 15 * mm)
            self.draft = Draft(self.knee, 2 * deg, neutral=self.origin)

    assert _error(Bad).code == "bad-feature-args"


def test_a_later_neutral_datum_is_timeline_order():
    class Backwards(Part):
        def build(self):
            self.base = Box(40 * mm, 40 * mm, 100 * mm)
            self.draft = Draft(self.base.side["+u"], 2 * deg, neutral=self.origin)
            self.knee = Datum.offset(self.origin, 15 * mm)
            self.draft.neutral = self.knee

    assert _error(Backwards).code == "timeline-order"


class Leg(Part):
    def build(self):
        self.base = Box(10 * mm, 10 * mm, 10 * mm)


def test_an_assembly_cannot_record_a_draft():
    class Kit(Assembly):
        def build(self):
            self.leg = Leg()
            self.draft = Draft(self.leg.base.top, 2 * deg, neutral=self.origin)

    err = _error(Kit)
    assert err.code == "assembly-feature"
    assert str(err).startswith("kit.draft: an Assembly has no body, so it cannot record the Draft 'draft'")

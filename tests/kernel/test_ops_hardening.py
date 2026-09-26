"""Milestone 0 carry-overs: dedupe by IsSame, single boolean build,
merge fallback, and derived-face sources."""
import pytest

from aicad.kernel import ops
from aicad.kernel.faces import edges_of_keys, faces_of, is_planar
from aicad.kernel.ops import _shape_or_raise, box, cut, fillet, fuse
from aicad.kernel.tagged import KernelOpError
from aicad.refs.tags import Tag, between


class FakeOp:
    def __init__(self, done=True):
        self.builds, self.done = 0, done

    def Build(self):
        self.builds += 1

    def IsDone(self):
        return self.done

    def Shape(self):
        return "shape"


def test_shape_or_raise_skips_build_when_asked():
    op = FakeOp()
    assert _shape_or_raise(op, "f", "msg", build=False, check=False) == "shape"
    assert op.builds == 0


def test_shape_or_raise_builds_by_default_and_checks_done():
    op = FakeOp(done=False)
    with pytest.raises(KernelOpError, match="f: msg"):
        _shape_or_raise(op, "f", "msg")
    assert op.builds == 1


def test_edges_of_adjacent_faces_are_deduped():
    b = box("base", 10, 20, 30)
    keys = [*b.ref("base", "top"), *b.ref("base", "front")]
    assert len(edges_of_keys(keys)) == 7  # 4 + 4, minus the shared edge


def test_fuse_keeps_unmerged_union_when_merge_is_invalid(monkeypatch):
    verdicts = iter([True, False])  # the boolean result is valid, the merge is not
    monkeypatch.setattr(ops, "is_valid", lambda shape: next(verdicts))
    part = fuse(box("a", 10, 10, 10), box("b", 10, 10, 10, at=(10, 0, 0)), "join")
    assert len(part.ref("a", "top")) == 1
    assert not part.ref("a", "top").one().face.IsSame(part.ref("b", "top").one().face)


def test_fillet_face_between_two_tagged_faces():
    base = box("base", 40, 30, 20)
    part = fillet(base, edges_of_keys(base.ref("base", "top")), 3, "round")
    face = part.ref("round", "face", between(Tag("base", "top"), Tag("base", "front"))).one().face
    assert not is_planar(face)
    assert len(part.ref("round", "faces")) == 4


def test_feature_identity_may_be_any_hashable():
    node = object()
    b = box(node, 10, 10, 10)
    assert len(b.ref(node, "top")) == 1


def test_shape_or_raise_rejects_invalid_result(monkeypatch):
    monkeypatch.setattr(ops, "is_valid", lambda shape: False)
    with pytest.raises(KernelOpError, match="f: msg: result is not a valid solid"):
        _shape_or_raise(FakeOp(), "f", "msg")


def test_cut_that_misses_raises_no_effect():
    base = box("base", 10, 10, 10)
    with pytest.raises(KernelOpError) as exc:
        cut(base, box("tool", 2, 2, 2, at=(20, 20, 20)), "miss")
    assert exc.value.code == "no-effect"


def test_fuse_of_contained_solid_raises_no_effect():
    base = box("base", 10, 10, 10)
    with pytest.raises(KernelOpError) as exc:
        fuse(base, box("inner", 2, 2, 2, at=(4, 4, 4)), "inner")
    assert exc.value.code == "no-effect"


def test_shape_or_raise_rejects_inside_out_solid(monkeypatch):
    """Found by fuzzing: BRepCheck passes an inside-out solid (negative volume)."""
    monkeypatch.setattr(ops, "is_valid", lambda shape: True)
    monkeypatch.setattr(ops, "volume", lambda shape: -433.0)
    with pytest.raises(KernelOpError, match="f: msg: result is not a valid solid"):
        _shape_or_raise(FakeOp(), "f", "msg")

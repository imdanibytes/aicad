"""Milestone 0 carry-overs: dedupe by IsSame, single boolean build,
merge fallback, and derived-face sources."""
import pytest

from aicad.kernel import ops
from aicad.kernel.faces import edges_of_keys, faces_of, is_planar, volume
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


# --- M2b Task 2, fix round 2: effect and direction thresholds -----------------------------------------


@pytest.mark.parametrize("side, size", [(1000, 0.5), (100, 0.05)])
def test_a_small_feature_on_a_big_body_has_an_effect(side, size):
    """The effect is judged against the tool, not the body: a 0.5mm boss on
    a 1m cube (0.125mm3, under 1e-9 of the cube) and a 0.05mm one on a
    100mm cube each change the body."""
    base = box("base", side, side, side)
    boss = fuse(base, box("boss", size, size, size, at=(0, 0, side)), "boss")
    assert volume(boss.shape) - side ** 3 == pytest.approx(size ** 3, abs=1e-6)  # float rounding of 1e9mm3: 1.2e-7
    assert len(boss.ref("boss", "top")) == 1
    pocket = cut(base, box("pocket", size, size, size, at=(0, 0, side - size)), "pocket")
    assert side ** 3 - volume(pocket.shape) == pytest.approx(size ** 3, abs=1e-6)  # float rounding of 1e9mm3: 1.2e-7


@pytest.mark.parametrize("side, size", [(1000, 0.5), (100, 0.05), (10, 2)])
def test_a_tool_inside_or_clear_of_a_big_body_still_has_no_effect(side, size):
    base = box("base", side, side, side)
    with pytest.raises(KernelOpError) as exc:
        fuse(base, box("inner", size, size, size, at=(side / 2, side / 2, side / 2)), "inner")
    assert exc.value.code == "no-effect"
    with pytest.raises(KernelOpError) as exc:
        cut(base, box("clear", size, size, size, at=(0, 0, side + size)), "clear")
    assert exc.value.code == "no-effect"


def _noisy_volume(monkeypatch, delta, *exact):
    """`ops.volume` off by `delta` for every shape but `exact` (the body
    and the tool), as the default-accuracy volume is on a freeform body."""
    real = ops.volume
    monkeypatch.setattr(ops, "volume", lambda s: real(s) if any(s.IsSame(e) for e in exact) else real(s) + delta)


def test_a_direction_trip_from_volume_noise_is_rechecked_precisely(monkeypatch):
    """Where the default volumes say a fuse lost material, the exact
    volumes are asked before refusing."""
    base, boss = box("base", 100, 100, 100), box("boss", 1, 1, 1, at=(0, 0, 100))
    _noisy_volume(monkeypatch, -1.5, base.shape, boss.shape)  # reads as a 0.5mm3 loss
    part = fuse(base, boss, "boss")
    assert len(part.ref("boss", "top")) == 1


def test_a_fuse_losing_less_than_a_billionth_of_a_big_body_is_refused():
    """A 1m cube that comes back 0.125mm3 short (1/8e9 of it) from a fuse
    has lost material: the tolerance on a body of planes is 1e-12 of it
    (its exact volume's noise is float rounding), not 1e-9."""
    base = box("base", 1000, 1000, 1000)
    short = cut(base, box("nick", 0.5, 0.5, 0.5, at=(0, 0, 999.5)), "nick")
    with pytest.raises(KernelOpError) as exc:
        ops._require_direction(base.shape, short.shape, "f", "fuse", 1)
    assert exc.value.code == "feature-failed"
    assert "boolean fuse failed: the result has less material than the body" in exc.value.message
    ops._require_direction(base.shape, base.shape, "f", "fuse", 1)  # unchanged is not a loss


def test_a_freeform_body_keeps_the_freeform_noise():
    """On a filleted, drafted D shape (BSpline fillet faces) a boolean
    re-trims the freeform faces: a 0.01mm cube fused on one changes the
    exact volume by about -1.1e-5mm3 (-1.6e-10 of the body), noise and not
    a lost fuse, so it has no effect. With the analytic bodies' 1e-12
    noise it would be refused as losing material."""
    from OCP.BRepAdaptor import BRepAdaptor_Surface
    from OCP.GeomAbs import GeomAbs_BSplineSurface

    from aicad.kernel import sweeps
    from aicad.kernel.faces import edges_of
    from aicad.kernel.frames import WORLD
    from aicad.kernel.sketch import sketch_face

    body = sweeps.tapered_prism("b", sketch_face("d_shape", {"d": 60, "across_flat": 40}, WORLD), 30, -6)
    body = fillet(body, edges_of(body.shape), 3, "f")
    freeform = [f for f in faces_of(body.shape) if BRepAdaptor_Surface(f).GetType() == GeomAbs_BSplineSurface]
    s = BRepAdaptor_Surface(freeform[2])
    p = s.Value(s.FirstUParameter() + 0.9 * (s.LastUParameter() - s.FirstUParameter()),
                (s.FirstVParameter() + s.LastVParameter()) / 2)
    tool = box("t", 0.01, 0.01, 0.01, at=(p.X() - 0.005, p.Y() - 0.005, p.Z() - 0.005))
    with pytest.raises(KernelOpError) as exc:
        fuse(body, tool, "t")
    assert exc.value.code == "no-effect"

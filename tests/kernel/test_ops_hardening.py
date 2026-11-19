"""Milestone 0 carry-overs: dedupe by IsSame, single boolean build,
merge fallback, and derived-face sources."""
import pytest

from aicad.kernel import op_guards, ops
from aicad.kernel.faces import edges_of_keys, exact_volume, faces_of, is_planar, volume
from aicad.kernel.ops import cylinder, fuse
from aicad.kernel.blend_ops import fillet
from aicad.kernel.op_guards import _shape_or_raise, box, cut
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
    for module in (ops, op_guards):
        monkeypatch.setattr(module, "is_valid", lambda shape: next(verdicts))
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
    monkeypatch.setattr(op_guards, "is_valid", lambda shape: False)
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
    monkeypatch.setattr(op_guards, "is_valid", lambda shape: True)
    monkeypatch.setattr(op_guards, "volume", lambda shape: -433.0)
    # read again exactly (OCCT-150), it is still inside out
    monkeypatch.setattr(op_guards, "volume_props", lambda shape, exact: type("P", (), {"Mass": lambda self: -433.0})())
    with pytest.raises(KernelOpError, match="f: msg: result is not a valid solid"):
        _shape_or_raise(FakeOp(), "f", "msg")


# --- M2b Task 2, fix rounds 2-3: the boolean guards measure tool-sized shapes only -------------------


def _common(a, b):
    """vol(a ∩ b), measured in the test to 1e-10."""
    from OCP.BRepAlgoAPI import BRepAlgoAPI_Common

    return exact_volume(BRepAlgoAPI_Common(a, b).Shape())


def _minus(a, b):
    """vol(a − b), measured in the test to 1e-10."""
    from OCP.BRepAlgoAPI import BRepAlgoAPI_Cut

    return exact_volume(BRepAlgoAPI_Cut(a, b).Shape())


def assert_fused(body, tool, result):
    """The result holds all of the tool."""
    assert _common(result.shape, tool.shape) == pytest.approx(exact_volume(tool.shape), rel=1e-6)


def assert_cut(body, tool, result):
    """The result holds none of the tool, adds nothing, and removed what of
    the body the tool overlapped."""
    assert _common(result.shape, tool.shape) == pytest.approx(0, abs=1e-9)
    assert _minus(result.shape, body.shape) == pytest.approx(0, abs=1e-9)
    assert _minus(body.shape, result.shape) == pytest.approx(_common(body.shape, tool.shape), rel=1e-6)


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


def test_the_effect_has_an_absolute_floor_of_1e_9_mm3():
    """A 0.0009mm cube (7.3e-10mm3) on a 1m cube adds less than 1e-9mm3: no
    effect; a 0.00105mm one (1.16e-9mm3) builds. Without the floor the
    noise would be 1e-6 of the tool, 7e-16mm3."""
    base = box("base", 1000, 1000, 1000)
    for s, op, at in ((0.0009, fuse, (300, 300, 1000)), (0.0009, cut, (300, 300, 1000 - 0.0009))):
        with pytest.raises(KernelOpError) as exc:
            op(base, box("t", s, s, s, at=at), "t")
        assert exc.value.code == "no-effect"
    s = 0.00105
    assert_fused(base, (t := box("t", s, s, s, at=(300, 300, 1000))), fuse(base, t, "t"))
    assert_cut(base, (t := box("t", s, s, s, at=(300, 300, 1000 - s))), cut(base, t, "t"))


def test_the_guards_never_read_the_body_volume(monkeypatch):
    """Differencing body volumes put the noise on the body's scale (fix
    round 3): here `volume()` is wildly off, and the guards do not care."""
    real = ops.volume
    for module in (ops, op_guards):
        monkeypatch.setattr(module, "volume", lambda s: 1.5 * real(s) + 1000)
    base = box("base", 100, 100, 100)
    assert_fused(base, (t := box("t", 1, 1, 1, at=(0, 0, 100))), fuse(base, t, "t"))
    assert_cut(base, (t := box("t", 1, 1, 1, at=(0, 0, 99))), cut(base, t, "t"))
    with pytest.raises(KernelOpError) as exc:
        fuse(base, box("t", 1, 1, 1, at=(50, 50, 50)), "t")
    assert exc.value.code == "no-effect"


def test_a_result_that_lost_the_tool_is_feature_failed_before_no_effect():
    """A fuse whose result lacks the tool, or a cut whose result still holds
    it, is `feature-failed` even where the body is unchanged (which would
    otherwise read as `no-effect`)."""
    base, boss = box("base", 10, 10, 10), box("boss", 2, 2, 2, at=(0, 0, 10))
    with pytest.raises(KernelOpError) as exc:
        op_guards._require_sound(base.shape, boss.shape, base.shape, "f", "fuse")
    assert exc.value.code == "feature-failed"
    assert exc.value.message == "boolean fuse failed: the fuse lost part of the tool (8mm3 of 8mm3)"
    nick = box("nick", 2, 2, 2, at=(0, 0, 8))
    with pytest.raises(KernelOpError) as exc:
        op_guards._require_sound(base.shape, nick.shape, base.shape, "f", "cut")
    assert exc.value.code == "feature-failed"
    assert exc.value.message == "boolean cut failed: the cut left material inside the tool (8mm3 of 8mm3)"
    # a tool that would have had no effect, in a result that is wrong: feature-failed first
    inner = box("inner", 2, 2, 2, at=(4, 4, 4))
    hollowed = cut(base, inner, "hollow")
    with pytest.raises(KernelOpError) as exc:
        op_guards._require_sound(base.shape, inner.shape, hollowed.shape, "f", "fuse")
    assert exc.value.code == "feature-failed"
    clear = box("clear", 2, 2, 2, at=(0, 0, 12))
    with pytest.raises(KernelOpError) as exc:
        op_guards._require_sound(base.shape, clear.shape, fuse(base, box("post", 2, 2, 4, at=(0, 0, 10)), "post").shape,
                           "f", "cut")
    assert exc.value.code == "feature-failed"


def test_an_add_pattern_of_overlapping_tools_is_checked_as_one_tool():
    """The guard's tool must not overlap itself: overlapping instances are
    fused first (a Common with an overlapping compound is undefined)."""
    base = box("base", 20, 20, 5)
    a, b = box("p", 4, 4, 3, at=(2, 2, 5)), box("q", 4, 4, 3, at=(4, 4, 5))
    part = fuse(base, [a, b], "pair")
    assert volume(part.shape) == pytest.approx(2000 + 3 * (16 + 16 - 4), rel=1e-12)


def _drafted_d_shape(scale):
    """A D shape widened 6deg and filleted all round: BSpline fillets."""
    from aicad.kernel import sweeps
    from aicad.kernel.faces import edges_of
    from aicad.kernel.frames import WORLD
    from aicad.kernel.sketch import sketch_face

    body = sweeps.tapered_prism("b", sketch_face("d_shape", {"d": 60 * scale, "across_flat": 40 * scale}, WORLD),
                                30 * scale, -6)
    return fillet(body, edges_of(body.shape), 3 * scale, "f")


@pytest.mark.parametrize("size", [1.0, 2.0])
def test_a_small_boss_and_pocket_on_a_big_filleted_part_build(size):
    """On a 300mm drafted, filleted D shape (8.5e6mm3), 1-2mm bosses and
    pockets were `no-effect` at a noise of 1e-6 of the body (fix round 2)."""
    body = _drafted_d_shape(5)
    top = 150
    boss = box("boss", size, size, size, at=(0, 0, top))
    assert_fused(body, boss, fuse(body, boss, "boss"))
    pocket = box("pocket", size, size, size, at=(0, 0, top - size))
    assert_cut(body, pocket, cut(body, pocket, "pocket"))


def _freeform_points(body, per_face):
    """Points spread over each BSpline face of `body`."""
    from OCP.BRepAdaptor import BRepAdaptor_Surface
    from OCP.GeomAbs import GeomAbs_BSplineSurface

    points = []
    for f in faces_of(body.shape):
        s = BRepAdaptor_Surface(f)
        if s.GetType() != GeomAbs_BSplineSurface:
            continue
        for k in range(per_face):
            u = s.FirstUParameter() + (k + 0.5) / per_face * (s.LastUParameter() - s.FirstUParameter())
            p = s.Value(u, (s.FirstVParameter() + s.LastVParameter()) / 2)
            points.append((p.X(), p.Y(), p.Z()))
    return points


def test_tools_straddling_a_fillet_build():
    """Cubes centred on the fillets' BSpline faces, half in the body: every
    fuse holds its tool and adds its outer part, every cut removes its
    inner part (fix round 2 called them all `no-effect`)."""
    body = _drafted_d_shape(1)
    for x, y, z in _freeform_points(body, 1)[::2]:  # every other fillet: each check costs a body-sized boolean
        for s in (0.5,):
            t = box("t", s, s, s, at=(x - s / 2, y - s / 2, z - s / 2))
            inside = _common(body.shape, t.shape)
            assert 0.1 * s ** 3 < inside < 0.9 * s ** 3  # it straddles the surface
            assert_fused(body, t, fuse(body, t, "t"))
            assert_cut(body, t, cut(body, t, "t"))


def test_a_cut_whose_volume_integral_reads_a_gain_builds():
    """The reviewer's q8: a 0.3mm cube cut at the foot of the D shape's
    fillet. OCCT's volume integral of the result read a gain (+0.0057mm3,
    at 1e-10 as at default accuracy), but the result holds nothing outside
    the body and nothing of the tool, and lacks exactly the body's part of
    the tool (a mesh of both agrees: about -0.012mm3). The geometry is
    right; only the integral is off, so the tool-scale guards build it.
    Only the boolean identities are asserted, not OCCT's misreading."""
    body = _drafted_d_shape(1)
    s = 0.3
    t = box("t", s, s, s, at=(26.414 - s / 2, 7.485 - s / 2, 0.008 - s / 2))
    assert_cut(body, t, cut(body, t, "t"))


def _pipe_tee():
    """Two crossing pipes of near-equal radius with two bores: analytic
    faces trimmed by BSpline intersection edges, on which OCCT's default
    volume was off by 1.6e-5 of the body (a cut read as an 18mm3 gain)."""
    tee = cylinder("a", 20, 100, at=(0, 0, -50))
    tee = fuse(tee, cylinder("b", 19.5, 100, at=(-50, 0, 0), axis=(1, 0, 0)), "b")
    tee = cut(tee, cylinder("c", 7, 100, at=(0, -50, 10), axis=(0, 1, 0)), "c")
    return cut(tee, cylinder("d", 5, 100, at=(-50, 0, -3), axis=(1, 0, 0)), "d")


@pytest.mark.parametrize("op, size", [(cut, 2.0), (fuse, 0.5)])
def test_a_tool_on_a_pipe_tee_saddle_is_right(op, size):
    import math

    tee = _pipe_tee()
    z = 14
    x = -math.sqrt(19.75 + z * z)  # on the saddle where the pipes meet
    y = math.sqrt(400 - x * x)
    t = box("t", size, size, size, at=(x - size / 2, y - size / 2, z - size / 2))
    result = op(tee, t, "t")
    (assert_fused if op is fuse else assert_cut)(tee, t, result)
    exact = exact_volume(result.shape) - exact_volume(tee.shape)  # forced exact: the default path is off here
    expected = exact_volume(t.shape) - _common(tee.shape, t.shape) if op is fuse else -_common(tee.shape, t.shape)
    assert exact == pytest.approx(expected, abs=1e-6)

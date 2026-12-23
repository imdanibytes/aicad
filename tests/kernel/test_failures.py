"""Kernel ops must raise KernelOpError, never a raw OCCT exception, and must
never silently no-op. Each case reproduces a failure the whole-branch review
found."""
import pytest

from aicad.kernel.faces import edges_of, edges_of_keys, exact_volume, is_valid, sound_solid
from aicad.kernel.ops import cylinder
from aicad.kernel.blend_ops import fillet, shell
from aicad.kernel.op_guards import box, cut
from aicad.kernel.tagged import KernelOpError


def test_shell_noop_on_solid_box_raises():
    base = box("base", 40, 30, 20)
    with pytest.raises(KernelOpError) as exc:
        shell(base, base.ref("base", "top"), 16, "shell")
    assert exc.value.feature == "shell"
    assert exc.value.code == "no-effect"


@pytest.mark.parametrize("rounded, opened, wall, hollow", [
    ("front", "top", 2, 36 * 26 * 18), ("bottom", "top", 2, 36 * 26 * 18), ("top", "bottom", 3, 34 * 24 * 17)])
def test_a_shell_no_thinner_than_a_round_leaves_a_square_hollow(rounded, opened, wall, hollow):
    """OCCT's shell does nothing, or fails, where the wall is as thick as a round outside it, or thicker: the round has
    no inside (`kernel/shell_rounds.py` makes it)."""
    base = box("base", 40, 30, 20)
    part = fillet(base, edges_of_keys(base.ref("base", rounded)), 2, "round")
    out = shell(part, part.ref("base", opened), wall, "shell")
    assert sound_solid(out.shape)
    assert exact_volume(part.shape) - exact_volume(out.shape) == pytest.approx(hollow, rel=1e-9)


def test_fillet_radius_too_large_raises():
    base = box("base", 40, 30, 20)
    edges = edges_of_keys(base.ref("base", "top"))
    with pytest.raises(KernelOpError) as exc:
        fillet(base, edges, 50, "round")
    assert exc.value.feature == "round"


def test_fillet_all_edges_tags_every_face():
    base = box("base", 40, 30, 20)
    edges = edges_of(base.shape)
    part = fillet(base, edges, 2, "round")
    assert is_valid(part.shape)
    assert all(part.table.faces[key] for key in part.table.faces)
    assert len(part.ref("round", "faces")) == 20


def test_shell_producing_invalid_solid_raises():
    """Found by fuzzing: OCCT reports success but returns an invalid solid."""
    base = box("base", 10, 10, 10)
    holed = cut(base, cylinder("hole", 1, 12, at=(5, 7.5, -1)), "hole")
    with pytest.raises(KernelOpError) as exc:
        shell(holed, holed.ref("base", "bottom"), 1, "shell")
    assert exc.value.feature == "shell"


def test_second_fillet_meeting_first_tags_every_face():
    """Found by fuzzing: where a new fillet runs into an old one, OCCT generates
    a face from an edge that was not filleted; it must still be tagged."""
    from aicad.kernel.faces import edges_of_keys
    base = box("base", 10, 10, 10)
    first = fillet(base, edges_of_keys(base.ref("base", "back")), 0.5, "round1")
    second = fillet(first, edges_of_keys(first.ref("base", "left")), 0.25, "round2")
    assert all(tags for tags in second.table.faces.values())


@pytest.mark.parametrize(
    "make, args, bad",
    [
        (box, ("b", -5, 10, 10), "dx=-5"),  # OCCT raises Standard_Failure
        (box, ("b", 10, 0, 10), "dy=0"),
        (cylinder, ("c", 0, 10), "r=0"),  # OCCT silently builds a degenerate shape
        (cylinder, ("c", 2, -1), "h=-1"),
    ],
)
def test_primitive_with_non_positive_size_raises(make, args, bad):
    with pytest.raises(KernelOpError, match=f"sizes must be positive, got {bad}") as exc:
        make(*args)
    assert exc.value.feature == args[0]


class ShapeOp:
    """A finished builder that returns a fixed shape."""

    def __init__(self, shape):
        self.shape = shape

    def IsDone(self):
        return True

    def Shape(self):
        return self.shape


def test_checked_result_must_be_a_single_solid():
    from aicad.kernel.ops import compound
    from aicad.kernel.op_guards import _shape_or_raise

    two = compound([box("a", 10, 10, 10), box("b", 10, 10, 10, at=(20, 0, 0))]).shape
    with pytest.raises(KernelOpError, match=r"^f: result is not a single solid \(2 solids\)$") as exc:
        _shape_or_raise(ShapeOp(two), "f", "op failed", build=False)
    assert exc.value.code == "invalid-solid"


def test_checked_result_may_be_a_compound_of_one_solid():
    from aicad.kernel.ops import compound
    from aicad.kernel.op_guards import _shape_or_raise

    one = compound([box("a", 10, 10, 10)]).shape
    assert _shape_or_raise(ShapeOp(one), "f", "op failed", build=False) is one


def test_fuse_of_disjoint_solids_raises():
    from aicad.kernel.ops import fuse

    a = box("a", 10, 10, 10)
    with pytest.raises(KernelOpError, match=r"^join: does not touch the body \(result would be 2 separate solids\); features join the body in the order build\(\) assigns them"):
        fuse(a, box("b", 10, 10, 10, at=(20, 0, 0)), "join")


def test_fillet_with_no_edges_raises():
    base = box("base", 10, 10, 10)
    with pytest.raises(KernelOpError, match="round: fillet needs at least one edge") as exc:
        fillet(base, [], 1, "round")
    assert exc.value.code == "feature-failed"


def test_shell_with_no_openings_raises():
    from aicad.refs.faceset import FaceSet
    from aicad.refs.tags import Tag

    base = box("base", 10, 10, 10)
    with pytest.raises(KernelOpError, match="hollow: shell needs at least one opening") as exc:
        shell(base, FaceSet(Tag("base", "gone"), (), None), 1, "hollow")
    assert exc.value.code == "feature-failed"


def test_box_role_queries_are_covered_by_kernel_errors(monkeypatch):
    from aicad.kernel import op_guards

    real = op_guards.BRepPrimAPI_MakeBox

    class Broken:
        def __init__(self, *args):
            self.mb = real(*args)

        def Shape(self):
            return self.mb.Shape()

        def __getattr__(self, name):  # TopFace() etc.
            raise RuntimeError("raw OCCT failure")

    monkeypatch.setattr(op_guards, "BRepPrimAPI_MakeBox", Broken)
    with pytest.raises(KernelOpError, match="b: box failed"):
        box("b", 10, 10, 10)


def test_cylinder_role_loop_is_covered_by_kernel_errors(monkeypatch):
    from aicad.kernel import ops

    def broken(face):
        raise RuntimeError("raw OCCT failure")

    monkeypatch.setattr(ops, "is_planar", broken)
    with pytest.raises(KernelOpError, match="c: cylinder failed"):
        cylinder("c", 2, 10)

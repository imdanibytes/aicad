"""The boolean guards, M2b Task 2 fix round 4 (M2 decision, 2026-09-30):

- a batched pattern checks each instance's own effect, so an instance
  that shares a face with the body (and so keeps its faces) is `no-effect`
  as it is alone (spec §5.2: the batch is the instances one at a time);
- a fuse's loss and effect are measured directly, vol(T − R) and
  vol(T − B), each one tool-sized Cut;
- a result's soundness is judged against the material the boolean acts on
  (vol(B ∩ T) for a cut, vol(T − B) for a fuse), not the tool, whose
  volume a through cut blows up with the body's diagonal;
- a result reaching outside the bounds of the body and the tool is
  `feature-failed`;
- the constants and the "not done" checks are pinned.
"""
import pytest
from OCP.BOPAlgo import BOPAlgo_GlueEnum
from OCP.BRepAlgoAPI import BRepAlgoAPI_Common, BRepAlgoAPI_Cut, BRepAlgoAPI_Fuse
from OCP.collections import List_TopoDS_Shape

from aicad import Box, Extrude, Part, Sketch, mm
from aicad.kernel import feature_apply
from aicad.kernel import nondestructive, op_guards, ops
from aicad.kernel.evaluate import evaluate
from aicad.kernel.faces import exact_volume
from aicad.kernel.ops import compound, fuse
from aicad.kernel.op_guards import box, cut
from aicad.kernel.tagged import KernelOpError, TaggedShape
from aicad.refs.tags import Tag, TagTable


def _minus(a, b):
    return exact_volume(BRepAlgoAPI_Cut(a, b).Shape())


def _common(a, b):
    return exact_volume(BRepAlgoAPI_Common(a, b).Shape())


# --- 1. a batched instance that shares a face with the body -----------------------------------------


class CutFlush(Part):
    """Instance 1 stands just off the base's edge, its side flush with the base's side."""

    def build(self):
        self.base = Box(40 * mm, 40 * mm, 10 * mm)
        self.pockets = Extrude(Sketch.rect(4 * mm, 4 * mm).on(self.base.top).at_each(
            [(0 * mm, 0 * mm), (22 * mm, 0 * mm)]), 2 * mm, cut=True)


class AddFlush(Part):
    """Instance 1 is sunk into the base, its top flush with the base's top."""

    def build(self):
        self.base = Box(40 * mm, 40 * mm, 10 * mm)
        self.blocks = Box(4 * mm, 4 * mm, 2 * mm).on(self.base.top).at_each(
            [(0 * mm, 0 * mm), (10 * mm, 0 * mm, -2 * mm)])


@pytest.mark.parametrize("case, where", [(CutFlush, "does not reach the body"), (AddFlush, "lies inside the body")],
                         ids=["cut", "add"])
@pytest.mark.parametrize("batch", [True, False], ids=["batched", "single"])
def test_an_instance_flush_with_the_body_is_no_effect_batched_as_alone(case, where, batch, monkeypatch):
    monkeypatch.setattr(feature_apply, "BATCH_PATTERNS", batch)
    p = case()
    with pytest.raises(KernelOpError) as info:
        evaluate(p)
    assert info.value.code == "no-effect"
    assert info.value.path == f"{p.features[-1].path}[1]"
    assert where in info.value.message


def _instance(i, *size, at):
    """A box tagged as instance `i` of the pattern feature "pat"."""
    t = box("t", *size, at=at)
    faces = {k: frozenset(Tag("pat", tag.role, index=i) for tag in tags) for k, tags in t.table.faces.items()}
    return TaggedShape(t.shape, TagTable(faces), {})


BASE = (20, 20, 5)
OTHER = ((4, 4, 3), (10, 10, 5))  # an instance standing on the top: it has an effect
FUSE_FIRSTS = {  # the reviewer's pat.py: each first instance alone is no-effect
    "inside, top flush": ((4, 4, 2), (2, 2, 3)),
    "strictly inside": ((4, 4, 2), (2, 2, 1)),
    "a corner, flush on three faces": ((4, 4, 5), (0, 0, 0)),
    "out by a sliver of 1e-7 of the tool": ((4, 4, 2 + 2e-7), (2, 2, 3)),
}


@pytest.mark.parametrize("size, at", FUSE_FIRSTS.values(), ids=FUSE_FIRSTS.keys())
def test_an_add_instance_inside_the_body_is_no_effect_in_a_batch(size, at):
    base = box("base", *BASE)
    first = _instance(0, *size, at=at)
    with pytest.raises(KernelOpError) as alone:
        fuse(base, first, "pat")
    assert alone.value.code == "no-effect"
    with pytest.raises(KernelOpError) as batched:
        fuse(base, [first, _instance(1, *OTHER[0], at=OTHER[1])], "pat")
    assert batched.value.code == "no-effect"
    assert batched.value.path == "pat[0]"
    assert "lies inside the body" in batched.value.message


CUT_FIRSTS = {
    "sits on the top face": ((4, 4, 2), (2, 2, 5)),
    "flush against a side, outside": ((4, 4, 2), (-4, 2, 2)),
}


@pytest.mark.parametrize("size, at", CUT_FIRSTS.values(), ids=CUT_FIRSTS.keys())
def test_a_cut_instance_touching_the_body_is_no_effect_in_a_batch(size, at):
    base = box("base", *BASE)
    first = _instance(0, *size, at=at)
    with pytest.raises(KernelOpError) as alone:
        cut(base, first, "pat")
    assert alone.value.code == "no-effect"
    tools = [first, _instance(1, 4, 4, 3, at=(10, 10, 3))]
    result = cut(base, compound(tools), "pat")  # as `extrude_cut` does a batch
    with pytest.raises(KernelOpError) as batched:
        op_guards._require_each_effect(result, base.shape, tools, "pat", "cut")
    assert batched.value.code == "no-effect"
    assert batched.value.path == "pat[0]"
    assert "does not reach the body" in batched.value.message


def test_an_instance_inside_an_earlier_one_is_no_effect_in_a_batch():
    """One at a time, instance 1 (inside instance 0, flush with its
    bottom and sides) adds nothing: its effect is judged after the
    instances before it, not only against the body."""
    base = box("base", *BASE)
    a = _instance(0, 4, 4, 3, at=(2, 2, 5))
    b = _instance(1, 4, 4, 2, at=(2, 2, 5))
    with pytest.raises(KernelOpError) as sequential:
        fuse(fuse(base, a, "pat"), b, "pat")
    assert sequential.value.code == "no-effect"
    with pytest.raises(KernelOpError) as batched:
        fuse(base, [a, b], "pat")
    assert batched.value.code == "no-effect"
    assert batched.value.path == "pat[1]"


def test_a_batch_whose_instances_all_have_an_effect_builds():
    base = box("base", *BASE)
    part = fuse(base, [_instance(0, 4, 4, 2, at=(2, 2, 4)), _instance(1, *OTHER[0], at=OTHER[1])], "pat")
    assert exact_volume(part.shape) == pytest.approx(2000 + 16 + 48, abs=1e-6)


# --- 2. a fuse's loss and effect, measured directly ----------------------------------------------


def test_a_tiny_fuse_on_a_freeform_face_builds():
    """The reviewer's ff.py: a 0.05mm cube straddling a fillet of a 180mm
    drafted D shape. The integral of R ∩ T read 2.5e-8mm3 short of T
    (2e-4 of it), so fix round 3 refused the fuse; vol(T − R) reads 0."""
    from tests.kernel.test_ops_hardening import _drafted_d_shape

    body = _drafted_d_shape(3)
    s = 0.05
    t = box("t", s, s, s, at=(85.44559461888242, 27.926666595772748, 7.823448535115086))
    result = fuse(body, t, "t")
    assert _minus(t.shape, result.shape) == pytest.approx(0, abs=1e-12)
    assert 0.3 * s ** 3 < _minus(t.shape, body.shape) < 0.7 * s ** 3


# --- 3. soundness judged against the material, not the tool ---------------------------------------


def test_a_membrane_left_across_a_through_cut_is_refused():
    """The reviewer's big.py: a through tool is as long as the body's
    diagonal (1416mm here), so 1e-6 of it (354mm3) hid a 1.4um membrane
    (350mm3) left across a 500mm cut in a 1mm plate. The cut removes
    250000mm3: the membrane is 1.4e-3 of that."""
    length = (2 * 1000 ** 2 + 1) ** 0.5 + 2
    plate = box("plate", 1000, 1000, 1)
    tool = box("tool", 500, 500, length, at=(250, 250, 1 - length))
    good = BRepAlgoAPI_Cut(plate.shape, tool.shape).Shape()
    op_guards._require_sound(plate.shape, tool.shape, good, "f", "cut")
    film = box("film", 500, 500, 0.0014, at=(250, 250, 0.5))
    bad = BRepAlgoAPI_Fuse(good, film.shape).Shape()
    with pytest.raises(KernelOpError) as exc:
        op_guards._require_sound(plate.shape, tool.shape, bad, "f", "cut")
    assert exc.value.code == "feature-failed"
    assert "the cut left material inside the tool (350mm3 of" in exc.value.message


def test_a_void_in_what_a_fuse_adds_is_refused():
    """A tool mostly inside the body (2.5e8mm3) that adds a 1mm slab
    (2.5e5mm3): a 0.9mm cube void (0.73mm3) in the slab is 3e-6 of what the
    fuse adds (refused), though under 1e-6 of the tool."""
    body = box("body", 1000, 1000, 1000)
    tool = box("tool", 500, 500, 1000, at=(250, 250, 1))
    good = BRepAlgoAPI_Fuse(body.shape, tool.shape).Shape()
    op_guards._require_sound(body.shape, tool.shape, good, "f", "fuse")
    bad = BRepAlgoAPI_Cut(good, box("void", 0.9, 0.9, 0.9, at=(500, 500, 1000.05)).shape).Shape()
    with pytest.raises(KernelOpError) as exc:
        op_guards._require_sound(body.shape, tool.shape, bad, "f", "fuse")
    assert exc.value.code == "feature-failed"
    assert "the fuse lost part of the tool (0.729mm3 of" in exc.value.message


def test_a_tool_that_has_no_effect_is_checked_at_the_tools_scale():
    """With nothing to add or remove there is no material to judge the
    result against: a defect within the tool's noise leaves the verdict
    `no-effect`, not `feature-failed`."""
    body = box("body", 10, 10, 10)
    inner = box("inner", 2, 2, 2, at=(4, 4, 4))  # 8mm3: noise 8e-6mm3
    dent = BRepAlgoAPI_Cut(body.shape, box("dent", 0.01, 0.01, 0.01, at=(5, 5, 5)).shape).Shape()  # 1e-6mm3
    with pytest.raises(KernelOpError) as exc:
        op_guards._require_sound(body.shape, inner.shape, dent, "f", "fuse")
    assert exc.value.code == "no-effect"


def test_a_huge_cutting_tool_trimming_a_little_off_is_a_cut():
    """Shed finding 1: a cut's effect is noise against the smaller of the tool
    and the target, since it removes at most the target. A 10m box trimming
    0.3% off a 47 x 100 x 3000mm rafter is far below the box's own noise
    (1e-6 of 1e12mm3) but well above the rafter's."""
    rafter = box("rafter", 3000, 47, 100)
    tool = box("trim", 10_000, 10_000, 10_000, at=(2991, -5000, -5000))
    out = cut(rafter, tool, "trim")
    assert exact_volume(out.shape) == pytest.approx(2991 * 47 * 100, rel=1e-9)


def test_a_huge_cutting_tool_that_misses_is_still_no_effect():
    """The target-scale noise does not hide a real miss: a 10m box just off
    the rafter's end removes nothing."""
    rafter = box("rafter", 3000, 47, 100)
    tool = box("trim", 10_000, 10_000, 10_000, at=(3001, -5000, -5000))
    with pytest.raises(KernelOpError) as exc:
        cut(rafter, tool, "trim")
    assert exc.value.code == "no-effect"


def test_a_fuse_keeps_the_tools_noise():
    """Only a cut is bounded by the target: a fuse's effect stays judged
    against its tool."""
    assert op_guards._no_effect("fuse", 100.0, 1e12, box("b", 1, 1, 1).shape)
    assert not op_guards._no_effect("cut", 100.0, 1e12, box("b", 3000, 47, 100).shape)


# --- 4. nothing gained outside the body and the tool ---------------------------------------------


def _with_blob(monkeypatch, at):
    """`_shape_or_raise` of the next boolean returns its result with a
    0.5mm cube fused on at `at`: a gain away from the body and the tool."""
    real = op_guards._shape_or_raise

    def stub(op, *args, **kwargs):
        shape = real(op, *args, **kwargs)
        return BRepAlgoAPI_Fuse(shape, box("blob", 0.5, 0.5, 0.5, at=at).shape).Shape()

    for module in (ops, op_guards):  # fuse runs in ops, cut in op_guards
        monkeypatch.setattr(module, "_shape_or_raise", stub)


@pytest.mark.parametrize("op, tool_at", [(fuse, (0, 0, 10)), (cut, (0, 0, 8))], ids=["fuse", "cut"])
def test_a_result_reaching_outside_the_body_and_the_tool_is_refused(op, tool_at, monkeypatch):
    body = box("body", 10, 10, 10)
    tool = box("tool", 2, 2, 2, at=tool_at)
    _with_blob(monkeypatch, (9.75, 5, 5))  # half in the body's side: one solid, 0.25mm outside both bounds
    with pytest.raises(KernelOpError) as exc:
        op(body, tool, "f")
    assert exc.value.code == "feature-failed"
    assert "reaches 0.25mm outside" in exc.value.message


def test_a_cut_result_must_lie_within_the_body():
    """A cut cannot add: its result lies within the body's bounds, even
    where the tool's reach further."""
    body = box("body", 10, 10, 10)
    tool = box("tool", 4, 4, 4, at=(0, 0, 8))
    bad = BRepAlgoAPI_Fuse(BRepAlgoAPI_Cut(body.shape, tool.shape).Shape(),
                           box("blob", 0.5, 0.5, 0.5, at=(6, 0, 10)).shape).Shape()
    with pytest.raises(KernelOpError) as exc:
        op_guards._require_sound(body.shape, tool.shape, bad, "f", "cut")
    assert "reaches 0.5mm outside the body" in exc.value.message


# --- 5. the constants and the not-done checks ------------------------------------------------------


class _NotDone:
    def __init__(self, *args):
        pass

    def IsDone(self):
        return False


@pytest.mark.parametrize("builder, op, at", [
    ("BRepAlgoAPI_Common", cut, (0, 0, 8)),
    ("BRepAlgoAPI_Cut", fuse, (0, 0, 10)),
], ids=["common", "cut"])
def test_a_guard_boolean_that_is_not_done_refuses_the_result(builder, op, at, monkeypatch):
    """A cut's guards are Commons, a fuse's Cuts; the op's own boolean is
    the other builder, so only the guard reports not done."""
    monkeypatch.setattr(nondestructive, builder, _NotDone)
    with pytest.raises(KernelOpError) as exc:
        op(box("body", 10, 10, 10), box("tool", 2, 2, 2, at=at), "f")
    assert exc.value.code == "feature-failed"
    assert "so nothing can be said about the result" in str(exc.value.__cause__)


# --- 6. fuse guards the shape it returns ---------------------------------------------------------


def test_fuse_falls_back_to_the_union_when_the_merge_loses_part_of_the_tool(monkeypatch):
    """The coplanar-face merge must not change the solid; if it did, the
    merged shape is refused and the valid un-merged union kept."""
    real = ops.ShapeUpgrade_UnifySameDomain

    class Lossy:
        def __init__(self, shape, *args):
            self.shape = BRepAlgoAPI_Cut(shape, box("bite", 1, 1, 1, at=(0, 0, 11)).shape).Shape()
            self.real = real(shape, *args)

        def Build(self):
            self.real.Build()

        def Shape(self):
            return self.shape

        def History(self):
            return self.real.History()

    monkeypatch.setattr(ops, "ShapeUpgrade_UnifySameDomain", Lossy)
    body, boss = box("body", 10, 10, 10), box("boss", 2, 2, 2, at=(0, 0, 10))
    part = fuse(body, boss, "boss")
    assert _minus(boss.shape, part.shape) == pytest.approx(0, abs=1e-12)
    assert exact_volume(part.shape) == pytest.approx(1008, abs=1e-9)


def test_the_merge_of_a_real_fuse_keeps_the_solid():
    """Pinned: on the fuses here the merge changes no volume (it only joins
    coplanar faces), so the guarded union and the returned shape agree."""
    body = box("body", 10, 10, 10)
    boss = box("boss", 10, 4, 3, at=(0, 0, 10))  # flush with three sides: faces to merge
    part = fuse(body, boss, "boss")
    union = BRepAlgoAPI_Fuse(body.shape, boss.shape).Shape()
    assert len(ops.faces_of(part.shape)) < len(ops.faces_of(union))
    assert exact_volume(part.shape) == pytest.approx(exact_volume(union), abs=1e-9)
    assert _minus(boss.shape, part.shape) == pytest.approx(0, abs=1e-12)


def test_the_fusing_of_overlapping_tools_names_no_hole(monkeypatch):
    """`_fuse_tools` fuses add tools too: its error is worded for either."""
    def fail(*args):
        raise RuntimeError("stub")

    monkeypatch.setattr(nondestructive, "BRepAlgoAPI_Fuse", fail)
    with pytest.raises(KernelOpError) as exc:
        ops._fuse_tools([box("a", 2, 2, 2), box("b", 2, 2, 2, at=(1, 0, 0))], "f")
    assert exc.value.message == "fusing overlapping tools failed"


@pytest.mark.parametrize("op", [fuse, cut])
@pytest.mark.parametrize("ratio, effect", [(0.9e-6, False), (1.1e-6, True)])
def test_the_noise_is_1e_6_of_the_tool(op, ratio, effect):
    """A 4 x 4 x (2 + h)mm tool reaching h into (a cut) or out of (a fuse)
    a 20mm cube: its effect is h / (2 + h) of it, exactly on these boxes.
    Under 1e-6 of the tool it had no effect; over, it builds (`TOOL_NOISE`,
    not a tighter 1e-13, which built both)."""
    assert op_guards.TOOL_NOISE == 1e-6
    h = 2 * ratio / (1 - ratio)
    base = box("base", 20, 20, 20)
    tool = box("t", 4, 4, 2 + h, at=(2, 2, 20 - 2 if op is fuse else 20 - h))
    if effect:
        op(base, tool, "t")
    else:
        with pytest.raises(KernelOpError) as exc:
            op(base, tool, "t")
        assert exc.value.code == "no-effect"


def test_the_guard_volumes_read_tool_sized_freeform_shapes_well_within_the_noise():
    """What `GUARD_EPS` buys: 2mm cubes straddling the D shape's fillets,
    whose parts inside and outside the body OCCT's default accuracy reads
    up to 1.5e-5 of the cube off (15 times the noise), a requested 1e-2
    9e-7 and 1e-4 1.4e-7 of it, read within 2e-8 of it (a fiftieth of the
    noise): a guard reading is never a sizeable part of the noise."""
    from tests.kernel.test_ops_hardening import _drafted_d_shape

    assert op_guards.GUARD_EPS == 1e-7
    body = _drafted_d_shape(1)
    s = 2.0
    worst = 0.0
    for x, y, z in [(29.32, 12.21, 28.09), (29.79, 12.27, 27.15), (-28.13, 8.96, 1.46)]:
        t = box("t", s, s, s, at=(x - s / 2, y - s / 2, z - s / 2)).shape
        for part in (BRepAlgoAPI_Cut(t, body.shape).Shape(), BRepAlgoAPI_Common(body.shape, t).Shape()):
            assert 0.05 * s ** 3 < exact_volume(part) < 0.95 * s ** 3
            worst = max(worst, abs(op_guards._guard_volume(part) - exact_volume(part)) / s ** 3)
    assert worst < 0.1 * op_guards.TOOL_NOISE


def test_a_glued_common_reads_zero_where_shapes_cross():
    """OCCT-042, why the guard never reads its defect boolean glued.

    `BOPAlgo_GlueShift` is ~6x faster (a gear ring's cut: 3.6s to 0.6s) and
    assumes the shapes meet only by coincidence. Where a result's faces cross
    the tool's, as a cut that returned the plate unchanged under a through tool
    does, glued `Common(result, tool)` reads 0 and reports success, where the
    4000mm3 left inside the tool is the defect the guard exists to see. If this
    fails (an OCCT upgrade), re-run `tools/probe_guard_glue.py` (seed 20261008:
    436 of 1354 injected defects read 0) before considering glue again."""
    plate = box("plate", 100, 100, 10)
    tool = box("tool", 20, 20, 30, at=(40, 40, -10))
    arguments, tools = List_TopoDS_Shape(), List_TopoDS_Shape()
    arguments.Append(plate.shape)  # the unchanged plate, as a cut's "result"
    tools.Append(tool.shape)
    glued = BRepAlgoAPI_Common()
    glued.SetArguments(arguments)
    glued.SetTools(tools)
    glued.SetGlue(BOPAlgo_GlueEnum.BOPAlgo_GlueShift)
    glued.Build()

    assert glued.IsDone()
    assert op_guards._guard_volume(glued.Shape()) == 0
    assert op_guards._guard_volume(BRepAlgoAPI_Common(plate.shape, tool.shape).Shape()) == pytest.approx(4000)

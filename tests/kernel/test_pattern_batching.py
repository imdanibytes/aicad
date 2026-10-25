"""Pattern batching (M2a Task 5, fix round 1): the instances of an add or
cut pattern are built each with its own `index` tags, then joined to the
body in one multi-argument boolean (instances whose bounding boxes overlap
fused first), not one boolean per instance. The result must be the same
as applying them one at a time (spec §5.2 "each instance its own feature
application"): same `describe()` (geometry, tags, indices) and the same
nominal frames. `evaluate.BATCH_PATTERNS = False` is the one-at-a-time
reference. A 10 x 10 grid of each stays well under 2s."""
import time

import pytest

from aicad import Box, Cylinder, Datum, Extrude, Holes, Part, Pose, Shell, Sketch, deg, grid, mm, polar
from aicad.kernel import evaluate as evaluate_module
from aicad.kernel.evaluate import evaluate
from aicad.kernel.fingerprint import describe

CORNERS = [(-20 * mm, -12 * mm), (20 * mm, -12 * mm), (20 * mm, 12 * mm), (-20 * mm, 12 * mm)]


class Standoffs(Part):
    def build(self):
        self.base = Box(70 * mm, 50 * mm, 3 * mm)
        self.standoffs = Cylinder(2.5 * mm, 6 * mm).on(self.base.top).at_each(CORNERS)
        self.inserts = Holes(2.5 * mm, 4 * mm).through(self.standoffs.top)
        self.cap = Cylinder(2 * mm, 2 * mm).on(self.standoffs[0].top)


class OverlappingAdd(Part):
    def build(self):
        self.base = Box(40 * mm, 20 * mm, 5 * mm)
        self.pads = Box(10 * mm, 10 * mm, 2 * mm).on(self.base.top).at_each(
            [(-4 * mm, 0 * mm), (4 * mm, 0 * mm), Pose(0 * mm, 3 * mm, turn=30 * deg)])


class OverlappingCut(Part):
    def build(self):
        self.base = Box(40 * mm, 20 * mm, 5 * mm)
        self.pockets = Extrude(Sketch.rect(8 * mm, 6 * mm).on(self.base.top).at_each(
            [(-3 * mm, 0 * mm), (3 * mm, 0 * mm), Pose(10 * mm, 0 * mm, turn=45 * deg)]), 2 * mm, cut=True)


class Wheel(Part):
    def build(self):
        self.disc = Cylinder(30 * mm, 5 * mm)
        self.ribs = Box(6 * mm, 2 * mm, 3 * mm).on(self.disc.top, turn=15 * deg).at_each(polar(8, 20 * mm))


class Slots(Part):
    def build(self):
        self.plate = Box(60 * mm, 30 * mm, 5 * mm)
        self.slots = Extrude(Sketch.slot(10 * mm, 4 * mm).on(self.plate.top, turn=90 * deg).at_each(
            [(-20 * mm, 0 * mm), (20 * mm, 0 * mm)]), cut=True)


class Stacked(Part):
    def build(self):
        self.levels = Datum.offsets(self.origin, [0 * mm, 3 * mm, 6 * mm])
        self.posts = Extrude(Sketch.circle(2 * mm).on(self.levels), 3 * mm)  # no body before: each on the last


class Lugs(Part):
    def build(self):
        self.base = Box(60 * mm, 60 * mm, 10 * mm)
        self.lugs = Box(2 * mm, 2 * mm, 2 * mm).on([self.base.front, self.base.top, self.base.back])
        self.notches = Extrude(Sketch.rect(3 * mm, 2 * mm).on([self.base.left, self.base.right]), 1 * mm, cut=True)


class Through(Part):
    def build(self):
        self.base = Box(40 * mm, 40 * mm, 5 * mm)
        self.cuts = Extrude(Sketch.polygon(6, across_flats=4 * mm).on(self.base.top).at_each(grid(3, 2, 8 * mm, 8 * mm)),
                            cut=True)


class DerivedFloor(Part):
    """A pattern on a derived face (a blind hole's bottom: no nominal frame,
    anchored at its centroid, which the first pocket moves): every instance
    reads the frame as it was before the feature (M6c spec §7)."""

    def build(self):
        self.base = Box(40 * mm, 40 * mm, 10 * mm)
        self.pit = Holes(12 * mm, 4 * mm).through(self.base.top)
        self.pockets = Extrude(Sketch.circle(1 * mm).on(self.pit.bottom).at_each([(-3 * mm, 0 * mm), (3 * mm, 0 * mm)]),
                               1 * mm, cut=True)


CASES = [Standoffs, OverlappingAdd, OverlappingCut, Wheel, Slots, Stacked, Lugs, Through, DerivedFloor]


def _frames(built):
    return {tag.canonical(): frame for tag, frame in built.body.frames.items()}


@pytest.mark.parametrize("case", CASES, ids=lambda c: c.__name__)
def test_batched_patterns_match_one_at_a_time(case, monkeypatch):
    batched = evaluate(case())
    monkeypatch.setattr(evaluate_module, "BATCH_PATTERNS", False)
    single = evaluate(case())
    assert describe(batched) == describe(single)
    a, b = _frames(batched), _frames(single)
    assert a.keys() == b.keys()
    for key in a:
        for x, y in zip((a[key].origin, a[key].u, a[key].v, a[key].n), (b[key].origin, b[key].u, b[key].v, b[key].n)):
            assert x == pytest.approx(y, abs=1e-9), key


class InsideBody(Part):
    def build(self):
        self.base = Box(40 * mm, 40 * mm, 10 * mm)
        # instance 0 stands on the top; instance 1 is sunk wholly inside the base
        self.blocks = Box(4 * mm, 4 * mm, 2 * mm).on(self.base.top).at_each([(0 * mm, 0 * mm), (10 * mm, 0 * mm, -6 * mm)])


class CutMisses(Part):
    def build(self):
        self.base = Box(40 * mm, 40 * mm, 10 * mm)
        self.pockets = Extrude(Sketch.rect(4 * mm, 4 * mm).on(self.base.top).at_each([(0 * mm, 0 * mm), (100 * mm, 0 * mm)]),
                               2 * mm, cut=True)


@pytest.mark.parametrize("case, where", [(InsideBody, "lies inside the body"), (CutMisses, "does not reach the body")],
                         ids=["inside", "misses"])
@pytest.mark.parametrize("batch", [True, False], ids=["batched", "single"])
def test_an_instance_with_no_effect_is_no_effect_naming_it(case, where, batch, monkeypatch):
    from aicad.kernel.tagged import KernelOpError

    monkeypatch.setattr(evaluate_module, "BATCH_PATTERNS", batch)
    p = case()
    with pytest.raises(KernelOpError) as info:
        evaluate(p)
    err = info.value
    assert err.code == "no-effect"
    assert err.path.endswith("[1]") and err.path == f"{p.features[-1].path}[1]"
    assert "had no effect" in err.message and where in err.message


class InsideAndApart(Part):
    """Instance 0 lies inside the floor (no-effect alone); instance 1 floats
    in the cavity, apart from the body (invalid-solid alone). The batch's
    one boolean has both faults: the instance's no-effect is reported, as
    one at a time does, not the batch's several solids."""

    def build(self):
        self.base = Box(120 * mm, 90 * mm, 20 * mm)
        self.cav = Shell(self.base.top, 2 * mm)
        self.levels = Datum.offsets(self.base.bottom, [-2 * mm, -5 * mm])
        self.ribs = Extrude(Sketch.rect(30 * mm, 2 * mm).on(self.levels, offset=(0 * mm, 38 * mm), turn=5 * deg),
                            1 * mm)


class MissesAndSplits(Part):
    """Instance 0 is lifted clear of the plate (no-effect alone); instance
    1 slots right across it (invalid-solid alone)."""

    def build(self):
        self.base = Box(40 * mm, 40 * mm, 5 * mm)
        self.slots = Extrude(Sketch.rect(60 * mm, 4 * mm).on(self.base.top).at_each(
            [Pose(0 * mm, -10 * mm, 20 * mm), Pose(0 * mm, 10 * mm)]), 5 * mm, cut=True)


@pytest.mark.parametrize("case, where", [(InsideAndApart, "lies inside the body"),
                                         (MissesAndSplits, "does not reach the body")], ids=["add", "cut"])
@pytest.mark.parametrize("batch", [True, False], ids=["batched", "single"])
def test_an_instance_with_no_effect_is_not_hidden_by_the_batchs_several_solids(case, where, batch, monkeypatch):
    from aicad.kernel.tagged import KernelOpError

    monkeypatch.setattr(evaluate_module, "BATCH_PATTERNS", batch)
    p = case()
    with pytest.raises(KernelOpError) as info:
        evaluate(p)
    err = info.value
    assert err.code == "no-effect", err.message
    assert err.path == f"{p.features[-1].path}[0]"
    assert where in err.message


class MissesAndSplitTarget(Part):
    """Instance 0 is lifted clear of the block (no-effect alone); instance
    1's target, a small blind hole's bottom, is split in two by a slot, so
    its frame does not resolve (reference-cardinality alone). The batch
    reads every frame first: it falls back so that, as one at a time, the
    first fault in index order is reported (M6c Task 7 review)."""

    def build(self):
        self.base = Box(80 * mm, 80 * mm, 20 * mm)
        self.pit = Holes(50 * mm, 6 * mm).through(self.base.top)
        self.pit2 = Holes(10 * mm, 3 * mm).through(self.base.bottom)
        self.slot = Extrude(Sketch.rect(20 * mm, 2 * mm).on(self.base.bottom), 4 * mm, cut=True)
        self.pockets = Extrude(Sketch.circle(1 * mm).on([self.pit.bottom, self.pit2.bottom], lift=20 * mm), 1 * mm,
                               cut=True)


@pytest.mark.parametrize("batch", [True, False], ids=["batched", "single"])
def test_an_instance_with_no_effect_is_not_hidden_by_a_later_instances_frame(batch, monkeypatch):
    from aicad.errors import AicadError

    monkeypatch.setattr(evaluate_module, "BATCH_PATTERNS", batch)
    p = MissesAndSplitTarget()
    with pytest.raises(AicadError) as info:
        evaluate(p)
    err = info.value
    assert err.code == "no-effect", err.message
    assert err.path == f"{p.pockets.path}[0]"
    assert "does not reach the body" in err.message
    with pytest.raises(AicadError) as alone:  # instance 1 alone: its frame's fault
        evaluate(SecondAlone())
    assert alone.value.code == "reference-cardinality", alone.value.message


class SecondAlone(MissesAndSplitTarget):
    """`MissesAndSplitTarget`'s instance 1 as a single feature."""

    def build(self):
        self.base = Box(80 * mm, 80 * mm, 20 * mm)
        self.pit = Holes(50 * mm, 6 * mm).through(self.base.top)
        self.pit2 = Holes(10 * mm, 3 * mm).through(self.base.bottom)
        self.slot = Extrude(Sketch.rect(20 * mm, 2 * mm).on(self.base.bottom), 4 * mm, cut=True)
        self.pockets = Extrude(Sketch.circle(1 * mm).on(self.pit2.bottom, lift=20 * mm), 1 * mm, cut=True)


def _spy(monkeypatch):
    """Record whether `fuse` or `extrude_cut` was given a list (a batch)."""
    batches = []
    for name in ("fuse", "extrude_cut"):
        real = getattr(evaluate_module, name)

        def spy(target, tool, *args, _real=real, _name=name, **kwargs):
            if isinstance(tool, list):
                batches.append(_name)
            return _real(target, tool, *args, **kwargs)

        monkeypatch.setattr(evaluate_module, name, spy)
    return batches


def test_a_pattern_on_a_derived_face_is_batched(monkeypatch):
    # M6c Task 7: was applied one instance at a time (each re-read the moved centroid); now batched
    batches = _spy(monkeypatch)
    evaluate(DerivedFloor())
    assert batches == ["extrude_cut"]


def test_a_pattern_on_nominal_frames_is_batched(monkeypatch):
    batches = _spy(monkeypatch)
    evaluate(Slots())
    evaluate(Wheel())
    assert batches == ["extrude_cut", "fuse"]


def _grid_part(cut: bool):
    class G(Part):
        def build(self):
            self.base = Box(100 * mm, 100 * mm, 5 * mm)
            if cut:
                self.f = Extrude(Sketch.circle(1 * mm).on(self.base.top).at_each(grid(10, 10, 8 * mm, 8 * mm)),
                                 2 * mm, cut=True)
            else:
                self.f = Cylinder(1 * mm, 3 * mm).on(self.base.top).at_each(grid(10, 10, 8 * mm, 8 * mm))

    return G()


@pytest.mark.parametrize("cut", [False, True], ids=["add", "cut"])
def test_a_10_by_10_grid_is_fast(cut):
    p = _grid_part(cut)
    start = time.perf_counter()
    built = evaluate(p)
    elapsed = time.perf_counter() - start
    assert p.f.count == 100
    assert all(len(built.faces(p.f[i].side)) == 1 for i in range(100))
    assert elapsed < 2.0, f"{elapsed:.2f}s"


def test_shapes_of_reads_an_occt_list_without_the_slow_python_iterator():
    """Iterating an OCP `List_TopoDS_Shape` with Python's iterator costs
    about 2ms per list, even an empty one; `propagate` asks one per face,
    so it dominated a large boolean. `shapes_of` reads the same shapes."""
    from OCP.BRepAlgoAPI import BRepAlgoAPI_Fuse
    from OCP.BRepPrimAPI import BRepPrimAPI_MakeBox
    from OCP.collections import List_TopoDS_Shape

    from aicad.kernel.faces import faces_of
    from aicad.kernel.history import shapes_of

    a, b = BRepPrimAPI_MakeBox(2, 2, 2).Shape(), BRepPrimAPI_MakeBox(1, 1, 5).Shape()
    op = BRepAlgoAPI_Fuse(a, b)
    lists = [op.Modified(f) for f in faces_of(a) + faces_of(b)]
    three = List_TopoDS_Shape()
    for f in faces_of(a)[:3]:
        three.Append(f)
    lists.append(three)
    assert {len(shapes_of(lst)) for lst in lists} >= {0, 1, 3}
    for lst in lists:
        got, want = shapes_of(lst), list(lst)
        assert len(got) == len(want) and all(x.IsSame(y) for x, y in zip(got, want))
    start = time.perf_counter()
    for _ in range(200):
        for lst in lists[:-1]:
            shapes_of(lst)
    assert (time.perf_counter() - start) / (200 * (len(lists) - 1)) < 1e-4

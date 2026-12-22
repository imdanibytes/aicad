"""M6c Task 7 (spec 2026-10-24-aicad-m6c-scale-design.md §7): an add or cut
pattern on a derived face (one with no nominal frame, anchored at its
centroid frame: here a blind hole's bottom) reads that frame once, on the
body as it is before the feature, for every instance, and is joined in one
boolean. Instances no longer drift with the centroid of a face their own
earlier instances cut; a 10 x 10 grid builds about as fast as on a nominal
face (within 3x, plus 0.5s: a load-proof bound), in the booleans a smaller
grid takes."""
import math
import time

import pytest

from aicad import Box, Cylinder, Datum, Extrude, Holes, Part, Sketch, grid, mm
from aicad.kernel import feature_apply
from aicad.kernel.evaluate import evaluate
from aicad.kernel.faces import centroid, volume
from aicad.kernel.fingerprint import describe
from tests.kernel.grid_steps import assert_grid_steps

GRID = grid(10, 10, 6 * mm, 6 * mm)


class Pit(Part):
    """A 120mm block with a 90mm blind hole 6mm deep: its bottom (z = 6) is derived."""

    def build(self):
        self.base = Box(120 * mm, 120 * mm, 12 * mm)
        self.pit = Holes(90 * mm, 6 * mm).through(self.base.top)


def _grid(cut: bool, nominal: bool = False, n: int = 10):
    """An `n` x `n` (10 x 10) grid of 3mm cut boxes 2mm deep, or of 3mm cylinders 2mm tall (as `test_pattern_batching`'s
    grid: 100 boxes cost the kernel about 1.8s on any face, nominal or derived), on the pit's bottom; with
    `nominal`, on the top of the same block without the pit (a nominal frame: batched before M6c too)."""

    at = GRID if n == 10 else grid(n, n, 6 * mm, 6 * mm)

    class GridOnPit(Pit):
        def build(self):
            if nominal:
                self.base = Box(120 * mm, 120 * mm, 12 * mm)
                face = self.base.top
            else:
                super().build()
                face = self.pit.bottom
            if cut:
                self.f = Extrude(Sketch.rect(3 * mm, 3 * mm).on(face).at_each(at), 2 * mm, cut=True)
            else:
                self.f = Cylinder(1.5 * mm, 2 * mm).on(face).at_each(at)

    return GridOnPit()


def _timed(part) -> tuple:
    start = time.process_time()
    built = evaluate(part)
    return built, time.process_time() - start


def _spy(monkeypatch):
    """Record whether `fuse` or `extrude_cut` was given a list (a batch)."""
    batches = []
    for name in ("fuse", "extrude_cut"):
        real = getattr(feature_apply, name)

        def spy(target, tool, *args, _real=real, _name=name, **kwargs):
            if isinstance(tool, list):
                batches.append(_name)
            return _real(target, tool, *args, **kwargs)

        monkeypatch.setattr(feature_apply, name, spy)
    return batches


@pytest.mark.parametrize("cut", [False, True], ids=["add", "cut"])
def test_a_10_by_10_grid_on_a_derived_face_is_fast_and_lands_on_the_frame_before_it(cut):
    before = evaluate(Pit())
    frame = before.frame_of(before.part.pit.bottom)
    assert before.part.pit.bottom.tag not in before.body.frames  # derived: anchored at its centroid
    p = _grid(cut)
    evaluate(Pit())  # imports and kernel warm-up are not the pattern's time
    _, nominal = _timed(_grid(cut, nominal=True))
    built, elapsed = _timed(p)
    assert p.f.count == 100
    # every instance where the frame before the feature says: its far end 2mm along (an add) or against (a cut) n
    along = -2.0 if cut else 2.0
    for i, pose in enumerate(GRID):
        u, v, _, _ = pose.mm()
        placed = frame.placed((u, v))
        want = tuple(o + along * n for o, n in zip(placed.origin, frame.n))
        (end,) = built.faces(p.f[i].end).keys
        assert centroid(end.face) == pytest.approx(want, abs=1e-6), i
        assert len(built.faces(p.f[i].side)) == (4 if cut else 1)
    change = -100 * 3 * 3 * 2 if cut else 100 * math.pi * 1.5**2 * 2
    assert volume(built.body.shape) == pytest.approx(volume(before.body.shape) + change, rel=1e-9)
    # one instance at a time, as before M6c, took 15-20x the nominal grid's time (cut 21.7s, add boxes 34.5s)
    assert elapsed < 3 * nominal + 0.5, f"{elapsed:.2f}s on the derived face, {nominal:.2f}s on a nominal one"


@pytest.mark.parametrize("cut", [False, True], ids=["add", "cut"])
def test_a_grid_on_a_derived_face_costs_the_booleans_of_one_a_quarter_its_size(cut, monkeypatch):
    """The spec's claim that 100 instances build fast (§7, §13): the booleans are the same however many there are, and
    each instance reads its frame once. Counted, not timed: "under 2s" of CPU failed on a slower CI machine."""
    assert_grid_steps(monkeypatch, lambda n: _grid(cut, n=n))


def test_a_pattern_on_a_derived_face_is_batched(monkeypatch):
    batches = _spy(monkeypatch)
    evaluate(_grid(cut=True))
    evaluate(_grid(cut=False))
    assert batches == ["extrude_cut", "fuse"]


OFFSETS = [(-20 * mm, 0 * mm), (20 * mm, 0 * mm), (0 * mm, 25 * mm)]


class ThreeOnPit(Pit):
    def build(self):
        super().build()
        self.pockets = Extrude(Sketch.rect(6 * mm, 4 * mm).on(self.pit.bottom).at_each(OFFSETS), 2 * mm, cut=True)


class ThreeOnSeat(Pit):
    """The same three pockets as three single features, each placed on the
    pit bottom's frame frozen before them (a datum)."""

    def build(self):
        super().build()
        self.seat = Datum.offset(self.pit.bottom, 0 * mm)
        self.p0 = Extrude(Sketch.rect(6 * mm, 4 * mm).on(self.seat, offset=OFFSETS[0]), 2 * mm, cut=True)
        self.p1 = Extrude(Sketch.rect(6 * mm, 4 * mm).on(self.seat, offset=OFFSETS[1]), 2 * mm, cut=True)
        self.p2 = Extrude(Sketch.rect(6 * mm, 4 * mm).on(self.seat, offset=OFFSETS[2]), 2 * mm, cut=True)


def geometry(built) -> list:
    """`describe(built)` without tags or paths: where the faces are, not what they are called."""
    out = []
    for solid in describe(built):
        faces = [{k: v for k, v in f.items() if k != "tags"} for f in solid["faces"]]
        faces.sort(key=lambda f: (f["surface"], f["area"], f["centroid"]))
        out.append({"volume": solid["volume"], "bounds": solid["bounds"], "faces": faces})
    return out


def test_a_3_instance_pattern_on_a_derived_face_equals_three_features_on_the_frame_before_it():
    pattern, single = evaluate(ThreeOnPit()), evaluate(ThreeOnSeat())
    assert geometry(pattern) == geometry(single)
    # instance 2 is where the frame before the feature puts it, not where the bottom's centroid moved to
    (end,) = pattern.faces(pattern.part.pockets[2].end).keys
    assert centroid(end.face) == pytest.approx((0, 25, 4), abs=1e-6)


def test_the_one_at_a_time_route_reads_the_same_frame(monkeypatch):
    batched = evaluate(ThreeOnPit())
    monkeypatch.setattr(feature_apply, "BATCH_PATTERNS", False)
    assert describe(evaluate(ThreeOnPit())) == describe(batched)


class OnTheirOwnFloor(Pit):
    """Instance 0's slot runs right across the pit bottom, splitting it in
    two before instance 1 is placed: read once before the feature, instance
    1 still has one face to anchor on (re-read, the bottom would be two
    pieces with no nominal frame to choose by: `reference-cardinality`)."""

    def build(self):
        super().build()
        self.slot = Extrude(Sketch.rect(100 * mm, 4 * mm).on(self.pit.bottom).at_each([(0 * mm, 0 * mm),
                                                                                    (0 * mm, 20 * mm)]),
                            1 * mm, cut=True)


@pytest.mark.parametrize("batch", [True, False], ids=["batched", "single"])
def test_an_instance_that_splits_the_face_does_not_move_or_fail_the_next(batch, monkeypatch):
    monkeypatch.setattr(feature_apply, "BATCH_PATTERNS", batch)
    p = OnTheirOwnFloor()
    built = evaluate(p)
    (end,) = built.faces(p.slot[1].end).keys
    c = centroid(end.face)
    assert (c[1], c[2]) == pytest.approx((20, 5), abs=1e-6)

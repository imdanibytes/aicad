"""Nominal-frame anchoring (spec §5.2): `.on()`, `Holes` and mates locate a
face by the frame its primitive gave it, so unrelated edits to that face
never shift what is anchored to it. Derived faces fall back to the centroid."""
import pytest

from aicad.core.features import Box, Cylinder, Holes, Shell
from aicad.core.part import Part, mate
from aicad.core.units import mm
from aicad.kernel.evaluate import evaluate
from aicad.kernel.faces import bounds, centroid, plane_normal
from aicad.kernel.frames import Frame, mate_transform
from aicad.kernel.ops import box, moved
from aicad.refs.tags import Tag


def one(built, ref):
    return built.faces(ref).one().face


def rigid(origin, x_axis):
    """A rigid motion taking the world frame to one at `origin` whose X axis
    is `x_axis` (Z stays world +Z). Built via `mate_transform` so this test
    needs no OCP import: the moving frame is world, the anchor is the target
    frame flipped (mate_transform lands `moving` on `anchor.flipped()`)."""
    world = Frame((0.0, 0.0, 0.0), (1.0, 0.0, 0.0), (0.0, 1.0, 0.0), (0.0, 0.0, 1.0))
    target = Frame(origin, x_axis, (0.0, 0.0, 0.0), (0.0, 0.0, 1.0))
    return mate_transform(target.flipped(), world)


# 1. Holes don't move when a boss is added elsewhere on the same face.

def plate_with_hole(boss: bool):
    class Plate(Part):
        def build(self):
            self.base = Box(60 * mm, 40 * mm, 5 * mm)
            if boss:
                self.boss = Box(10 * mm, 10 * mm, 10 * mm).on(self.base.top, offset=(20 * mm, 10 * mm))
            self.hole = Holes(3 * mm, at=[(0 * mm, 0 * mm)]).through(self.base.top)

    return Plate().record()


@pytest.mark.parametrize("boss", [False, True])
def test_hole_ignores_boss_elsewhere_on_face(boss):
    p = plate_with_hole(boss)
    wall = centroid(one(evaluate(p), p.hole.wall))
    assert wall[:2] == pytest.approx((0, 0), abs=1e-6)


# 2. A placement doesn't move when an earlier edit changes the host face.

def plate_with_block(hole: bool):
    class Plate(Part):
        def build(self):
            self.base = Box(60 * mm, 40 * mm, 5 * mm)
            if hole:
                self.hole = Holes(4 * mm, at=[(15 * mm, 8 * mm)]).through(self.base.top)
            self.block = Box(8 * mm, 6 * mm, 4 * mm).on(self.base.top, offset=(-12 * mm, -7 * mm))

    return Plate().record()


def test_placement_ignores_earlier_hole_in_host_face():
    plain, drilled = plate_with_block(False), plate_with_block(True)
    want = centroid(one(evaluate(plain), plain.block.top))
    got = centroid(one(evaluate(drilled), drilled.block.top))
    assert want == pytest.approx((-12, -7, 9), abs=1e-6)
    assert got == pytest.approx(want, abs=1e-6)


# 3. Mates are unaffected by edits to the anchor face.

def stack(hole: bool):
    class Plate(Part):
        def build(self):
            self.base = Box(40 * mm, 20 * mm, 3 * mm)
            if hole:
                self.hole = Holes(3 * mm, at=[(12 * mm, 4 * mm)]).through(self.base.top)
            self.port("top", self.base.top)
            self.port("bottom", self.base.bottom)

    class Cap(Part):
        def build(self):
            self.base = Box(10 * mm, 10 * mm, 5 * mm)
            self.port("bottom", self.base.bottom)

    class Stack(Part):
        def build(self):
            self.plate = Plate()
            self.cap = Cap()
            mate(self.plate.top, self.cap.bottom)

    return Stack().record()


def test_mate_ignores_hole_in_anchor_face():
    plain, drilled = evaluate(stack(False)), evaluate(stack(True))
    want = bounds(plain.children["cap"].body.shape)
    got = bounds(drilled.children["cap"].body.shape)
    assert want == pytest.approx((-5, -5, 3, 5, 5, 8), abs=1e-6)
    assert got == pytest.approx(want, abs=1e-6)


# 4. Derived faces still fall back to the centroid frame.

def test_on_shell_inner_face_uses_centroid_frame():
    class Cup(Part):
        def build(self):
            self.body = Box(30 * mm, 20 * mm, 15 * mm)
            self.hollow = Shell(self.body.top, 2 * mm)
            self.peg = Cylinder(2 * mm, 3 * mm).on(self.hollow.inner(self.body.bottom))

    c = Cup().record()
    built = evaluate(c)
    top = one(built, c.peg.top)
    assert plane_normal(top) == pytest.approx((0, 0, 1))
    assert centroid(top) == pytest.approx((0, 0, 2 + 3), abs=1e-6)


# 5. Frame.transformed

def test_frame_transformed_by_rotation_and_translation():
    trsf = rigid((10.0, 0.0, 0.0), (0.0, 1.0, 0.0))  # 90 deg about Z, then +10 in x
    frame = Frame((1.0, 0.0, 0.0), (1.0, 0.0, 0.0), (0.0, 1.0, 0.0), (0.0, 0.0, 1.0))
    got = frame.transformed(trsf)
    assert got.origin == pytest.approx((10, 1, 0), abs=1e-12)
    assert got.u == pytest.approx((0, 1, 0), abs=1e-12)
    assert got.v == pytest.approx((-1, 0, 0), abs=1e-12)
    assert got.n == pytest.approx((0, 0, 1), abs=1e-12)


# 6. moved() carries frames.

def test_moved_translates_frames():
    part = box("b", 10, 20, 30)
    assert part.frames[Tag("b", "top")].origin == pytest.approx((5, 10, 30))
    shifted = moved(part, rigid((1.0, 2.0, 3.0), (1.0, 0.0, 0.0)))
    assert shifted.frames[Tag("b", "top")].origin == pytest.approx((6, 12, 33), abs=1e-12)
    assert shifted.frames[Tag("b", "top")].n == pytest.approx((0, 0, 1), abs=1e-12)

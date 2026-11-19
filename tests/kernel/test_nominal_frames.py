"""Nominal-frame anchoring (spec §5.2): `.on()`, `Holes` and mates locate a
face by the frame its primitive gave it, so unrelated edits to that face
never shift what is anchored to it. Derived faces fall back to the centroid."""
import pytest

from aicad.core.features import Box, Cylinder, Holes, Shell
from aicad.core.part import Part
from aicad.core.part_joints import mate
from aicad.core.units import mm
from aicad.errors import AicadError
from aicad.kernel.evaluate import evaluate
from aicad.kernel.feature_apply import _flat_frame
from aicad.kernel.faces import bounds, centroid, plane_normal
from aicad.kernel.frames import Frame, face_frame, mate_transform
from aicad.kernel.ops import extrude, moved
from aicad.kernel.op_guards import box
from aicad.kernel.tagged import TaggedShape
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


# 4. A shell's inner faces anchor at their source face's frame, offset inward.

def test_on_shell_inner_face_uses_the_offset_source_frame():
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


def test_shell_inner_frame_is_the_source_frame_flipped_and_offset_by_the_thickness():
    """The inner face of `base.<side>` faces the other way (into the
    cavity), so its frame is the source's `flipped()` (v kept, u and n
    reversed: still right-handed, and exactly what `face_frame` gives the
    inner face) moved `thickness` along the source's -n."""

    class Cup(Part):
        def build(self):
            self.base = Box(30 * mm, 20 * mm, 15 * mm)
            self.hollow = Shell(self.base.top, 2 * mm)

    c = Cup().record()
    built = evaluate(c)
    frames = built.body.frames
    for role in ("bottom", "front", "back", "left", "right"):
        source = frames[getattr(c.base, role).tag]
        inner = c.hollow.inner(getattr(c.base, role))
        got = frames[inner.tag]
        assert got.origin == pytest.approx(tuple(o - 2 * n for o, n in zip(source.origin, source.n)), abs=1e-12)
        assert got.u == pytest.approx(tuple(-x for x in source.u), abs=1e-12)
        assert got.v == pytest.approx(source.v, abs=1e-12)
        assert got.n == pytest.approx(tuple(-x for x in source.n), abs=1e-12)
        # the same axes the face's own centroid frame has, with the nominal centre
        own = face_frame(one(built, inner))
        assert (*got.u, *got.v, *got.n) == pytest.approx((*own.u, *own.v, *own.n), abs=1e-12)
    assert frames[c.hollow.inner(c.base.bottom).tag].origin == pytest.approx((0, 0, 2), abs=1e-12)


def test_shell_inner_face_without_a_source_frame_has_none():
    """Inner faces offset from a curved face, or blending between two
    faces, have no source frame and keep the centroid fallback."""

    class Can(Part):
        def build(self):
            self.base = Cylinder(10 * mm, 20 * mm)
            self.hollow = Shell(self.base.top, 2 * mm)

    c = Can().record()
    built = evaluate(c)
    assert c.hollow.inner(c.base.side).tag not in built.body.frames
    assert c.hollow.inner(c.base.bottom).tag in built.body.frames


def shelf_with_standoffs(first_u):
    """The reviewer's drift probe: two standoffs on a shelled floor."""

    class Tray(Part):
        def build(self):
            self.base = Box(80 * mm, 60 * mm, 30 * mm)
            self.cavity = Shell(self.base.top, 2 * mm)
            floor = self.cavity.inner(self.base.bottom)
            self.a = Box(10 * mm, 10 * mm, 5 * mm).on(floor, offset=(first_u * mm, 0 * mm))
            self.b = Box(6 * mm, 6 * mm, 5 * mm).on(floor, offset=(25 * mm, 15 * mm))

    return Tray().record()


@pytest.mark.parametrize("first_u", [0, -25, 20])
def test_moving_one_standoff_on_a_shelled_floor_does_not_move_another(first_u):
    p = shelf_with_standoffs(first_u)
    b_top = one(evaluate(p), p.b.top)
    assert centroid(b_top) == pytest.approx((25, 15, 2 + 5), abs=1e-6)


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


def test_moved_rotates_every_frame_axis():
    """A rotation that is not about Z (x -> z, y -> -y, z -> x, then a shift):
    u, v and n of every face frame turn with the part, and each moved frame
    still sits on its moved face (same normal, origin at the face centre)."""
    target = Frame((1.0, 2.0, 3.0), (0.0, 0.0, 1.0), (0.0, -1.0, 0.0), (1.0, 0.0, 0.0))
    trsf = mate_transform(target.flipped(), Frame((0.0, 0.0, 0.0), (1.0, 0.0, 0.0), (0.0, 1.0, 0.0), (0.0, 0.0, 1.0)))

    def turn(d):
        return (d[2], -d[1], d[0])

    part = box("b", 10, 20, 30)
    spun = moved(part, trsf)
    for role in ("top", "bottom", "front", "back", "left", "right"):
        tag = Tag("b", role)
        before, after = part.frames[tag], spun.frames[tag]
        for axis in ("u", "v", "n"):
            assert getattr(after, axis) == pytest.approx(turn(getattr(before, axis)), abs=1e-12), (role, axis)
        assert after.origin == pytest.approx(tuple(t + o for t, o in zip(turn(before.origin), target.origin)))
        face = spun.ref("b", role).one().face
        assert plane_normal(face) == pytest.approx(after.n, abs=1e-12)
        assert centroid(face) == pytest.approx(after.origin, abs=1e-9)


# 7. A chained mate through a flipped middle part keeps the intrinsic twist.

def test_chained_mate_through_flipped_middle_part_pins_orientation():
    """`mid` is flipped onto `base` top-to-top (a half turn about world Y), so
    its `front` face still faces -Y but its intrinsic v now points world -Z
    (a frame re-derived from world "up" would say +Z). `tip` is mated to that
    face, so its footprint follows the intrinsic frame: `tip.front` points
    world +Z. Re-deriving mid's frame would point it at -Z instead."""

    class Block(Part):
        def build(self):
            self.body = Box(10 * mm, 4 * mm, 20 * mm)  # distinct sizes: the footprint shows the twist
            self.port("top", self.body.top)
            self.port("front", self.body.front)
            self.port("bottom", self.body.bottom)

    class Chain(Part):
        def build(self):
            self.base, self.mid, self.tip = Block(), Block(), Block()
            mate(self.base.top, self.mid.top)
            mate(self.mid.front, self.tip.bottom)

    chain = Chain().record()
    built = evaluate(chain)
    mid, tip = built.children["mid"], built.children["tip"]

    mid_front = mid.body.frames[chain.mid.body.front.tag]
    assert mid_front.n == pytest.approx((0, -1, 0), abs=1e-12)
    assert mid_front.u == pytest.approx((-1, 0, 0), abs=1e-12)
    assert mid_front.v == pytest.approx((0, 0, -1), abs=1e-12)

    assert plane_normal(one(built, chain.tip.body.front)) == pytest.approx((0, 0, 1), abs=1e-12)
    assert plane_normal(one(built, chain.tip.body.top)) == pytest.approx((0, -1, 0), abs=1e-12)
    # tip's local x (10mm) runs along world x, local y (4mm) along z, local z (20mm) along y.
    x0, y0, z0, x1, y1, z1 = bounds(tip.body.shape)
    assert (x1 - x0, y1 - y0, z1 - z0) == pytest.approx((10, 20, 4), abs=1e-6)
    # base spans z 0..20; mid, flipped on top, spans z 20..40 and y -2..2.
    assert bounds(mid.body.shape) == pytest.approx((-5, -2, 20, 5, 2, 40), abs=1e-6)
    assert (y0, y1) == pytest.approx((-22, -2), abs=1e-6)  # sticks out of mid's front
    assert (z0, z1) == pytest.approx((28, 32), abs=1e-6)  # centred on mid's front face


# 8. Only derived tags may lack a nominal frame.

def _drop_frames(monkeypatch):
    """Primitives built without their nominal frames, as a cache load that
    lost them would produce (spec §10, milestone 1c)."""
    import aicad.kernel.feature_apply as feature_apply

    def frameless(*args, **kwargs):
        made = extrude(*args, **kwargs)
        return TaggedShape(made.shape, made.table, {})

    monkeypatch.setattr(feature_apply, "extrude", frameless)  # a Box is an Extrude (M2a Task 4)


def test_primitive_face_without_a_frame_is_a_missing_frame_error(monkeypatch):
    _drop_frames(monkeypatch)
    with pytest.raises(AicadError) as exc:
        evaluate(plate_with_block(False))
    assert exc.value.code == "missing-frame"
    assert exc.value.path == "plate.block"
    assert str(exc.value) == (
        "plate.block: plate.base.top has no nominal frame; a primitive face always has one "
        "(the geometry lost it, e.g. a cache load that dropped frames)"
    )


def test_mate_on_a_primitive_face_without_a_frame_is_a_missing_frame_error(monkeypatch):
    _drop_frames(monkeypatch)
    with pytest.raises(AicadError) as exc:
        evaluate(stack(False))
    assert exc.value.code == "missing-frame"
    assert exc.value.path == "stack.plate.top"  # the mate's port


def test_shell_rim_is_derived_and_uses_its_centroid_frame():
    class Cup(Part):
        def build(self):
            self.body = Box(30 * mm, 20 * mm, 15 * mm)
            self.hollow = Shell(self.body.top, 2 * mm)

    c = Cup().record()
    built = evaluate(c)
    assert c.hollow.rim.tag not in built.body.frames
    frame = _flat_frame(built.body, built.faces(c.hollow.rim), c.hollow.rim, c.hollow)
    assert frame == face_frame(one(built, c.hollow.rim))

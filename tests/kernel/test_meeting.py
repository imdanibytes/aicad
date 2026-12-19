"""M2d Task 2, evaluation: `meeting(a, b)` and its regions (spec M2d §2).
Closed-form oracles: volumes and areas from box arithmetic written here,
normals from vector arithmetic written here, never from the code under
test.

The corner: `front`, a 100 x 9 x 100mm board (x -50..50, y -4.5..4.5, z
0..100), and `side`, a 9 x 50 x 100mm board at (-45.5, 20.5) (x -50..-41, y
-4.5..45.5): they overlap in the 9 x 9 x 100mm block x -50..-41, y
-4.5..4.5. Front's rest lies at +x of the block, side's at +y: an L."""
import math

import pytest

from aicad import Assembly, Box, Cut, Length, Part, build, deg, meeting, mm
from aicad.errors import AicadError
from aicad.kernel.boolean import meeting_region, meeting_result
from aicad.kernel.evaluate import evaluate
from aicad.kernel.faces import faces_of, is_planar, plane_normal, surface_props, volume_props
from aicad.kernel.measure_expr import measure

REL = 1e-9
BLOCK = 9 * 9 * 100


def vol(shape) -> float:
    return volume_props(shape).Mass()


def rot_z(v, degrees):
    a = math.radians(degrees)
    c, s = math.cos(a), math.sin(a)
    return (c * v[0] - s * v[1], s * v[0] + c * v[1], v[2])


class Board(Part):
    height: Length = 100 * mm

    def build(self):
        self.base = Box(100 * mm, 9 * mm, self.height)


class Side(Part):
    height: Length = 100 * mm

    def build(self):
        self.base = Box(9 * mm, 50 * mm, self.height)


class Corner(Assembly):
    height: Length = 100 * mm

    def build(self):
        self.front = Board(height=self.height)
        self.side = Side(height=self.height).at(-45.5 * mm, 20.5 * mm, 0 * mm)
        self.m = meeting(self.front, self.side)


def test_an_overlap_at_a_corner():
    asm = Corner()
    info = meeting_result(evaluate(asm), asm.m).info
    assert info.kind == "overlap"
    assert info.volume == pytest.approx(BLOCK, rel=REL)
    assert info.extents == pytest.approx((9, 9, 100), abs=1e-9)
    assert info.along == "+z"
    assert info.corner is True and info.meet == "corner"
    assert info.depth == pytest.approx(9, abs=1e-9)
    assert info.a_thickness == pytest.approx(9) and info.b_thickness == pytest.approx(9)
    assert set(info.a_faces) == {"-x", "+y", "-y", "+z", "-z"}


def test_measures_of_the_meeting():
    result = build(Corner())
    assert result.ok, str(result)
    assert measure(result, "corner.m.volume")["value"] == {"value": pytest.approx(BLOCK, rel=REL), "unit": "mm3"}
    center = measure(result, "corner.m.center")["value"]
    assert [c["value"] for c in center] == pytest.approx([-45.5, 0, 50], abs=1e-9)
    box = measure(result, "bbox(corner.m)")["value"]
    assert [c["value"] for c in box["min"]] == pytest.approx([-50, -4.5, 0], abs=1e-6)
    assert [c["value"] for c in box["max"]] == pytest.approx([-41, 4.5, 100], abs=1e-6)


class Butted(Assembly):
    """The side moved out to touch front's -x end (x -59..-50)."""

    def build(self):
        self.front = Board()
        self.side = Side().at(-54.5 * mm, 20.5 * mm, 0 * mm)
        self.m = meeting(self.front, self.side)


def test_a_contact():
    asm = Butted()
    info = meeting_result(evaluate(asm), asm.m).info
    assert info.kind == "contact" and info.volume == 0
    assert info.area == pytest.approx(9 * 100, rel=REL)
    result = build(Butted())
    assert measure(result, "butted.m.area")["value"] == {"value": pytest.approx(900.0, rel=REL), "unit": "mm2"}


def test_a_cut_by_a_contact_is_refused():
    class Cutting(Butted):
        def build(self):
            super().build()
            self.c = Cut(self.front, by=self.m)

    with pytest.raises(AicadError) as info:
        evaluate(Cutting())
    assert info.value.code == "bad-feature-args" and "it cannot cut" in info.value.message


def test_boards_apart_are_reference_cardinality_naming_the_gap():
    class Apart(Assembly):
        def build(self):
            self.front = Board()
            self.side = Side().at(-57.5 * mm, 20.5 * mm, 0 * mm)  # x -62..-53: 3mm off front's end
            self.m = meeting(self.front, self.side)

    with pytest.raises(AicadError) as info:
        evaluate(Apart())
    err = info.value
    assert err.code == "reference-cardinality" and err.path == "apart.m"
    assert err.message == ("meeting(front, side): front and side do not meet; they are 3mm apart at the closest: a "
                           "meeting needs them to overlap or touch"), err.message


def _slabs(asm, pattern, n):
    built = evaluate(asm)
    return [meeting_region(built, pattern[i])[0] for i in range(n)], meeting_result(built, asm.m)


@pytest.mark.parametrize("height, n", [(100, 11), (90, 11)])  # 100/9 = 11.1; 90/9 = 10, a tie between 9 and 11: up
def test_odd_slabs_count(height, n):
    asm = Corner(height=height * mm)
    asm.record()
    pattern = asm.m.slabs(odd=True)
    slabs, result = _slabs(asm, pattern, n)
    assert result.counts[pattern.key] == n
    for slab in slabs:
        assert vol(slab) == pytest.approx(9 * 9 * height / n, rel=REL)
    built = evaluate(asm)
    with pytest.raises(AicadError) as info:
        meeting_region(built, pattern[n])
    assert info.value.code == "bad-feature-args" and f"there are {n} slabs (0-{n - 1})" in info.value.message


def test_a_count_overrides_and_slabs_run_along_the_axis():
    asm = Corner()
    asm.record()
    slabs, _ = _slabs(asm, asm.m.slabs(5), 5)
    for i, slab in enumerate(slabs):
        assert vol(slab) == pytest.approx(9 * 9 * 20, rel=REL)
        zs = sorted({round(p, 9) for f in faces_of(slab) if is_planar(f)
                     for p in [surface_props(f).CentreOfMass().Z()]})
        assert zs[0] == pytest.approx(20 * i) and zs[-1] == pytest.approx(20 * (i + 1))  # slab i: z 20i..20(i+1)
    reverse, _ = _slabs(asm, asm.m.slabs(5, along="-z"), 1)
    top = max(surface_props(f).CentreOfMass().Z() for f in faces_of(reverse[0]))
    assert top == pytest.approx(100)  # along -z, slab 0 is at the far end


def _normals(shape):
    return [plane_normal(f) for f in faces_of(shape) if is_planar(f)]


def _has(normals, v):
    return any(all(abs(a - b) < 1e-9 for a, b in zip(n, v)) for n in normals)


def test_half_toward_each_part():
    asm = Corner()
    asm.record()
    built = evaluate(asm)
    to_side = meeting_region(built, asm.m.half(toward=asm.side))[0]
    to_front = meeting_region(built, asm.m.half(toward=asm.front))[0]
    assert vol(to_side) == pytest.approx(BLOCK / 2, rel=REL)
    assert vol(to_front) == pytest.approx(BLOCK / 2, rel=REL)
    # The diagonal runs through the inner edge (x -41, y 4.5) and the outer one (x -50, y -4.5). The half
    # toward side holds side's face of the block (y = 4.5); its diagonal face points away from it.
    e, o = (-41.0, 4.5), (-50.0, -4.5)
    d = (e[0] - o[0], e[1] - o[1])
    n = (d[1] / math.hypot(*d), -d[0] / math.hypot(*d), 0.0)  # (1, -1)/sqrt 2: perpendicular to the diagonal
    assert n[0] * (0 - 0) + n[1] * (4.5 - -4.5) < 0  # it points away from y = 4.5
    assert _has(_normals(to_side), n)
    assert _has(_normals(to_front), (-n[0], -n[1], 0.0))
    side_face = [f for f in faces_of(to_side) if is_planar(f) and _has([plane_normal(f)], (0.0, 1.0, 0.0))]
    assert sum(surface_props(f).Mass() for f in side_face) == pytest.approx(9 * 100, rel=REL)


class Tee(Assembly):
    """`side` ends in the middle of front's face (x -4.5..4.5, y -4.5..45.5): a tee."""

    def build(self):
        self.front = Board()
        self.side = Side().at(0 * mm, 20.5 * mm, 0 * mm)
        self.m = meeting(self.front, self.side)
        self.c = Cut(self.front, by=self.m.half(toward=self.side))


def test_a_tee_has_no_half():
    asm = Tee()
    with pytest.raises(AicadError) as info:
        evaluate(asm)
    assert info.value.code == "bad-feature-args" and info.value.path == "tee.c"
    assert info.value.message == "meeting(front, side) is not a corner: front and side meet in a tee"


class Turned(Assembly):
    """The corner, the front placed at (5, -3, 2) turned 20deg and the side
    placed relative to it as in `Corner`."""

    def build(self):
        at, turn = (5.0, -3.0, 2.0), 20.0
        offset = rot_z((-45.5, 20.5, 0.0), turn)
        self.front = Board().at(at[0] * mm, at[1] * mm, at[2] * mm, turn=turn * deg)
        self.side = Side().at((at[0] + offset[0]) * mm, (at[1] + offset[1]) * mm, (at[2] + offset[2]) * mm,
                              turn=turn * deg)
        self.m = meeting(self.front, self.side)
        self.c = Cut(self.front, by=self.m.half(toward=self.side))


class World(Assembly):
    def build(self):
        self.box = Turned().at(0 * mm, 0 * mm, 0 * mm, turn=30 * deg)


def test_frames_under_turns():
    world = World()
    result = build(world)
    assert result.ok, str(result)
    box = world.box
    built = evaluate(world).children["box"]
    info = meeting_result(built, box.m).info
    assert info.kind == "overlap" and info.corner and info.along == "+z"
    assert info.extents == pytest.approx((9, 9, 100), abs=1e-9)
    assert info.depth == pytest.approx(9, abs=1e-9)
    assert info.volume == pytest.approx(BLOCK, rel=REL)
    for i, slab in enumerate(meeting_region(built, box.m.slabs(5)[i])[0] for i in range(5)):
        assert vol(slab) == pytest.approx(9 * 9 * 20, rel=REL)
    # The block's centre, (-45.5, 0, 50) in front's axes, moved by front's placement and the world's turn.
    local = rot_z((-45.5, 0.0, 50.0), 20.0)
    expected = rot_z((local[0] + 5.0, local[1] - 3.0, local[2] + 2.0), 30.0)
    center = measure(result, "world.box.m.center")["value"]
    assert [c["value"] for c in center] == pytest.approx(list(expected), abs=1e-9)
    # front keeps the half next to its own rest: its diagonal face's normal is (-1, 1)/sqrt 2 in its axes,
    # turned by 20deg then 30deg in the world.
    n = rot_z((-1 / math.sqrt(2), 1 / math.sqrt(2), 0.0), 50.0)
    front = built.children["front"]
    assert vol(front.body.shape) == pytest.approx(100 * 9 * 100 - BLOCK / 2, rel=REL)
    walls = measure(result, "world.box.front.cut_by[m.half].normal")["value"]
    assert walls == pytest.approx(list(n), abs=1e-9)


class Fingered(Assembly):
    """The corner as a finger joint written out: front loses the odd slabs, side the even ones."""

    shift: Length = 0 * mm  # moves side along x: the same block, elsewhere

    def build(self):
        self.front = Board()
        self.side = Side().at(-45.5 * mm + self.shift, 20.5 * mm, 0 * mm)
        self.m = meeting(self.front, self.side)
        self.c_front = Cut(self.front, by=self.m.slabs(5)[1::2])
        self.c_side = Cut(self.side, by=self.m.slabs(5)[0::2])


def test_a_region_cut_is_cached_and_its_inputs_miss():
    from aicad.cache import BuildCache
    from aicad.core.graph import Ref

    cache = BuildCache(None)
    first = build(Fingered(), cache=cache)
    assert first.ok, str(first)
    assert "fingered.c_front" in first.cache["misses"]
    second = build(Fingered(), cache=cache)
    assert "fingered.c_front" in second.cache["hits"] and "fingered.c_side" in second.cache["hits"]
    front = second.built.children["front"]
    assert vol(front.body.shape) == pytest.approx(100 * 9 * 100 - 2 * 9 * 9 * 20, rel=REL)
    assert len(second.built.faces(Ref(second.built.part.c_front, "cut_by", key="m.slabs"))) > 0  # the tags survive
    moved = build(Fingered(shift=1 * mm), cache=cache)  # side moved 1mm along front: the block is at x -49..-40
    assert moved.ok, str(moved)
    assert "fingered.c_front" in moved.cache["misses"] and "fingered.c_side" in moved.cache["misses"]
    front = moved.built.children["front"]
    assert vol(front.body.shape) == pytest.approx(100 * 9 * 100 - 2 * 9 * 9 * 20, rel=REL)
    assert measure(moved, "bbox(fingered.c_front)")["value"]["min"][0]["value"] == pytest.approx(-49, abs=1e-6)


# --- fix round 1 -----------------------------------------------------------------------------------------


class NubbedSide(Part):
    """`Side` with a nub `nub` x `nub` x 1mm on its top, over the corner block
    (side's local y -25..-16 is the block's -4.5..4.5)."""

    nub: Length = 0.5 * mm

    def build(self):
        self.base = Box(9 * mm, 50 * mm, 100 * mm)
        self.cap = Box(self.nub, self.nub, 1 * mm).at(0 * mm, -20.5 * mm, 100 * mm)


@pytest.mark.parametrize("nub, rest", [(0.5, ("+y",)), (3.0, ("+y", "+z"))])
def test_a_rest_touches_a_face_over_more_than_one_percent(nub, rest):
    """The block's top face is 81mm²: a 0.5mm nub over it is 0.3% (not a
    rest), a 3mm nub 11% (a rest: side runs past the top)."""

    class Nubbed(Assembly):
        def build(self):
            self.front = Board()
            self.side = NubbedSide(nub=nub * mm).at(-45.5 * mm, 20.5 * mm, 0 * mm)
            self.m = meeting(self.front, self.side)

    asm = Nubbed()
    info = meeting_result(evaluate(asm), asm.m).info
    assert info.b_rest == rest and info.a_rest == ("+x",)
    assert info.corner is (len(rest) == 1)


def test_rests_extents_and_squareness():
    asm = Corner()
    info = meeting_result(evaluate(asm), asm.m).info
    assert info.a_rest == ("+x",) and info.b_rest == ("+y",)
    assert info.a_extents == pytest.approx((100, 9, 100)) and info.b_extents == pytest.approx((9, 50, 100))
    assert info.square is True and info.angle == 0
    butted = Butted()
    info = meeting_result(evaluate(butted), butted.m).info
    # front's end sits on side's face: front runs past the contact nowhere across its edges, side at +y
    assert info.kind == "contact" and info.a_rest == () and info.b_rest == ("+y",)


def test_a_turned_part_is_not_square_and_has_its_angle():
    class Turned60(Assembly):
        def build(self):
            self.front = Board()
            self.side = Side().at(-40 * mm, 20 * mm, 0 * mm, turn=30 * deg)
            self.m = meeting(self.front, self.side)

    asm = Turned60()
    info = meeting_result(evaluate(asm), asm.m).info
    assert info.square is False and info.angle == pytest.approx(30)


def test_parts_touching_only_along_an_edge():
    class Edged(Assembly):
        def build(self):
            self.front = Board()
            self.side = Side().at(54.5 * mm, 29.5 * mm, 0 * mm)  # x 50..59, y 4.5..54.5: front's +x, +y edge
            self.m = meeting(self.front, self.side)

    with pytest.raises(AicadError) as info:
        evaluate(Edged())
    err = info.value
    assert err.code == "reference-cardinality"
    assert err.message == ("meeting(front, side): front and side touch only along an edge or a curve (no shared "
                           "face, no overlap): a meeting needs them to overlap or share a face; move one so they share "
                           "a face or overlap"), err.message


def test_slabs_along_the_edge():
    """A corner 40mm across (side 40mm thick), 30mm tall: the longest extent
    is across the corner (x), the edge runs along z."""

    class Thick(Assembly):
        def build(self):
            self.front = Board(height=30 * mm)
            self.side = Box40(height=30 * mm).at(-30 * mm, 20.5 * mm, 0 * mm)
            self.m = meeting(self.front, self.side)

    asm = Thick()
    asm.record()
    built = evaluate(asm)
    assert meeting_result(built, asm.m).info.along == "+x"
    for i in range(3):
        slab = meeting_region(built, asm.m.slabs(3, along="edge")[i])[0]
        assert vol(slab) == pytest.approx(40 * 9 * 10, rel=REL)
        zs = [surface_props(f).CentreOfMass().Z() for f in faces_of(slab)]
        assert min(zs) == pytest.approx(10 * i) and max(zs) == pytest.approx(10 * (i + 1))

    class TeeSlabs(Assembly):
        def build(self):
            self.front = Board()
            self.side = Side().at(0 * mm, 20.5 * mm, 0 * mm)
            self.m = meeting(self.front, self.side)
            self.c = Cut(self.front, by=self.m.slabs(3, along="edge")[1])

    with pytest.raises(AicadError) as info:
        evaluate(TeeSlabs())
    assert info.value.code == "bad-feature-args"
    assert info.value.message == ('meeting(front, side) is not a corner: front and side meet in a tee, so it has no '
                                  'corner edge for slabs(along="edge"): give an axis, along="+z"')


class Box40(Part):
    height: Length = 100 * mm

    def build(self):
        self.base = Box(40 * mm, 50 * mm, self.height)

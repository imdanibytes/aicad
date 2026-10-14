"""Checks say where (L1 spec §4): gap() takes a frame or datum port as its infinite plane; a failing gap names the
nearest points and the face each lies on; a failing no_interference gives the overlap's volume, box and centre in
the checking part's frame and the faces of each part that bound it, which render --highlight diagnostics shows."""
import dataclasses
import re

import pytest

from aicad import Assembly, Box, Datum, Length, Part, build, deg, gap, min_wall, mm, no_interference


class Block(Part):
    def build(self):
        self.body = Box(10 * mm, 10 * mm, 10 * mm)
        self.port("top", self.body.top)
        self.port("right", self.body.right)


class Level(Part):
    def build(self):
        self.plate = Box(40 * mm, 40 * mm, 1 * mm)
        self.up_level = Datum.offset(self.origin, 25 * mm)  # a port may not share its datum's name
        self.low_level = Datum.offset(self.origin, 5 * mm)
        self.side_frame = Datum.frame(at=(0 * mm, 0 * mm, 0 * mm), normal="+x")
        self.port("up", self.up_level)
        self.port("low", self.low_level)
        self.port("side", self.side_frame)
        self.port("floor", self.plate.top)


def kit(make):
    class Kit(Assembly):
        def build(self):
            self.level = Level()
            self.block = Block().at(0 * mm, 0 * mm, 5 * mm)  # z 5..15

        def checks(self):
            yield make(self)

    return Kit


def only(result):
    [c] = result.checks
    return c


def test_a_gap_to_a_datum_port_is_to_its_plane():
    c = only(build(kit(lambda s: gap(s.level.up, s.block.top, at_least=9 * mm, at_most=11 * mm))()))
    assert c.passed, c.message
    assert c.measured.value == pytest.approx(10.0)


def test_a_gap_from_a_plane_to_a_face_and_between_two_parallel_planes():
    c = only(build(kit(lambda s: gap(s.level.up, s.level.floor, at_least=23 * mm))()))
    assert c.passed and c.measured.value == pytest.approx(24.0)
    c = only(build(kit(lambda s: gap(s.level.up, s.level.low, at_least=19 * mm))()))
    assert c.passed and c.measured.value == pytest.approx(20.0)


def test_two_frames_that_meet_fail_saying_so():
    c = only(build(kit(lambda s: gap(s.level.up, s.level.side, at_least=1 * mm))()))
    assert not c.passed and c.code == "not-measurable" and "they meet" in c.message
    assert "gap() to a plane needs a parallel plane or a face: measure angle(a, b), or gap two faces" in c.message


def test_a_failing_gap_names_the_nearest_points_and_their_faces():
    c = only(build(kit(lambda s: gap(s.level.floor, s.block.top, at_least=20 * mm))()))
    assert not c.passed
    assert c.message.startswith("gap(level.floor, block.top) is 14mm, expected >= 20mm; nearest points (")
    assert re.search(r"\)mm on kit\.level\.plate\.top and \([^)]*, 15\)mm on kit\.block\.body\.top$", c.message), \
        c.message


def test_a_failing_gap_to_a_plane_reads_the_plane_of_its_port():
    c = only(build(kit(lambda s: gap(s.level.up, s.block.top, at_least=12 * mm))()))
    assert not c.passed
    assert re.search(r"; nearest points \([^)]*, 25\)mm on the plane of kit\.level\.up and \([^)]*, 15\)mm on "
                     r"kit\.block\.body\.top$", c.message), c.message


def test_a_part_may_gap_from_its_own_datum():
    class Shelf(Part):
        def build(self):
            self.body = Box(20 * mm, 20 * mm, 4 * mm)
            self.mark = Datum.offset(self.origin, 10 * mm)

        def checks(self):
            yield gap(self.mark, self.body.top, at_least=6 * mm, at_most=6 * mm)

    c = only(build(Shelf()))
    assert c.passed and c.name == "gap(mark, body.top)", c.message
    assert c.measured.value == pytest.approx(6.0)


def test_a_frame_port_still_refuses_a_pattern_port():
    from aicad import Holes

    class Drilled(Part):
        def build(self):
            self.body = Box(20 * mm, 20 * mm, 2 * mm)
            self.holes = Holes(3 * mm, at=[(-5 * mm, 0 * mm), (5 * mm, 0 * mm)]).through(self.body.top)
            self.port("mount", self.holes)

    class Rig(Assembly):
        def build(self):
            self.d = Drilled()

        def checks(self):
            yield gap(self.d.mount, self.d.mount, at_least=1 * mm)

    c = only(build(Rig()))
    assert not c.passed and c.code == "bad-check-args" and "(a pattern port)" in c.message


class A(Part):
    def build(self):
        self.body = Box(10 * mm, 10 * mm, 10 * mm)  # x -5..5, y -5..5, z 0..10


class B(Part):
    def build(self):
        self.body = Box(10 * mm, 10 * mm, 10 * mm)


class Pair(Assembly):
    def build(self):
        self.a = A()
        self.b = B().at(7 * mm, 3 * mm, 4 * mm)  # x 2..12, y -2..8, z 4..14: they share x 2..5, y -2..5, z 4..10

    def checks(self):
        yield no_interference(self.a, self.b)


class Moved(Assembly):
    def build(self):
        self.pair = Pair().at(100 * mm, 0 * mm, 0 * mm)


class Turned(Assembly):
    def build(self):
        self.pair = Pair().at(50 * mm, 20 * mm, 3 * mm, turn=90 * deg)


class Nested(Assembly):
    """The checking part two levels down, each level moved and turned."""

    def build(self):
        self.t = Turned().at(-200 * mm, 0 * mm, 7 * mm, turn=30 * deg)


def box_of(message: str) -> list[float]:
    m = re.search(r"in x (\S+)\.\.(\S+), y (\S+)\.\.(\S+), z (\S+)\.\.(\S+)mm", message)
    return [float(v) for v in m.groups()]


@pytest.mark.parametrize("root, path", [(Pair, "pair"), (Moved, "moved.pair"), (Nested, "nested.t.pair")])
def test_an_overlap_names_its_box_centre_and_faces_in_the_checking_parts_frame(root, path):
    result = build(root())
    [c] = [c for c in result.checks if c.name.startswith("no_interference")]
    assert not c.passed and c.measured.value == pytest.approx(3 * 7 * 6)
    assert c.message.startswith(f"{path}.a and {path}.b overlap by 126mm³ in ")
    assert box_of(c.message) == pytest.approx([2, 5, -2, 5, 4, 10], abs=0.01)  # within 0.01mm (spec §12)
    assert "(centre (3.5, 1.5, 7)mm)" in c.message
    for face in ("a.body.right", "a.body.back", "a.body.top", "b.body.left", "b.body.front", "b.body.bottom"):
        assert f"{path}.{face}" in c.message, c.message
    assert f"bounded by a: {path}.a.body." in c.message and f"; b: {path}.b.body." in c.message, c.message
    assert c.local_location == pytest.approx((3.5, 1.5, 7), abs=1e-6)
    if root is not Nested:
        shift = 100 if root is Moved else 0
        assert c.location == pytest.approx((3.5 + shift, 1.5, 7), abs=1e-6)  # the location stays in the world
    else:
        assert c.location[0] < -100  # in the world, far from the checking part's own frame
    assert len(c.marks) == 6 and "marks" not in c.to_dict()


class Bar(Part):
    def build(self):
        self.body = Box(60 * mm, 4 * mm, 4 * mm)  # x -30..30, y -2..2, z 0..4


class Peg(Part):
    width: Length = 4 * mm

    def build(self):
        self.body = Box(self.width, 4 * mm, 4 * mm)


def pegged(*pegs):
    """A bar and one child holding pegs `(x, width)` that clash with it: one pair, its overlap in pieces."""

    class Pegs(Assembly):
        def build(self):
            for i, (x, w) in enumerate(pegs):
                setattr(self, f"p{i}", Peg(width=w * mm).at(x * mm, 0 * mm, 0 * mm))

    class Rig(Assembly):
        def build(self):
            self.bar = Bar()
            self.pegs = Pegs()

        def checks(self):
            yield no_interference(self.bar, self.pegs)

    return Rig()


def test_an_overlap_in_pieces_names_each_piece_largest_first_and_is_located_at_the_largest():
    c = only(build(pegged((-25, 4), (25, 6))))
    assert not c.passed and c.measured.value == pytest.approx(64 + 96)
    assert c.message.startswith(
        "rig.bar and rig.pegs overlap by 160mm³ in 2 pieces: 96mm³ in x 22..28, y -2..2, z 0..4mm "
        "(centre (25, 0, 2)mm), and 64mm³ in x -27..-23, y -2..2, z 0..4mm (centre (-25, 0, 2)mm), bounded by bar: rig.bar.body."), c.message
    assert c.location == pytest.approx((25, 0, 2), abs=1e-6)  # the largest piece, not mid-bar
    assert any(m[0] > 20 for m in c.marks) and any(m[0] < -20 for m in c.marks)  # both pieces' faces are marked


def test_an_overlap_in_many_pieces_names_three_and_counts_the_rest():
    c = only(build(pegged((-24, 2), (-12, 3), (0, 4), (12, 5), (24, 6))))
    assert "in 5 pieces: 96mm³ in x 21..27" in c.message
    assert "and 64mm³ in x -2..2, y -2..2, z 0..4mm (centre (0, 0, 2)mm), and 2 more pieces, bounded by" in c.message
    assert c.location == pytest.approx((24, 0, 2), abs=1e-6)


def test_render_highlights_the_overlap(tmp_path):
    from aicad.kernel.render import render

    result = build(Pair())
    views = render(result, views=("iso",), size=(200, 150), highlight="diagnostics")
    assert len(views) == 1 and views[0].png
    result.checks[:] = [dataclasses.replace(c, marks=()) for c in result.checks]  # the centre's faces only
    unmarked = render(result, views=("iso",), size=(200, 150), highlight="diagnostics")
    assert unmarked[0].png != views[0].png  # the overlap's six bounding faces are highlighted, not just two


# --- a failed check's location in the text form (Task 1 review: failures say where) -------------------------------


class Outer(Assembly):
    def build(self):
        self.kit = kit(lambda s: gap(s.level.up, s.level.low, at_least=30 * mm))().at(100 * mm, 0 * mm, 0 * mm)


def test_a_failed_checks_text_says_where_in_the_checking_parts_frame():
    from aicad.diagnostics import format_result

    result = build(Outer())
    [c] = [c for c in result.checks if not c.passed]
    assert c.location == pytest.approx((100, 0, 15))  # midway between the planes, in the world
    assert c.to_dict()["location"] == pytest.approx([100, 0, 15])  # the JSON is unchanged
    lines = format_result(result).splitlines()
    row = next(i for i, line in enumerate(lines) if "  FAIL  " in line)
    assert "nearest points (0, 0, 25)mm" in lines[row]  # a gap says where by its nearest points: no midpoint line
    assert not lines[row + 1].startswith("    "), lines


class Thin(Part):
    def build(self):
        self.body = Box(40 * mm, 20 * mm, 0.5 * mm)

    def checks(self):
        yield min_wall(0.8 * mm)


class Shelf(Assembly):
    def build(self):
        self.thin = Thin().at(100 * mm, 0 * mm, 0 * mm, turn=90 * deg)


def test_a_failed_checks_text_gives_its_location_in_the_checking_parts_frame():
    from aicad.diagnostics import format_result, point_text

    result = build(Shelf())
    [c] = [c for c in result.checks if not c.passed]
    x, y, z = c.local_location
    assert abs(x) <= 20 and abs(y) <= 10 and z == pytest.approx(0.25)  # on the plate, in its own frame
    assert c.location[0] > 80  # the JSON location stays in the world
    lines = format_result(result).splitlines()
    row = next(i for i, line in enumerate(lines) if "  FAIL  " in line)
    assert lines[row + 1] == f"    at {point_text(c.local_location)}", lines


def test_a_location_the_message_already_gives_is_not_repeated():
    from aicad.diagnostics import format_result

    result = build(Moved())
    text = format_result(result)
    assert "(centre (3.5, 1.5, 7)mm)" in text and "    at (" not in text, text


# --- probe FINDINGS quick fix 4: an overlap at a hole placed without at= says it sits at the face's centroid ----------


class Slotted(Part):
    """A 40 x 10 x 5mm plate, a 3mm hole through its top: with no at=, at the top's centroid, x 0."""

    hole_at = None

    def build(self):
        from aicad import Holes

        self.plate = Box(40 * mm, 10 * mm, 5 * mm)
        at = type(self).hole_at
        self.bore = (Holes(3 * mm) if at is None else Holes(3 * mm, at=[at])).through(self.plate.top)


class Pin(Part):
    def build(self):
        from aicad import Cylinder

        self.body = Cylinder(1.5 * mm, 10 * mm)


def _pinned(at):
    class Pinned(Assembly):
        """A pin meant for a hole at x 2.5, the hole elsewhere (the orrery's D-bore mid-slot)."""

        def build(self):
            self.plate = type("Plate", (Slotted,), {"hole_at": at})()
            self.pin = Pin().at(2.5 * mm, 0 * mm, -2 * mm)

        def checks(self):
            yield no_interference(self.plate, self.pin)

    return Pinned()


def test_an_overlap_at_a_hole_placed_without_at_says_it_sits_at_the_faces_centroid():
    """The orrery probe: `Holes(...).through(slot_face)` put the bore mid-slot, and the only symptom was an overlap."""
    c = only(build(_pinned(None)))
    assert not c.passed, c.message
    assert "pinned.plate.bore has no at=, so it sits at its face's centroid" in c.message[:200], c.message


def test_an_overlap_at_a_placed_hole_says_nothing_of_centroids():
    c = only(build(_pinned((1 * mm, 0 * mm))))
    assert not c.passed and "centroid" not in c.message, c.message

"""Bad designs on purpose: random parts each built to break one check in a way known by construction, which the check
must reject, with the same family's good designs, which it must pass (a check that rejects everything proves as
little as one that passes everything). Each family puts the flaw where a check that samples instead of covering
would miss it: a plate's wall round holes anywhere, a hole's sliver to the edge at any angle, a tube, a pin, a knife
edge; two parts overlapping by a thousandth of a millimetre along any axis.

A family a check still misses is kept here as a strict xfail naming its issue: fixing the check turns it into a
pass, and the strict xfail then fails until its mark is taken off.

    uv run pytest tests/test_fuzz_bad_designs.py --hypothesis-profile=fuzz   # the long hunt"""
import math

import pytest
from hypothesis import assume, example, given
from hypothesis import strategies as st

from aicad import Box, Chamfer, Cylinder, Datum, Extrude, Holes, Part, Revolve, Sketch, apart, build, fits, gap, hole
from aicad import min_wall, mm, no_interference
from aicad.catalog import M3, M3_HEATSET

LIMIT = 1.0  # mm: every min_wall family's limit
BAND = 0.03  # mm: a wall this near the limit is neither (the rays' refinement reads a curved wall to about 0.01mm)


def _wall(part) -> tuple[str, float | None, str]:
    (check,) = build(part).checks
    return check.status, None if check.measured is None else check.measured.value, check.message


def _judged(status: str, measured: float | None, message: str, truth: float, *, tol: float = 0.02) -> None:
    """A min_wall verdict against the wall the part was built with: under the limit fails, over it passes; a failing
    reading is the true wall to `tol`."""
    assume(abs(truth - LIMIT) > BAND)
    if truth < LIMIT:
        assert status == "fail", f"a {truth:.3f}mm wall passed min_wall({LIMIT}mm): {message}"
        assert measured == pytest.approx(truth, abs=tol), message
    else:
        assert status == "pass", f"a {truth:.3f}mm wall failed min_wall({LIMIT}mm): {message}"


# --- min_wall: a plate, holes anywhere through it -------------------------------------------------------------


@given(st.floats(0.2, 2.5), st.lists(st.tuples(st.floats(1, 6), st.floats(-14, 14), st.floats(-14, 14)), max_size=5))
def test_a_plate_with_holes_anywhere_reads_its_thickness(t, holes):
    # every hole well inside the 42mm plate and clear of the others: the plate's thickness is its thinnest wall
    for i, (d, x, y) in enumerate(holes):
        assume(21 - max(abs(x), abs(y)) - d / 2 > 3)
        for d2, x2, y2 in holes[:i]:
            assume(math.hypot(x - x2, y - y2) - (d + d2) / 2 > 3)

    class Plate(Part):
        process = "fdm"

        def build(self):
            self.plate = Box(42 * mm, 42 * mm, t * mm)
            for i, (d, x, y) in enumerate(holes):
                setattr(self, f"h{i}", Holes(d * mm, at=[(x * mm, y * mm)]).through(self.plate.top))

        def checks(self):
            yield min_wall(LIMIT * mm)

    _judged(*_wall(Plate()), min(t, 3.0))


# --- min_wall: curved walls --------------------------------------------------------------------------------------


@given(st.floats(2, 8), st.floats(0.05, 3), st.floats(-0.6, 0.6))
def test_a_hole_near_an_edge_reads_its_sliver(d, sliver, along):
    """A hole `sliver` mm from the plate's +x side, anywhere along it: the wall from its curved side to the flat."""
    x = 10 - sliver - d / 2
    y = along * (10 - d / 2 - 3)

    class Edge(Part):
        process = "fdm"

        def build(self):
            self.plate = Box(20 * mm, 20 * mm, 5 * mm)
            self.hole = Holes(d * mm, at=[(x * mm, y * mm)]).through(self.plate.top)

        def checks(self):
            yield min_wall(LIMIT * mm)

    _judged(*_wall(Edge()), min(sliver, 5.0))


@given(st.floats(2, 15), st.floats(0.1, 3), st.floats(4, 20))
def test_a_tube_reads_its_wall(r, wall, h):
    assume(r - wall > 0.5)

    class Tube(Part):
        process = "fdm"

        def build(self):
            self.body = Cylinder(r * mm, h * mm)
            self.bore = Holes(2 * (r - wall) * mm, at=[(0 * mm, 0 * mm)]).through(self.body.top)

        def checks(self):
            yield min_wall(LIMIT * mm)

    _judged(*_wall(Tube()), wall)


@given(st.floats(0.1, 2), st.floats(4, 20))
def test_a_pin_reads_its_diameter(r, h):
    class Pin(Part):
        process = "fdm"

        def build(self):
            self.body = Cylinder(r * mm, h * mm)

        def checks(self):
            yield min_wall(LIMIT * mm)

    _judged(*_wall(Pin()), 2 * r)


@given(st.floats(0.05, 3), st.floats(3, 6), st.floats(15, 30))
def test_a_wedge_reads_its_edge(edge, height, length):
    """A wedge `height` tall tapering over `length` to an end face `edge` tall: narrower than 30deg, a knife edge
    whose end is its thinnest wall."""
    assume(math.degrees(math.atan2(height - edge, length)) < 25)

    class Wedge(Part):
        process = "fdm"

        def build(self):
            pts = [(0 * mm, 0 * mm), (length * mm, 0 * mm), (length * mm, edge * mm), (0 * mm, height * mm)]
            self.body = Extrude(Sketch.polygon(points=pts), 10 * mm)

        def checks(self):
            yield min_wall(LIMIT * mm)

    _judged(*_wall(Wedge()), edge)


@given(st.floats(2, 60), st.floats(5, 30), st.booleans())
def test_a_wedge_brought_to_an_edge_has_no_wall_there(angle, length, turned):
    """#330: the wedge with no end face at all is 0 thick at its edge, turned round an axis or not. Past 30deg the edge
    is a corner, not a knife edge."""
    assume(abs(angle - 30) > 0.5)

    class Edge(Part):
        process = "fdm"

        def build(self):
            tall = length * math.tan(math.radians(angle))
            pts = [(20 * mm, 0 * mm), ((20 + length) * mm, 0 * mm), (20 * mm, tall * mm)]
            if turned:
                self.axial = Datum.axial("+z")
                self.body = Revolve(Sketch.polygon(points=pts).on(self.axial))
            else:
                self.body = Extrude(Sketch.polygon(points=pts), 30 * mm)

        def checks(self):
            yield min_wall(LIMIT * mm)

    status, measured, message = _wall(Edge())
    if angle < 30:
        assert status == "fail" and measured == 0 and "sharp edge" in message, message
    else:
        assert "sharp edge" not in message, message


@given(st.floats(4, 28))
def test_a_narrow_groove_is_no_sharp_edge(angle):
    """A V groove's two sides face each other across air: the material round its bottom is the block's."""
    half = 8 * math.tan(math.radians(angle / 2))

    class Grooved(Part):
        process = "fdm"

        def build(self):
            pts = [(-20, 0), (20, 0), (20, 16), (half, 16), (0, 8), (-half, 16), (-20, 16)]
            self.body = Extrude(Sketch.polygon(points=[(x * mm, y * mm) for x, y in pts]), 30 * mm)

        def checks(self):
            yield min_wall(LIMIT * mm)

    status, _, message = _wall(Grooved())
    assert status == "pass" and "sharp edge" not in message, message


# --- no_interference and apart: two blocks, along any axis --------------------------------------------------------


def _block(dx, dy, dz):
    class Block(Part):
        def build(self):
            self.body = Box(dx * mm, dy * mm, dz * mm)

    return Block()


_SIZES = st.tuples(st.floats(1, 30), st.floats(1, 30), st.floats(1, 30))


@given(_SIZES, _SIZES, st.sampled_from(range(3)), st.sampled_from((-1, 1)), st.floats(-1e-3, 3),
       st.floats(-0.45, 0.45), st.floats(-0.45, 0.45))
def test_two_blocks_overlap_exactly_when_they_do(a, b, axis, side, overlap, s, t):
    """`b` stands against `a` along `axis`, sunk `overlap` mm into it (negative: that far clear), its centre anywhere
    over `a`'s face: no_interference fails exactly when they overlap, and by the overlap's volume."""
    assume(abs(overlap) > 1e-4)
    centre = [0.0, 0.0, 0.0]
    centre[axis] = side * ((a[axis] + b[axis]) / 2 - overlap)
    others = [k for k in range(3) if k != axis]
    for k, f in zip(others, (s, t)):
        centre[k] = f * min(a[k], b[k])  # the faces overlap over at least a tenth of the smaller one
    lo = [max(-a[k] / 2, centre[k] - b[k] / 2) for k in range(3)]
    hi = [min(a[k] / 2, centre[k] + b[k] / 2) for k in range(3)]
    volume = math.prod(max(0.0, h - l) for l, h in zip(lo, hi))

    class Pair(Part):
        def build(self):
            self.a = _block(*a)
            self.b = _block(*b).at(centre[0] * mm, centre[1] * mm, (centre[2] - b[2] / 2 + a[2] / 2) * mm)

        def checks(self):
            yield no_interference(self.a, self.b)

    (check,) = build(Pair()).checks
    if overlap > 0:
        assert check.status == "fail", f"{overlap}mm deep overlap passed: {check.message}"
        assert check.measured.value == pytest.approx(volume, rel=1e-3, abs=1e-6)
    else:
        assert check.status == "pass", check.message


@given(st.floats(0, 5), st.floats(0.1, 5), st.sampled_from(range(3)))
def test_apart_fails_exactly_under_its_distance(g, at_least, axis):
    assume(abs(g - at_least) > 1e-3)
    shift = [0.0, 0.0, 0.0]
    shift[axis] = 10 + g

    class Pair(Part):
        def build(self):
            self.a = _block(10, 10, 10)
            self.b = _block(10, 10, 10).at(shift[0] * mm, shift[1] * mm, shift[2] * mm)

        def checks(self):
            yield apart(self.a, self.b, at_least * mm)

    (check,) = build(Pair()).checks
    assert (check.status == "fail") == (g < at_least), check.message
    assert check.measured.value == pytest.approx(g, abs=1e-6)


# --- insert wall and pilot wall: thin places between their even rays -----------------------------------------------


@given(st.floats(0.1, 0.25), st.floats(0.2, 0.6), st.integers(0, 35))
def test_insert_wall_finds_a_narrow_slot_between_its_even_rays(width, wall, ray):
    """A slot `width` mm wide cut in from the side toward an M3 insert's hole, ending `wall` mm from its bore, aimed
    halfway between two of the check's even rays."""
    r = M3_HEATSET.hole_d.value / 2 + 0.1  # printed: [fits] hole on the diameter
    angle = math.radians(10 * ray + 5)
    reach = 10 - r - wall  # the slot runs from `wall` off the bore out past the boss's side

    class Boss(Part):
        process = "fdm"

        def build(self):
            self.body = Cylinder(10 * mm, 10 * mm)
            self.holes = Holes(hole.insert(M3_HEATSET), at=[(0 * mm, 0 * mm)]).through(self.body.top)
            c, d = (math.cos(angle), math.sin(angle)), (-math.sin(angle), math.cos(angle))  # along, across
            corners = [(r + wall + a * (reach + 1), b * width / 2) for a, b in ((0, -1), (1, -1), (1, 1), (0, 1))]
            slot = Sketch.polygon(points=[((x * c[0] + y * d[0]) * mm, (x * c[1] + y * d[1]) * mm)
                                          for x, y in corners]).on(self.body.top)
            self.slot = Extrude(slot, 10 * mm, cut=True)

    checks = {c.name: c for c in build(Boss()).checks}
    insert = checks["holes: insert wall"]
    assert insert.status == "fail", insert.message
    assert insert.measured.value == pytest.approx(wall, abs=0.01), insert.message


@given(st.floats(0.1, 0.25), st.floats(0.15, 0.85), st.floats(0.2, 0.6))
def test_insert_wall_finds_a_groove_at_any_depth(width, share, wall):
    """A groove `width` mm tall turned round an M3 insert's boss to `wall` mm off its bore, its middle at `share` of the
    hole's depth: the check's even rays read four depths."""
    r = M3_HEATSET.hole_d.value / 2 + 0.1  # printed: [fits] hole on the diameter
    z = 10 - share * (M3_HEATSET.depth.value + 1)  # the hole starts at the boss's top, 10mm up

    class Boss(Part):
        process = "fdm"

        def build(self):
            self.body = Cylinder(8 * mm, 10 * mm)
            self.holes = Holes(hole.insert(M3_HEATSET), at=[(0 * mm, 0 * mm)]).through(self.body.top)
            self.axis = Datum.axial("+z")
            ring = [(r + wall, z - width / 2), (9, z - width / 2), (9, z + width / 2), (r + wall, z + width / 2)]
            self.groove = Revolve(Sketch.polygon(points=[(x * mm, y * mm) for x, y in ring]).on(self.axis), cut=True)

    [insert] = [c for c in build(Boss()).checks if c.name == "holes: insert wall"]
    assert insert.status == "fail", insert.message
    assert insert.measured.value == pytest.approx(wall, abs=0.01), insert.message


@given(st.floats(0.1, 0.25), st.floats(0.1, 0.25), st.floats(0.2, 0.8), st.floats(0, 360))
@example(width=0.25, height=0.25, share=0.5, turn=4.0)
def test_insert_wall_finds_a_slit_into_the_bore(width, height, share, turn):
    """A slit `width` x `height` mm from the boss's side right into the bore, at any angle and depth: 0mm of wall."""
    z = 10 - share * (M3_HEATSET.depth.value + 1)

    class Boss(Part):
        process = "fdm"

        def build(self):
            self.body = Cylinder(6 * mm, 10 * mm)
            self.holes = Holes(hole.insert(M3_HEATSET), at=[(0 * mm, 0 * mm)]).through(self.body.top)
            self.level = Datum.frame(at=(0 * mm, 0 * mm, (z - height / 2) * mm), normal="+z")
            c, s = math.cos(math.radians(turn)), math.sin(math.radians(turn))
            corners = [(x * c - y * s, x * s + y * c)
                       for x, y in ((1, -width / 2), (8, -width / 2), (8, width / 2), (1, width / 2))]
            self.slit = Extrude(Sketch.polygon(points=[(x * mm, y * mm) for x, y in corners]).on(self.level),
                                height * mm, cut=True)

    [insert] = [c for c in build(Boss()).checks if c.name == "holes: insert wall"]
    assert insert.status == "fail" and insert.measured.value == 0, insert.message


@given(st.floats(1.7, 4))
def test_insert_wall_passes_a_boss_with_a_wall_to_spare(wall):
    """The same boss whole, chamfered at its mouth and its rim: its wall read as built, no aimed ray finding less."""
    r = M3_HEATSET.hole_d.value / 2 + 0.1  # printed: [fits] hole on the diameter

    class Boss(Part):
        process = "fdm"

        def build(self):
            self.body = Cylinder((r + wall) * mm, 10 * mm)
            self.holes = Holes(hole.insert(M3_HEATSET), at=[(0 * mm, 0 * mm)]).through(self.body.top)
            self.lead = Chamfer(0.4 * mm, edges_between=(self.body.top, self.holes.wall))
            self.rim = Chamfer(0.4 * mm, edges_between=(self.body.top, self.body.side))

    [insert] = [c for c in build(Boss()).checks if c.name == "holes: insert wall"]
    assert insert.status == "pass", insert.message
    assert insert.measured.value == pytest.approx(wall, abs=0.02), insert.message


@given(st.floats(0.3, 1.1))
def test_a_hole_that_comes_out_into_another_has_its_wall(share):
    """A pilot set for a grub screw that meets a cross bore at `share` of its depth: the bore is its open end, no thin
    wall (the plotter's pen clamp)."""
    class Clamp(Part):
        process = "fdm"

        def build(self):
            self.body = Box(30 * mm, 30 * mm, 30 * mm)
            self.pilot = Holes(hole.pilot(M3, kind="forming"), 10 * mm).through(self.body.right)
            self.cross = Holes(12 * mm, at=[(15 * mm - (10 * share + 6) * mm, 0 * mm)]).through(self.body.top)

    [wall] = [c for c in build(Clamp()).checks if c.name == "pilot: pilot wall"]
    assert wall.status == "pass", wall.message


# --- fits and gap: a part beside its container, faces near at one edge only -----------------------------------------


@given(st.floats(2, 6), st.floats(12, 25))
def test_fits_refuses_a_part_outside_an_l_but_inside_its_box(size, at):
    """A block in the empty corner of an L (two bars meeting at a corner): inside the L's bounding box, touching
    nothing, and not inside the L."""

    class Ell(Part):
        def build(self):
            self.a = Box(40 * mm, 8 * mm, 10 * mm).at(0 * mm, -16 * mm, 0 * mm)
            self.b = Box(8 * mm, 40 * mm, 10 * mm).at(-16 * mm, 0 * mm, 0 * mm)

    class Outside(Part):
        def build(self):
            self.ell = Ell()
            self.x = _block(size, size, size).at((at - 12) * mm, (at - 12) * mm, 0 * mm)

        def checks(self):
            yield fits(self.x, inside=self.ell)

    (check,) = build(Outside()).checks
    assert check.status == "fail", check.message


@given(st.floats(0.05, 0.5))
def test_gap_at_most_refuses_faces_close_at_one_edge_only(near):
    """A plate over another, offset so their faces overlap along a strip at one edge only: `near` apart over the
    strip, nothing under the rest of the upper plate. gap(at_most=1mm) is meant to say the plates lie within 1mm."""

    class Plate(Part):
        def build(self):
            self.body = Box(20 * mm, 20 * mm, 2 * mm)
            self.port("top", self.body.top)
            self.port("bottom", self.body.bottom)

    class Stack(Part):
        def build(self):
            self.a = Plate()
            self.b = Plate().at((20 - 1) * mm, 0 * mm, (2 + near) * mm)

        def checks(self):
            yield gap(self.a.top, self.b.bottom, at_most=1 * mm)

    (check,) = build(Stack()).checks
    assert check.status == "fail", check.message

"""Hole-pattern geometry for card rules (`aicad.cards._geometry`): plain vectors, and hole centres fitted to a
nominal rectangle in any orientation, however lopsided the holes along its edges."""
import math

import pytest

from aicad.cards._core import as_length, by_text, range_text, whole, whole_count
from aicad.cards._geometry import (RectangleFit, add, as_point, box_middle, countersink_fault, countersinks_text, cross,
                                   dot, fit_rectangle, in_plane_distance, mean, mm_text, norm, onto_plane,
                                   perpendiculars, point_text, rectangle_corners, scale, sub, unit_vector, xyz)
from aicad.core.units import Quantity, mm


def rect(w, h, extra=()):
    """The corners of a w x h rectangle about the origin in the XY plane, counter-clockwise, then `extra`."""
    return [(-w / 2, -h / 2, 0.0), (w / 2, -h / 2, 0.0), (w / 2, h / 2, 0.0), (-w / 2, h / 2, 0.0)] + [
        (x, y, 0.0) for x, y in extra]


def placed(points, degrees=30.0, tilt=20.0, at=(120.0, -40.0, 15.0)):
    """`points` turned about Z, tilted about X and moved: the same pattern on a face somewhere in an assembly."""
    a, t = math.radians(degrees), math.radians(tilt)
    out = []
    for x, y, z in points:
        x, y = x * math.cos(a) - y * math.sin(a), x * math.sin(a) + y * math.cos(a)
        y, z = y * math.cos(t) - z * math.sin(t), y * math.sin(t) + z * math.cos(t)
        out.append(add((x, y, z), at))
    return out


def as_set(points, places=6):
    return {tuple(round(c, places) for c in p) for p in points}


# --- vectors -------------------------------------------------------------------------------------------------------


def test_the_vector_helpers():
    a, b = (1.0, 2.0, 3.0), (4.0, -5.0, 6.0)
    assert add(a, b) == (5.0, -3.0, 9.0) and sub(a, b) == (-3.0, 7.0, -3.0) and scale(a, 2) == (2.0, 4.0, 6.0)
    assert dot(a, b) == 12.0 and cross((1.0, 0.0, 0.0), (0.0, 1.0, 0.0)) == (0.0, 0.0, 1.0)
    assert norm((3.0, 4.0, 0.0)) == 5.0 and mean([a, b]) == (2.5, -1.5, 4.5)
    assert xyz((1 * mm, 2 * mm, 3 * mm)) == (1.0, 2.0, 3.0)


def test_in_plane_distance_leaves_out_the_offset_along_the_normal():
    # a hole centre on the plate's far side, 6mm below the pad, 2mm off to one side
    assert in_plane_distance((2.0, 0.0, -6.0), (0.0, 0.0, 0.0), (0.0, 0.0, 1.0)) == pytest.approx(2.0)
    assert onto_plane((2.0, 3.0, -6.0), (0.0, 0.0, 1.5), (0.0, 0.0, 1.0)) == (2.0, 3.0, 1.5)


def test_box_middle_and_mm_text():
    box = {"min": (-10 * mm, 0 * mm, 2 * mm), "max": (30 * mm, 8 * mm, 2 * mm)}
    assert box_middle(box) == (10.0, 4.0, 2.0)
    assert mm_text(1.126) == "1.13mm" and mm_text(-0.001) == "0mm" and mm_text(101.6) == "101.6mm"


# --- the rectangle's corners ---------------------------------------------------------------------------------------


@pytest.mark.parametrize("points", [rect(100, 100), rect(200, 100, [(0, -50), (0, 50)]), placed(rect(75, 75)),
                                    placed(rect(400, 200, [(0, 100), (100, -100)]), degrees=-65, tilt=80)],
                         ids=["square", "mis-e", "placed", "mis-f-placed"])
def test_the_corners_are_the_rectangles_whatever_its_place(points):
    corners = rectangle_corners(points)
    assert as_set(corners) == as_set(points[:4])
    # counter-clockwise about some normal: consecutive corners share a side
    sides = [norm(sub(corners[(i + 1) % 4], corners[i])) for i in range(4)]
    assert sides[0] == pytest.approx(sides[2]) and sides[1] == pytest.approx(sides[3])


def test_lopsided_edge_holes_do_not_move_the_corners():
    # MIS-F 1000 x 1000: nine holes on the top edge and one on the bottom. The holes' mean is pulled up, and the
    # bottom hole at x=400 lies further from it than either top corner: the four furthest from the mean are wrong.
    points = rect(1000, 1000, [(-400 + 100 * i, 500) for i in range(9)] + [(400, -500)])
    middle = mean(points)
    furthest = sorted(points, key=lambda p: -norm(sub(p, middle)))[:4]
    assert (400.0, -500.0, 0.0) in furthest  # the old way's mistake
    assert as_set(rectangle_corners(points)) == as_set(rect(1000, 1000))
    assert as_set(rectangle_corners(placed(points))) == as_set(placed(rect(1000, 1000)))


def test_a_hole_outside_the_rectangle_leaves_the_nearest_corners():
    points = rect(100, 100, [(0, 80)])  # a stray hole 30mm past the top edge
    assert as_set(rectangle_corners(points)) == as_set(rect(100, 100))


@pytest.mark.parametrize("points", [
    rect(100, 100)[:3],  # three
    [(float(x), 0.0, 0.0) for x in range(5)],  # collinear
    [(0.0, 0.0, 0.0), (100.0, 0.0, 0.0), (50.0, 80.0, 0.0), (50.0, 20.0, 0.0)],  # a triangle and a point inside it
], ids=["three", "collinear", "triangle"])
def test_no_rectangle_gives_none(points):
    assert rectangle_corners(points) is None
    assert fit_rectangle(points, 100, 100, 0.25) is None


# --- fitting to the nominal rectangle -------------------------------------------------------------------------------


def test_an_exact_pattern_fits_with_no_error():
    fit = fit_rectangle(placed(rect(200, 100, [(0, -50), (0, 50)])), 200, 100, 0.25,
                        lambda w, h: [(0.0, -h / 2), (0.0, h / 2)] if w >= h else [(-w / 2, 0.0), (w / 2, 0.0)])
    assert isinstance(fit, RectangleFit)
    assert fit.sides == pytest.approx((200, 100)) and (fit.w, fit.h) == pytest.approx((200, 100))
    assert fit.worst == pytest.approx(0, abs=1e-9) and fit.stray == ()
    assert fit.centre == pytest.approx((120.0, -40.0, 15.0))
    assert dot(fit.u, fit.v) == pytest.approx(0, abs=1e-12) and norm(fit.u) == pytest.approx(1)
    assert norm(sub(fit.at(fit.w / 2, fit.h / 2), fit.centre)) == pytest.approx(math.hypot(100, 50))


def test_a_turned_pattern_swaps_the_nominal_sizes_and_gives_the_width_first():
    fit = fit_rectangle(rect(100, 200), 200, 100, 0.25)  # asked 200 wide, lying 200 high
    assert fit.sides == pytest.approx((200, 100))
    assert norm(sub(fit.at(fit.w / 2, 0), fit.centre)) == pytest.approx(100)  # w runs the 200mm way


def test_off_places_are_measured_as_worst_or_stray():
    inch = [(x * 1.016, y * 1.016, 0.0) for x, y, _ in rect(100, 100)]
    assert fit_rectangle(inch, 100, 100, 0.25).worst == pytest.approx(math.hypot(0.8, 0.8))  # 1.13mm
    fit = fit_rectangle(rect(100, 100, [(0, 30)]), 100, 100, 0.25)
    assert fit.worst == pytest.approx(0, abs=1e-9) and fit.stray == pytest.approx((math.hypot(50, 20),))
    nudged = rect(400, 200, [(0.2, 100)])  # on its 100mm-step place within the tolerance

    def steps(w, h):  # the 100mm steps along the two width edges only, in the orientation asked
        return [(-w / 2 + 100 * i, y) for i in range(1, round(w / 100)) for y in (-h / 2, h / 2)]

    for points in (nudged, placed(nudged), [(y, x, z) for x, y, z in nudged]):  # as asked, placed, lying turned
        fit = fit_rectangle(points, 400, 200, 0.5, steps)
        assert fit.stray == () and fit.worst == pytest.approx(0.2)


def test_the_fit_maps_the_places_of_a_turned_pattern_itself():
    # asked 200 wide x 100 high with one extra place, the middle of the +height side; the holes lie turned, 200 high.
    # The callback is asked in the orientation given and the fit maps (x, y) to (y, x): the place lands on the middle
    # of a 200mm side (x = +-50). Unmapped it would land on a 100mm side's middle (y = +-100), 111.8mm from both.
    asked = []

    def one_side(w, h):
        asked.append((w, h))
        return [(0.0, h / 2)]

    turned = set()
    for degrees in (0, 30, 90, 120, 200):  # the hull's first edge, and so u, falls on either side across these
        fit = fit_rectangle(placed(rect(100, 200, [(50, 0), (-50, 0)]), degrees=degrees), 200, 100, 0.25, one_side)
        assert asked[-1] == (200, 100)
        assert fit.sides == pytest.approx((200, 100))
        turned.add(fit.w == pytest.approx(100))
        # one hole is on the place; a rectangle has no handedness, so which one is the fit's sign of u: the other
        # is the mirror place, the 100mm across
        assert fit.worst == pytest.approx(0, abs=1e-9) and fit.stray == pytest.approx((100.0,)), degrees
    assert turned == {True, False}  # both paths taken


# --- the helpers the card modules share (M2e final review) ----------------------------------------------------------


def test_the_shared_text_and_size_helpers():
    assert range_text(2 * mm, 3 * mm) == "2 to 3mm" and by_text(117 * mm, 117 * mm) == "117 x 117mm"
    assert as_length(-1e-9) == 0 * mm and as_length(1.23456789).value == 1.234568
    assert point_text((-50.0, -0.0, 8.0)) == "(-50.0, 0.0, 8.0)mm" and xyz(as_point((1.0, 2.0, 3.0))) == (1, 2, 3)
    assert [whole(n) for n in (100, 100.0, 100.5, "100", True, 100 * mm)] == [100, 100, None, None, None, None]
    assert [whole_count(n) for n in (2, 2.0, 0, -1, False)] == [2, 2, None, None, None]


def test_unit_vector_and_perpendiculars():
    assert unit_vector((3.0, 0.0, 4.0)) == pytest.approx((0.6, 0.0, 0.8))
    for n in ((0.0, 0.0, 1.0), (1.0, 0.0, 0.0), unit_vector((1.0, 2.0, -2.0))):
        p, q = perpendiculars(n)
        assert [abs(dot(a, b)) for a, b in ((p, n), (q, n), (p, q))] == pytest.approx([0, 0, 0], abs=1e-12)
        assert (norm(p), norm(q)) == pytest.approx((1, 1))


def seat(angle: float, across: float, z: float = 0.0) -> dict:
    return {"angle": Quantity(angle, "angle"), "diameter": across * mm, "mouth": (0 * mm, 0 * mm, z * mm)}


@pytest.mark.parametrize("seats, fault", [
    ([seat(82, 8), seat(82, 8)], None),
    ([seat(82, 8), None], (2, "none", 0.0, 0.0)),
    ([seat(90, 8)], (1, "angle", 90, 8)),
    ([seat(82, 8, -2.5)], (1, "off", 82, 2.5)),
    ([seat(82, 6)], (1, "narrow", 82, 6)),
    ([seat(82, 11)], (1, "wide", 82, 11)),
])
def test_countersink_fault_is_the_first_hole_out_of_the_band(seats, fault):
    found = countersink_fault(seats, (0.0, 0.0, 1.0), (0.0, 0.0, 0.0), (80, 82), (7, 10), 0.01)
    assert found == (pytest.approx(fault) if fault else None)
    assert countersink_fault([seat(82, 11)], (0.0, 0.0, 1.0), (0.0, 0.0, 0.0), (80, 82), (7, None), 0.01) is None
    assert countersinks_text([seat(82, 8.73), seat(81, 8.734)]) == "82deg, 8.73mm across; 81deg, 8.73mm across"

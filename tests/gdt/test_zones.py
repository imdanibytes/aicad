"""The stack-up solver on cases worked by hand."""
from dataclasses import replace

import pytest

from aicad.kits.gdt.zones import Loose, Mate, ZoneSurface, Wanted, Zone, packs, stacked, unfilled

UP = (0, 0, 1)


def flat(name, z, normal=UP, half=50):
    return ZoneSurface(name, "plane", ((-half, -half, z), (half, -half, z), (half, half, z), (-half, half, z)), normal,
                   part=name[1:])


def rod(name, x, size, inner, y=0.0):
    return ZoneSurface(name, "cylinder", ((x, y, 0), (x, y, 10)), UP, 5, size, inner, part=name)


@pytest.fixture
def plates():
    """Three plates of 10 ±0.05 one on another: `(zones, mates, the bottom, the top)`."""
    zones, mates, under, first = [], [], None, None
    for i in range(3):
        low, high = flat(f"b{i}", 10 * i, (0, 0, -1)), flat(f"t{i}", 10 * i + 10)
        zones.append(Zone(f"thick {i}", high, 0.1, ((low,),)))
        if under is None:
            first = low
        else:
            mates.append(Mate(f"seat {i}", "seat", low, under))
        under = high
    return zones, mates, first, under


def test_three_plates_add_up(plates):
    zones, mates, low, high = plates
    got = stacked(zones, mates, Wanted(low, high, UP, ((0, 0, 30),)))
    assert (got.least.change, got.most.change) == (pytest.approx(-0.15), pytest.approx(0.15))
    assert got.likely == (pytest.approx(-0.05 * 3**0.5), pytest.approx(0.05 * 3**0.5))
    assert [share[2] for share in got.shares] == [pytest.approx(0.05)] * 3


@pytest.mark.parametrize("wider", range(3))
def test_tolerances_that_give_the_same_are_listed_by_name(plates, wider):
    """The solver's last digit differs between machines: it must not order them."""
    zones, mates, low, high = plates
    zones[wider] = replace(zones[wider], t=zones[wider].t + 1e-10)
    got = stacked(zones, mates, Wanted(low, high, UP, ((0, 0, 30),)))
    assert [share[0] for share in got.shares] == ["thick 0", "thick 1", "thick 2"]


def test_a_tilt_grows_with_its_lever_arm(plates):
    zones, mates, low, high = plates  # 200 out from faces 50 to each side: each plate's 0.05 becomes 0.2
    got = stacked(zones, mates, Wanted(low, high, UP, ((200, 0, 30),)))
    assert got.most.change == pytest.approx(0.6)


def test_a_loose_pin_moves_by_half_its_largest_clearance():
    hole, pin = rod("hole", 0, (0.015, 0.0), True), rod("pin", 0, (-0.005, -0.014), False)
    got = stacked([Zone("place", hole, 0.02, ((flat("A", 0),),))], [Mate("fit", "play", pin, hole)],
                  Wanted(hole, pin, (1, 0, 0), ((0, 0, 5),)))
    assert got.most.change == pytest.approx((0.015 + 0.014) / 2, abs=1e-5)


def test_maximum_material_lets_the_zone_grow_with_the_hole():
    datums = ((flat("A", 0),), (rod("B", -30, (0.015, 0.0), True),), (rod("C", 0, (0.015, 0.0), True, 30),))
    hole = rod("hole", 0, (0.015, 0.0), True)
    wanted = Wanted(datums[1][0], hole, (1, 0, 0), ((0, 0, 5),))
    fixed = stacked([Zone("place", hole, 0.02, datums)], [], wanted)
    grows = stacked([Zone("place", hole, 0.02, datums, mmc=True)], [], wanted)
    assert fixed.most.change == pytest.approx(0.01, abs=1e-5)
    assert grows.most.change == pytest.approx(0.01 + 0.0075, abs=1e-5)


def test_what_nothing_holds_is_loose():
    with pytest.raises(Loose):
        stacked([], [], Wanted(rod("B", -30, None, True), rod("hole", 0, None, True), (1, 0, 0), ((0, 0, 5),)))


def test_shim_packs_leave_gaps_where_no_pack_fits():
    made = packs((0.1, 0.2))
    assert made[0] == 0 and 0.3 in [round(p, 6) for p in made]
    assert unfilled(0.05, 0.6, 0.05, 0.15, made) == []
    assert unfilled(0.02, 0.6, 0.05, 0.15, made)  # a room under the least float: nothing goes in and nothing is enough


def test_a_faces_outline_is_the_same_however_its_edges_run():
    import numpy as np
    from build123d import Circle, Pos, Rectangle

    from aicad.kernel.face_place import outline

    plate = Rectangle(40, 20) + Pos(20, 3) * Circle(9)
    split = plate.intersect(Pos(-11, 0) * Rectangle(43.7, 60)) + plate.intersect(Pos(31, 0) * Rectangle(40.3, 60))
    up = np.array([0, 0, 1.0])
    whole, parts = outline([plate.face().wrapped], up), outline([f.wrapped for f in split.faces()], up)
    assert np.allclose(whole, parts, atol=1e-6)
    assert np.max(np.hypot(whole[:, 0] - 20, whole[:, 1] - 3)[whole[:, 0] > 21]) == pytest.approx(9, abs=1e-6)

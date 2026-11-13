"""`aicad.parts.lego` (the Lego example): the elements' sizes and LEGO numbers, `Layout`'s cells as turned, its
clashes and its clutch (`holds`, `unheld`), and the house's layout at its default size. Pure Python: no kernel."""
import importlib.util
from pathlib import Path

import pytest

from aicad.parts import lego
from aicad.parts.lego import (
    Baseplate32,
    Brick1x4,
    Brick2x2,
    Brick2x4,
    Layout,
    LegoError,
    PlacedElement,
    Plate2x4,
    Slope2x2,
    Slope4x2,
)

HOUSE = Path(__file__).parents[2] / "examples" / "lego" / "parts" / "house.py"


def _house():
    spec = importlib.util.spec_from_file_location("lego_house", HOUSE)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def test_the_elements_carry_legos_numbers_and_sizes():
    assert Brick2x4().designation == "LEGO 3001 Brick 2 x 4"
    assert (Brick2x4.nx, Brick2x4.ny, Brick2x4.levels) == (2, 4, 3)
    assert Plate2x4().height == pytest.approx(3.2) and Brick2x4().height == pytest.approx(9.6)
    assert Baseplate32().height == lego.BASE_T
    assert Brick2x4.process == "none" and Brick2x4.material == "abs"  # bought, ABS
    # the tube fills the gap four studs leave, to the micron: the stud's nominal line contact
    assert 2 * (4 * 2 ** 0.5 - lego.STUD_R) - 2 * lego.TUBE_R == pytest.approx(0.0, abs=0.01)
    assert lego.PITCH - 2 * lego.STUD_R == pytest.approx(2 * lego.PIN_R)  # the pin between two studs


def test_a_turned_element_fills_its_turned_footprint():
    p = PlacedElement(Brick2x4, 3, 5, 0, turn=90)
    assert p.size == (4, 2)
    assert sorted(p.cells()) == sorted((i, j) for i in range(3, 7) for j in range(5, 7))
    assert p.centre() == pytest.approx((5 * 8.0, 6 * 8.0, lego.BASE_T))
    for turn in lego.TURNS:  # every turn keeps the footprint's cells inside its box
        q = PlacedElement(Slope4x2, 0, 0, 0, turn=turn)
        fx, fy = q.size
        assert sorted(q.cells()) == sorted((i, j) for i in range(fx) for j in range(fy))


def test_a_slopes_studs_are_its_back_row_as_turned():
    assert sorted(PlacedElement(Slope2x2, 0, 0, 0).stud_cells()) == [(0, 1), (1, 1)]  # +y row
    assert sorted(PlacedElement(Slope2x2, 0, 0, 0, turn=180).stud_cells()) == [(0, 0), (1, 0)]  # falls toward +y
    assert sorted(PlacedElement(Slope2x2, 0, 0, 0, turn=90).stud_cells()) == [(0, 0), (0, 1)]


def test_clashes_name_a_shared_cell_and_a_brick_off_the_plate():
    lay = Layout()
    lay.add(Brick2x2, 0, 0, 0)
    lay.add(Plate2x4, 1, 1, 2)  # in the brick's top plate at cell (1, 1)
    lay.add(Brick1x4, 31, 30, 0)  # runs off the far edge
    out = lay.clashes()
    assert any("both fill cell (1, 1) at level 2" in c for c in out)
    assert any("off the baseplate at cell (31, 32)" in c for c in out)
    assert Layout(items=[PlacedElement(Brick2x2, 4, 4, 3)]).clashes() == []  # in the air, but not in another's cell


def test_unheld_follows_the_studs_from_the_baseplate():
    lay = Layout()
    a = lay.add(Brick2x4, 0, 0, 0)
    b = lay.add(Brick2x4, 1, 0, 3)  # on a's right column of studs
    c = lay.add(Brick2x2, 10, 10, 3)  # in the air
    assert lay.unheld() == [c]
    links = lay.holds()
    assert 0 in links[1] and 1 in links[0] and -1 in links[0]  # both ways, and a on the baseplate
    # a bridge: held from above where nothing is under it
    lay = Layout()
    lay.add(Brick2x2, 0, 0, 0)
    lay.add(Brick2x2, 2, 0, 3)  # its underside over nothing
    lay.add(Brick2x4, 1, 0, 6, turn=90)  # on the second's studs, and over cell column 4
    assert [p.i for p in lay.unheld()] == [2, 1]
    lay.add(Brick2x2, 4, 0, 0)
    lay.add(Brick2x2, 4, 0, 3)  # a pier under the long brick's column 4: it holds it, and it the second from above
    assert lay.unheld() == []
    assert a is not b


def test_add_refuses_what_is_not_an_element_on_the_grid():
    lay = Layout()
    with pytest.raises(LegoError):
        lay.add(Baseplate32, 0, 0, 0)
    with pytest.raises(LegoError):
        lay.add(Brick2x4, 0, 0, 0, turn=45)
    with pytest.raises(LegoError):
        lay.add(Brick2x4, 0.5, 0, 0)


def test_the_house_layout_is_whole_and_held():
    house = _house()
    for w, d, c, count in ((8, 6, 3, 39), (24, 12, 8, 256), (30, 30, 24, 1128)):
        lay = Layout()
        house.house(lay, (32 - w) // 2, (32 - d) // 2, w, d, c)
        assert len(lay.items) == count
        assert lay.clashes() == [] and lay.unheld() == []


def test_the_bond_breaks_its_joints_half_a_brick_from_the_course_under_it():
    house = _house()
    even = house._pieces(0, 16, 0, house.WALL_BRICKS)
    odd = house._pieces(0, 16, 2, house.WALL_BRICKS)
    joints = lambda ps: {at for at, _ in ps[1:]}
    assert joints(even) == {4, 8, 12} and joints(odd) == {2, 6, 10, 14}
    assert sum(n for _, n in odd) == 16

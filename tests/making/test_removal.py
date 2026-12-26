"""What a tool reaches from one direction (`aicad.kits.making.removal`), against shapes whose answer is geometry: a
pocket is cleared when the cutter fits in it and the holder either fits too or never gets down to it."""
import numpy as np
import pytest
from hypothesis import given, settings
from hypothesis import strategies as st

from aicad.kits.making.removal import MAYBE, SURE, Blocks, Cutter, HeightGrid, cleared, highest_within, mill, tip_floor

H = 0.5
SPREAD = H * 2 ** -0.5  # the maps below are made cell by cell, so a reading is at most half a cell's diagonal away


def cutter(d=10.0, out=30.0, holder=((40.0, 50.0),), flute=20.0, corner=0.0):
    return Cutter("t", d, flute, out, holder, corner=corner)


def pocket(width, deep, across=60.0):
    """A block's top at z = 0 with a square pocket `width` wide and `deep` in its middle: `(grid, height map, inside)`."""
    grid = HeightGrid.over((-across / 2, -across / 2), (across / 2, across / 2), 30.0, H)
    x = grid.x0 + H * np.arange(grid.nx)
    y = grid.y0 + H * np.arange(grid.ny)
    out = np.maximum(np.abs(x)[None, :], np.abs(y)[:, None])
    top = np.where(out <= across / 2, 0.0, -np.inf)
    return grid, np.where(out < width / 2, -deep, top), out < width / 2


def cuts(tool, width, deep, sense):
    """Whether `tool` gets to the pocket's floor at its middle, from the solid block."""
    grid, part, inside = pocket(width, deep)
    left = np.where(np.isfinite(part), 0.0, -np.inf)
    got = mill(tool, part, left, grid.empty(), H, SPREAD, sense)
    return got.left[grid.ny // 2, grid.nx // 2] <= -deep + 1e-6


@settings(max_examples=60, deadline=None)
@given(width=st.floats(6, 50), deep=st.floats(2, 40), d=st.floats(3, 25), out=st.floats(5, 45),
       holder=st.floats(26, 45))
def test_a_pocket_is_cut_only_by_a_tool_that_fits_it(width, deep, d, out, holder):
    """A tool that stands `out` cuts that deep all over the pocket, then as deep again where its holder follows it in;
    past that it depends on how far the holder can move, which no line of geometry says."""
    tool = cutter(d=d, out=out, holder=((holder, 60.0),), flute=min(out, 60.0))
    if cuts(tool, width, deep, SURE):
        assert d <= width and (out >= deep or holder <= width)
    if d <= width and (out >= deep or (holder <= width and 2 * out >= deep)):
        assert cuts(tool, width, deep, MAYBE)
    room = 6 * H  # clear of the walls by more than the maps can blur, the sure reading finds it too
    if d + room <= width and (out >= deep or (holder + room <= width and 2 * out >= deep)):
        assert cuts(tool, width, deep, SURE)


def test_a_holder_meets_stock_an_earlier_tool_would_have_cleared():
    """The holder can't come down beside a wall of stock; with the stock faced off first it can."""
    grid, part, _ = pocket(16.0, 25.0)
    tall = np.where(np.isfinite(part), 20.0, -np.inf)
    short = cutter(d=10.0, out=30.0)
    face = cutter(d=40.0, out=60.0, flute=25.0)
    ledge = np.where(np.arange(grid.nx)[None, :] * H + grid.x0 < -14.0, 20.0, -np.inf)  # what the tool may not cut
    middle = (grid.ny // 2, grid.nx // 2)
    alone = mill(short, np.maximum(part, ledge), tall, grid.empty(), H, SPREAD)
    assert alone.left[middle] > -25.0
    faced = mill(face, part, tall, grid.empty(), H, SPREAD).left
    assert mill(short, part, faced, grid.empty(), H, SPREAD).left[middle] == pytest.approx(-25.0)


def test_a_ball_nose_leaves_its_radius_in_a_corner():
    grid, part, _ = pocket(30.0, 15.0)
    ball = cutter(d=8.0, corner=4.0)
    left = np.where(np.isfinite(part), 0.0, -np.inf)
    j, i = grid.ny // 2, int(round((14.0 - grid.x0) / H))  # 1mm off the wall
    low = mill(ball, part, left, grid.empty(), H, SPREAD, MAYBE).left[j, i]
    high = mill(ball, part, left, grid.empty(), H, SPREAD, SURE).left[j, i]
    exact = -15.0 + 4.0 - (16.0 - 9.0) ** 0.5
    assert low <= exact <= high


# a cube 10mm tall on a table: a cutter whose rim is past the cube's face rides on it, one short of it clears it
@pytest.mark.parametrize("x, r, height", [(14.0, 5.0, 10.0), (16.0, 5.0, 0.0), (0.0, 5.0, 10.0), (29.0, 20.0, 10.0),
                                          (31.0, 20.0, 0.0)])
def test_a_tip_rides_on_the_highest_thing_under_its_disc(x, r, height):
    grid = HeightGrid.over((-40, -40), (40, 40), 25.0, H)
    top = grid.box((-10, -10, 0), (10, 10, 10), grid.box((-40, -40, -1), (40, 40, 0), grid.empty()))
    j, i = int(round(-grid.y0 / H)), int(round((x - grid.x0) / H))
    tool = cutter(d=2 * r)
    sure = tip_floor(tool, top, grid.empty(), H, SPREAD, SURE)[j, i]
    maybe = tip_floor(tool, top, grid.empty(), H, SPREAD, MAYBE)[j, i]
    assert maybe <= height <= sure
    assert sure == maybe == height or abs(abs(x) - 10 - r) < 2 * H


def test_what_is_cleared_lies_between_the_two_readings():
    grid, part, _ = pocket(30.0, 10.0)
    tool = cutter(d=10.0)
    tip = tip_floor(tool, part, grid.empty(), H, SPREAD, SURE)
    assert (cleared(tool, tip, H, SPREAD, SURE) >= cleared(tool, tip, H, SPREAD, MAYBE)).all()


def test_the_material_seen_from_another_side_is_never_too_low():
    full = np.zeros((20, 20, 20), bool)
    full[5:10, 5:10, 5:15] = True
    blocks = Blocks(np.zeros(3), 1.0, full)
    turn = np.array([[0.0, 1.0, 0.0], [0.0, 0.0, 1.0], [1.0, 0.0, 0.0]])  # looked at along +x
    grid = HeightGrid.over((0, 0), (20, 20), 3.0, 0.5)
    top = blocks.top(turn, grid)
    assert highest_within(top, grid, (7.0, 10.0), 0.4)[0] >= 9.5
    assert highest_within(top, grid, (1.0, 10.0), 0.4)[0] == -np.inf
    cut = blocks.drop(lambda p: p[:, 2] > 9.5)
    assert cut.full.sum() == 5 * 5 * 5


def test_a_chamfer_mill_is_read_as_discs_either_side_of_its_cone():
    cone = Cutter("c", 10.0, 4.0, 30.0, ((14.0, 60.0),), point=4.0, tip=2.0)
    for outer, side in ((False, 1), (True, -1)):
        for radius, z in cone.cutting(outer):
            assert side * (z - (radius - 1.0)) >= -1e-9  # the cone is 1mm out at its tip and 45 degrees
        assert max(r for r, _ in cone.cutting(outer)) == 5.0

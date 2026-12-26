"""A sliced file read back, on files written by hand (`by_hand`): what each says is laid, and each way a print goes wrong found in it,
one at a time, where it is and as large as it is."""
import numpy as np
import pytest
import shapely

from aicad.analysis.program import ProgramError
from aicad.kits.slicing.laid_layers import CellGrid, bead_layers, picture_layers, read_gcode, read_pictures, seconds_of
from aicad.kits.slicing.laid_reading import PrintRules, clear_along, read_laid
from tests.slicing.by_hand import gcode, sl1, stack

IN, HELD = "Solid infill", "Support material"
RULES = PrintRules(wide=0.8, near=0.3, gap=0.25, reach=5.0, tool=2.0)
LEG, TOP = shapely.box(-5, -5, 5, 5), shapely.box(-20, -5, 20, 5)
GRID = CellGrid.round((-20, -5), (20, 5), 5.0)


def tee(z):
    """A leg 10mm high under a top 40mm long and 2mm thick."""
    return LEG if z < 10 else TOP


def read(section, tall=12.0, part=tee):
    laid = read_gcode(gcode(stack(section, tall)), 1.75)
    return read_laid(bead_layers(laid, GRID, (0, 0)), part, GRID, RULES, 12.0)


def props(z, of=TOP.difference(LEG.buffer(1))):
    return {IN: tee(z)} | ({HELD: of} if z < 9.8 else {})


def test_a_part_laid_whole_on_supports_has_nothing_wrong():
    found = read(props)
    assert (found.missing.much, found.past.much, found.adrift.much, found.stuck.much) == (0, 0, 0, 0)
    assert found.reaching.at is None
    assert found.part == pytest.approx(10 * 10 * 10 + 40 * 10 * 2, rel=0.02)
    assert found.support == pytest.approx(2 * 14 * 10 * 9.8, rel=0.03)
    assert np.unique(found.touches[:, 2]) == pytest.approx([10])  # the top's underside, and no more
    assert len(found.touches) * found.cell == pytest.approx(2 * 14 * 10, rel=0.03)


def test_an_arm_with_nothing_under_it_is_found_by_how_far_it_reaches():
    found = read(lambda z: {IN: tee(z)})
    assert found.reaching.worst == pytest.approx(15, abs=0.3) and abs(found.reaching.at[0]) == pytest.approx(20, abs=0.3)
    assert found.reaching.at[2] == pytest.approx(10)


def test_a_layer_that_starts_on_nothing_is_found():
    island = shapely.box(12, -2, 16, 2)
    part = lambda z: LEG if z < 6 else LEG.union(island)  # noqa: E731
    found = read(lambda z: {IN: part(z)}, part=part)
    assert found.adrift.much == pytest.approx(16, rel=0.05) and found.adrift.at[2] == pytest.approx(6)


@pytest.mark.parametrize("left, where", [(shapely.box(3, -5, 5, 5), 3.5), (shapely.box(-5, -5, -3, 5), -4.5)])
def test_a_piece_the_file_leaves_out_is_found(left, where):
    found = read(lambda z: props(z) if z > 4 else {**props(z), IN: LEG.difference(left)})
    # the band along the outline, as inside it lies infill, less what is near what is laid, and its first layer
    assert found.missing.much == pytest.approx((0.8 * 10 + 2 * 0.8 * (2 - 0.8 - 0.3)) * 3.8, rel=0.05)
    assert found.missing.at[0] == pytest.approx(where, abs=1.5)


def test_whole_heights_the_file_leaves_out_are_found():
    assert read(props, tall=11.0).missing.much == pytest.approx(40 * 10, rel=0.1)  # its top never laid
    gone = stack(props, 12.0)
    laid = read_gcode(gcode([(t, r) for t, r in gone if not 4 < t < 6]), 1.75)
    assert read_laid(bead_layers(laid, GRID, (0, 0)), tee, GRID, RULES, 12.0).missing.much > 100


def test_what_is_laid_past_the_part_is_found():
    found = read(lambda z: {IN: tee(z).union(shapely.box(4, -1, 8, 1)) if z < 1 else tee(z), **({HELD: props(z)[HELD]} if 1 < z < 9.8 else {})})
    assert found.past.much == pytest.approx(3 * 2 * 1, rel=0.3)


def test_support_shut_in_a_room_with_a_slit_is_stuck_and_in_the_open_is_not():
    room, slit = shapely.box(-12, -3, 0, 3), shapely.box(-20, -0.5, -12, 0.5)

    def box(z):
        return TOP if not 2 < z < 10 else TOP.difference(room).difference(slit)
    found = read(lambda z: {IN: box(z)} | ({HELD: room.buffer(-0.5)} if 2.2 < z < 9.8 else {}), part=box)
    assert found.stuck.much == pytest.approx(11 * 5 * 7.4, rel=0.15)
    assert -12 < found.stuck.at[0] < 0 and 2 < found.stuck.at[2] < 10


@pytest.mark.parametrize("way", [(1, 0, 0), (0, -1, 0), (0, 0, 1), (1, 1, 0), (-1, 0, 1), (1, -1, 1)])
def test_a_way_out_is_clear_only_past_nothing(way):
    room = np.random.default_rng(3).random((7, 8, 9)) > 0.15
    clear, shape = clear_along(room, way), np.array(room.shape)
    for at in np.ndindex(room.shape):
        here, seen = np.array(at), True
        while ((here >= 0) & (here < shape)).all():
            seen &= bool(room[tuple(here)])
            here = here + way[::-1]
        assert clear[at] == seen


def test_the_cells_of_a_section_are_those_whose_middle_is_in_it():
    ring = shapely.Point(3, 4).buffer(5).difference(shapely.Point(3, 4).buffer(3))
    region = shapely.union_all([ring, shapely.Point(3, 4).buffer(1), shapely.box(9, 0, 12.03, 7)])
    grid = CellGrid.round((-2, -1), (12, 9), 2)
    x, y = grid.centres(*np.indices((grid.ny, grid.nx)))
    assert (grid.filled(region) == shapely.contains_xy(region, x, y)).all()
    assert not grid.filled(shapely.Polygon()).any()


def test_a_file_s_own_figures_are_read_beside_its_moves():
    read_ = read_gcode(gcode(stack(props, 12.0), said=100.0), 1.75)
    assert read_.said == 100 and read_.seconds == 3723 and read_.filament > 900
    assert seconds_of("1d 1h 1m 1s") == 90061


@pytest.mark.parametrize("line", ["G2 X1 Y1 I1 J0 E1", "G20", "G91"])
def test_a_move_it_cannot_read_is_refused(line):
    text = gcode(stack(props, 1.0)).replace("; filament used", f"{line}\n; filament used")
    with pytest.raises(ProgramError, match="is not a straight move"):
        read_gcode(text, 1.75)


def test_a_file_that_does_not_say_its_figures_is_refused():
    with pytest.raises(ProgramError, match="does not say its filament used"):
        read_gcode("G1 X1 Y1\n", 1.75)


@pytest.mark.parametrize("upright", [False, True])
@pytest.mark.parametrize("mirror", [(0, 0), (1, 0), (0, 1), (1, 1)])
def test_a_resin_file_s_pictures_lie_where_the_bed_has_them(upright, mirror):
    """A block at x 6 to 9 and y 2 to 4 of a bed 16 by 10mm, stored every way a printer's screen has it."""
    x, y = (np.arange(160) + 0.5) / 10, (np.arange(100) + 0.5) / 10
    lit = ((y > 2) & (y < 4))[:, None] & ((x > 6) & (x < 9))  # y up, x right
    if upright:
        stored = lit.T  # rows are x, columns y
        stored = stored if mirror[1] else stored[::-1]
        stored = stored if mirror[0] else stored[:, ::-1]
    else:
        stored = lit if mirror[1] else lit[::-1]
        stored = stored[:, ::-1] if mirror[0] else stored
    file, tally = read_pictures(sl1([stored * 255] * 3, 0.05, 0.1, upright, mirror)), []
    grid = CellGrid.round((0, 0), (16, 10), 0.0)
    layers = list(picture_layers(file, grid, (0, 0), tally))
    assert len(layers) == 3 and layers[2].high == pytest.approx(0.15) and [a for a, _ in tally] == pytest.approx([6.0] * 3) and not any(e for _, e in tally)
    rows, columns = np.nonzero(layers[1].part)
    gx, gy = grid.centres(rows, columns)
    assert (gx.min(), gx.max(), gy.min(), gy.max()) == pytest.approx((6.05, 8.95, 2.05, 3.95), abs=0.11)


@pytest.mark.parametrize("lit, at_edge", [((0, 5), True), ((5, 60), True), ((5, 59), False)])
def test_a_picture_lit_to_the_screen_s_edge_is_told(lit, at_edge):
    picture = np.zeros((40, 60), np.uint8)
    picture[10:20, lit[0]:lit[1]] = 255
    tally = []
    list(picture_layers(read_pictures(sl1([picture], 0.05, 0.1)), CellGrid.round((0, 0), (6, 4), 0.0), (0, 0), tally))
    assert tally[0][1] is at_edge

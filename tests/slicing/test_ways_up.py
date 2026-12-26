"""Which ways up are worth slicing, and the turn on the bed that fits a part, on boxes worked out by hand."""
import numpy as np
import pytest

from aicad.kits.slicing.ways_up import likely_ways, turn_to_fit

CORNERS = np.array([(x, y, z) for x in (0, 1) for y in (0, 1) for z in (0, 1)], float)
FACES = [(0, 1, 3, 2), (4, 6, 7, 5), (0, 4, 5, 1), (2, 3, 7, 6), (0, 2, 6, 4), (1, 5, 7, 3)]


def box(low, high) -> np.ndarray:
    points = np.array(low) + CORNERS * (np.array(high) - np.array(low))
    return np.array([points[list(t)] for a, b, c, d in FACES for t in ((a, b, c), (a, c, d))])


TEE = np.concatenate((box((-5, -5, 0), (5, 5, 10)), box((-20, -5, 10), (20, 5, 12))))
NONE = np.zeros(len(TEE), bool)


def ways(mesh=TEE, resin=False, clean=NONE, count=4, fits=lambda way: True, now=(0, 0, 1)):
    return likely_ways(mesh, resin, 45.0, clean, count, fits, now)


def test_filament_stands_a_tee_on_its_top_or_a_side():
    found = ways()
    assert {(0, 0, -1), (0, 1, 0), (0, -1, 0)} <= {tuple(np.round(w, 6)) for w in found[:3]}
    assert found[0] in ((0, 1, 0), (0, -1, 0))  # 10mm tall lying on its side, 12 on its top
    assert (0, 0, 1) not in found


def test_a_way_whose_clean_face_hangs_or_that_does_not_fit_is_left_out():
    top = (TEE[:, :, 2] == 12).all(axis=1)
    assert (0, 0, -1) in ways(clean=NONE, count=9)
    assert (0, 0, -1) in ways(clean=top, count=9)  # it lies on the bed, on no support
    assert not any(w[2] < -0.72 for w in ways(resin=True, clean=top, count=20))  # resin is held off it
    assert (0, 0, -1) not in ways(count=9, fits=lambda way: way[2] == 0)


def test_filament_does_not_stand_on_edges_alone():
    """The tee leant over rests on an edge of its top and one of its leg: a flat of its outer hull, and none of its own."""
    assert all(max(abs(v) for v in w) > 0.99 for w in ways(count=20))


def test_resin_leans_and_no_two_ways_are_alike():
    found = np.array([*ways(resin=True, count=6), (0, 0, 1)])
    assert (np.abs(found[:-1]).max(axis=1) < 0.99).any()
    assert (np.triu(found @ found.T, 1) < np.cos(np.radians(20))).all()


@pytest.mark.parametrize("size, bed, turn", [((40, 10), (50, 50), 0), ((40, 10), (12, 50), 90), ((40, 2), (30, 30), 45)])
def test_a_part_is_turned_only_where_it_does_not_fit(size, bed, turn):
    mesh = box((-size[0] / 2, -size[1] / 2, 0), (size[0] / 2, size[1] / 2, 3))
    assert turn_to_fit(mesh, lambda s: max(s[0] - bed[0], s[1] - bed[1])) == turn

"""Clamping under friction (`aicad.kits.making.clamping`) and a part's give (`making.bricks`), against hand formulas."""
import numpy as np
import pytest

from aicad.kits.making.clamping import Clamping, PressPoint
from aicad.kits.making.bricks import Bricks


def in_a_vise(force=1000.0, mu=0.2):
    """A 60 x 40mm block 10mm deep between jaws on its y faces, on nothing: friction alone holds it."""
    spots = [PressPoint((x, y, z), (0, -np.sign(y), 0), mu, "jaw" if y > 0 else None)
             for x in (-30, 30) for y in (-20, 20) for z in (0, 10)]
    return Clamping(spots, {"jaw": force})


@pytest.mark.parametrize("push", [(1, 0, 0), (-1, 0, 0), (0, 0, 1)])
def test_a_vise_holds_by_two_jaws_friction(push):
    """It slides at 2 x friction x the jaw's force."""
    margin = in_a_vise().margin(100 * np.array(push, float), (0, 0, 5))
    assert margin * 100 == pytest.approx(2 * 0.2 * 1000, rel=1e-6)


def test_a_slanted_push_is_never_read_as_held_better_than_it_is():
    """The pyramid stands inside the cone: at most the cone's 400N, at least its 8-sided share."""
    a = np.radians(22.5)
    got = 100 * in_a_vise().margin(100 * np.array([np.cos(a), 0, np.sin(a)]), (0, 0, 5))
    assert 400 * np.cos(np.radians(22.5)) - 1e-6 <= got <= 400 + 1e-6


def test_a_push_off_centre_tips_the_part_before_it_slides():
    """On a table under its own weight W, half width b, pushed at height t: it tips at W b / t."""
    table = [PressPoint((x, y, 0), (0, 0, 1), 1.0) for x in (-20, 20) for y in (-20, 20)]
    hold = Clamping(table, {}, weight=(0, 0, -100.0), centre=(0, 0, 30))
    assert 10 * hold.margin((10, 0, 0), (0, 0, 60)) == pytest.approx(100 * 20 / 60, rel=1e-6)


def test_nothing_holds_a_push_away_from_the_only_stop():
    stop = [PressPoint((0, y, z), (1, 0, 0), 0.3) for y in (-5, 5) for z in (0, 10)]
    assert Clamping(stop, {}).margin((10, 0, 0), (0, 0, 5)) == 0


def test_a_cantilever_gives_what_beam_theory_says():
    """60 x 20 x 3mm, 50N at its end: between the beam's F L^3 / 3EI and the wide plate's, (1 - nu^2) of it."""
    e, nu, length, b, t = 70_000.0, 0.33, 60.0, 20.0, 3.0
    xs, ys, zs = np.linspace(0, length, 21), np.linspace(0, b, 8), np.linspace(0, t, 3)
    root = np.array([(0, y, z) for y in ys for z in zs])
    solid = Bricks(xs, ys, zs, np.ones((20, 7, 2), bool), e, nu, [(root, (0, 1, 2))])
    tip = solid.near(np.array([(length, y, z) for y in ys for z in zs]))
    down = -solid.moved(tip, np.tile([0, 0, -50 / len(tip)], (len(tip), 1)))[tip, 2].mean()
    beam = 50 * length ** 3 / 3 / e / (b * t ** 3 / 12)
    assert beam * (1 - nu ** 2) < down < beam


def test_a_push_on_a_patch_gives_the_same_on_a_finer_grid():
    """A push on one node has no answer: it grows with every finer grid."""
    patch, point = [], []
    for size in (3.0, 1.5):
        a, z = np.arange(0, 36.1, size), np.arange(0, 12.1, size)
        full = np.ones((len(a) - 1, len(a) - 1, len(z) - 1), bool)
        solid = Bricks(a, a, z, full, 70000, 0.33, [(np.array([[x, y, 0.0] for x in a for y in a]), (0, 1, 2))])
        at, down = np.array([18.0, 18.0, 12.0]), np.array([0.0, 0.0, -1000.0])
        patch.append(solid.pushed(solid.around(at, 8.0), down)[2])
        point.append(solid.pushed(solid.near(at), down)[2])
    assert patch[1] == pytest.approx(patch[0], rel=0.1)
    assert point[1] / point[0] > 1.5

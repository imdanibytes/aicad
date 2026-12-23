"""`aicad.kits.mech.forces`: a running linkage's pin forces, against the energy they must account for and a slider
crank's own closed form."""
import math

import numpy as np
import pytest

from aicad import deg
from aicad.kits import mech
from aicad.kits.mech.forces import LinkWeight, linkage_forces, motions
from tests.mech.test_linkage import Block, four_bar

SPEED = 6000.0  # deg/s


def _energy(lk, weights, at):
    out = 0.0
    for link, m in motions(lk, at, SPEED).items():
        if link not in weights:
            continue
        w = weights[link]
        c, s = math.cos(m.turn), math.sin(m.turn)
        arm = (c * w.centre[0] - s * w.centre[1], s * w.centre[0] + c * w.centre[1])
        h = 1e-3  # deg: the origin's speed by a small step
        a, b = (np.array(lk.solve(at + k * h)[link][:2]) for k in (-1, 1))
        v = (b - a) / (2 * h) * SPEED + m.rate * np.array([-arm[1], arm[0]])
        out += 0.5 * w.mass * v @ v + 0.5 * w.inertia * m.rate ** 2
    return out


def test_the_drives_work_is_the_change_of_the_links_energy():
    lk, (_, crank, coupler, rocker) = four_bar()
    weights = {id(crank): LinkWeight(2e-4, (20, 45), 0.3), id(coupler): LinkWeight(4e-4, (70, 20), 1.2),
               id(rocker): LinkWeight(3e-4, (5, 50), 0.8)}
    at, h = 12.0, 0.05
    push = (30.0, -45.0)
    got = linkage_forces(lk, at, SPEED, weights, [(coupler, lk.pin_point("d", at), push)])
    power = (_energy(lk, weights, at + h) - _energy(lk, weights, at - h)) / (2 * h) * SPEED
    moved = (np.array(lk.pin_point("d", at + h)) - np.array(lk.pin_point("d", at - h))) / (2 * h) * SPEED
    assert got.drive * math.radians(SPEED) + np.dot(push, moved) == pytest.approx(power, rel=1e-4)


def _slider_crank(r=41.0, length=131.0):
    block, crank, rod, piston = Block(), Block(), Block(), Block()
    pins = [mech.LinkPin("main", block, (0, 0), crank, (0, 0)), mech.LinkPin("big", rod, (0, 0), crank, (0, r)),
            mech.LinkPin("small", piston, (0, 0), rod, (0, length))]
    slide = mech.LinkSlide("bore", piston, (0, 0), block, (0, 0), along=(0, 1))
    lk = mech.Linkage(block, pins, slides=[slide], drive="main", range=(-30 * deg, 400 * deg),
                      guess={rod: (0, r, 0 * deg), piston: (0, r + length, 0 * deg)})
    return lk, crank, rod, piston


def test_a_pistons_pull_at_the_top_is_its_weight_by_the_closed_form():
    r, length, w = 41.0, 131.0, 6500 / 60 * 2 * math.pi
    lk, crank, rod, piston = _slider_crank(r, length)
    weights = {id(crank): LinkWeight(1e-3, (0, 0), 1.0), id(rod): LinkWeight(5e-4, (0, 40.0), 1.5),
               id(piston): LinkWeight(4e-4, (0, 0), 0.1)}
    got = linkage_forces(lk, 360.0, 6500 * 6, weights)
    a_piston = r * w ** 2 * (1 + r / length)
    assert got.pins["small"] == pytest.approx((0, a_piston * 4e-4), rel=1e-6, abs=1e-2)  # the piston pulls up
    a_rod = r * w ** 2 * (1 + r / length * 40.0 / length)
    assert got.pins["big"] == pytest.approx((0, a_piston * 4e-4 + a_rod * 5e-4), rel=1e-6, abs=1e-2)
    pushed = linkage_forces(lk, 360.0, 0.0, weights, [(piston, (0, r + length), (0.0, -33878.0))])
    assert pushed.pins["small"] == pytest.approx((0, -33878.0), abs=1e-3) and abs(pushed.drive) < 1


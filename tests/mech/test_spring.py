"""Compression springs (the hose valve): EN 13906-1's rate, solid length, least working length, Bergstrasser's
corrected stress and buckling, the working range's checks, and `CoilSpring` drawn as a true helix."""
import math

import pytest

from aicad import build, mm
from aicad.kits import mech
from aicad.profile import Profile

SPRING = mech.CompressionSpring(1.9 * mm, 17 * mm, 6, 46 * mm)


def test_the_valves_spring_by_hand():
    assert SPRING.rate.value == pytest.approx(70000 * 1.9 ** 4 / (8 * 17 ** 3 * 6))
    assert SPRING.solid.value == pytest.approx(8 * 1.9)  # ground ends: 6 active + 2 dead coils
    assert SPRING.shortest.value == pytest.approx(15.2 + 6 * (0.0015 * 289 / 1.9 + 0.19))
    assert SPRING.force(24 * mm).value == pytest.approx(SPRING.rate.value * 22)
    w = 17 / 1.9
    assert SPRING.k == pytest.approx((w + 0.5) / (w - 0.75))
    assert SPRING.stress(24 * mm) == pytest.approx(SPRING.k * 8 * SPRING.force(24 * mm).value * 17 / (math.pi * 1.9 ** 3))
    assert SPRING.Rm == pytest.approx(1815 - 265 * math.log(1.9))
    assert all(c.ok for c in SPRING.checks(24 * mm, 30 * mm, axis_guided=True))
    assert SPRING.length_at(SPRING.force(24 * mm)).value == pytest.approx(24)


def test_a_long_unguided_spring_buckles():
    long = mech.CompressionSpring(1 * mm, 8 * mm, 30, 120 * mm, guided=False)
    assert math.isfinite(long.buckling_deflection)
    assert long.buckles(60 * mm)
    [buckle] = [c for c in long.checks(60 * mm, 100 * mm) if c.name.endswith("buckling")]
    assert not buckle.ok
    assert SPRING.buckling_deflection == math.inf  # stubby: never


def test_overstressed_and_too_short():
    hard = mech.CompressionSpring(1.6 * mm, 17 * mm, 4, 60 * mm)
    assert {c.name.split(": ")[1] for c in hard.checks(12 * mm, 20 * mm) if not c.ok} == {"stress", "stress at solid"}
    short = mech.CompressionSpring(1.4 * mm, 17 * mm, 5, 47 * mm)
    assert {c.name.split(": ")[1] for c in short.checks(11 * mm, 20 * mm) if not c.ok} == {"shortest length"}


@pytest.mark.parametrize("call, words", [
    (lambda: mech.CompressionSpring(1 * mm, 8 * mm, 1, 20 * mm), "at least 2 active coils"),
    (lambda: mech.CompressionSpring(1 * mm, 8 * mm, 5, 6 * mm), "not over the solid length"),
    (lambda: mech.CompressionSpring(9 * mm, 8 * mm, 5, 90 * mm), "thinner than its mean diameter"),
    (lambda: mech.CompressionSpring(1 * mm, 8 * mm, 5, 20 * mm, material="titanium"), "spring wire is one of"),
    (lambda: mech.CoilSpring(SPRING, 15 * mm), "touches coil to coil"),  # its solid length is 15.2mm
])
def test_refusals(call, words):
    with pytest.raises(mech.SpringError, match=words):
        call()




def test_a_coil_spring_is_drawn_to_its_length():
    from aicad.kernel.faces import extent_along

    result = build(mech.CoilSpring(SPRING, 26 * mm), Profile(process="turn"))
    shape = result.built.local_body.shape
    assert extent_along(shape, (0, 0, 0), (0, 0, 1)) == pytest.approx((0.0, 26.0), abs=0.02)
    assert extent_along(shape, (0, 0, 0), (1, 0, 0))[1] == pytest.approx(17 / 2 + 1.9 / 2, abs=0.02)

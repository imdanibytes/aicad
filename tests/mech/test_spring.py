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


def test_the_valves_spring_fatigue_by_hand():
    """EN 13906-1 by VDFI L-001's Goodman lines (1.4310, not peened, 10^7): at d 1.9, TU = 335 - 138 lg 1.9 = 296.5
    and TO = 900 - 305 lg 1.9 = 815.0MPa. Rate 3.868N/mm: 85.1N at 24mm, 61.9N at 30; k 1.1525, so tau = 7.274 F:
    tau_k1 450.1, tau_k2 619.0, a stroke of 168.8MPa against min(296.5 + 0.911 x 450.1, 815.0) - 450.1 = 256.5."""
    lg = math.log10(1.9)
    t1, t2 = SPRING.stress(30 * mm), SPRING.stress(24 * mm)
    allow = min(335 - 138 * lg + 0.911 * t1, 900 - 305 * lg) - t1
    assert SPRING.fatigue_strength(t1) == pytest.approx(allow)
    assert allow == pytest.approx(256.5, abs=0.1) and t2 - t1 == pytest.approx(168.8, abs=0.1)
    [c] = SPRING.fatigue_checks(24 * mm, 30 * mm, cycles=1e7, name="spring")
    assert c.ok and c.name == "spring: fatigue" and c.measured == "169MPa"
    assert c.expected == "<= 256MPa (tau_kH from tau_k1 450MPa)"
    # 10^6: 1.17 x the stroke; between, log-linear; past 10^7 the 10^7 line; under 10^6 the 10^6 one
    assert SPRING.fatigue_strength(t1, cycles=1e6) == pytest.approx(1.17 * allow)
    assert SPRING.fatigue_strength(t1, cycles=10 ** 6.5) == pytest.approx(1.17 ** 0.5 * allow)
    assert SPRING.fatigue_strength(t1, cycles=1e9) == pytest.approx(allow)
    assert SPRING.fatigue_strength(t1, cycles=1e4) == pytest.approx(1.17 * allow)
    # shot-peened: TU 595 - 172 lg 1.9, slope 0.804
    assert SPRING.fatigue_strength(t1, peened=True) == pytest.approx(
        min(595 - 172 * lg + 0.804 * t1, 900 - 305 * lg) - t1)
    # the cut-off: from a lower stress at TO no stroke is left
    assert SPRING.fatigue_strength(900) == 0.0


def test_music_wire_fatigue_and_a_spring_that_tires():
    # DH at d 1 (lg 0): TU 430, slope 0.879, TO 1195: from tau_k1 300, min(430 + 263.7, 1195) - 300 = 393.7
    dh = mech.CompressionSpring(1 * mm, 8 * mm, 5, 20 * mm, material="music_wire")
    assert dh.fatigue_strength(300) == pytest.approx(430 + 0.879 * 300 - 300)
    # a wire under 1mm reads the 1mm line
    thin = mech.CompressionSpring(0.5 * mm, 5 * mm, 5, 10 * mm, material="music_wire")
    assert thin.fatigue_strength(300) == pytest.approx(dh.fatigue_strength(300))
    # the valve's spring stroked from 34mm to 22: tau_k1 337.7, tau_k2 675.3, a stroke of 337.6 over
    # min(296.5 + 0.911 x 337.7, 815) - 337.7 = 266.4: it tires; shot-peened, min(547.0 + 0.804 x 337.7, 815) - 337.7
    # = 477.3: it holds
    [c] = SPRING.fatigue_checks(22 * mm, 34 * mm, cycles=1e7)
    assert not c.ok and c.measured == "338MPa" and c.expected.startswith("<= 266MPa")
    assert "shot-peened spring (peened=True)" in c.fix
    [p] = SPRING.fatigue_checks(22 * mm, 34 * mm, cycles=1e7, peened=True)
    assert p.ok and p.expected.startswith("<= 477MPa") and "shot-peened" in p.note


@pytest.mark.parametrize("kwargs, words", [
    ({"cycles": 5000}, r"10\^4 or more"),
    ({"cycles": float("inf")}, r"10\^4 or more"),
    ({"cycles": 1e6, "peened": "yes"}, "peened= is True or False"),
])
def test_fatigue_refusals(kwargs, words):
    with pytest.raises(mech.SpringError, match=words):
        list(SPRING.fatigue_checks(24 * mm, 30 * mm, **kwargs))


def test_fatigue_lengths_refused():
    with pytest.raises(mech.SpringError, match="the shortest length, then the longer one"):
        list(SPRING.fatigue_checks(30 * mm, 24 * mm, cycles=1e6))
    with pytest.raises(mech.SpringError, match="at most the free length"):
        list(SPRING.fatigue_checks(24 * mm, 50 * mm, cycles=1e6))

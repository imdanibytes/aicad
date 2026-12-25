"""`fluid.regulator` (fluids round two): a hollow-stem regulator's force balance. The set point is (spring + p_in
A_in) / A_close; a stem sealed on the seat line's diameter is balanced (no drift); the drift check's fix names the
stem diameters that hold a limit; a diaphragm's area moves with the lift; the dead band is the sliding seals'
friction either way; the lift passes the flow through the seat's curtain."""
import math

import pytest

from aicad import mm
from aicad.kits import fluid, mech

bar = fluid.bar
HEAD = fluid.Gland(fluid.oring(25 * mm, 1.5 * mm), "piston", 28 * mm)
ROD = fluid.Gland(fluid.oring(11.6 * mm, 2 * mm), "rod", 12 * mm)
SPRING = mech.CompressionSpring(1.9 * mm, 17 * mm, 6, 46 * mm)


def reg(seat, stem=12, **kw):
    return fluid.regulator(HEAD, seat_d=seat * mm, stem_d=stem * mm, spring=SPRING, shut=24 * mm, **kw)


def test_the_set_point_is_the_force_balance():
    r = reg(10)
    a_close = math.pi / 4 * (28 ** 2 - 10 ** 2)
    a_in = math.pi / 4 * (12 ** 2 - 10 ** 2)
    f = SPRING.force(24 * mm).value
    assert r.set_point(3 * bar).value == pytest.approx((f + 0.3 * a_in) / a_close)
    assert r.drift_rate == pytest.approx(a_in / a_close)
    assert r.set_point(3 * bar, 1 * mm).value < r.set_point(3 * bar).value  # the spring lengthens: it droops


def test_a_stem_on_the_seat_line_balances_it_and_the_fix_names_the_diameters():
    assert reg(12).drift_rate == 0 and reg(12).balancing_d.value == 12
    [_, _, drift] = reg(10).checks(inlet=(3 * bar, 8 * bar), target=(1 * bar, 3 * bar), drift=0.1 * bar)
    assert not drift.ok and "Ø10, the seat line's, balances it" in drift.fix
    lo, hi = reg(10).stems_for(0.01, 0.5)
    for stem in (lo, hi):
        moved = reg(10, stem).set_point(8 * bar).value - reg(10, stem).set_point(3 * bar).value
        assert abs(moved) == pytest.approx(0.01, rel=1e-6)


def test_the_lift_passes_the_flow_and_the_band_counts_friction_both_ways():
    r = reg(11.7, glands=[HEAD, (ROD, "inlet")])
    lift, p_out = r.lift_for(15 * fluid.lpm.value, 0.3)
    area = math.pi * 11.7 * lift
    assert fluid.orifice_flow(area * mm * mm, (0.3 - p_out) * 10 * bar).value == pytest.approx(15 * fluid.lpm.value,
                                                                                               rel=1e-4)
    friction = HEAD.friction(r.set_point(3 * bar)).value + ROD.friction(3 * bar).value
    assert r.band(0.3, r.set_point(3 * bar).value) == pytest.approx(2 * friction / r.close_area())


def test_a_diaphragms_area_moves_with_the_lift():
    d = fluid.diaphragm(44 * mm, 30 * mm, 1.2 * mm, depth=3 * mm)
    r = fluid.regulator(d, seat_d=11.7 * mm, stem_d=12 * mm, spring=SPRING, shut=24 * mm, travel=-1 * mm)
    assert r.sense_area(0) == pytest.approx(d.effective_area(-1).value)
    assert r.sense_area(2) == pytest.approx(d.effective_area(1).value)
    names = [c.name for c in r.checks(inlet=(3 * bar, 8 * bar), target=(0.5 * bar, 1 * bar), band=0.1 * bar)]
    assert names[-1] == "regulator: dead band"


@pytest.mark.parametrize("call, words", [
    (lambda: fluid.regulator(3, seat_d=10 * mm, stem_d=12 * mm, spring=SPRING, shut=24 * mm), "senses on"),
    (lambda: fluid.regulator(HEAD, seat_d=10 * mm, stem_d=12 * mm, spring=3, shut=24 * mm), "CompressionSpring"),
    (lambda: fluid.regulator(HEAD, seat_d=30 * mm, stem_d=12 * mm, spring=SPRING, shut=24 * mm), "must exceed"),
    (lambda: reg(10, glands=[(HEAD, "middle")]), "inlet"),
    (lambda: list(reg(10).checks(inlet=3 * bar, target=(1 * bar, 2 * bar))), "lo, hi"),
])
def test_refusals(call, words):
    with pytest.raises(fluid.SealError, match=words):
        call()


def test_the_lift_is_found_where_the_inlet_only_just_reaches_the_set_point():
    """At an inlet equal to the shut set point there is no drop across the seat at lift 0, but the set point falls as
    the spring lengthens, so a lift passes the flow (a fixed point from lift 0 never left it)."""
    r = reg(11.7)
    p = 0.3
    for _ in range(50):
        p = r._p_out(p)  # the inlet the element shuts at with that same inlet on its stem
    q = 2 * fluid.lpm.value
    lift, _ = r.lift_for(q, p)
    assert 0 < lift < math.inf
    assert r.curtain(lift, p, 0.0, q) == pytest.approx(q, rel=1e-6)


def test_the_line_between_the_seat_and_the_chamber_takes_a_lift_more():
    between = fluid.Line(fluid.pipe(8 * mm, 38 * mm), fluid.fitting(1.0, 8 * mm))
    q = 15 * fluid.lpm.value
    plain, with_line = reg(11.7).lift_for(q, 0.3), reg(11.7, between=between).lift_for(q, 0.3)
    assert with_line[0] > plain[0]
    assert reg(11.7).lift_for(1e9, 0.3)[0] == math.inf  # no lift passes a flood


def test_the_dead_band_is_read_at_the_inlet_that_makes_it_widest():
    """#133: the seal on the inlet's side drags most at the highest inlet; read at the lowest, it passed."""
    r = reg(12, glands=[HEAD, (ROD, "inlet")])
    low, high = (r.band(p, r._p_out(p)) for p in (0.2, 10.0))
    assert high > 2 * low
    [*_, check] = r.checks(inlet=(2 * bar, 100 * bar), target=(0 * bar, 100 * bar), band=(low * 10 + 0.01) * bar)
    assert not check.ok and check.measured == f"±{high * 5:.2f}bar" and "at 100bar in" in check.note


def test_one_inlet_pressure_has_no_drift():
    """#133: a supply that never changes divided by nothing."""
    [*_, drift] = reg(10).checks(inlet=(5 * bar, 5 * bar), target=(0 * bar, 20 * bar), drift=1 * bar)
    assert drift.ok and reg(10).stems_for(0.1, 0.0) == (0.0, math.inf)


@pytest.mark.parametrize("given, words", [
    ({"inlet": (10 * bar, 2 * bar), "target": (0 * bar, 20 * bar)}, "the lower first"),
    ({"inlet": (2 * bar, 10 * bar), "target": (3 * bar, 1 * bar)}, "the lower first"),
    ({"inlet": (2 * bar, 10 * bar), "target": (0 * bar, 20 * bar), "drift": -1 * bar}, "0 or more"),
    ({"inlet": (2 * bar, 10 * bar), "target": (0 * bar, 20 * bar), "flow": -15 * fluid.lpm}, "0 or more"),
])
def test_ranges_and_limits_the_wrong_way_round_are_refused(given, words):
    with pytest.raises(fluid.SealError, match=words):
        list(reg(10).checks(**given))

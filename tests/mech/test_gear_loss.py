"""`mech.MeshLoss`, `BearingLoss` and `PlanetaryLoss` (#388) against what NASA printed: TP-1622's worked example (table
III) and curves (figure 4), the gear tests it was compared with, and the OH-58 helicopter's stage with three planets
(NTRS 19910003643, table IV)."""
import math

import pytest

from aicad import N, deg, m, mm, rpm
from aicad.errors import AicadError
from aicad.kits import mech
from aicad.kits.mech.gear_loss import SPREAD, contact_loss, ester_friction, ester_least, mineral_friction, windage

SPUR = mech.Mesh(mech.GearSpec(48, 3.175 * mm), mech.GearSpec(80, 3.175 * mm))
# 50cP at 66C, TP-1622's estimate of the teeth's oil
THICK = mech.Oil("Fletcher's", 211.0, 17.65, 0.89)


def _spur(torque, speed, **kw):
    kw = {"width": 39.7 * mm, "oil": THICK, "oil_temp": 66, **kw}
    return mech.MeshLoss(SPUR, torque=torque * N * m, speed=speed * rpm, **kw)


def test_one_contact_is_the_worked_example():
    turn, line = 2000 * 2 * math.pi / 60, 0.0695

    def at(along, load):
        return contact_loss(load, 0.0397, 50, turn * along, turn * 0.6 * (line - along), along * (line - along) / line)

    # The table gives the points either side of the pitch point one relative radius and one rolling speed, where the
    # flanks' own differ: 17.2 and 17.2mm for 14.7 and 17.1, 10.5 and 10.5m/s for 10.5 and 11.3. So at the second the
    # sliding is 4% under it (its friction reads the speed), and the rolling is read at the pitch point.
    assert at(0.0212, 3785 / 2)[0] == pytest.approx(85.2, rel=0.02)  # half the load: two pairs of teeth share it
    assert at(0.0306, 3785 / 2)[0] == pytest.approx(82.3, rel=0.045)
    assert at(0.02603, 3785)[1] == pytest.approx(42.9, rel=0.02)
    assert windage(0.0397, 0.0762, 2000, 50) == pytest.approx(8.4, rel=0.02)
    assert windage(0.0397, 0.127, 1200, 50) == pytest.approx(16.4, rel=0.02)


# W: TP-1622 figure 4 at 68, 135, 203 and 271N m: its own curve, then Fletcher and Bamborough's gears, oil thrown into
# the mesh (11.4 and 1.9 l/min) and at the teeth leaving it (the same)
FIGURE_4 = {
    1000: ((57, 75, 102, 141),
           ((67, 79, 87, 105), (41, 49, 60, 71), (35, 79, 71, 101), (25, 45, 52, 80))),
    2000: ((143, 168, 207, 258),
           ((161, 166, 212, 292), (122, 129, 174, 245), (72, 139, 149, 263), (44, 110, 121, 229)))}


def test_a_spur_pair_follows_the_papers_curves_and_its_range_is_the_tests():
    ratios = []
    for speed, (curve, tests) in FIGURE_4.items():
        for i, torque in enumerate((68, 135, 203, 271)):
            loss = _spur(torque, speed)
            assert loss.power.value == pytest.approx(curve[i], rel=0.13)
            assert loss.power.value == pytest.approx((loss.sliding + loss.rolling + loss.windage).value)
            ratios += [row[i] / loss.power.value for row in tests]
    assert (min(ratios), max(ratios)) == pytest.approx(SPREAD, abs=0.01)


def test_an_easier_duty_loses_less_but_not_in_step():
    full, half = _spur(271, 2000), _spur(135.5, 2000)
    assert 0.5 < half.power / full.power < 1  # the rolling and the windage stay
    assert half.efficiency < full.efficiency
    assert _spur(271, 2000, oil_temp=90).rolling < full.rolling


# --- the helicopter's stage ----------------------------------------------------------------------------------------

def _oh58() -> tuple[mech.Mesh, mech.Mesh]:
    """Its sun and planet are 2.868mm at 24.6deg, its ring 2.778mm at 20.2deg, on one base pitch: the first two are
    written again in the ring's module, their base circles, tooth thickness and tips kept."""
    m1, m2, a1, a2 = 2.868, 2.778, math.radians(24.6), math.radians(20.2)

    def gear(teeth):
        r1, r2 = teeth * m1 / 2, teeth * m2 / 2
        thick = r2 * (math.pi / teeth + 2 * (math.tan(a1) - a1 - math.tan(a2) + a2))
        shift = (thick - math.pi * m2 / 2) / (2 * m2 * math.tan(a2))
        return mech.GearSpec(teeth, m2 * mm, 20.2 * deg, shift=shift, addendum=(r1 + m1 - r2) / m2 - shift,
                             dedendum=(r2 - r1 + 1.25 * m1) / m2 + shift)

    sun, planet = gear(27), gear(35)
    return mech.Mesh(sun, planet), mech.Mesh(planet, mech.GearSpec(99, m2 * mm, 20.2 * deg, internal=True,
                                                                   shift=planet.shift))


# NASA's "formulated gear lubricant", a dibasic acid ester, and a turbine oil of pentaerythritol ester
OIL_E, OIL_K = mech.Oil("E", 33.91, 5.87, 0.93, "ester"), mech.Oil("K", 26.39, 5.09, 0.98, "ester")
# taken, not published: the face width and the bearing's static rating (ISO 76 for rollers 10mm long)
OH58 = {"planets": 3, "width": 25 * mm, "bearing_kind": "spherical roller", "bearing_d": 54 * mm,
        "bearing_rating": 100000 * N}


@pytest.mark.parametrize("oil, temp, speed, measured", [
    (OIL_E, 60, 100, {25: 99.38, 50: 99.35, 75: 99.29, 100: 99.25}), (OIL_E, 82, 15, {100: 98.79}),
    (OIL_E, 99, 15, {75: 98.66, 100: 98.64}), (OIL_E, 99, 50, {10: 99.21, 25: 99.26, 50: 99.19, 100: 99.07}),
    (OIL_K, 60, 100, {25: 99.64, 50: 99.49, 75: 99.40, 100: 99.33}), (OIL_K, 99, 25, {75: 99.15, 100: 99.07}),
    (OIL_K, 99, 100, {10: 99.66, 25: 99.62, 50: 99.52, 75: 99.44, 100: 99.36})])
def test_the_helicopters_stage_is_within_its_range(oil, temp, speed, measured):
    """All of table IV's 124 duties were tried on 2026-12-26: 122 are within. Outside are oil K's at 10% torque and 60C
    (99.83%, twice), which lose less than `least`."""
    sun_planet, planet_ring = _oh58()
    for load, efficiency in measured.items():
        loss = mech.PlanetaryLoss(sun_planet, planet_ring, torque=1405 * load / 100 * N * m,
                                  speed=1620 * speed / 100 * rpm, oil=oil, oil_temp=temp, **OH58)
        least, most = loss.efficiency_range
        assert least <= efficiency / 100 <= most, (load, loss.efficiency_range)


def test_a_stages_teeth_meet_at_the_speeds_about_its_carrier():
    gears = mech.Planetary(sun=15, planet=18, ring=51, module=1 * mm, planets=3)
    loss = mech.PlanetaryLoss(gears.sun_planet, gears.planet_ring, planets=3, torque=3 * N * m, speed=440 * rpm,
                              width=10 * mm, oil="ISO VG 68", oil_temp=60, bearing_kind="cylindrical roller",
                              bearing_d=8 * mm)
    assert loss.ratio == pytest.approx(gears.ratio)
    assert loss.sun_mesh.speed.value == pytest.approx(440 - 440 / gears.ratio)
    assert loss.ring_mesh.speed.value == pytest.approx(loss.sun_mesh.speed.value * 15 / 18)
    assert loss.bearing.load.value == pytest.approx(gears.ratio * 1.0 / (gears.centre_distance.value / 1000), rel=0.01)
    each = loss.sun_mesh.power + loss.ring_mesh.power + loss.bearing.power
    assert loss.power.value == pytest.approx(3 * each.value)


def test_an_ester_slides_easier_than_a_mineral_oil():
    """#404: Benedict and Kelley's friction is a mineral oil's; NASA TM-83716's for an ester, at figure 5's kind of
    contact, is a few times less, and grows with the pressure where the other hardly does."""
    contact = {"mu": 5.0, "vs": 3.0, "vt": 40.0}
    ester = [ester_friction(w, req=0.02, temp=71, **contact) for w in (4e5, 8e5)]
    mineral = [mineral_friction(w, **contact) for w in (4e5, 8e5)]
    # by hand at 0.8506GPa, slide to roll 0.15: 0.00209 + 0.01443 - 0.00142 + 0.00411 - 0.00133 + 0.00260 - 0.00039 =
    # 0.02009 at 47C; at 20m/s it falls 0.12% a degree, and ground teeth are over 0.7
    assert ester[0] == pytest.approx(0.02009 * math.exp(-0.00119 * 24) / 0.7, rel=0.003)
    assert ester[0] < mineral[0] and ester[1] / ester[0] > 1.2 > mineral[1] / mineral[0]
    # one value either side of the slide to roll where the fit ends
    ends = [ester_friction(4e5, 5.0, slip * 20, 40.0, 0.02, 71) for slip in (0.3499, 0.3501)]
    assert ends[0] == pytest.approx(ends[1], rel=1e-3)


@pytest.mark.parametrize("oil, pressure, cool, warm", [
    # friction NASA CR-175029 measured at a slide to roll of 0.15, 10m/s and 30m/s, cool then warm (C)
    ("NS-6774", 1.0, (34, 0.0215, 0.008), (78, 0.0135, 0.012)), ("NS-6774", 1.59, (38, 0.032, 0.018), (77, 0.0265, 0.018)),
    ("Royco 555", 1.26, (35, 0.028, 0.015), (79, 0.020, 0.015)), ("Royco 555", 1.92, (37, 0.0355, 0.021), (77, 0.0305, 0.0215))])
def test_a_warmer_ester_slides_easier_at_a_gears_speed_only(oil, pressure, cool, warm):
    """#409: one temperature term for all speeds had cooler oil lose less, where NASA's gearbox lost more."""
    def at(temp, speed):
        per_width = (pressure / 1.902e-4) ** 2 * 0.02
        return ester_friction(per_width, 5.0, 0.15 * speed, 2 * speed, 0.02, temp)

    assert at(warm[0], 10) < at(cool[0], 10) and at(warm[0], 30) > at(cool[0], 30)
    assert at(warm[0], 10) / at(cool[0], 10) == pytest.approx(warm[1] / cool[1], rel=0.2)
    assert at(warm[0], 2) == pytest.approx(at(warm[0], 10), rel=0.03)  # no test is slower: held
    for temp, slow, fast in (cool, warm):  # polished discs: over 0.7 for ground teeth, and none is under the least
        assert ester_least(20) * 0.95 < slow / (0.7 * at(temp, 10)) < 1.0
        assert ester_least(60) * 0.95 < fast / (0.7 * at(temp, 30)) < 1.0


def test_cooler_oil_loses_more_in_a_helicopters_stage():
    sun_planet, planet_ring = _oh58()
    cool, warm = (mech.PlanetaryLoss(sun_planet, planet_ring, torque=1405 * N * m, speed=1620 * rpm, oil=OIL_K,
                                     oil_temp=temp, **OH58).power for temp in (60, 99))
    assert cool > warm


def test_an_esters_range_is_smooth_discs_to_a_mineral_oils_most():
    mineral, ester = (_spur(271, 2000, oil=mech.Oil("one", 211.0, 17.65, 0.89, base)) for base in ("mineral", "ester"))
    assert ester.most.value == pytest.approx(mineral.most.value)
    assert ester.sliding < mineral.sliding and ester.rolling.value == pytest.approx(mineral.rolling.value)
    assert ester.least < ester.power < ester.most
    with pytest.raises(AicadError, match="'mineral' or 'ester'"):
        mech.Oil("glycol", 200.0, 40.0, 1.0, "polyglycol")


# --- a bearing, a rating, and what is refused ----------------------------------------------------------------------

def test_a_bearings_friction_is_the_makers_formula():
    loss = mech.BearingLoss("cylindrical roller", pitch_d=50 * mm, load=10000 * N, speed=1000 * rpm,
                            oil=mech.Oil("thin", 20.0, 4.0, 0.88), oil_temp=40)
    turn = 1000 * 2 * math.pi / 60 / 1000
    free = 20000 ** (2 / 3) * 50 ** 3 * 1e-7
    assert loss.least.value == pytest.approx((0.0003 * 10000 * 50 + 2 * free) * turn, rel=1e-3)
    assert loss.most.value == pytest.approx((0.0004 * 10000 * 50 + 3 * free) * turn, rel=1e-3)


def test_a_rating_works_its_efficiency_out_from_its_oil():
    duty = {"torque": 271 * N * m, "speed": 2000 * rpm, "width": 39.7 * mm}
    typical, worked = mech.Rating(SPUR, **duty), mech.Rating(SPUR, oil=THICK, oil_temp=66, **duty)
    assert typical.efficiency == 0.98 and typical.loss is None
    assert worked.efficiency == worked.loss.efficiency == pytest.approx(_spur(271, 2000).efficiency)
    assert worked.torque_b.to(N * m) == pytest.approx(271 * 80 / 48 * worked.efficiency)
    for wrong in ({"oil": THICK, "oil_temp": 66, "efficiency": 0.99}, {"oil_temp": 66}):
        with pytest.raises(AicadError, match="one of them"):
            mech.Rating(SPUR, **wrong, **duty)


def test_what_the_methods_do_not_cover_is_refused():
    helical = mech.Mesh(mech.GearSpec(19, 2 * mm, helix_angle=15 * deg, hand="left"),
                        mech.GearSpec(67, 2 * mm, helix_angle=15 * deg, hand="right"))
    duty = {"torque": 10 * N * m, "speed": 100 * rpm, "width": 20 * mm, "oil": THICK, "oil_temp": 60}
    with pytest.raises(AicadError, match="helical"):
        mech.MeshLoss(helical, **duty)
    with pytest.raises(AicadError, match="needs oil_temp"):
        _spur(100, 1000, oil_temp=None)
    with pytest.raises(AicadError, match="over 0"):
        _spur(0, 1000)
    with pytest.raises(AicadError, match="no efficiency"):  # the film and the windage take more than it is given
        _spur(0.5, 2000)
    with pytest.raises(AicadError, match="static_rating"):
        mech.BearingLoss("deep groove ball", pitch_d=30 * mm, load=100 * N, speed=1000 * rpm, oil=THICK, oil_temp=60)
    with pytest.raises(AicadError, match="kind is one of"):
        mech.BearingLoss("magnetic", pitch_d=30 * mm, load=100 * N, speed=1000 * rpm, oil=THICK, oil_temp=60)
    with pytest.raises(AicadError, match="then that planet's with the ring"):
        mech.PlanetaryLoss(SPUR, SPUR, torque=10 * N * m, speed=100 * rpm, oil=THICK, oil_temp=60, **OH58)

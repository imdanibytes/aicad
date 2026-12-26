"""The propeller kit's sums against propellers that were measured, a motor on its maker's bench, and a finite element run.

The propellers' shapes and their thrust and power coefficients are the University of Illinois' (J. B. Brandt, R. W. Deters,
G. K. Ananda and M. S. Selig, UIUC Propeller Data Site, volumes 1 and 2, https://m-selig.ae.illinois.edu/props/propDB.html). Those
in `nasa_drones.json`, their sections' camber with them, and the lift of the five drones they fly on are from C. Russell and others,
NASA/TM-2018-219758 (appendix A's tables and drawings, tables C74 to C88). Nothing in the kit is fitted to them:
`blade_air.THRUST_RATIO`, `POWER_RATIO` and `ON_A_DRONE`, which every check's range is made of, hold them.

What stands `under` one propeller of each drone was read off that report's photographs (figures 1 to 5) before any loss was worked out, widths good
to a quarter and depths to a third: `(from, to, width at each, how far up its top faces, depth)`, mm, along the arm from the motor's axis."""
import json
import math
from pathlib import Path

import numpy as np
import pytest

from aicad import A, V, rpm
from aicad.kits import propeller
from aicad.kits.aero.air_state import AirState
from aicad.kits.aero.wash import standing
from aicad.kits.aero.wing_sections import AIR_ROUGH, AIR_SMOOTH
from aicad.kits.propeller.blade_air import ON_A_DRONE, POWER_RATIO, THRUST_RATIO, Blown, blow
from aicad.kits.propeller.blade_bend import BladeBeam, Matter, bent, twisted
from aicad.kits.propeller.blade_width import works

AIR = AirState(1.225, 1.79e-5, 340.0)
OUT = np.arange(3, 21) / 20  # of the radius: where every shape below is given
# diameter mm; chords over the radius; pitches deg; then (rpm, thrust coefficient, power coefficient) standing still
MEASURED = {
    "APC E 10x5": (254.0, (.130, .149, .173, .189, .197, .201, .200, .194, .186, .174, .160, .145, .128, .112, .096, .081, .061, .041),
                   (32.76, 37.19, 33.54, 29.25, 25.64, 22.54, 20.27, 18.46, 17.05, 15.97, 14.87, 14.09, 13.39, 12.84, 12.25, 11.37,
                    10.19, 8.99),
                   ((2508, .0914, .0374), (4176, .0950, .0367), (5596, .0975, .0373), (6708, .0994, .0379))),
    "APC E 9x4.5": (228.6, (.157, .163, .187, .206, .217, .222, .222, .217, .209, .197, .183, .167, .150, .133, .116, .099, .074, .049),
                    (34.8, 36.5, 34.26, 29.64, 25.62, 22.53, 20.25, 18.37, 16.83, 15.51, 14.38, 13.45, 12.56, 12.09, 11.25, 10.46,
                     9.68, 8.90),
                    ((2499, .0893, .0393), (4271, .0961, .0383), (5450, .0989, .0386), (6922, .1012, .0392))),
    "DA4002 9x6.75": (228.6, (.1198, .1128, .1436, .1689, .1775, .1782, .1773, .1782, .1790, .1787, .1787, .1786, .1785, .1790, .1792,
                              .1792, .1692, .0154),
                      (42.481, 44.647, 41.154, 37.475, 34.027, 30.549, 27.875, 25.831, 23.996, 22.396, 21.009, 19.814, 18.786,
                       17.957, 17.245, 16.657, 13.973, 2.117),
                      ((1546.7, .1259, .0884), (2946.7, .1327, .0866), (4443, .1354, .0780), (5943, .1405, .0801))),
    "DA4002 5x3.75": (127.0, (.1253, .1121, .1384, .1594, .1705, .1760, .1780, .1783, .1778, .1788, .1801, .1797, .1804, .1810, .1796,
                              .1793, .1555, .0226),
                      (41.466, 44.054, 40.139, 36.43, 33.121, 30.108, 27.726, 25.858, 24.093, 22.396, 20.921, 19.817, 18.933,
                       18.173, 17.534, 16.84, 14.427, 15.523),
                      ((1976.7, .1240, .0957), (3986.7, .1255, .0919), (5930, .1254, .0886), (7440, .1290, .0926))),
    "APC Slow Flyer 10x4.7": (254.0, (.109, .132, .156, .176, .193, .206, .216, .223, .226, .225, .219, .210, .197, .179, .157, .130,
                                      .087, .042),
                              (21.11, 23.90, 24.65, 24.11, 22.78, 21.01, 19.00, 17.06, 15.33, 13.82, 12.51, 11.36, 10.27, 9.32,
                               8.36, 7.27, 6.15, 5.04),
                              ((2377, .1059, .0431), (4029, .1158, .0466), (5417, .1252, .0508), (6528, .1299, .0531))),
}
# the 10x5 at 6005rpm in the tunnel: (advance ratio, thrust coefficient, power coefficient)
IN_WIND = ((.093, .0942, .0385), (.194, .0868, .0396), (.291, .0732, .0387), (.380, .0527, .0324), (.484, .0338, .0249))

DRONES = json.loads(Path(__file__).with_name("nasa_drones.json").read_text(encoding="utf-8"))  # mm, deg; rpm, N and N·m
SLOWEST = {"3DR Solo": 5500, "DJI Phantom 3": 5000, "3DR Iris+": 5500, "Drone America x8, T-Motor 11x3.7": 4500,
           "SUI Endurance, T-Motor 15x5": 3500}  # about the speed each drone hovers at: slower, the balance reads too little

# the share of its propellers' lift each drone lost, measured and reckoned: what is left is not explained
FOUND = {"3DR Solo": (.112, .041), "DJI Phantom 3": (.080, .050), "3DR Iris+": (.065, .045), "Drone America x8, T-Motor 11x3.7": (.123, .029),
         "SUI Endurance, T-Motor 15x5": (.044, .020)}


def as_measured(name):
    diameter, chords, pitches, _ = MEASURED[name]
    half = diameter / 2
    return propeller.BladeShape(diameter, 0.1499 * diameter, 2, tuple(OUT * half), tuple(np.array(chords) * half), pitches,
                                tuple(np.linspace(0.12, 0.09, len(OUT))), 0.01)


def reckoned(shape, turns, climb=0.0) -> tuple:
    """The thrust and power coefficients, the mean of the air's two states."""
    n, across = turns / 60, shape.diameter / 1000
    both = [blow(shape, turns, AIR, state, climb=climb) for state in (AIR_ROUGH, AIR_SMOOTH)]
    return (np.mean([b.thrust for b in both]) / (AIR.density * n**2 * across**4),
            np.mean([b.torque for b in both]) * 2 * math.pi / (AIR.density * n**2 * across**5))


def ratios(name) -> tuple:
    """Measured over reckoned: every speed's thrust, and every speed's power."""
    shape = as_measured(name)
    rows = [(ct / got[0], cp / got[1]) for turns, ct, cp in MEASURED[name][3] for got in [reckoned(shape, turns)]]
    return tuple(np.array(rows).T)


@pytest.mark.parametrize("name", [n for n in MEASURED if "Slow" not in n])
def test_a_measured_propeller_is_inside_the_range_a_check_allows(name):
    thrust, power = ratios(name)
    assert THRUST_RATIO[0] <= thrust.min() and thrust.max() <= THRUST_RATIO[1], thrust
    assert POWER_RATIO[0] <= power.min() and power.max() <= POWER_RATIO[1], power


def test_a_soft_propeller_of_more_curved_sections_is_outside_it():
    """The mismatch `aicad help propeller` tells of: it gives more thrust, for more power, than its shape says."""
    thrust, power = ratios("APC Slow Flyer 10x4.7")
    assert 1.20 < thrust.min() and thrust.max() < 1.30, thrust
    assert 1.20 < power.min() and power.max() < 1.56, power


def stands_under(drone):
    half, patch = drone["diameter"] / 2, 0.5
    along = np.arange(-half, half, patch) + patch / 2
    x, y = np.meshgrid(along, along)
    out, seen = np.hypot(x, y), []
    for start, end, wide, wider, facing, depth in drone["under"]:
        bar = (x >= start) & (x < end) & (abs(y) < np.interp(x, (start, end), (wide, wider)) / 2)
        on = (out < half) & (bar if start else out < end)
        seen.append(np.stack((out[on], np.full(on.sum(), depth), np.full(on.sum(), facing))))
    return standing(half, *np.concatenate(seen, axis=1), patch**2)


@pytest.mark.parametrize("name", DRONES)
def test_a_drone_and_its_propeller_alone_are_inside_the_range_a_check_allows(name):
    drone = DRONES[name]
    shape = propeller.BladeShape(drone["diameter"], drone["hub"], 2, *(tuple(drone[k]) for k in ("radii", "chords", "pitches", "thicks")),
                                 cambers=tuple(drone["cambers"]))

    def gives(turns, density, stands=None):
        air = AirState(density, 1.79e-5, 340.0)
        both = [blow(shape, turns, air, state, stands=stands) for state in (AIR_ROUGH, AIR_SMOOTH)]
        return np.mean([(b.thrust, b.torque, b.gives(stands is None)[1]) for b in both], axis=0)
    out = np.array([(thrust, torque) / gives(turns, drone["density"])[:2] for turns, thrust, torque in drone["alone"] if turns >= SLOWEST[name]])
    assert THRUST_RATIO[0] <= out[:, 0].min() and out[:, 0].max() <= THRUST_RATIO[1], out
    assert POWER_RATIO[0] <= out[:, 1].min() and out[:, 1].max() <= POWER_RATIO[1], out
    whole = drone["whole_density"]  # the air was not the same in the two tests
    under, turned, lifted = stands_under(drone), *np.array([row for row in drone["drone"] if row[0] >= SLOWEST[name]]).T
    lifted = lifted / drone["rotors"]
    blades, left = np.array([gives(turns, whole, under)[[0, 2]] for turns in turned]).T
    assert ON_A_DRONE <= (lifted / blades).min() and (lifted / left).max() <= THRUST_RATIO[1], (lifted / blades, lifted / left)

    # what it lost, and how much of that is found
    speeds, thrusts = np.array(drone["alone"])[:, :2].T
    lost = 1 - np.mean(lifted / (np.interp(turned, speeds, thrusts / speeds**2) * turned**2 * whole / drone["density"]))
    found = 1 - np.mean([one / gives(turns, whole)[0] for one, turns in zip(left, turned)])
    assert FOUND[name] == (pytest.approx(lost, abs=0.002), pytest.approx(found, abs=0.002))


def test_a_blade_loses_by_being_wide_and_a_narrow_one_does_not():
    def lost(wide):
        blade = propeller.BladeShape(380.0, 70.0, 2, (35.0, 100.0, 190.0), (wide,) * 3, (20.0, 14.0, 9.0), (0.1,) * 3, 0.01)
        kept, raised = works(blade, np.array([90.0, 130.0, 170.0]))
        return 1 - kept + raised
    assert lost(1.0).max() < 0.01 and lost(30.0)[-1] > 0.15


def test_a_propeller_moving_forward_in_the_tunnel():
    shape = as_measured("APC E 10x5")
    for advance, ct, cp in IN_WIND:
        got = reckoned(shape, 6005, climb=advance * 6005 / 60 * 0.254)
        assert got == (pytest.approx(ct, abs=0.012), pytest.approx(cp, abs=0.006)), advance


def test_a_motor_part_open_takes_what_its_maker_measured():
    """T-Motor's AIR2216II KV920 on 16V with its own propeller: only the full-throttle row was given to `Motor`."""
    motor = propeller.Motor(920, idle=0.8 * A, full=(16 * V, 16.37 * A, 9857 * rpm), most=17 * A)
    for torque, turns, amps in ((0.06, 5780, 3.60), (0.12, 8096, 9.20), (0.18, 9857, 16.37)):  # 50, 75 and 100% throttle
        drawn = motor.volts(torque, turns) * motor.amps(torque) / 16
        assert drawn == pytest.approx(amps, rel=0.15), turns


def strip(wide=20.0, deep=0.1):
    """A straight blade alike along its length, flat in the plane it turns in."""
    return propeller.BladeShape(240.0, 40.0, 2, (20.0, 60.0, 120.0), (wide,) * 3, (0.0,) * 3, (deep,) * 3, 0.5)


def test_a_straight_blade_bends_and_rings_as_a_cantilever():
    beam, matter = BladeBeam.of(strip()), Matter(2e9, 1000.0, 0.4)
    none, long, load = 0 * beam.radii, 0.1, 20.0
    got = bent(beam, Blown(0, 0, beam.radii, beam.widths, none + load, none, none, none, none), 1e-6, matter)
    stiff = matter.modulus * beam.second[0, 2]
    assert got.moves == pytest.approx(load * long**4 / (8 * stiff), rel=0.01)
    assert got.modes[0] == pytest.approx(3.516 / (2 * math.pi) * math.sqrt(stiff / (matter.density * beam.area[0])) / long**2, rel=0.01)


def test_a_straight_blade_is_pulled_by_its_spin():
    beam, matter = BladeBeam.of(strip()), Matter(2e9, 1000.0, 0.4)
    none, spin = 0 * beam.radii, 8000 * math.pi / 30
    got = bent(beam, Blown(0, 0, beam.radii, beam.widths, none, none, none, none, none), 8000, matter)
    assert got.stress == pytest.approx(matter.density * spin**2 * (0.12**2 - 0.02**2) / 2, rel=0.03)


def test_a_twisted_blade_against_finite_elements():
    """A 254mm blade in nylon flat out, spun and blown on: CalculiX 2.21, large movements, 27,800 ten-node tetrahedra, the
    blade fast on the hub's cylinder, and each section's own lift, drag and moment spread over it. The shape and the push of the
    air on it (N/m, N·m/m at the rings) are the ones it was run with, in `solved_blade.json`. The highest stress is
    read from 1.3mm off the hub, past the corner, which the kit doesn't read."""
    solved = json.loads(Path(__file__).with_name("solved_blade.json").read_text(encoding="utf-8"))
    lifts, drags, twists = (np.array(solved.pop(k)) for k in ("lifts", "drags", "twists"))
    beam = BladeBeam.of(propeller.BladeShape(blades=2, **{k: tuple(v) if isinstance(v, list) else v for k, v in solved.items()}))
    matter, turns, none = Matter(1.65e9, 1010.0, 0.4), 11574.0, 0 * beam.radii
    blown = Blown(0, 0, beam.radii, beam.widths, lifts, drags, twists, none, none)
    turned = np.degrees(twisted(beam, blown, turns, matter)[0])
    for out, found in ((40, 1.06), (50, 1.30), (60, 1.56), (80, 3.05), (100, 5.31), (117, 7.80)):
        assert np.interp(out / 1000, beam.radii, turned) == pytest.approx(found, abs=0.3), out
    got = bent(beam, blown, turns, matter)
    assert got.stress / 1e6 == pytest.approx(11.8, rel=0.15)

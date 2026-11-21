"""A planetary gearbox printed in PETG: the sun turns on a 5mm D-shaft, the ring is held, and the carrier turns
4.4 times slower. mech.Planetary.options picks the tooth counts (aicad help gears), and every gear sits at its pose
for the crank, so `aicad build parts/gearbox.py -o crank=3deg` turns the whole train.

Intake (all assumed: this is an example): about 4.5:1 from a 5mm D-shaft, inside 60mm across, light hand-turned
loads (no strength rating: torque is not modelled), PETG on a 0.4mm nozzle.
Options: Planetary.options ranks sun 15, planets 18, ring 51 (4.4:1) first; 14/16/46 (4.29:1) and 14/19/52 (4.71:1)
are further from 4.5. Module 1mm is the floor (designing-for-fdm): a 1.25mm set needs a rim over 60mm.
The standard: involute spur gears, 20deg pressure angle, module 1mm, KHK's dimensions, the ring's addendum cut to
0.91 against internal interference; every size comes from GB, none by hand. The D-shaft (bought in, modelled so the
sun's bore is checked against it): 5mm, 4.5mm across its flat (typical; check the motor's drawing).
Printing: each gear flat on its face (its axis along Z, the teeth along the layers); the carrier's plate on the bed,
its pins up. No bed chamfer on the gears: at module 1mm a 0.4mm chamfer would take most of a tooth's top land (0.48mm
at the smallest) at the first layer; tune the first layer, or raise [fits] gear_backlash if the bottom layer binds.
building-mechanisms: bought-in (the 5mm D-shaft, modelled here: the catalogue has no D-shaft; its flat typical);
stroke (mech.turns_ok over the carrier's turn, every gear at its pose); n/a: guide-rods, lead-screw, motor-mount,
reach, nut-traps, load-path and cables (no rods, linear bearings, lead screw, motor plate, screws, nuts, hung load or
cable here)."""
from aicad import Angle, Assembly, Extrude, Part, Sketch, deg, fit, mm, no_interference
from aicad.kits import mech

GB = mech.Planetary.options(ratio=4.5, planets=3, fits_in=60 * mm, process="fdm")[0]  # sun 15, planets 18, ring 51, module 1mm
WIDTH = 6 * mm
PIN = 3 * mm
SHAFT_D, SHAFT_FLAT = 5 * mm, 4.5 * mm  # the D-shaft's diameter and the size across its flat


class Carrier(Part):
    """A plate under the gears, a pin up through each planet, and a hole for the sun's shaft."""

    def build(self):
        self.plate = Extrude(Sketch.circle(GB.centre_distance + 5 * mm), 3 * mm)
        self.shaft_hole = Extrude(Sketch.circle(4 * mm).on(self.plate.end), cut=True)
        pins = [(p.u, p.v) for p in GB.planet_poses(0 * deg)]
        self.pins = Extrude(Sketch.circle(PIN / 2).on(self.plate.end).at_each(pins), WIDTH + 0.5 * mm)


class Shaft(Part):
    """The 5mm D-shaft, bought in: not printed, modelled for the checks."""

    process = "none"

    def build(self):
        self.rod = Extrude(Sketch.d_shape(SHAFT_D, SHAFT_FLAT), 15 * mm)


class Gearbox(Assembly):
    crank: Angle = 0 * deg  # the carrier's turn: every pose follows it

    def build(self):
        bore_d = fit(SHAFT_D, "clearance")
        bore = Sketch.d_shape(bore_d, SHAFT_FLAT + (bore_d - SHAFT_D))  # across the flat grows by the clearance too
        self.sun = mech.SpurGear(GB.sun, WIDTH, bore=bore).at(GB.sun_pose(self.crank))
        self.planets = mech.SpurGear(GB.planet, WIDTH, bore=fit(PIN, "clearance")).at_each(GB.planet_poses(self.crank))
        self.ring = mech.RingGear(GB.ring, WIDTH, GB.rim_d).at(GB.ring_pose())
        self.carrier = Carrier().at(GB.carrier_pose(self.crank, n=-3.5 * mm))
        self.shaft = Shaft().at(GB.sun_pose(self.crank, n=-10 * mm))  # turned with the sun, its flat on the bore's

    def checks(self):
        yield from GB.checks(parts=(self.sun, self.planets, self.ring))
        yield mech.meshes_ok(self.sun, self.planets, GB.sun_planet)
        yield mech.meshes_ok(self.planets, self.ring, GB.planet_ring)
        yield mech.turns_ok(self, GB, sun=self.sun, planets=self.planets, ring=self.ring)
        yield no_interference(self.carrier, self.planets)
        yield no_interference(self.sun, self.shaft)
        yield no_interference(self.carrier, self.shaft)


__main_part__ = Gearbox

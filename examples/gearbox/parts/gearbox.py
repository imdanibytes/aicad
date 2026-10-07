"""A planetary gearbox printed in PETG: the sun turns on a 5mm D-shaft, the ring is held, and the carrier turns
4.4 times slower. mech.Planetary.options picks the tooth counts (aicad help gears), and every gear sits at its pose
for the crank, so `aicad build parts/gearbox.py -o crank=3deg` turns the whole train.

Intake (all assumed: this is an example): about 4.5:1 from a 5mm D-shaft, inside 60mm across, light hand-turned
loads (no strength rating: torque is not modelled), PETG on a 0.4mm nozzle.
Options: Planetary.options ranks sun 15, planets 18, ring 51 (4.4:1) first; 14/19/52 (4.71:1) and 14/16/46 (4.29:1)
are further from 4.5. Module 1mm is the floor (designing-for-fdm): a 1.25mm set needs a rim over 60mm.
The standard: involute spur gears, 20deg pressure angle, module 1mm, KHK's dimensions, the ring's addendum cut to
0.91 against internal interference; every size comes from GB, none by hand.
Printing: each gear flat on its face (its axis along Z, the teeth along the layers); the carrier's plate on the bed,
its pins up. No bed chamfer on the gears: at module 1mm a 0.4mm chamfer would take most of a tooth's top land (0.48mm
at the smallest) at the first layer; tune the first layer, or raise [fits] gear_backlash if the bottom layer binds."""
from aicad import Angle, Assembly, Extrude, Part, Sketch, deg, fit, mm, no_interference
from aicad.kits import mech

GB = mech.Planetary.options(ratio=4.5, planets=3, fits_in=60 * mm)[0]  # sun 15, planets 18, ring 51, module 1mm
WIDTH = 6 * mm
PIN = 3 * mm


class Carrier(Part):
    """A plate under the gears, a pin up through each planet, and a hole for the sun's shaft."""

    def build(self):
        self.plate = Extrude(Sketch.circle(GB.centre_distance + 5 * mm), 3 * mm)
        self.shaft_hole = Extrude(Sketch.circle(4 * mm).on(self.plate.end), cut=True)
        pins = [(p.u, p.v) for p in GB.planet_poses(0 * deg)]
        self.pins = Extrude(Sketch.circle(PIN / 2).on(self.plate.end).at_each(pins), WIDTH + 0.5 * mm)


class Gearbox(Assembly):
    crank: Angle = 0 * deg  # the carrier's turn: every pose follows it

    def build(self):
        shaft = Sketch.d_shape(fit(5 * mm, "clearance"), 4.5 * mm)
        self.sun = mech.SpurGear(GB.sun, WIDTH, bore=shaft).at(GB.sun_pose(self.crank))
        self.planets = mech.SpurGear(GB.planet, WIDTH, bore=fit(PIN, "clearance")).at_each(GB.planet_poses(self.crank))
        self.ring = mech.RingGear(GB.ring, WIDTH, GB.rim_d).at(GB.ring_pose())
        self.carrier = Carrier().at(GB.carrier_pose(self.crank, n=-3.5 * mm))

    def checks(self):
        yield from GB.checks()
        yield mech.meshes(self.sun, self.planets, GB.sun_planet)
        yield mech.meshes(self.planets, self.ring, GB.planet_ring)
        yield mech.turns(self, GB, sun=self.sun, planets=self.planets, ring=self.ring)
        yield no_interference(self.carrier, self.planets)


__main_part__ = Gearbox

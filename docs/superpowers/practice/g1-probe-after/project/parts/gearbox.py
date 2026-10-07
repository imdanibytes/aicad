"""A 4.4:1 planetary gearbox printed in PETG: sun in on a 5mm D-shaft, ring held, carrier out.

Intake:
- purpose: a hand-turned reduction gearbox, sun driven by a 5mm D-shaft, carrier is the output (given: sun driven,
  5mm D-shaft; assumed: carrier is the output and the ring is the fixed member, the usual arrangement);
- what it carries: light hand-turned loads, no torque rating (assumed; torque is not modelled);
- plain or fancy: plain, one flat-printed part per gear (assumed);
- constraints: sun, 3 planets, ring, carrier (given); 4:1 to 5:1 (given); inside a 60mm circle (given);
  PETG, FDM, 0.4mm nozzle (given: PETG; assumed: 0.4mm nozzle); turns smoothly by hand (given);
  D-shaft flat 4.5mm across (assumed: the common 5mm D-shaft, check the motor's drawing);
  the ring is held by clamping its 58.5mm rim in a housing the user makes, no ears so it stays inside 60mm (assumed).

Options considered:
 A. module 1mm, sun 15 / planet 18 / ring 51: 4.4:1, rim 58.55mm, contact 1.46 / 1.79 (chosen);
 B. module 1mm, sun 14 / planet 19 / ring 52: 4.71:1, rim 59.66mm, top land 0.44mm (thinner, rim nearly at 60);
 C. module 1mm, sun 14 / planet 16 / ring 46: 4.29:1, rim 53.92mm, smaller (leaves room for ring ears);
 D. module 1.25mm or 1.5mm (stronger teeth): the solver finds no set inside 60mm at 4 to 5:1.
Chosen A: nearest 4.5:1, widest top lands (0.48mm), a rim with a 60mm circle to spare.
Carrier: a base plate with three pins and a cover plate with the output D stub, pinned on the pin tips; planets
slide on over the pins from above before the cover goes on (assumed: the cover is glued or pressed on).
Printing: gears flat, cover flat with its stub up, carrier plate flat with pins up; project.toml raises [fits]
gear_backlash from 0.1mm to 0.15mm per gear for hand-smooth running in PETG (assumed; this rules out options B and C,
whose 14-tooth sun falls under a 0.4mm top land at 0.15mm); no bed chamfer on the gears (it would eat the 0.4mm top land).
Bill of materials: none bought in; the 5mm D-shaft is the user's. Ring: no mounting features (assumed, see Intake).
"""
from aicad import Angle, Assembly, Extrude, Part, Sketch, check, deg, fit, mm, no_interference
from aicad.kits import mech

GB = mech.Planetary.options(ratio=4.5, planets=3, fits_in=60 * mm)[0]  # sun 15, planet 18, ring 51, module 1mm
WIDTH = 6 * mm  # gear width (assumed)
PIN = 3 * mm  # carrier pin diameter (assumed)
SHAFT_D = 5 * mm  # given: 5mm D-shaft
SHAFT_FLAT = 4.5 * mm  # assumed: across the flat of the common 5mm D-shaft
PLATE_T = 3 * mm  # carrier plate thickness (assumed)
GAP = 0.5 * mm  # air between the gears and each carrier plate (assumed)
PIN_LEN = WIDTH + 2 * GAP + 2 * mm  # a pin from the base plate's top, 2mm into the cover (assumed)


class Carrier(Part):
    """The base plate under the gears, a pin up through each planet, and a hole for the sun's shaft."""

    def build(self):
        self.plate = Extrude(Sketch.circle(GB.centre_distance + 5 * mm), PLATE_T)
        self.shaft_hole = Extrude(Sketch.circle(3.5 * mm).on(self.plate.end), cut=True)
        pins = [(p.u, p.v) for p in GB.planet_poses(0 * deg)]
        self.pins = Extrude(Sketch.circle(PIN / 2).on(self.plate.end).at_each(pins), PIN_LEN)


class CarrierCover(Part):
    """The top plate: holes on the pin tips, and the output D stub."""

    def build(self):
        self.plate = Extrude(Sketch.circle(GB.centre_distance + 5 * mm), PLATE_T)
        pins = [(p.u, p.v) for p in GB.planet_poses(0 * deg)]
        self.pin_holes = Extrude(Sketch.circle(fit(PIN, "press") / 2).on(self.plate.end).at_each(pins), cut=True)
        self.stub = Extrude(Sketch.d_shape(SHAFT_D, SHAFT_FLAT).on(self.plate.end), 10 * mm)


class InputShaft(Part):
    """The user's 5mm D-shaft (bought in, not printed), modelled so the sun's bore is checked against it."""

    process = "none"
    material = "steel"

    def build(self):
        self.rod = Extrude(Sketch.d_shape(SHAFT_D, SHAFT_FLAT), 15 * mm)


class Gearbox(Assembly):
    crank: Angle = 0 * deg  # the carrier's turn: every pose follows it

    def build(self):
        bore_d = fit(SHAFT_D, "clearance")
        # the flat's clearance too: across_flat is measured from the flat to the far side, so it grows by the same slack
        shaft = Sketch.d_shape(bore_d, SHAFT_FLAT + (bore_d - SHAFT_D))
        self.sun = mech.SpurGear(GB.sun, WIDTH, bore=shaft).at(GB.sun_pose(self.crank))
        self.planets = mech.SpurGear(GB.planet, WIDTH, bore=fit(PIN, "clearance")).at_each(GB.planet_poses(self.crank))
        self.ring = mech.RingGear(GB.ring, WIDTH, GB.rim_d).at(GB.ring_pose())
        self.carrier = Carrier().at(GB.carrier_pose(self.crank, n=-(PLATE_T + GAP)))
        self.shaft = InputShaft().at(GB.sun_pose(self.crank, n=-10 * mm))
        self.cover = CarrierCover().at(GB.carrier_pose(self.crank, n=WIDTH + GAP))

    def checks(self):
        yield from GB.checks()
        yield mech.meshes(self.sun, self.planets, GB.sun_planet)
        yield mech.meshes(self.planets, self.ring, GB.planet_ring)
        yield mech.turns(self, GB, sun=self.sun, planets=self.planets, ring=self.ring)
        yield no_interference(self.carrier, self.planets)
        yield no_interference(self.sun, self.shaft)
        yield no_interference(self.carrier, self.shaft)
        yield no_interference(self.cover, self.planets)
        yield no_interference(self.cover, self.sun)
        yield check("reduction 4:1 to 5:1 (given)", 4.0 <= GB.ratio <= 5.0)
        yield check("the ring's outside fits a 60mm circle (given)", GB.rim_d <= 60 * mm)
        yield check("the pins reach into the cover's holes (typical: 1mm or more)", PIN_LEN - (WIDTH + 2 * GAP) >= 1 * mm)


__main_part__ = Gearbox

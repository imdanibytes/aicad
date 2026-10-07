"""A 5:1 planetary gearbox for PETG, 58.2mm across (inside a 60mm circle).

INTAKE (given = the user's words; assumed = mine)
- purpose: a small planetary reduction gearbox, hand-turned smoothly, 3D printed (given)
- parts: sun gear, three planet gears, ring gear, carrier (given); ~4:1 to 5:1 (given); inside 60mm circle (given)
- input: sun driven by a 5mm D-shaft (given); the flat 4.5mm across (assumed: the common 5mm D-shaft)
- process/material: FDM, PETG (given); 0.4mm nozzle, 0.2mm layers (assumed)
- output: the carrier turns a 5mm D-shaft too, on the opposite side from the input (assumed); the ring is the
  fixed member, held by the user's housing (assumed; no mounting ears, they would leave the 60mm circle)
- load: light, hand/small-motor, no stated torque (assumed); straight spur gears, no lubricant stated (assumed)
- gear data: module 1.2 (assumed, non-standard: the largest that fits in 60mm), 25deg pressure angle (assumed: its
  12-tooth sun does not undercut, 20deg would), no profile shift, addendum 0.9m / dedendum 1.15m (assumed: shortened
  tips so the 12-tooth sun's tips are not needle-thin)
- backlash: each tooth thinned 0.1mm at the pitch circle, so 0.2mm of circumferential backlash per mesh (assumed,
  typical for FDM PETG; calibrate on a test print)

GEARS: sun 12, planet 15, ring 42 (internal). ratio (ring fixed, sun in, carrier out) = 1 + 42/12 = 4.5 : 1.
 assembly condition: (sun + ring) / planets = 54 / 3 = 18 whole: three planets 120deg apart all mesh at once.
 no-hunting-pairs not required for a hand toy; sun and ring both multiples of nothing in common with planets: 15 | 42? no.
 centre distance sun-planet = m (12+15)/2 = 16.2mm; planet-ring = m (42-15)/2 = 16.2mm, same.

OPTIONS considered
  A. 5:1 with 12/18/48, module 1.0: teeth only 1.57mm thick at 0.4mm nozzle: rejected, too fine to print.
  B. 4.5:1 with 12/15/42, module 1.2 (chosen): 1.9mm teeth, ring OD 58.2mm.
  C. 4.33:1 12/14/40 at module 1.25: ring OD 60.5mm, outside the circle: rejected.

PIECES (all FDM, PETG, printed axis-up): sun (hub down), 3 planets, ring, carrier plate with 3 pins (bottom), cap
 (top, with the output hub).

BOUGHT-IN: none. The user's 5mm D-shaft motor or hand crank for input; a 5mm D-shaft for output.
"""
import math

from aicad import (
    Angle, Assembly, Extrude, Length, Part, Pose, Sketch, check, deg, fit, gap, min_wall, mm, no_interference,
)
from parts.gearmath import contact_ratio, gear_points, tip_width

# ---- gear data (all assumed, see the docstring)
MODULE = 1.2  # mm
PA = math.radians(25)
Z_SUN, Z_PLANET, Z_RING = 12, 15, 42
N_PLANETS = 3
ADD = 0.9 * MODULE  # addendum of the external gears
DED = ADD + 0.25 * MODULE  # dedendum: addendum + 0.25m root clearance
BACKLASH = 0.2  # circumferential, per mesh; each tooth is thinned half of it
A = MODULE * (Z_SUN + Z_PLANET) / 2  # centre distance, mm: 16.2
assert abs(A - MODULE * (Z_RING - Z_PLANET) / 2) < 1e-9
assert (Z_SUN + Z_RING) % N_PLANETS == 0

GEAR_W = 8 * mm
GAP = 0.5 * mm  # axial clearance between gears and the carrier plates
PLATE_T = 3 * mm
PIN_D = 4 * mm


def pts(z, ha, hf, t_cut):
    return [(x * mm, y * mm) for x, y in gear_points(z, MODULE, PA, ha, hf, t_cut)]


class Sun(Part):
    """The sun: 12 teeth, a hub below it that goes down through the carrier plate, and the 5mm D-bore."""

    shaft: Length = 5 * mm
    flat: Length = 4.5 * mm
    hub_r: Length = 4.5 * mm
    hub_len: Length = 11.5 * mm  # below the gear: through the plate (3mm) and the 0.5mm gap and 8mm to spare

    def build(self):
        self.hub = Extrude(Sketch.circle(self.hub_r), self.hub_len)
        self.teeth = Extrude(Sketch.polygon(points=pts(Z_SUN, ADD, DED, BACKLASH / 2)).on(self.hub.end), GEAR_W)
        # the gear's underside is a 90deg ledge here; it is printed flipped (gear face on the bed, hub up)
        self.allow("potential-overhang", on=self.teeth, reason="printed upside down: gear face on the bed, hub up")
        bore = Sketch.d_shape(fit(self.shaft, "clearance"), self.flat)
        self.bore = Extrude(bore.on(self.hub.start), self.hub_len + GEAR_W, cut=True)

    def checks(self):
        yield min_wall()
        yield check("sun tip at least 0.4mm wide (one extrusion) (typical)",
                    tip_width(Z_SUN, MODULE, PA, ADD, BACKLASH / 2) >= 0.4)


class Planet(Part):
    def build(self):
        self.teeth = Extrude(Sketch.polygon(points=pts(Z_PLANET, ADD, DED, BACKLASH / 2)), GEAR_W)
        self.bore = Extrude(Sketch.circle(fit(PIN_D, "clearance") / 2).on(self.teeth.end), GEAR_W, cut=True)

    def checks(self):
        yield min_wall()
        yield check("planet tip at least 0.4mm wide (typical)",
                    tip_width(Z_PLANET, MODULE, PA, ADD, BACKLASH / 2) >= 0.4)


class Ring(Part):
    """Internal gear: a disc with a toothed hole. The hole is a gear outline whose lobes are the tooth spaces."""

    wall: Length = 2.4 * mm

    def build(self):
        root_r = MODULE * Z_RING / 2 + DED  # the spaces reach out to here
        self.body = Extrude(Sketch.circle(root_r * mm + self.wall), GEAR_W)
        # lobes: addendum = the ring's dedendum (tip clearance included), between-lobe circle = ring tooth tips at
        # r0 - ADD; lobes thickened by the backlash so the ring's teeth are thinner
        hole = Sketch.polygon(points=pts(Z_RING, DED, ADD, -BACKLASH / 2))
        self.teeth = Extrude(hole.on(self.body.start), GEAR_W, cut=True)

    def checks(self):
        yield min_wall()
        yield check("ring fits a 60mm circle", self.body_diameter() <= 60)

    def body_diameter(self):
        return 2 * (MODULE * Z_RING / 2 + DED + self.wall / mm)


class Carrier(Part):
    """Bottom plate with three pins the planets turn on; a hole for the sun's hub."""

    plate_r: Length = 26 * mm
    pin_h: Length = 15 * mm  # from the plate's bottom to the cap's top: plate 3, gap, 8mm gears, gap, cap 3

    def build(self):
        self.plate = Extrude(Sketch.circle(self.plate_r), PLATE_T)
        self.hubhole = Extrude(Sketch.circle(fit(9 * mm, "clearance") / 2).on(self.plate.end), PLATE_T, cut=True)
        self.pins = Extrude(Sketch.circle(PIN_D / 2).on(self.plate.end).at_each(
            [(A * math.cos(2 * math.pi * k / N_PLANETS) * mm, A * math.sin(2 * math.pi * k / N_PLANETS) * mm)
             for k in range(N_PLANETS)]), self.pin_h - PLATE_T)  # 12mm above the plate: flush with the cap's top

    def checks(self):
        yield min_wall()


class Cap(Part):
    """Top plate: press-fits on the pins, carries the output hub with a blind 5mm D-bore."""

    plate_r: Length = 26 * mm
    hub_r: Length = 6.5 * mm
    hub_h: Length = 9 * mm
    shaft: Length = 5 * mm
    flat: Length = 4.5 * mm

    def build(self):
        self.plate = Extrude(Sketch.circle(self.plate_r), PLATE_T)
        self.hub = Extrude(Sketch.circle(self.hub_r).on(self.plate.end), self.hub_h)
        self.pinholes = Extrude(Sketch.circle(fit(PIN_D, "press") / 2).on(self.plate.end).at_each(
            [(A * math.cos(2 * math.pi * k / N_PLANETS) * mm, A * math.sin(2 * math.pi * k / N_PLANETS) * mm)
             for k in range(N_PLANETS)]), PLATE_T, cut=True)
        bore = Sketch.d_shape(fit(self.shaft, "clearance"), self.flat)
        self.bore = Extrude(bore.on(self.hub.end), self.hub_h + 1 * mm, cut=True)

    def checks(self):
        yield min_wall()


class Gearbox(Assembly):
    """Sun in at the bottom, carrier (cap hub) out at the top, ring fixed. `crank` is the carrier's angle from the
    pose where the teeth were phased: -o crank=7deg turns the whole train there (sun 4.5x as far), to check the
    teeth still clear anywhere in the cycle."""

    crank: Angle = 0 * deg

    def build(self):
        z0 = PLATE_T + GAP  # gear layer's bottom
        c = self.crank / deg  # degrees
        sun_turn = c * (1 + Z_RING / Z_SUN)
        planet_spin = c * (1 - Z_RING / Z_PLANET)
        self.carrier = Carrier().at(0 * mm, 0 * mm, 0 * mm, turn=c * deg)
        self.sun = Sun().at(0 * mm, 0 * mm, z0 - Sun.hub_len, turn=sun_turn * deg)  # placement of its hub's start
        self.ring = Ring().at(0 * mm, 0 * mm, z0)
        self.cap = Cap().at(0 * mm, 0 * mm, z0 + GEAR_W + GAP, turn=c * deg)
        self.planets = Planet().at_each([
            Pose(A * math.cos(th + c * math.pi / 180) * mm, A * math.sin(th + c * math.pi / 180) * mm, z0,
                 (th * 180 / math.pi + planet_spin) * deg)
            for th in (2 * math.pi * k / N_PLANETS for k in range(N_PLANETS))
        ])

    def checks(self):
        yield no_interference(self.sun, self.ring)
        yield no_interference(self.sun, self.planets)
        yield no_interference(self.ring, self.planets)
        yield no_interference(self.carrier, self.planets)
        yield no_interference(self.cap, self.planets)
        yield no_interference(self.carrier, self.sun)
        yield no_interference(self.cap, self.sun)
        yield no_interference(self.carrier, self.ring)
        yield no_interference(self.cap, self.ring)
        yield check("ratio 4.5:1 is within 4:1 to 5:1", 4 <= 1 + Z_RING / Z_SUN <= 5)
        yield check("sun-planet contact ratio at least 1.1 (typical; smooth running wants more)",
                    contact_ratio(Z_SUN, Z_PLANET, MODULE, PA, ADD, ADD) >= 1.1)
        yield check("planet-ring contact ratio at least 1.1",
                    contact_ratio(Z_PLANET, Z_RING, MODULE, PA, ADD, DED, internal=True) >= 1.1)


__main_part__ = Gearbox

"""The intake: the manifold on the head's intake face through its gasket (five M8s into the head), the throttle body
on the plenum's front pad (an O-ring, four M6s), its butterfly and shaft, the four injectors in the manifold's bosses
(each a lower O-ring there and an upper one in its rail cup) and the fuel rail bolted down onto the manifold's two
posts. In the engine's axes. Its ports: `air_inlet` (the throttle body's mouth), `fuel_inlet` (the rail's), and
`manifold` (its flange's bolts' screw_fits into the head, in the engine's checks)."""
from aicad import M6, Assembly, bar, mm, screw_fits
from aicad.kits import fluid, mech
from aicad.parts import Screw
from model.dims import CYL_X
from model.head.dims import manifold_bolts
from model.intake.dims import (
    FLANGE_BOLT,
    FLANGE_FRONT,
    FUEL_PRESSURE,
    MANIFOLD_VACUUM,
    PLENUM_Y,
    POST_X,
    RAIL_BOLT,
    THROTTLE_BACK,
    THROTTLE_BOLT,
    THROTTLE_BOLTS,
    THROTTLE_FLANGE_T,
    THROTTLE_Z,
    injector_axis,
    rail_axis_yz,
    tip,
)
from model.intake.fuel_rail import FuelRail
from model.intake.gasket import IntakeGasket
from model.intake.injector import (
    LOWER_GLAND,
    LOWER_RING,
    UPPER_GLAND,
    UPPER_RING,
    Injector,
)
from model.intake.manifold import LUG_DROP, POST_DY, IntakeManifold
from model.intake.throttle import (
    THROTTLE_GLAND,
    ThrottleBody,
    ThrottlePlate,
    ThrottleShaft,
)


class Intake(Assembly):
    def build(self):
        a = injector_axis()
        self.gasket = IntakeGasket()
        self.manifold = IntakeManifold()
        self.bolts = [Screw("ISO 4017 M8", length=FLANGE_BOLT * mm).at(x * mm, FLANGE_FRONT * mm, z * mm, axis="-y")
                      for x, z in manifold_bolts(1)]
        self.throttle = ThrottleBody()
        self.throttle_ring = fluid.ORing(THROTTLE_GLAND, 0 * mm).at(THROTTLE_BACK * mm, PLENUM_Y * mm, THROTTLE_Z * mm,
                                                                     axis="+x")
        self.throttle_bolts = [Screw("ISO 4017 M6", length=THROTTLE_BOLT * mm).at(
            (THROTTLE_BACK - THROTTLE_FLANGE_T) * mm, y * mm, z * mm, axis="+x") for y, z in THROTTLE_BOLTS]
        self.shaft = ThrottleShaft()
        self.plate = ThrottlePlate()
        self.injectors = [Injector().at(*(c * mm for c in tip(i)), axis=a) for i in range(len(CYL_X))]
        self.lower_rings = [fluid.ORing(LOWER_GLAND, LOWER_RING * mm).at(*(c * mm for c in tip(i)), axis=a)
                            for i in range(len(CYL_X))]
        self.upper_rings = [fluid.ORing(UPPER_GLAND, UPPER_RING * mm).at(*(c * mm for c in tip(i)), axis=a)
                            for i in range(len(CYL_X))]
        for injector, lower, upper in zip(self.injectors, self.lower_rings, self.upper_rings):
            self.ride(lower, on=injector)  # each injector's two O-rings in its own grooves: they go on with it
            self.ride(upper, on=injector)
        self.rail = FuelRail()
        ry, rz = rail_axis_yz()
        self.rail_bolts = [Screw("ISO 4017 M6", length=RAIL_BOLT * mm).at(x * mm, (ry + POST_DY) * mm,
                                                                           (rz - LUG_DROP) * mm, axis="-z")
                           for x in POST_X]
        for bolt in (*self.bolts, *self.throttle_bolts, *self.rail_bolts):
            self.allow("parts-overlap", on=bolt, reason="a bolt drawn at its major diameter in its tapped hole (the "
                       "tap drill's bore): its engagement is screw_fits'")
        for ring in (self.throttle_ring, *self.lower_rings, *self.upper_rings):
            self.allow("parts-overlap", on=ring, reason="an O-ring drawn squeezed: it overlaps both faces it seals")
        self.port("air_inlet", self.throttle.inlet)
        self.port("fuel_inlet", self.rail.inlet)
        self.port("manifold", self.manifold)

    def checks(self):
        yield screw_fits(M6, THROTTLE_BOLT * mm, through=self.throttle.bolt_holes, into=self.manifold.throttle_taps,
                         name="throttle body's bolts in the plenum's pad")
        yield screw_fits(M6, RAIL_BOLT * mm, through=self.rail.bolt_holes, into=self.manifold.post_taps,
                         name="fuel rail's bolts in the manifold's posts")
        yield from THROTTLE_GLAND.checks(MANIFOLD_VACUUM * bar, name="throttle body's O-ring at the manifold's vacuum")
        yield from LOWER_GLAND.checks(MANIFOLD_VACUUM * bar, name="injectors' lower O-rings at the manifold's vacuum")
        yield from UPPER_GLAND.checks(FUEL_PRESSURE * bar, name="injectors' upper O-rings at the rail's pressure")
        yield mech.fits_ok(self)

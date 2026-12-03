"""The lubrication's fixed parts: the oil pump (its housing, back plate and outer rotor; the inner rotor turns with the
crank, a child of `model/crank`), its plugs and O-rings, the pickup, the spin-on filter on its nipple, the sump with
its gasket, drain nut and plug, and the dipstick in its tube. In the engine's axes. Its ports: `pickup_mouth` (the
strainer's mouth, n down out of the oil), what the engine's oil check (`model/oiling.py`) opens the circuit at."""
from aicad import M6, Assembly, mm, screw_fits
from aicad.kits import fluid
from aicad.parts import Screw, ScrewPlug, SealingRing, screw_plug, sealing_ring
from model.dims import BLOCK_FRONT, SUMP_Z
from model.lubrication.dims import (
    DRAIN_PLUG,
    DRAIN_X,
    DRAIN_Y,
    FILTER_Y,
    FILTER_Z,
    GALLERY_MOUTH,
    HOUSING_BOLTS,
    HOUSING_FRONT,
    OUTLET,
    PICKUP_Y,
    PORT_X,
    RETURN_X,
    SIDE_PLUG,
    SIDE_Y,
    SUMP_FLOOR,
    SUMP_T,
    TOP_PLUG,
    TOP_Z,
)
from model.lubrication.dipstick import Dipstick, DipstickTube
from model.lubrication.filter import FilterNipple, OilFilter
from model.lubrication.pickup import FLANGE_T, Pickup
from model.lubrication.pump import (
    GALLERY_GLAND,
    PICKUP_BOLTS,
    PICKUP_GLAND,
    OilPumpHousing,
    OuterRotor,
    PumpPlate,
)
from model.lubrication.sump import TOP, DrainNut, Sump, SumpGasket, bolt_points

HOUSING_BOLT = 50.0     # ISO 4017 M8 x 50: the housing's 31 and the plate's 5, 14 into the block
SUMP_BOLT = 16.0        # ISO 4017 M6 x 16: the flange and the gasket, 13.5 into the block or the housing
PICKUP_BOLT = 20.0      # ISO 4017 M6 x 20: the flange's 5, 15 into the housing's foot (2.5d in aluminium)


def plug(name: str, at: tuple, axis: str, out: tuple) -> tuple:
    """A DIN 908 plug and its ring at a tapped mouth `at`, `axis` into the hole, `out` the unit vector out of it."""
    spec = screw_plug(name)
    ring = sealing_ring(spec.ring)
    s = ring.s.value
    p = tuple((c + s * o) * mm for c, o in zip(at, out))
    return SealingRing(ring.name).at(*p, axis=axis), ScrewPlug(spec.name).at(*p, axis=axis)


class Lubrication(Assembly):
    def build(self):
        self.housing = OilPumpHousing()
        self.plate = PumpPlate()
        self.outer_rotor = OuterRotor()
        gy, gz = GALLERY_MOUTH
        self.gallery_ring = fluid.ORing(GALLERY_GLAND, 0 * mm).at(BLOCK_FRONT * mm, gy * mm, gz * mm, axis="+x")
        self.housing_bolts = [Screw("ISO 4017 M8", length=HOUSING_BOLT * mm).at(HOUSING_FRONT * mm, y * mm, z * mm,
                                                                                    axis="+x")
                              for y, z in HOUSING_BOLTS]
        self.outlet_ring, self.outlet_plug = plug(SIDE_PLUG, (PORT_X, SIDE_Y, OUTLET[1]), "+y", (0, -1, 0))
        self.return_ring, self.return_plug = plug(SIDE_PLUG, (RETURN_X, SIDE_Y, FILTER_Z), "+y", (0, -1, 0))
        self.riser_ring, self.riser_plug = plug(TOP_PLUG, (RETURN_X, gy, TOP_Z), "-z", (0, 0, 1))
        # the pickup on the housing's foot
        self.pickup = Pickup()
        self.pickup_ring = fluid.ORing(PICKUP_GLAND, 0 * mm).at(PORT_X * mm, PICKUP_Y * mm, SUMP_Z * mm, axis="+z")
        self.pickup_bolts = [Screw("ISO 4017 M6", length=PICKUP_BOLT * mm).at(
            PORT_X * mm, (PICKUP_Y + dy) * mm, (SUMP_Z - FLANGE_T) * mm) for dy in PICKUP_BOLTS]
        # the filter on its nipple
        self.nipple = FilterNipple().at(HOUSING_FRONT * mm, FILTER_Y * mm, FILTER_Z * mm, axis="-x")
        self.filter = OilFilter().at(HOUSING_FRONT * mm, FILTER_Y * mm, FILTER_Z * mm, axis="-x")
        # the sump
        self.gasket = SumpGasket()
        self.sump = Sump()
        self.sump_bolts = [Screw("ISO 4017 M6", length=SUMP_BOLT * mm).at(x * mm, y * mm, (TOP - SUMP_T) * mm)
                           for x, y in bolt_points()]
        self.drain_nut = DrainNut()
        self.drain_ring, self.drain_plug = plug(DRAIN_PLUG, (DRAIN_X, DRAIN_Y, SUMP_FLOOR), "+z", (0, 0, -1))
        self.dipstick_tube = DipstickTube()
        self.dipstick = Dipstick()
        # the build order's units: the pickup's O-ring in its flange's groove; the tube brazed through the sump's wall,
        # and the dipstick in it (it flexes round the tube's bend, which the build order's straight moves don't check)
        self.ride(self.pickup_ring, on=self.pickup)
        self.ride(self.dipstick_tube, on=self.sump)
        self.ride(self.dipstick, on=self.dipstick_tube)
        # the nipple and the pickup's bolts thread into the housing; the housing's and the sump's bolts into the block
        # (outside this assembly: on= alone); the plugs overlap nothing, so take no allow (#60.5)
        for part in (*self.pickup_bolts, self.nipple):
            self.allow("parts-overlap", on=part, with_=self.housing, reason="a thread drawn at its major diameter in "
                       "its tapped hole (the tap drill's bore): its engagement is screw_fits'")
        self.allow("parts-overlap", on=self.nipple, with_=self.filter, reason="the spin-on filter's threaded hub on "
                   "its nipple, both drawn at the thread's major diameter")
        for part in (*self.housing_bolts, *self.sump_bolts):
            self.allow("parts-overlap", on=part, reason="a thread drawn at its major diameter in its tapped hole (the "
                       "tap drill's bore): its engagement is screw_fits'")
        for ring in (self.gallery_ring, self.pickup_ring):
            self.allow("parts-overlap", on=ring, reason="an O-ring drawn squeezed: it overlaps both faces it seals by "
                       "its squeeze")
        self.port("pickup_mouth", self.pickup.mouth)
        self.port("housing", self.housing)

    def checks(self):
        yield screw_fits(M6, PICKUP_BOLT * mm, through=self.pickup.bolt_holes, into=self.housing.pickup_taps)

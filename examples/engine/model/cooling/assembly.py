"""The cooling's parts: the water pump (housing, back plate, shaft, impeller, bearing, seal, pulley; the pulley a wrap
of the cam belt), the outlet's O-ring, the thermostat and its housing on the head's rear face, and the plug in the
head's intake water gallery's front mouth. In the engine's axes. Its ports: `inlet` (the pump's spigot's mouth) and
`outlet` (the thermostat housing's), what the engine's coolant check (`model/coolant.py`) opens the circuit at; and
`pump`, the pump's turn (`mech.Swing`, range=None: the pulley with its shaft and impeller about the shaft's axis, the
engine ties it to the crank at the belt's ratio, `PUMP_RATIO`), drawn there at `crank_angle`."""
from aicad import Angle, Assembly, deg, mm
from aicad.kits import fluid, mech
from aicad.parts import LipSeal, Screw
from model.cooling.dims import (
    COVER_T,
    BOSS_FRONT,
    CAVITY_FRONT,
    OUTLET,
    PUMP_BOLTS,
    PUMP_TEETH,
    PUMP_Y,
    PUMP_Z,
    SHAFT_FRONT,
    STAT_BACK,
    STAT_BOLTS,
    STAT_Y,
    STAT_Z,
    WALL_FRONT,
)
from model.cooling.pump import (
    OUTLET_GLAND,
    SEAL,
    Impeller,
    PumpPulley,
    PumpShaft,
    WaterPumpHousing,
    WaterPumpPlate,
)
from model.cooling.thermostat import COVER_AT, COVER_GLAND, STAT_GLAND, OutletCover, Thermostat, ThermostatHousing
from model.dims import BLOCK_FRONT
from model.head.dims import WATER_Y, WATER_Z
from model.lubrication.assembly import plug
from model.timing.dims import CRANK_TEETH

PUMP_BOLT = 35.0        # ISO 4017 M6 x 35: the housing's 20 and the plate's 4, 11 into the block
STAT_BOLT = 50.0        # ISO 4017 M6 x 50: the housing's 31 and the cover's 8, 11 into the head
GALLERY_PLUG = "DIN 908 M14x1.5"


PUMP_RATIO = CRANK_TEETH / PUMP_TEETH  # the pump's turn per the crank's: 21T over 24T, the same way round (both
# wraps on the belt's teeth side)


class Cooling(Assembly):
    crank_angle: Angle = 0 * deg  # the engine's crank angle: the pump stands PUMP_RATIO of it round

    def build(self):
        turn = PUMP_RATIO * self.crank_angle.value
        self.pump_housing = WaterPumpHousing()
        self.pump_plate = WaterPumpPlate()
        self.pump_shaft = PumpShaft().at(SHAFT_FRONT * mm, PUMP_Y * mm, PUMP_Z * mm, turn=turn * deg, axis="+x")
        self.impeller = Impeller(turn=turn * deg)
        self.pump_bearing = mech.BallBearing("6202").at(BOSS_FRONT * mm, PUMP_Y * mm, PUMP_Z * mm, axis="+x")
        self.pump_seal = LipSeal(SEAL).at(CAVITY_FRONT * mm, PUMP_Y * mm, PUMP_Z * mm, axis="-x")
        self.pump_pulley = PumpPulley().at(SHAFT_FRONT * mm, PUMP_Y * mm, PUMP_Z * mm, turn=turn * deg, axis="+x")
        # the pump's turn: the pulley, its shaft and the impeller about the shaft's axis, in its bearing and seal (the
        # shaft's k5 in the bearing's inner ring turns with it: the bearing's own balls are not drawn)
        self.pump = mech.Swing(self.pump_pulley, about=self.pump_housing.shaft_axis, range=None,
                               at=turn * deg, carried=[self.pump_shaft, self.impeller],
                               rides=[self.pump_bearing, self.pump_seal, self.pump_housing, self.pump_plate])
        oy, oz = OUTLET
        self.outlet_ring = fluid.ORing(OUTLET_GLAND, 0 * mm).at(BLOCK_FRONT * mm, oy * mm, oz * mm, axis="+x")
        self.pump_bolts = [Screw("ISO 4017 M6", length=PUMP_BOLT * mm).at(WALL_FRONT * mm, y * mm, z * mm, axis="+x")
                           for y, z in PUMP_BOLTS]
        # the thermostat on the head's rear face; the intake gallery's front mouth plugged
        self.stat_housing = ThermostatHousing()
        self.thermostat = Thermostat()
        self.outlet_cover = OutletCover()
        self.ride(self.thermostat, on=self.stat_housing)  # dropped into its chamber, then bolted on with it
        self.stat_ring = fluid.ORing(STAT_GLAND, 0 * mm).at(STAT_BACK * mm, STAT_Y * mm, STAT_Z * mm, axis="-x")
        self.cover_ring = fluid.ORing(COVER_GLAND, 0 * mm).at(COVER_AT * mm, STAT_Y * mm, STAT_Z * mm, axis="-x")
        end = COVER_AT + COVER_T
        self.stat_bolts = [Screw("ISO 4017 M6", length=STAT_BOLT * mm).at(end * mm, y * mm, z * mm, axis="-x")
                           for y, z in STAT_BOLTS]
        self.gallery_ring, self.gallery_plug = plug(GALLERY_PLUG, (BLOCK_FRONT, WATER_Y, WATER_Z), "+x", (-1, 0, 0))
        for ring in (self.outlet_ring, self.stat_ring, self.cover_ring):
            self.allow("parts-overlap", on=ring, reason="an O-ring drawn squeezed: it overlaps both faces it seals by "
                       "its squeeze")
        self.port("pump", self.pump)
        self.port("inlet", self.pump_housing.mouth)
        self.port("outlet", self.outlet_cover.mouth)

    def checks(self):
        yield mech.fits_ok(self)

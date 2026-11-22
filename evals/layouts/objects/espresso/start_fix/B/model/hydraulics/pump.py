"""The vibration pump: a bought 230V, 48W pump of about 15 bar, on two rubber pedestals on the chassis; inlet spigot on
top, outlet spigot (bored 6mm) at the +x end. Drawn about its own z (its length); the assembly lays it along +x."""
from aicad import Cylinder, Datum, Extrude, Part, Power, Pressure, Sketch, V, W, bar, mm

from model.dims import MAINS_V, PIPE_ID, PIPE_OD
from model.hydraulics.dims import PEDESTAL, PUMP_INLET_X, PUMP_LEN, PUMP_R, PUMP_SPIGOT, PUMP_X

SPIGOT = PUMP_SPIGOT
WATTS = 48.0


class Pump(Part):
    process = "none"      # bought
    material = "aluminium_6061"
    max_pressure: Pressure = 15.0 * bar     # a vibration pump's dead-head pressure: 15 bar (the ULKA EP5's class)

    def build(self):
        self.body = Cylinder(PUMP_R * mm, PUMP_LEN * mm)
        # local +y is up: the inlet spigot on top (over the tank's outlet), the outlet along the length's end
        self.inlet = Cylinder(PIPE_OD / 2 * mm, (PUMP_R + SPIGOT - 2) * mm).at(
            0 * mm, 2 * mm, (PUMP_LEN / 2 + PUMP_INLET_X - PUMP_X) * mm, axis="+y")
        self.outlet = Cylinder(PIPE_OD / 2 * mm, (SPIGOT + 1) * mm).at(0 * mm, 0 * mm, (PUMP_LEN - 1) * mm)
        self.outlet_bore = Extrude(Sketch.circle(PIPE_ID / 2 * mm).on(self.outlet.end), SPIGOT * mm, cut=True)
        self.pedestal_a = Cylinder(10 * mm, (PEDESTAL + 2) * mm).at(0 * mm, -(PUMP_R - 2) * mm, PUMP_LEN * 0.2 * mm,
                                                                     axis="-y")
        self.pedestal_b = Cylinder(10 * mm, (PEDESTAL + 2) * mm).at(0 * mm, -(PUMP_R - 2) * mm, PUMP_LEN * 0.8 * mm,
                                                                     axis="-y")
        # where the water leaves the pump: the bore's closure at the body's end, n out of the water (toward the pump)
        self.outlet_frame = Datum.frame(at=(0 * mm, 0 * mm, PUMP_LEN * mm), normal="-z")
        self.port("outlet_at", self.outlet_frame)
        self.supply_frame = Datum.frame(at=(-8 * mm, PUMP_R * mm, PUMP_LEN * 0.3 * mm), normal="+y")
        self.pe_frame = Datum.frame(at=(8 * mm, PUMP_R * mm, PUMP_LEN * 0.3 * mm), normal="+y")
        self.port("supply", self.supply_frame, power=Power.into(MAINS_V * V, watts=WATTS * W, ac=True,
                                                                source="the pump's plate, 48W at 230V"))
        self.port("pe", self.pe_frame, power=Power.earth())

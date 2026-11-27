"""The electrics: the mains inlet in the back panel, the power switch and the pressure gauge in the front fascia, the
thermostat under the boiler, the earth stud on the chassis. The wires between them and the hydraulics' loads are laid in
the machine's assembly (a wire joins two ports of two sub-assemblies). Parts are placed in the machine's axes."""
from aicad import Assembly, deg, mm

from model.dims import (BASE_TOP, BOILER_BOTTOM, BOILER_Y, FASCIA_Y, GAUGE_X, GAUGE_Z, HALF_D, MAINS_INLET_X, MAINS_INLET_Z,
                        STUD_X, STUD_Y, SWITCH_X, SWITCH_Z, THERMOSTAT_X)
from model.electrics.earth_stud import EarthStud
from model.electrics.mains_inlet import MainsInlet
from model.electrics.power_switch import PowerSwitch
from model.electrics.pressure_gauge import PressureGauge
from model.electrics.thermostat import Thermostat


class Electrics(Assembly):
    def build(self):
        self.mains_inlet = MainsInlet().at(MAINS_INLET_X * mm, HALF_D * mm, MAINS_INLET_Z * mm, turn=90 * deg, axis="+y")
        self.power_switch = PowerSwitch().at(SWITCH_X * mm, FASCIA_Y * mm, SWITCH_Z * mm, axis="-y")
        self.thermostat = Thermostat().at(THERMOSTAT_X * mm, BOILER_Y * mm, BOILER_BOTTOM * mm)
        self.pressure_gauge = PressureGauge().at(GAUGE_X * mm, FASCIA_Y * mm, GAUGE_Z * mm, axis="-y")
        self.earth_stud = EarthStud().at(STUD_X * mm, STUD_Y * mm, BASE_TOP * mm)
        self.port("line", self.mains_inlet.line)
        self.port("inlet_pe", self.mains_inlet.pe)
        self.port("switch_line", self.power_switch.line)
        self.port("switch_load", self.power_switch.load)
        self.port("thermostat_line", self.thermostat.line)
        self.port("thermostat_load", self.thermostat.load)
        self.port("stud", self.earth_stud.pe)

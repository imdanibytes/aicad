"""The boiler: a brass shell between two brass end caps, the 1200W element through the right cap, the pressurestat on
the left, the safety valve on top. Placed in the machine's axes, the shell along x."""
import math

from aicad import Assembly, check, mm
from aicad.kits import fluid

from model.dims import PIPE_ID, BOILER_TOP, BOILER_Y, BOILER_Z, CAP_T, SAFETY_X
from model.hydraulics.boiler.boiler_end import BoilerEnd
from model.hydraulics.boiler.boiler_shell import BoilerShell
from model.hydraulics.boiler.dims import (BORE_D, ELEMENT_D, ELEMENT_LEN, FLANGE_T, HOUSING_H, LEFT_CAP_X, RIGHT_CAP_X,
                                          SHELL_X0, TUBE_LEN)
from model.hydraulics.boiler.element import Element
from model.hydraulics.boiler.pressurestat import Pressurestat
from model.hydraulics.boiler.safety_valve import SafetyValve


class Boiler(Assembly):
    def build(self):
        y, z = BOILER_Y * mm, BOILER_Z * mm
        self.boiler_shell = BoilerShell().at(SHELL_X0 * mm, y, z, axis="+x")
        self.boiler_end = [BoilerEnd().at(LEFT_CAP_X * mm, y, z, axis="+x"),
                           BoilerEnd().at((RIGHT_CAP_X - CAP_T) * mm, y, z, axis="+x")]
        self.element = Element().at((RIGHT_CAP_X + HOUSING_H + FLANGE_T) * mm, y, z, axis="-x")
        self.pressurestat = Pressurestat().at(LEFT_CAP_X * mm, y, z, axis="-x")
        self.safety_valve = SafetyValve().at(SAFETY_X * mm, y, BOILER_TOP * mm)
        # what the wiring reaches: the element's tabs, the pressurestat's contacts, the shell's earth tag
        self.port("element_supply", self.element.supply)
        self.port("element_pe", self.element.pe)
        self.port("pressurestat_line", self.pressurestat.line)
        self.port("pressurestat_load", self.pressurestat.load)
        self.port("shell_pe", self.boiler_shell.pe)

    def checks(self):
        shell = self.boiler_shell
        # about 1.0 litre of water: the bore's volume less the element's rod inside it
        litres = (math.pi * (BORE_D / 2) ** 2 * TUBE_LEN - math.pi * (ELEMENT_D / 2) ** 2 * ELEMENT_LEN) / 1e6
        yield check(f"the boiler holds about 1.0 litre ({litres:.3f} litres)", 0.95 <= litres <= 1.05)
        # the steam pressure the pressurestat holds is under the safety valve's lift, with margin
        yield check("the pressurestat's 1.5 bar is under the safety valve's 2.0 bar (25% margin)",
                    self.pressurestat.cuts_out_at * 1.25 <= self.safety_valve.lifts_at)
        openings = [fluid.opening(shell.water_in, PIPE_ID * mm), fluid.opening(shell.water_out, PIPE_ID * mm),
                    fluid.opening(shell.steam_out, PIPE_ID * mm)]
        yield fluid.passages_ok(*openings)
        yield fluid.walls_ok(*openings, pressure=12 * fluid.bar, safety=4)

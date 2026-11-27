"""The hydraulics: the tank and its lid, the pump, the over-pressure valve, the boiler (a sub-assembly), the steam wand
and the pipes between them. Parts are placed in the machine's axes."""
from aicad import Assembly, bar, check, mm
from aicad.kits import mech

from model.dims import (BOILER_BOTTOM, BOILER_FRONT, BOILER_TOP, BOILER_Y, BOILER_Z, FEED_NIPPLE, GROUP_X, PORT_FLAT, STEAM_X, TANK_H, TANK_SEAT_GAP, TOP_Z, WATER_IN_X)
from model.hydraulics.boiler.assembly import Boiler
from model.hydraulics.dims import (OPV_LEN, PUMP_INLET_TOP, PUMP_INLET_X, PUMP_LEN, PUMP_TIP_X, PUMP_X, PUMP_Y, PUMP_Z,
                                   TANK_LIFT, TANK_SPIGOT, WAND_ORIGIN_Z)
from model.hydraulics.opv import Opv
from model.hydraulics.pipe import Pipe
from model.hydraulics.pump import Pump
from model.hydraulics.steam_wand import SteamWand
from model.hydraulics.tank import Tank
from model.hydraulics.tank_lid import TankLid


class Hydraulics(Assembly):
    def build(self):
        self.tank = Tank()
        self.tank_lid = TankLid()
        self.pump = Pump().at((PUMP_X - PUMP_LEN / 2) * mm, PUMP_Y * mm, PUMP_Z * mm, axis="+x")
        self.opv = Opv().at(PUMP_TIP_X * mm, PUMP_Y * mm, PUMP_Z * mm, axis="+x")
        self.boiler = Boiler()
        self.steam_wand = SteamWand().at(STEAM_X * mm, BOILER_Y * mm, WAND_ORIGIN_Z * mm)
        # the pipes, each a route from one seat to the next: its ends flat on the part's face it joins
        tank_out = TOP_Z + TANK_SEAT_GAP - TANK_H - TANK_SPIGOT
        opv_end = PUMP_TIP_X + OPV_LEN
        flat = PORT_FLAT
        self.pipe = [
            # tank to pump: a straight hose from the tank's spigot down to the pump's inlet spigot
            Pipe([(PUMP_INLET_X, PUMP_Y, PUMP_INLET_TOP), (PUMP_INLET_X, PUMP_Y, tank_out)]).at(0 * mm, 0 * mm, 0 * mm),
            # pump to boiler: out of the OPV along +x, back along -y under the boiler, up to its inlet
            Pipe([(opv_end, PUMP_Y, PUMP_Z), (WATER_IN_X, PUMP_Y, PUMP_Z), (WATER_IN_X, BOILER_Y, PUMP_Z),
                  (WATER_IN_X, BOILER_Y, BOILER_BOTTOM + flat)]).at(0 * mm, 0 * mm, 0 * mm),
            # boiler to group: the nipple from the shell's front flat to the group's arm
            Pipe([(GROUP_X, BOILER_FRONT - FEED_NIPPLE, BOILER_Z), (GROUP_X, BOILER_FRONT + flat, BOILER_Z)]).at(
                0 * mm, 0 * mm, 0 * mm),
            # boiler to wand: the riser from the shell's top flat to the wand's first leg
            Pipe([(STEAM_X, BOILER_Y, BOILER_TOP - flat), (STEAM_X, BOILER_Y, WAND_ORIGIN_Z)]).at(0 * mm, 0 * mm, 0 * mm),
        ]
        # the tank lifts straight up out of the top cover, its lid on it, the hose left on the pump (it pulls off the spigot)
        self.tank_slide = mech.Slide(self.tank, along="+z", range=(0 * mm, TANK_LIFT * mm), carried=[self.tank_lid],
                                     rides=[self.pipe[0]])
        self.port("tank_travel", self.tank_slide)
        # what the wiring and the pressure checks reach
        self.port("element_supply", self.boiler.element_supply)
        self.port("element_pe", self.boiler.element_pe)
        self.port("pressurestat_line", self.boiler.pressurestat_line)
        self.port("pressurestat_load", self.boiler.pressurestat_load)
        self.port("shell_pe", self.boiler.shell_pe)
        self.port("pump_supply", self.pump.supply)
        self.port("pump_pe", self.pump.pe)
        self.port("pump_out", self.pump.outlet_at)
        self.port("wand_tip", self.steam_wand.tip)

    def checks(self):
        yield check("the OPV opens at 12 bar, over the 9 bar the pump holds at the group", self.opv.opens_at == 12 * bar)
        yield check("the pump's rating is over the OPV's setting", self.pump.max_pressure > self.opv.opens_at)

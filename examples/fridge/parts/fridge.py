"""A small refrigerator as one system: what it is made of, how its parts act on each other, what each must hold to, and
the days it must live through.

Its circuit, its heat and its thermostat are three analyses that know nothing of each other: they meet on the facets they
read and write (`aicad help analyses`). The sizes and the films' conductances are a first design's, chosen, not measured."""
from aicad import (Assembly, FlowPort, Phase, Sim, Thing, V, connect, degC, degF, given, hour, limit, m, minute, mm, psi)
from aicad.kits import thermal
from parts.bodies import BAY_HIGH, DEEP, WALL, Cabinet, Condenser, DoorPanel, Evaporator, HermeticCompressor, Shelf
from refrigeration import Capillary, Door, Plug, Thermostat


class Room(Thing):
    temperature = 21 * degC

    def build(self):
        self.air = FlowPort("heat")


class Fridge(Assembly):
    def build(self):
        self.cabinet = Cabinet()
        self.panel = DoorPanel().at(0 * mm, -27.5 * mm, 5 * mm)
        self.low_shelf = Shelf().at(0 * mm, 250 * mm, 400 * mm)
        self.high_shelf = Shelf().at(0 * mm, 250 * mm, 580 * mm)
        self.evaporator = Evaporator().at(0 * mm, (DEEP - WALL - 5) * mm, 330 * mm)
        self.condenser = Condenser().at(0 * mm, (DEEP + 12) * mm, (BAY_HIGH + 50) * mm)

        # what has no shape
        self.room = Room()
        self.food = thermal.HeatMass(holds=40_000.0)  # about 10 kg of it
        self.plug = Plug()
        self.capillary = Capillary()
        self.compressor = HermeticCompressor().at(120 * mm, (DEEP - 110) * mm, 0 * mm)
        self.thermostat = Thermostat(runs=self.compressor, feels=self.food, plug=self.plug)

        # the refrigerant, round and round
        connect(self.compressor.discharge, self.condenser.inlet)
        connect(self.condenser.outlet, self.capillary.inlet)
        connect(self.capillary.outlet, self.evaporator.inlet)
        connect(self.evaporator.outlet, self.compressor.suction)

        # the heat, in through the walls and out at the back
        self.walls = thermal.Insulation(area=2.4 * m * m, thickness=WALL * mm, conductivity=0.022, within=0.1)
        self.door = Door()
        self.inside_air = thermal.HeatPath(passes=5.0)
        self.back_air = thermal.HeatPath(passes=9.0)
        self.bay_air = thermal.HeatPath(passes=0.9)
        connect(self.room.air, self.walls.a, self.door.a, self.back_air.a, self.bay_air.a)
        connect(self.food.skin, self.walls.b, self.door.b, self.inside_air.a)
        connect(self.inside_air.b, self.evaporator.skin)
        connect(self.back_air.b, self.condenser.skin)
        connect(self.bay_air.b, self.compressor.shell)

        # what each must hold to, whatever happens
        limit(self.food, "temperature", at_most=45 * degF, during="cooling")
        limit(self.compressor, "temperature", at_most=166 * degF)
        limit(self.compressor.discharge, "refrigerant_pressure", at_most=200 * psi)

    def sims(self):
        def day(name: str, room):
            opened = given(self.door, openness=1.0)
            return Sim(name, given(self.room, temperature=room), given(self.plug, mains=230 * V), over=4 * hour,
                       start=given(self.food, temperature=4 * degC) + given(self.thermostat, running=0.0),
                       phases=[Phase("door open", opened, at=1 * hour, lasting=2 * minute),
                               Phase("door open again", opened, at=2 * hour, lasting=2 * minute)], doing="cooling")

        yield day("normal day", 24 * degC)
        yield day("hot day", 43 * degC)


__main_part__ = Fridge

"""Changes to the redesign's examples/fridge that must not pass (or must), one each. Copy this and run_odd.py into a copy of
that example: `parts/odd.py`, `run_odd.py`; then `python run_odd.py PowerCut`."""
import sys
from aicad import W, given, Sim, Phase, V, degC, hour, minute, limit, degF, psi, connect, m, mm
from aicad.kits import thermal
from parts.fridge import Fridge, Room
from refrigeration import Door, Thermostat, Capillary, Plug


class Short(Fridge):
    """One day, so a run is quick."""
    room_at = 24
    hours = 2

    def sims(self):
        yield Sim("day", given(self.room, temperature=self.room_at * degC), *self.world(), over=self.hours * hour, start=self.begins(), phases=self.phases(), doing="cooling")

    def world(self):
        return (given(self.plug, mains=230 * V),)

    def begins(self):
        return given(self.food, temperature=4 * degC) + given(self.thermostat, running=0.0)

    def phases(self):
        return ()


class PowerCut(Short):
    """Off for 90 minutes on a hot day: the food must pass 45F, by hand from 4C at 1.156 W/K and 40 kJ/K: 4 to 9.6C."""
    room_at = 43
    def phases(self): return [Phase("cut", given(self.plug, mains=0 * V), at=10 * minute, lasting=90 * minute)]


class BrownOut(Short):
    """189 V: never runs."""
    room_at = 43
    def world(self): return (given(self.plug, mains=189 * V),)


class NoPlug(Short):
    """Nobody says the plug is live."""
    room_at = 43
    def world(self): return ()


class HalfOpen(Short):
    """A door 3 times wide open is no door."""
    def phases(self): return [Phase("open", given(self.door, openness=3.0), at=10 * minute, lasting=2 * minute)]


class LessThanShut(Short):
    """A door less than shut: it cools the food."""
    room_at = 43
    def world(self): return (given(self.plug, mains=0 * V), given(self.door, openness=-0.11))


class SecondThermostat(Short):
    """Two thermostats on one compressor."""
    def build(self):
        super().build()
        self.other = Thermostat(runs=self.compressor, feels=self.food, plug=self.plug)
        self.other_plug = Plug()


class Inverted(Short):
    """On above 3, off below 5."""
    def build(self):
        super().build()
        self.thermostat.on_above, self.thermostat.off_below = 3 * degC, 5 * degC  # refused: frozen-part


class UnsureDoor(Short):
    """A seal known only to 90%, on a hot day with no power: the band must show."""
    room_at = 43
    def world(self): return (given(self.plug, mains=0 * V),)
    def build(self):
        super().build()
        object.__setattr__(self.door, "within", 0.9); object.__setattr__(self.door, "passes", 1.0)


class RoomAt31(Short): room_at, hours = 31, 4
class RoomAt28(Short): room_at, hours = 28, 4


class Reversed(Fridge):
    """The evaporator outside and the condenser on the food's side."""
    sims, world, begins, phases, room_at, hours = Short.sims, Short.world, Short.begins, Short.phases, 24, 2

    def build(self):
        import parts.fridge as f
        real = f.connect
        swap = {}

        def crossed(*ends):
            if any(e.owner is getattr(self, "evaporator", None) or e.owner is getattr(self, "condenser", None) for e in ends) \
                    and all(str(e).split(".")[-1] != "skin" for e in ends):
                other = {id(self.evaporator): self.condenser, id(self.condenser): self.evaporator}
                ends = tuple(getattr(other[id(e.owner)], e.name) if id(e.owner) in other else e for e in ends)
            return real(*ends)
        f.connect = crossed
        try:
            super().build()
        finally:
            f.connect = real


class ColdStart(Short):
    """The start leaves out the thermostat: what does it take for `running`?"""
    room_at = 24
    def begins(self): return given(self.food, temperature=4 * degC)


class WarmLoad(Short):
    """Food put in at 30 C: over 45F from the first moment, so the limit must fail at 0 s."""
    def begins(self): return given(self.food, temperature=30 * degC) + given(self.thermostat, running=0.0)


class DoorAtTheEnd(Short):
    """The door opens for the last two minutes, and at the switching moment too."""
    room_at = 43
    def phases(self): return [Phase("late", given(self.door, openness=1.0), at=118 * minute, lasting=2 * minute)]


class Lamp(Short):
    """A 60 W lamp left on inside with the power cut: 60 W into 40 kJ/K is +10.8 K in 2 h."""
    def world(self): return (given(self.plug, mains=0 * V),)
    def checks(self): yield thermal.source(self.food, 60 * W)

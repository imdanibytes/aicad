"""How warm the drone gets hovering on a 40°C day, the hottest its video unit is sold for.

The motors' and boards' heat comes from the drone's own circuit; the video unit's, the GPS's and the receiver's is what they
draw. Each arm stands in its propeller's wash, about 10m/s; the middle of the drone in the
slow air they draw past it. The canopy's three openings let 2m³/h through (assumed).

    uv run aicad analyse examples/drone/parts/hover.py
"""
from aicad import A, W
from aicad.kits import thermal
from model.drone import ARMS, Drone

DRAWN = thermal.convection(10, 5, 20)  # W/m²K: air drawn past the middle at 1m/s (assumed) gives a flat plate 110mm long 11
WASH = thermal.convection(60, 30, 90)  # W/m²K: 10m/s across a cylinder 28mm thick (Hilpert) gives about 70
WASHED = 600                           # m³/h of it past each arm


class Hovering(Drone):
    motor_leads = 3.4 * A  # hovering at two thirds throttle: the motor's own current is that much more than the battery's

    def build(self):
        super().build()
        self.allow("temperature-band", reason="each part's likely temperature is under its limit; only the least air assumed "
                   "takes one over it, by 15°C at most. To be measured on the first flight")

    def held_to(self):
        """Nothing of the circuit flat out: that lasts seconds."""

    def sims(self):
        return ()

    def checks(self):
        yield thermal.source(self.video, 9.9 * W)
        yield thermal.source(self.stack.esc, 3 * W)  # its switching (assumed); its resistance's is the circuit's
        yield thermal.source(self.gps, 1 * W)
        yield thermal.source(self.receiver, 0.5 * W)
        yield thermal.network(ambient=40, convection=DRAWN, enclosure=(
            thermal.enclosure(self.stack, walls=(self.canopy,), flow=2, name="canopy"),
            *(thermal.enclosure(getattr(self, n), walls=(), flow=WASHED, convection=WASH, name=f"{n} wash") for n in ARMS)))
        for name in ARMS:
            yield thermal.temps_ok(getattr(self, name).motor, below=80)
        yield thermal.temps_ok(self.stack.esc, below=100)
        yield thermal.temps_ok(self.stack.fc, below=85)  # the grade of small electronics; its maker says none (assumed)
        yield thermal.temps_ok(self.receiver, below=85)  # the same
        yield thermal.temps_ok(self.video, below=80)
        yield thermal.temps_ok(self.battery, below=60)


__main_part__ = Hovering

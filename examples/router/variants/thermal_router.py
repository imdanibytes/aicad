"""The analysis layer's P3 example (spec `2026-11-15-aicad-analysis-layer-design.md` §4): the router as built, with the
heats aicad has no loss figure for stated, a thermal network of its parts in still 30°C room air, and the driver
bay's parts held under their limits.

    aicad analyse variants/thermal_router.py --facet heat,temperature

What the circuits give on their own (`aicad analyse parts/router.py --facet heat`): each cable's I²R and the two
supplies' losses from their catalogue efficiency (the LRS-350-48's 0.89 at its 270W out: 33W). What they cannot
give, stated here (each assumed, none from a datasheet this session could open):
- each DM556T driver: 4W at 2.8A (a two-phase chopper's bridge and sense losses; assumed);
- each NEMA 23 motor: both phases at the driver's 2.8A through its 0.9Ω windings, 2 x I²R (its catalogue resistance:
  derived; iron losses left out);
- the spindle: 15W in its body (assumed: its own fan carries the rest of its losses out), the governor 2% of it, the contactor's coil 2W,
  the controller board 1W, the PWM converter 0.5W, the bay fan its 2.4W;
- the 24V supply's loss, 1.6W: the circuits give none, as the board on its output states no draw.

Its own checks are the thermal ones alone (the router's are `parts/router.py`'s); it lives outside parts/, as the weak
router does."""
from aicad import *
from aicad import thermal
from parts.router import Router

DRIVER_W = 4.0  # W per DM556T at 2.8A (assumed)


def winding_heat(motor, amps: float = 2.8) -> float:
    """Both phases' I²R at `amps`, W: 2 x I² x its catalogue phase resistance (derived)."""
    return 2 * amps * amps * motor.spec.torque.resistance


class ThermalRouter(Router):
    def checks(self):
        for drv in (self.drv_x, self.drv_y, self.drv_z):
            yield thermal.source(drv, DRIVER_W * W)
        for motor in (self.x.motor, self.y.motor, self.x.z.motor):
            yield thermal.source(motor, winding_heat(motor) * W)
        yield thermal.source(self.x.z.spindle, 15 * W)  # 3% of its 500W in its body: its own fan blows the rest out
        yield thermal.source(self.governor, 10 * W)
        yield thermal.source(self.mains.k, 2 * W)
        yield thermal.source(self.board, 1 * W)
        # the LRS-50-24's loss: its output's watts are not known (the board states no draw), so (1 - 0.88)/0.88 x
        # about 12W out (the board's 7W, the converter's and the fan's 2.4W; assumed)
        yield thermal.source(self.psu24, 1.6 * W)
        yield thermal.source(self.converter, 0.5 * W)
        yield thermal.source(self.fan, 2.4 * W)
        yield thermal.source(self.mains.start, 0 * W)  # a pushbutton's contacts: none worth counting
        yield thermal.source(self.mains.stop, 0 * W)
        yield thermal.source(self.board_feed, 0 * W)  # its current is not known (the board states no draw): its I²R is mW
        yield thermal.network(ambient=30)
        yield thermal.temps_ok(self.drv_x, below=70)  # the DM556T's case limit (assumed: its 0 to 50°C ambient + 20K)
        yield thermal.temps_ok(self.psu, below=70)
        yield thermal.temps_ok(self.board, below=60)


__main_part__ = ThermalRouter

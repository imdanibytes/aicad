"""The analysis layer's P3 example (spec `2026-11-15-aicad-analysis-layer-design.md` §4): the router as built, with the
heats aicad has no loss figure for stated, a thermal network of its parts in still 30°C room air, and the driver
bay's parts held under their limits.

    aicad analyse variants/thermal_router.py --facet heat,temperature

What the circuits give on their own (`aicad analyse parts/router.py --facet heat`): each cable's I²R, the two
supplies' losses from their catalogue efficiency (the LRS-350-48's 0.89 at its 270W out: 33W), and since heat round
two each device's loss figure by what it is (`aicad.kits.electrics_facets.loss_data`): each NEMA 23's windings, 2 x
I²R at its 2.8A through its 0.9Ω (derived); each DM556T's bridges and logic (assumed: 3.6W at 2.8A and 48V); the
governor's (1 - 0.9)/0.9 of its 500W out (assumed); the spindle's body, 5% of its losses (assumed: its own fan blows
the rest out); the contactor's coil and poles; the bay fan's 2.4W (`BayFan.heat_share`). What they still cannot give,
stated here (each assumed, none from a datasheet this session could open):
- the controller board 1W, the PWM converter 0.5W (neither states a draw);
- the 24V supply's loss, 1.6W: the circuits give none, as the board on its output states no draw.

Its own checks are the thermal ones alone (the router's are `parts/router.py`'s); it lives outside parts/, as the weak
router does."""
from aicad import *
from aicad.kits import thermal
from parts.router import Router

class ThermalRouter(Router):
    def checks(self):
        yield thermal.source(self.board, 1 * W)
        # the LRS-50-24's loss: its output's watts are not known (the board states no draw), so (1 - 0.88)/0.88 x
        # about 12W out (the board's 7W, the converter's and the fan's 2.4W; assumed)
        yield thermal.source(self.psu24, 1.6 * W)
        yield thermal.source(self.converter, 0.5 * W)
        yield thermal.source(self.board_feed, 0 * W)  # its current is not known (the board states no draw): its I²R is mW
        yield thermal.network(ambient=30)
        yield thermal.temps_ok(self.drv_x, below=70)  # the DM556T's case limit (assumed: its 0 to 50°C ambient + 20K)
        yield thermal.temps_ok(self.psu, below=70)
        yield thermal.temps_ok(self.board, below=60)


__main_part__ = ThermalRouter

"""The radar head warmed: its tracker's T/R modules (assumed 40W, spread behind its board) in a 35°C enclosure, the
board's temperature from a thermal network of the head's parts, and the patches' resonance read from it. The rf
kit reads `temperature` by facet name: the thermal kit's network is composed in by the core, and neither kit
imports the other.

    aicad analyse variants/warm_radar.py --facet temperature,f_res

It lives outside parts/, as the router's thermal variant does."""
from parts.radar import Radar

from aicad import W, thermal
from aicad.kits import rf


class WarmRadar(Radar):
    def checks(self):
        yield thermal.source(self.tracker.board, 40 * W)  # its T/R modules, behind the board (assumed)
        yield thermal.network(ambient=35)
        yield rf.patch(self.tracker)
        yield rf.detune_ok(self.tracker, within=10 * rf.MHz)


__main_part__ = WarmRadar

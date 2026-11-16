"""The radar head warmed and grown: the analysis layer's composition test (spec §4.1). Its tracker's T/R modules
(assumed 40W behind its board) in a 35°C enclosure give the board's temperature (the thermal kit's network); the
growth kit grows every part freely from the tracker's board, held at its middle, so each patch's feed port moves
(`shift[port]`) and the board strains (`strain[part]`); the rf kit reads both by facet name alone:

- `rf.pattern(..., deform=True)`: each element where it moved to, driven as designed. A uniform expansion ε of the
  board moves the 20° beam to asin(sin 20° / (1 + ε)): about −ε·tan 20°, thousandths of a degree here;
- `rf.patch(..., strain=True)`: the patches' resonance at the board's temperature (its TCεr) and strain (f₀/(1+ε),
  banded down to Yi 2011's measured share).

No kit imports another: the core composes network -> growth -> rf by the facets they read.

    aicad analyse variants/hot_radar.py --facet pointing,f_res"""
from parts.radar import Radar

from aicad import W, deg, thermal
from aicad.kits import growth, rf


class HotRadar(Radar):
    def checks(self):
        yield thermal.source(self.tracker.board, 40 * W)  # its T/R modules, behind the board (assumed)
        yield thermal.network(ambient=35)
        yield growth.free(anchor=self.tracker.board)
        yield rf.pattern(self.tracker, steer=(20 * deg, 0 * deg), deform=True)
        yield rf.beam_ok(self.tracker, pointing=0.5 * deg, gain=30, sidelobes=-25)
        yield rf.patch(self.tracker, strain=True)
        yield rf.detune_ok(self.tracker, within=10 * rf.MHz)


__main_part__ = HotRadar

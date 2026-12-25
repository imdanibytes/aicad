"""The probe's plotter (G2b after-probe, `parts/plotter.py`, with E1's `strut` flag) under the checks E1's tests read:
holds on the X belt loop, and belt_ok's frame rule, as built and strutted."""
from aicad.kits.structure import holds_ok
from aicad.kits import mech
from parts.plotter import Plotter


class HoldsX(Plotter):
    """holds on the X belt loop as the probe built it: the motor tower, the base's three tiles, the idler mount."""

    def checks(self):
        yield holds_ok(self.xbridge, self.arm_l, self.tile_c, self.arm_r, self.xmount, loads=self.xbelt)


class HoldsStrut(HoldsX):
    """The same loop with the X rods bearing on both towers (the rods on the path too)."""

    strut = True

    def checks(self):
        yield holds_ok(self.xbridge, self.arm_l, self.tile_c, self.arm_r, self.xmount, self.xrods, loads=self.xbelt)


class BeltX(Plotter):
    """belt_ok on the X belt, with its frame rule."""

    def checks(self):
        yield from mech.belt_ok(self.xbelt, slide=self.xslide())


class BeltStrut(BeltX):
    strut = True


__main_part__ = HoldsX

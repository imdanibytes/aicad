"""The brew group: the E61-style body, its gasket, the dispersion block and shower screen stacked in the bore, and the
lever on top. Parts are placed in the machine's axes, the brew axis at (GROUP_X, GROUP_Y)."""
from aicad import Assembly, mm

from model.dims import GROUP_X, GROUP_Y, GROUP_Z
from model.group.dims import BOSS_H, GASKET_T, LEVER_ARM_D, SCREEN_T
from model.group.lever import Lever
from model.group.dispersion_block import DispersionBlock
from model.group.gasket import Gasket
from model.group.group_body import GroupBody
from model.group.shower_screen import ShowerScreen


class Group(Assembly):
    def build(self):
        at = (GROUP_X * mm, GROUP_Y * mm)
        self.group_body = GroupBody().at(*at, GROUP_Z * mm)
        self.gasket = Gasket().at(*at, GROUP_Z * mm)
        self.shower_screen = ShowerScreen().at(*at, (GROUP_Z + GASKET_T) * mm)
        self.dispersion_block = DispersionBlock().at(*at, (GROUP_Z + GASKET_T + SCREEN_T) * mm)
        self.lever = Lever().at(*at, (GROUP_Z + BOSS_H + LEVER_ARM_D / 2) * mm, axis="+x")
        self.port("brew", self.group_body.brew)

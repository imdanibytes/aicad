"""Dial test pose: all three axes mid-travel, 30N push at the collet vs at the tip."""
from aicad import *
from aicad.kits import mech
from parts.router import Router as Base, N, mm


class Mid(Base):
    def checks(self):
        x, y, z = self.x.travel, self.y.travel, self.x.ztravel
        at = [(x.to(0 * mm), y.to(0 * mm), z.to(0 * mm))]
        yield mech.tip_ok(self.x.cutter.nut, self.y.spoil, load=30 * N, k=0.01 * N / (mm * 1e-3), at=at, name="tip_ok collet")
        yield mech.tip_ok(self.x.cutter.tip, self.y.spoil, load=30 * N, k=0.01 * N / (mm * 1e-3), at=at, name="tip_ok tip")

__main_part__ = Mid

"""The boiler's safety valve: a brass spring-loaded valve screwed into the shell's top, set to lift at 2.0 bar. Drawn
with its seat on the shell's outside at z 0, up."""
from aicad import Cylinder, Part, Pressure, bar, mm

from model.hydraulics.boiler.dims import SAFETY_PORT_D


class SafetyValve(Part):
    process = "none"      # bought
    material = "brass"
    lifts_at: Pressure = 2.0 * bar     # the brief: 2.0 bar

    def build(self):
        self.spigot = Cylinder(SAFETY_PORT_D / 2 * mm, 8 * mm).at(0 * mm, 0 * mm, -8 * mm)
        self.body = Cylinder(10 * mm, 18 * mm)
        self.cap = Cylinder(6 * mm, 8 * mm).at(0 * mm, 0 * mm, 18 * mm)

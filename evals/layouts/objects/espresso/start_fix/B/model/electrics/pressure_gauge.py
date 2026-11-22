"""The pressure gauge: a 50mm dial in the front fascia, bourdon tube behind it; it reads the pump's pressure at the
group. Drawn with its origin on the panel's face, +z out of the panel."""
from aicad import Cylinder, Part, mm

from model.electrics.dims import GAUGE_NECK, PANEL_T


class PressureGauge(Part):
    process = "none"      # bought
    material = "brass"

    def build(self):
        self.bezel = Cylinder(28 * mm, 4 * mm)
        self.neck = Cylinder(GAUGE_NECK / 2 * mm, PANEL_T * mm).at(0 * mm, 0 * mm, -PANEL_T * mm)
        self.case = Cylinder(GAUGE_NECK / 2 * mm, 28 * mm).at(0 * mm, 0 * mm, -(PANEL_T + 28) * mm)

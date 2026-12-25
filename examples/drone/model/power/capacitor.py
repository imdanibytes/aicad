"""The capacitor across the motor controllers' battery pads: it comes with the board."""
from aicad import Cylinder, Part, g, mm
from aicad.kits import circuit


class Capacitor(Part):
    """1000µF, 35V, tied down between the plates behind the video unit, its two wires to the battery's pads (not drawn)."""

    process, material = "none", "aluminium_6061"
    weighs = 6 * g
    designation = "capacitor, 1000µF 35V low-ESR, with the motor controllers"
    source = "Holybro's sheet for the Tekko32 F4 names it; 12.5 x 20mm and 6g are its usual size (assumed)"

    def build(self):
        self.can = Cylinder(6.25 * mm, 20 * mm)
        self.store = circuit.Capacitor(farads=0.001, ohms=0.02)

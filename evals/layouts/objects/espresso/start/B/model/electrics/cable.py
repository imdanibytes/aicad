"""A wire of the machine: one 1mm² (live) or 2.5mm² green-yellow (earth) PVC core between two ports. The same part at
every run of the wiring."""
from aicad.parts import Cable as _Cable

LIVE = "H07V_K_1"
EARTH = "H07V_K_25_GNYE"


class Cable(_Cable):
    def __init__(self, ends, *, earth=False, **kw):
        super().__init__(EARTH if earth else LIVE, ends=ends, **kw)

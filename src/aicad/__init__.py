"""aicad: AI-native parametric CAD. `from aicad import *` gives the DSL."""
from aicad.core.features import Box, Cylinder, Fillet, Holes, Shell
from aicad.core.part import Part, mate
from aicad.core.units import Angle, Length, cm, deg, inch, mm
from aicad.kernel.evaluate import Built, evaluate

__all__ = [
    "Angle", "Box", "Built", "Cylinder", "Fillet", "Holes", "Length", "Part", "Shell",
    "cm", "deg", "evaluate", "inch", "mate", "mm",
]

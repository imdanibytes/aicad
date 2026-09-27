"""aicad: AI-native parametric CAD. `from aicad import *` gives the DSL."""
from aicad.catalog import (
    BEARING_608,
    M3,
    M3_HEATSET,
    M4,
    M4_HEATSET,
    M5,
    Bearing,
    Bolt,
    Insert,
    clearance,
    fit,
    insert_hole,
    lookup,
)
from aicad.core.features import Box, Cylinder, Fillet, Holes, Shell
from aicad.core.part import Part, mate
from aicad.core.units import Angle, Length, cm, deg, inch, mm
from aicad.kernel.evaluate import Built, evaluate

__all__ = [
    "Angle", "BEARING_608", "Bearing", "Bolt", "Box", "Built", "Cylinder", "Fillet",
    "Holes", "Insert", "Length", "M3", "M3_HEATSET", "M4", "M4_HEATSET", "M5", "Part", "Shell",
    "cm", "clearance", "deg", "evaluate", "fit", "inch", "insert_hole", "lookup", "mate", "mm",
]

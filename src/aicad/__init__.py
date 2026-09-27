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
from aicad._build import BuildResult, build
from aicad.checks import CheckResult, check, fits, max_overhang, min_wall, no_interference
from aicad.core.features import Box, Cylinder, Fillet, Holes, Shell
from aicad.core.part import Part, mate
from aicad.core.units import Angle, Length, cm, deg, inch, mm
from aicad.diagnostics import Diagnostic, format_result
from aicad.kernel.evaluate import Built, evaluate

__all__ = [
    "Angle", "BEARING_608", "Bearing", "Bolt", "Box", "BuildResult", "Built", "CheckResult", "Cylinder",
    "Diagnostic", "Fillet", "Holes", "Insert", "Length", "M3", "M3_HEATSET", "M4", "M4_HEATSET", "M5", "Part",
    "Shell", "build", "check", "clearance", "cm", "deg", "evaluate", "fit", "fits", "format_result", "inch",
    "insert_hole", "lookup", "mate", "max_overhang", "min_wall", "mm", "no_interference",
]

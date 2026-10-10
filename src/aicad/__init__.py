"""aicad: AI-native parametric CAD. `from aicad import *` gives the DSL.

Names are imported lazily (PEP 562), so `import aicad` and the pure layers
(`import aicad.core.part`) never load the kernel or OpenCascade; the first
use of `aicad.build`, `aicad.evaluate` or `aicad.Built` does."""
import sys
from importlib import import_module
from types import ModuleType

# name -> module it comes from
_LAZY = {
    **dict.fromkeys(
        ("BEARING_608", "D_SHAFT_6", "JACK_712A", "M3_FLAT", "M4_FLAT", "M5_FLAT", "M6_FLAT", "PANEL_M8", "PANEL_M12",
         "SHAFT_1_4", "PanelPart", "Shaft", "KEYSTONE_204", "KEYSTONE_209", "KEYSTONE_228", "KEYSTONE_238", "KEYSTONE_290",
         "KEYSTONE_291", "KEYSTONE_5240", "KEYSTONE_5241", "KEYSTONE_5250", "KEYSTONE_5251", "M2", "M2_5", "M2_5_HEATSET", "M2_HEATSET", "M3", "M3_HEATSET", "M4", "M4_HEATSET", "M5", "M6", "UNC1_4_20", "UNC3_8_16", "UNC6_32", "USB_C", "WOOD_6", "WOOD_6_PAN", "WOOD_8",
         "WOOD_8_PAN", "WOOD_10", "WOOD_10_PAN", "WOOD_12", "WOOD_12_PAN", "Bearing", "Bolt", "Connector",
         "Contact", "Insert", "WoodScrew",
         "clearance", "fit", "insert_hole", "lookup"),
        "aicad.catalog",
    ),
    **dict.fromkeys(("BuildResult", "build"), "aicad._build"),
    **dict.fromkeys(
        ("CheckResult", "Moved", "Shift", "check", "fits", "gap", "max_overhang", "min_wall", "no_interference",
         "screw_fits"),
        "aicad.checks",
    ),
    **dict.fromkeys(("Box", "Chamfer", "Cylinder", "Fillet", "Holes", "Shell"), "aicad.core.features"),
    **dict.fromkeys(("Datum",), "aicad.core.datums"),
    **dict.fromkeys(("Cut", "Tool", "meeting"), "aicad.core.boolean"),
    **dict.fromkeys(("Draft", "Extrude", "HelicalSweep", "Loft", "Revolve", "Split"), "aicad.core.features"),
    **dict.fromkeys(("Sketch",), "aicad.core.sketch"),
    **dict.fromkeys(("Thread",), "aicad.thread.feature"),
    **dict.fromkeys(("threads_mate",), "aicad.thread.mate"),
    **dict.fromkeys(("reach", "ball_key", "hex_key", "screwdriver", "thumb_screw"), "aicad.reach"),
    **dict.fromkeys(("Stack",), "aicad.core.stack"),
    **dict.fromkeys(("xyz",), "aicad.core.xyz"),
    **dict.fromkeys(("Pose", "grid", "polar"), "aicad.core.pattern"),
    **dict.fromkeys(("Assembly", "Part", "joint", "mate"), "aicad.core.part"),
    **dict.fromkeys(("Angle", "Length", "cm", "deg", "hypot", "inch", "mm", "mm2", "mm3", "sqrt"), "aicad.core.units"),
    **dict.fromkeys(("Diagnostic", "format_result"), "aicad.diagnostics"),
    **dict.fromkeys(("Built", "evaluate"), "aicad.kernel.evaluate"),
    **dict.fromkeys(("build_file", "find_root", "load_part_class", "read_project_file"), "aicad.project"),
}

__all__ = [
    "Angle", "Assembly", "BEARING_608", "Bearing", "Bolt", "Box", "BuildResult", "Built", "Chamfer", "CheckResult", "Connector", "Contact", "Cut", "Cylinder",
    "D_SHAFT_6", "Datum", "Diagnostic", "Draft", "Extrude", "Fillet", "HelicalSweep", "Holes", "Insert", "JACK_712A", "KEYSTONE_204", "KEYSTONE_209", "KEYSTONE_228", "KEYSTONE_238",
    "KEYSTONE_290", "KEYSTONE_291", "KEYSTONE_5240", "KEYSTONE_5241", "KEYSTONE_5250", "KEYSTONE_5251", "Length", "Loft", "M2", "M2_5", "M2_5_HEATSET", "M2_HEATSET", "M3", "M3_FLAT", "M3_HEATSET", "M4", "M4_FLAT", "M4_HEATSET", "M5", "M5_FLAT", "M6", "M6_FLAT", "Moved", "PANEL_M8", "PANEL_M12", "Part",
    "PanelPart", "Pose", "Revolve", "SHAFT_1_4", "Shaft", "Shell", "Shift", "Sketch", "Split", "Stack", "Thread", "Tool", "UNC1_4_20", "UNC3_8_16", "UNC6_32", "USB_C", "WOOD_10", "WOOD_10_PAN", "WOOD_12", "WOOD_12_PAN", "WOOD_6", "WOOD_6_PAN",
    "WOOD_8", "WOOD_8_PAN", "WoodScrew", "ball_key", "build", "check", "clearance", "cards", "cm", "deg", "evaluate", "fit", "fits", "format_result", "gap", "grid", "hex_key", "hole", "hypot", "inch",
    "insert_hole", "joint", "lookup", "mate", "max_overhang", "meeting", "min_wall", "mm", "mm2", "mm3", "no_interference", "polar", "reach", "read_project_file", "screw_fits", "screwdriver", "sqrt", "thread", "threads_mate", "thumb_screw", "xyz",
]


def __getattr__(name: str):
    if name in ("cards", "hole", "thread"):  # the subpackages themselves: `aicad.cards.vesa`, `aicad.hole.clearance`
        value = globals()[name] = import_module(f"aicad.{name}")
        return value
    module = _LAZY.get(name)
    if module is None:
        from aicad.errors import UnknownRoleError  # also an AttributeError, so hasattr() works

        raise UnknownRoleError(f"module 'aicad' has no attribute '{name}'")
    value = getattr(import_module(module), name)
    globals()[name] = value  # later lookups skip this hook
    return value


class _Package(ModuleType):
    """`aicad` itself. Importing a submodule sets the package's attribute of that name to it, after the module
    runs, so `import aicad.reach` (the kernel does) would hide the `reach()` it exports and `from aicad import reach`
    would answer the module. An exported name keeps its own value: the submodule's attribute of that name."""

    def __setattr__(self, name: str, value) -> None:
        if (_LAZY.get(name) == f"aicad.{name}" and getattr(value, "__name__", None) == f"aicad.{name}"
                and hasattr(value, name)):
            value = getattr(value, name)
        super().__setattr__(name, value)


sys.modules[__name__].__class__ = _Package


def __dir__() -> list[str]:
    return sorted(set(globals()) | set(_LAZY) | {"cards", "hole", "thread"})  # the subpackages, imported on first use

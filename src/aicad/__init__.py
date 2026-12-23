"""aicad: AI-native parametric CAD. `from aicad import *` gives the DSL.

Names are imported lazily (PEP 562), so `import aicad` and the pure layers
(`import aicad.core.part`) never load the kernel or OpenCascade; the first
use of `aicad.build`, `aicad.evaluate` or `aicad.Built` does."""
from importlib import import_module

import aicad.kit  # noqa: F401 - the registry, so that a name the core lacks is asked of the installed kits


# name -> module it comes from
_LAZY = {
    **dict.fromkeys(
        ("BEARING_608", "D_SHAFT_6", "JACK_712A", "M3_FLAT", "M4_FLAT", "M5_FLAT", "M6_FLAT", "PANEL_M8", "PANEL_M12",
         "SHAFT_1_4", "PanelPart", "Shaft", "KEYSTONE_204", "KEYSTONE_209", "KEYSTONE_228", "KEYSTONE_238", "KEYSTONE_290",
         "KEYSTONE_291", "KEYSTONE_5240", "KEYSTONE_5241", "KEYSTONE_5250", "KEYSTONE_5251", "M2", "M2_5", "M2_5_HEATSET", "M2_HEATSET", "M3", "M3_HEATSET", "M4", "M4_HEATSET", "M5", "M6", "M8", "M10", "M12", "UNC1_4_20", "UNC3_8_16", "UNC6_32", "USB_C", "WOOD_6", "WOOD_6_PAN", "WOOD_8",
         "WOOD_8_PAN", "WOOD_10", "WOOD_10_PAN", "WOOD_12", "WOOD_12_PAN", "Bearing", "Bolt", "Connector",
         "Contact", "Insert", "WoodScrew",
         "clearance", "fit", "insert_hole"),
        "aicad.catalog",
    ),
    "lookup": "aicad.library.catalogue_search",  # every catalogue searched, the bought-in parts' too
    **dict.fromkeys(("BuildResult", "build"), "aicad._build"),
    **dict.fromkeys(
        ("CheckResult", "apart", "centre_of_mass", "check", "fits", "gap", "mass", "max_overhang", "measure", "min_wall",
         "no_interference", "rest_points", "smooth"),
        "aicad.checks",
    ),
    **dict.fromkeys(("Moved", "Shift"), "aicad.core.motions"),
    "screw_fits": "aicad.hole.screw_fits",
    **dict.fromkeys(("Box", "Chamfer", "Cylinder", "Fillet", "Holes", "Shell"), "aicad.core.features"),
    **dict.fromkeys(("Datum",), "aicad.core.datums"),
    **dict.fromkeys(("Choice", "Count", "Flag"), "aicad.core.options"),
    "Constrained": "aicad.core.constrain",
    "build_variants": "aicad.variants", "variant": "aicad.core.part_sizes",
    **dict.fromkeys(("Combine", "Knit", "Offset", "Surface", "Thicken", "Trim"), "aicad.core.multibody"),
    **dict.fromkeys(("Tolerance",), "aicad.core.iso286"),  # tolerance values: a size's limit deviations
    **dict.fromkeys(("Cut", "Tool", "meeting"), "aicad.core.boolean"),
    **dict.fromkeys(("Draft", "Extrude", "HelicalSweep", "Loft", "Revolve", "Split", "Sweep", "Wrap"),
                   "aicad.core.features"),
    **dict.fromkeys(("Spine",), "aicad.core.spine"),  # path sweeps: a sweep's 3D path
    **dict.fromkeys(("Skin",), "aicad.core.freeform"),  # organic shapes: a skin through rings, formulas, blobs
    **dict.fromkeys(("Grow",), "aicad.core.grow"),  # grown bodies: a body laid out from its loads, drawn in a form
    **dict.fromkeys(("StepFile",), "aicad.step_file"),
    **dict.fromkeys(("Sketch",), "aicad.core.sketch"),
    **dict.fromkeys(("Thread",), "aicad.thread.feature"),
    **dict.fromkeys(("threads_mate",), "aicad.thread.mate"),
    **dict.fromkeys(("any_of", "reach", "ball_key", "hex_key", "screwdriver", "socket_wrench", "thumb_screw"), "aicad.access"),
    **dict.fromkeys(("Stack",), "aicad.core.stack"),
    **dict.fromkeys(("xyz",), "aicad.core.xyz"),
    **dict.fromkeys(("Pose", "grid", "pitched", "polar"), "aicad.core.pattern"),
    **dict.fromkeys(("Layup",), "aicad.core.layup"),  # the tire example: layered sections
    **dict.fromkeys(("WrenchFlats", "spanner", "spanner_fits"), "aicad.core.flats"),  # wrench flats (hardware §4)
    **dict.fromkeys(("Assembly", "Part"), "aicad.core.part"),
    **dict.fromkeys(("attach", "drill", "joint", "mate", "relate", "rests"), "aicad.core.part_joints"),
    **dict.fromkeys(("FlowPort", "connect"), "aicad.core.connect"),
    "Thing": "aicad.core.thing",
    **dict.fromkeys(("Sim", "Phase", "given", "limit"), "aicad.core.situation"),
    **dict.fromkeys(("Relation",), "aicad.core.relations"),  # W1: relations as data
    **dict.fromkeys(("A", "Angle", "Force", "Hz", "Length", "MPa", "N", "Pressure", "SignedLength", "Torque", "bar", "cm", "deg", "degC", "degF", "g", "hour", "hypot", "inch", "kN", "kPa", "kg", "m", "minute", "mm", "mm2", "mm3", "psi", "rpm", "s", "sqrt", "um", "V", "W"), "aicad.core.units"),
    **dict.fromkeys(("Power",), "aicad.core.power"),  # W3
    **dict.fromkeys(("Pin",), "aicad.core.pins"),  # W5: a port's terminals
    **dict.fromkeys(("probe",), "aicad.sim"),  # simulation mode: a part's probes()
    **dict.fromkeys(("Diagnostic", "format_result"), "aicad.diagnostics"),
    **dict.fromkeys(("Built", "evaluate"), "aicad.kernel.evaluate"),
    **dict.fromkeys(("build_file", "find_root", "load_part_class", "read_project_file"), "aicad.project"),
    **dict.fromkeys(("Load", "Support", "feet_ok", "holds_ok"), "aicad.structure"),
    **dict.fromkeys(("cables_ok",), "aicad.cables.ok"),  # W1
    **dict.fromkeys(("electrics_ok", "estop_ok"), "aicad.electrics.electrics_ok"),  # W3, W4
    **dict.fromkeys(("wiring_ok",), "aicad.electrics.wiring_ok"),  # W5: wiring to the pin
    **dict.fromkeys(("controller_ok",), "aicad.kits.cnc.controller"),  # the controller's settings
    **dict.fromkeys(("grip_ok", "grips_ok"), "aicad.parts.fasteners"),  # hardware spec §2: a fastener's grip
    **dict.fromkeys(("buy", "build_order", "step_note"), "aicad.fab.declare"),  # F1: the fab pack
    **dict.fromkeys(("Auto", "Detail", "Dim", "Note", "Section"), "aicad.drawing.decl"),  # M9b: a part's drawing()
}

__all__ = [
    "A", "Angle", "Assembly", "Auto", "BEARING_608", "Bearing", "Bolt", "Box", "BuildResult", "Built", "Chamfer", "CheckResult", "Choice", "Constrained", "build_variants", "variant", "Count", "Flag", "Combine", "Knit", "Offset", "Surface", "Thicken", "Trim", "Connector", "Contact", "Cut", "Cylinder",
    "D_SHAFT_6", "Datum", "Detail", "Diagnostic", "Dim", "Draft", "Extrude", "Fillet", "Force", "Grow", "HelicalSweep", "Holes", "Hz", "Insert", "JACK_712A", "KEYSTONE_204", "KEYSTONE_209", "KEYSTONE_228", "KEYSTONE_238",
    "KEYSTONE_290", "KEYSTONE_291", "KEYSTONE_5240", "KEYSTONE_5241", "KEYSTONE_5250", "KEYSTONE_5251", "Length", "Layup", "Load", "Loft", "MPa", "M2", "M2_5", "M2_5_HEATSET", "M2_HEATSET", "M3", "M3_FLAT", "M3_HEATSET", "M4", "M4_FLAT", "M4_HEATSET", "M5", "M5_FLAT", "M6", "M6_FLAT", "M8", "M10", "M12", "Moved", "N", "Note", "PANEL_M8", "PANEL_M12", "Part",
    "PanelPart", "Pin", "Pose", "Power", "Pressure", "Relation", "Revolve", "SHAFT_1_4", "Section", "Shaft", "Shell", "Shift", "SignedLength", "Sketch", "Skin", "Spine", "Split", "Stack", "StepFile", "Support", "Sweep", "Thread", "Tolerance", "Tool", "Torque", "UNC1_4_20", "UNC3_8_16", "UNC6_32", "USB_C", "WOOD_10", "WOOD_10_PAN", "WOOD_12", "WOOD_12_PAN", "WOOD_6", "WOOD_6_PAN", "Wrap",
    "WOOD_8", "WOOD_8_PAN", "WoodScrew", "any_of", "apart", "attach", "ball_key", "bar", "build", "build_order", "buy", "cables_ok", "centre_of_mass", "check", "clearance", "controller_ok", "electrics_ok", "estop_ok", "wiring_ok", "cards", "cm", "deg", "drill", "evaluate", "feet_ok", "fit", "fits", "format_result", "g", "gap", "grid", "grip_ok", "grips_ok", "hex_key", "holds_ok", "hole", "hypot", "inch",
    "insert_hole", "joint", "kN", "kPa", "kg", "lookup", "m", "mass", "mate", "max_overhang", "measure", "meeting", "min_wall", "mm", "mm2", "mm3", "no_interference", "pitched", "polar", "probe", "psi", "reach", "read_project_file", "relate", "rest_points", "rests", "rpm", "s", "screw_fits", "smooth", "W", "screwdriver", "socket_wrench", "sim", "sqrt", "step_note", "thread", "threads_mate", "thumb_screw", "um", "V", "xyz",
    "WrenchFlats", "spanner", "spanner_fits",  # wrench flats (hardware §4)
    "FlowPort", "Phase", "Sim", "Thing", "connect", "degC", "degF", "given", "hour", "limit", "minute",
]
_SUBPACKAGES = ("cards", "hole", "sim", "thread")  # imported on first use: `aicad.cards.vesa`


def __getattr__(name: str):
    if name in _SUBPACKAGES:  # the subpackages themselves: `aicad.cards.vesa`, `aicad.hole.clearance`
        value = globals()[name] = import_module(f"aicad.{name}")
        return value
    module = _LAZY.get(name)
    if module is None:
        raise AttributeError(f"module 'aicad' has no attribute '{name}'")  # builtin-ok: a module __getattr__ raises it
    value = getattr(import_module(module), name)
    globals()[name] = value  # later lookups skip this hook
    return value


def __dir__() -> list[str]:
    return sorted(set(globals()) | set(_LAZY) | set(_SUBPACKAGES))  # the subpackages, imported on first use

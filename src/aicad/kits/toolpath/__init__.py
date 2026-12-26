"""The toolpath kit, `from aicad.kits import toolpath`: G-code for a part's route (`aicad.kits.making`), written by FreeCAD's
CAM and then cut in simulation, from the file itself, against the part the design asks for.

    def checks(self):
        made = ROUTE(self)
        yield from making.route_ok(self, made)
        yield from toolpath.gcode_ok(self, made, machine=toolpath.machine("linuxcnc", speeds=..., travel=...), cuts=(
            toolpath.cut(ROUGH, speed=10000*rpm, feed=1200*mm/minute, down=4*mm, over=2*mm, flutes=3), ...))

`aicad export --format gcode` writes the files, and so does the fab pack, only where every check of them passes.

Pure Python: the kernel side is `aicad.kits.toolpath.kernel`."""
from aicad.analysis.kits import Code
from aicad.kit import Kit, register
from aicad.kits.toolpath.cutting_plan import Mill3, ToolCut, cut, machine
from aicad.kits.toolpath.freecad_ask import FREECAD
from aicad.kits.toolpath.gcode_ok import GcodeClear, GcodeForce, GcodeMakes, gcode_ok

__all__ = ["GcodeClear", "GcodeForce", "GcodeMakes", "KIT", "Mill3", "ToolCut", "cut", "gcode_ok", "machine"]

KIT = register(Kit(
    name="toolpath", module=__name__, requires=("cnc", "making"),
    summary="G-code for a part's route: written by FreeCAD's CAM, read back and cut in simulation against the part, its "
            "holder and its clamps",
    codes=(Code("gcode-off", "toolpath.gcode_ok: the G-code leaves metal on the part or cuts into it"),
           Code("gcode-unsafe", "toolpath.gcode_ok: a setup's G-code runs into something, or its control would refuse it"),
           Code("gcode-force", "toolpath.gcode_ok: a cut is heavier than the force the route's hold was checked for")),
    warnings=("gcode-unread",), stops=("bad-toolpath",),
    packs=("aicad.kits.toolpath.kernel.fab_gcode",),
    exports=(("gcode", "aicad.kits.toolpath.kernel.fab_gcode:export_gcode"),),
    programs=(FREECAD,)))

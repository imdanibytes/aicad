"""The slicing kit, `from aicad.kits import slicing`: a printed part taken to the file its printer runs, supports and all, by
PrusaSlicer, and that file read back and held against the part.

    class Bracket(Part):
        process, material = "fdm", "petg"
        def checks(self):
            yield slicing.prints_ok(self, clean=[self.seat.bottom], within=3 * hour)

`aicad export --format sliced` writes the file for the printer `[slicing]` names, and so does the fab pack, only where the check
passes. Filament (`"fdm"`) and resin (`"sla"`) prints; a sintered part needs no supports, and its shop slices it.

Pure Python: the kernel side is `aicad.kits.slicing.kernel`."""
from aicad.analysis.kits import Code
from aicad.kit import Kit, register
from aicad.kits.slicing.prints_ok import LeastTouchingOk, PrintsOk, least_touching_ok, prints_ok
from aicad.kits.slicing.slicer_ask import PRUSASLICER, UVTOOLS
from aicad.kits.slicing.slicing_settings import SETTINGS

_FILES = "aicad.kits.slicing.kernel.fab_sliced"

KIT = register(Kit(
    name="slicing", module=__name__, requires=("resin",),
    summary="printed parts sliced for their printer by PrusaSlicer, supports and all, and the file read back and held against the part",
    settings=SETTINGS,
    codes=(Code("print-misses", "slicing.prints_ok: some of the part is not in the sliced file, being too thin", analysis_only=False),
           Code("print-in-air", "slicing.prints_ok: a layer starts on nothing, or runs too far out over nothing", analysis_only=False),
           Code("print-off-bed", "slicing.prints_ok: the print runs past what its printer reaches", analysis_only=False),
           Code("print-supports", "slicing.prints_ok: a support touches a face that must be clean, or no tool gets to it", analysis_only=False),
           Code("print-slow", "slicing.prints_ok: the print takes longer than it may", analysis_only=False),
           Code("print-way", "slicing.least_touching_ok: supports touch the part clearly less another way up", analysis_only=False)),
    packs=(_FILES,), exports=(("sliced", f"{_FILES}:export_sliced"),), programs=(PRUSASLICER, UVTOOLS)))

__all__ = ["KIT", "LeastTouchingOk", "PrintsOk", "least_touching_ok", "prints_ok"]

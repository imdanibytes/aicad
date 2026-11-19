"""The sheet kit's processes (`process = "sheet"`): each an `aicad.process.Process`, registered by the kit's
`Kit(processes=...)` (open core spec §4.3). Light: it imports `aicad.process` alone (never OCP, `aicad.kernel` or the
kit's heavier modules); its kernel modules are named as strings, read on first use."""
from aicad.process import Process

# cut flat from one sheet (laser or punch), bent on a press brake, louvres formed
# (`aicad.kits.sheet.kernel.sheet_lints`, `aicad.kits.sheet.sheet_rules`): read off the part's flat pattern
# (`aicad.kits.sheet.kernel.unfold`)
SHEET = Process("sheet", "sheet metal: cut flat (laser or punch), bent on a press brake, louvres formed", "sheet",
                ("sheet-unfold", "sheet-size", "sheet-bend-radius", "sheet-flange-length", "sheet-hole-bend",
                 "sheet-hole-edge", "sheet-bend-relief", "sheet-louvre", "sheet-blank", "sheet-clinch",
                 "sheet-corner", "sheet-hem", "sheet-form", "sheet-bend-order", "sheet-brake-force", "hole-edge"),
                lints_module="aicad.kits.sheet.kernel.sheet_lints", part_file="step",
                fab_module="aicad.kits.sheet.kernel.fab_sheet",
                # the flat pattern and the blank read the whole part
                scopable=("sheet-size", "sheet-bend-radius", "sheet-flange-length", "sheet-hole-bend",
                          "sheet-hole-edge", "sheet-bend-relief", "sheet-louvre", "sheet-clinch", "sheet-corner",
                          "sheet-hem", "sheet-form", "sheet-bend-order", "sheet-brake-force", "hole-edge"),
                blank="aicad.kits.sheet.kernel.sheet_lints:blank", places=1)

PROCESSES = (SHEET,)  # the kit's `processes`, in this order

"""The sheet kit (open core spec §4.3): `process = "sheet"`, sheet metal cut flat and bent on a press brake, declared
in `processes`, and its features, `sheet.Flange`, `sheet.Louvres`, `sheet.Corner`, `sheet.Hem`, `sheet.Jog`,
`sheet.Embosses`, `sheet.ExtrudedHoles` and `sheet.Perforation` (`features`, recorded as any feature; built by the
kernel function each names as its `applied_by`, `aicad.core.graph.Feature`).

- `features`: the features recorded (pure);
- `sheet_rules`: the sheet-metal rules, each figure on its source;
- `kernel/sheet_features`: the features built; `kernel/unfold`: the flat pattern; `kernel/bend_order`: the bend order
  on the brake; `kernel/sheet_lints`: the body lints; `kernel/fab_sheet`: the fab pack's flats and
  `aicad export --format flat`; `kernel/drawing_flat`: a flat pattern's view on its drawing (kernel)."""
from aicad.kit import Kit, register
from aicad.kits.sheet.features import Corner, Embosses, ExtrudedHoles, Flange, Hem, Jog, Louvres, Perforation
from aicad.kits.sheet.sheet_process import PROCESSES
from aicad.kits.sheet.sheet_settings import SETTINGS

# in the order `aicad help features` lists them (`aicad.reference.kit_features`)
__all__ = ["Flange", "Louvres", "Corner", "Hem", "Jog", "Embosses", "ExtrudedHoles", "Perforation"]

# the kit's declaration (`aicad.kit`): found by `aicad/builtin_kits/sheet.kit`
KIT = register(Kit(
    name="sheet", module=__name__,
    summary=("sheet metal: the sheet process (cut flat, bent on a press brake), its flat patterns, lints, bend "
             "order and the fab pack's sheet/"),
    processes=PROCESSES, settings=SETTINGS))

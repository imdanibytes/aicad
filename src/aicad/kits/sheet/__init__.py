"""The sheet kit (open core spec §4.3): `process = "sheet"`, sheet metal cut flat and bent on a press brake, declared
in `processes`. The sheet features themselves (`aicad.Flange`, ...) are recorded by the core (`aicad.core.sheet`).

- `sheet_rules`: the sheet-metal rules, each figure on its source;
- `kernel/sheet_features`: the features built; `kernel/unfold`: the flat pattern; `kernel/bend_order`: the bend order
  on the brake; `kernel/sheet_lints`: the body lints; `kernel/fab_sheet`: the fab pack's flats; `kernel/compare_sheet`:
  a render beside its flat (kernel)."""
from aicad.kit import Kit, register
from aicad.kits.sheet.sheet_process import PROCESSES

__all__: list = []

# the kit's declaration (`aicad.kit`): found by `aicad/builtin_kits/sheet.kit`
KIT = register(Kit(
    name="sheet", module=__name__,
    summary=("sheet metal: the sheet process (cut flat, bent on a press brake), its flat patterns, lints, bend "
             "order and the fab pack's sheet/"),
    processes=PROCESSES))

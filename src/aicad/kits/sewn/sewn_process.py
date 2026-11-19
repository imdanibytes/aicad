"""The sewn kit's processes (`process = "sewn"`): each an `aicad.process.Process`, registered by the kit's
`Kit(processes=...)` (open core spec §4.3). Light: it imports `aicad.process` alone (never OCP, `aicad.kernel` or the
kit's heavier modules); its kernel modules are named as strings, read on first use."""
from aicad.process import Process

# cut from a roll of fabric and sewn: a panel whose edges are hemmed or sewn into sleeves round rails
# (`aicad.kits.sewn`, `aicad.kits.sewn.kernel.sewn_lints`); its cut patterns at 1:1 in the fab pack's `sewn/`
# (`aicad.kits.sewn.kernel.fab_sewn`)
SEWN = Process("sewn", "sewn textile: fabric panels cut from a roll, hemmed, and sewn into sleeves round their "
                       "rails (aicad.kits.sewn)", "sewn", ("sewn-stock", "sewn-width", "hole-edge"),
               lints_module="aicad.kits.sewn.kernel.sewn_lints", part_file="step",
               fab_module="aicad.kits.sewn.kernel.fab_sewn",
               colour="#8C7B55", scopable=("hole-edge",), blank="aicad.kits.sewn.kernel.sewn_lints:blank", places=0)

PROCESSES = (SEWN,)  # the kit's `processes`, in this order

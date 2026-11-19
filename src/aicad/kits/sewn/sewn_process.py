"""The sewn kit's processes (`process = "sewn"`): each an `aicad.process.Process`, registered by the kit's
`Kit(processes=...)` (open core spec §4.3). Light: it imports `aicad.process` and `aicad.lints` alone (never OCP, `aicad.kernel` or the
kit's heavier modules); its kernel modules are named as strings, read on first use."""
from aicad.lints import LintInfo
from aicad.process import Process

# what each lint measures and its fix (`aicad.lints`, `aicad help lints`)
SEWN_LINTS = (
    # the sewn lints (`aicad.kits.sewn.kernel.sewn_lints`, `aicad.kits.sewn`): read off the panel's cut pattern
    LintInfo(
        "sewn-stock", "info", ("sewn",),
        "the fabric a sewn panel is cut from: its material, thickness and weight per area, the roll's width ([sewn] "
        "roll_width), the panel's finished and cut size (each end's hem or sleeve and the side hems added), its cut "
        "area, its sleeves and the cut piece's mass; a sewn part not made by sewn.panel has no pattern to read",
        "nothing: it is the cutting list's line (sewn.md)",
    ),
    LintInfo(
        "sewn-width", "warning", ("sewn",),
        "a sewn panel's cut piece against the roll it is cut from: its narrower side wider than the roll ([sewn] "
        "roll_width, 60in by default) can't be cut in one piece",
        "narrow the panel, buy a wider roll ([sewn] roll_width), or make it of two panels seamed together",
    ),
)

# cut from a roll of fabric and sewn: a panel whose edges are hemmed or sewn into sleeves round rails
# (`aicad.kits.sewn`, `aicad.kits.sewn.kernel.sewn_lints`); its cut patterns at 1:1 in the fab pack's `sewn/`
# (`aicad.kits.sewn.kernel.fab_sewn`)
SEWN = Process("sewn", "sewn textile: fabric panels cut from a roll, hemmed, and sewn into sleeves round their "
                       "rails (aicad.kits.sewn)", "sewn", ("sewn-stock", "sewn-width", "hole-edge"),
               lints_module="aicad.kits.sewn.kernel.sewn_lints", lint_infos=SEWN_LINTS, part_file="step",
               pack="aicad.kits.sewn.kernel.fab_sewn",
               colour="#8C7B55", scopable=("hole-edge",), blank="aicad.kits.sewn.kernel.sewn_lints:blank", places=0)

PROCESSES = (SEWN,)  # the kit's `processes`, in this order

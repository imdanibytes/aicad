"""The wood kit's processes (`process = "wood"`): each an `aicad.process.Process`, registered by the kit's
`Kit(processes=...)` (open core spec §4.3). Light: it imports `aicad.process` alone (never OCP, `aicad.kernel` or the
kit's heavier modules); its kernel modules are named as strings, read on first use."""
from aicad.process import Process

# solid wood, sawn from rough stock, planed and joined in a woodshop (by hand, a table saw, a router): the stock it is
# dressed from and its grain (`aicad.kits.wood.kernel.wood_lints`, `aicad.kits.wood.wood_rules`); the cut list in the
# fab pack (`aicad.kits.wood.kernel.fab_wood`)
WOOD = Process("wood", "solid wood: sawn from rough stock, planed and joined in a woodshop (hand tools, a table "
                       "saw, a router)", "wood", ("wood-stock", "wood-blank", "wood-mixed", "wood-grain", "wood-cup",
                                                "hole-edge"),
               lints_module="aicad.kits.wood.kernel.wood_lints", part_file="step",
               fab_module="aicad.kits.wood.kernel.fab_wood",
               colour="#B5835A", scopable=("hole-edge",), blank="aicad.kits.wood.kernel.wood_lints:blank",
               part_check="aicad.kits.wood.wood_rules:check_part", places=0)

PROCESSES = (WOOD,)  # the kit's `processes`, in this order

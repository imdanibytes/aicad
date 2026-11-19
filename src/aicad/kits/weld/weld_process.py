"""The weld kit's processes (`process = "tube"`): each an `aicad.process.Process`, registered by the kit's
`Kit(processes=...)` (open core spec §4.3). Light: it imports `aicad.process` alone (never OCP, `aicad.kernel` or the
kit's heavier modules); its kernel modules are named as strings, read on first use."""
from aicad.process import Process

# cut from round tube stock and coped, slotted or socketed to be welded into a frame (`aicad.kits.weld`,
# `aicad.kits.weld.kernel.tube_lints`); its holes drilled as a milled part's
TUBE = Process("tube", "cut from round tube stock, its ends coped to the tubes it is welded to (aicad.kits.weld)",
               None, ("tube-stock", "tube-bend", "hole-edge"),
               lints_module="aicad.kits.weld.kernel.tube_lints", machined=True,
               fab_module="aicad.kits.weld.kernel.fab_welds",
               scopable=("hole-edge",), blank="aicad.kits.weld.kernel.tube_lints:blank")

PROCESSES = (TUBE,)  # the kit's `processes`, in this order

"""The cut kit's processes (`process = "cut"`): each an `aicad.process.Process`, registered by the kit's
`Kit(processes=...)` (open core spec §4.3). Light: it imports `aicad.process` alone (never OCP, `aicad.kernel` or the
kit's heavier modules); its kernel modules are named as strings, read on first use."""
from aicad.process import Process

# cut as a 2D profile from plate by a laser, a waterjet or a plasma torch: every face a plate face or a wall square to
# them through the whole thickness (`aicad.kits.cut.kernel.cut_lints`, `aicad.kits.cut.cut_rules`); its profiles at
# 1:1 in the fab pack's `cut/` (`aicad.kits.cut.kernel.fab_cut`)
CUT = Process("cut", "profile cut from plate (laser, waterjet or plasma): a 2D outline and its holes through the "
                     "plate's thickness", "cut",
              ("cut-profile", "cut-small-hole", "cut-thickness", "cut-stock", "hole-edge"),
              lints_module="aicad.kits.cut.kernel.cut_lints", part_file="step",
              fab_module="aicad.kits.cut.kernel.fab_cut",
              colour="#6F8FAF", scopable=("cut-profile", "cut-small-hole", "hole-edge"),
              blank="aicad.kits.cut.kernel.cut_lints:blank", places=1)

PROCESSES = (CUT,)  # the kit's `processes`, in this order

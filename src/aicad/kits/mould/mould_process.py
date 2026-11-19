"""The mould kit's processes (`process = "mould"`): each an `aicad.process.Process`, registered by the kit's
`Kit(processes=...)` (open core spec §4.3). Light: it imports `aicad.process` alone (never OCP, `aicad.kernel` or the
kit's heavier modules); its kernel modules are named as strings, read on first use."""
from aicad.process import Process

# moulded in an elastomer (rubber: compression, transfer or injection moulded; a tire cured in its press), read
# against its mould's pieces (`aicad.kits.mould.mould`, `aicad.kits.mould.kernel.mould_lints`)
MOULD = Process("mould", "moulding in rubber or another elastomer (compression, transfer or injection; a tire "
                         "cured in its press)", "mould",
                ("mould-draft", "mould-undercut", "mould-thin-wall", "mould-inside-corner", "mould-core-pin",
                 "mould-sink", "mould-rib", "mould-boss-sink", "hole-edge"),
                lints_module="aicad.kits.mould.kernel.mould_lints", part_file="step", own_axes=True,
                scopable=("mould-draft", "mould-undercut", "mould-thin-wall", "mould-inside-corner",
                          "mould-core-pin", "mould-sink", "mould-rib", "mould-boss-sink", "hole-edge"),
                unframed="moulded", part_check="aicad.kits.mould.mould:mould_of",
                fab_module="aicad.kits.mould.kernel.fab_mould")

PROCESSES = (MOULD,)  # the kit's `processes`, in this order

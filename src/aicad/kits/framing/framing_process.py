"""The framing kit's processes (`process = "timber"`, `process = "board"`): each an `aicad.process.Process`, registered
by the kit's `Kit(processes=...)` (open core spec §4.3). Light: it imports `aicad.process` alone (never OCP,
`aicad.kernel` or the kit's heavier modules); its kernel modules are named as strings, read on first use."""
from aicad.process import Process

# sawn to length from a timber merchant's stock section, notched and trimmed where it bears, nailed into a frame
# (`aicad.kits.framing`, `aicad.kits.framing.kernel.timber_lints`, `aicad.kits.framing.framing_rules`); its cut list
# in `timber.md`
TIMBER = Process("timber", "sawn timber: cut to length from a merchant's stock section (the timber card), notched "
                 "and trimmed where it bears, nailed (aicad.kits.framing)", "timber",
                 ("timber-stock", "timber-length", "hole-edge"),
                 lints_module="aicad.kits.framing.kernel.timber_lints", machined=True,
                 fab_module="aicad.kits.framing.kernel.fab_timber",
                 colour="#C8A165", scopable=("hole-edge",), blank="aicad.kits.framing.kernel.timber_lints:blank",
                 places=0)

# sheet goods: plywood, OSB, MDF and cladding panels cut from the sheets a merchant sells, nested on them by the fab
# pack's `boards.md` (`aicad.kits.framing.kernel.board_lints`, `aicad.kits.framing.board_rules`); a framing kit
# `Board` placed on the members by its face and nailed (`aicad.kits.framing.sheet`)
BOARD = Process("board", "sheet goods: plywood, OSB, MDF and cladding panels cut from the sheets a merchant sells "
                "(the timber card's; aicad.kits.framing.sheet)", "board", ("board-stock", "board-size", "hole-edge"),
                lints_module="aicad.kits.framing.kernel.board_lints", part_file="step",
                fab_module="aicad.kits.framing.kernel.fab_boards",
                colour="#D6B97C", scopable=("hole-edge",), blank="aicad.kits.framing.kernel.board_lints:blank",
                places=0)

PROCESSES = (TIMBER, BOARD,)  # the kit's `processes`, in this order

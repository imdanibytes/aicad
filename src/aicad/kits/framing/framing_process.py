"""The framing kit's processes (`process = "timber"`, `process = "board"`): each an `aicad.process.Process`, registered
by the kit's `Kit(processes=...)` (open core spec §4.3). Light: it imports `aicad.process` and `aicad.lints` alone (never OCP,
`aicad.kernel` or the kit's heavier modules); its kernel modules are named as strings, read on first use."""
from aicad.lints import LintInfo
from aicad.process import Process

# what each lint measures and its fix (`aicad.lints`, `aicad help lints`)
TIMBER_LINTS = (
    # the timber lints (`aicad.kits.framing.kernel.timber_lints`, the timber card, `aicad.kits.framing.framing_rules`)
    LintInfo(
        "timber-stock", "info", ("timber",),
        "the stock a timber member is sawn from: its section and grade (the timber card's spec), its cut length (its "
        "longest edge), each end square, angled or notched, and its mass",
        "nothing: it is the cut list's line; a member that is not a framing.Member names no stock",
    ),
    LintInfo(
        "timber-length", "warning", ("timber",),
        "a timber member longer than the longest length its stock is sold in (the timber card's stock lengths, less "
        "the cut list's end trim)",
        "split the member and splice it over a support, or allow('timber-length', reason=...) naming the longer stock",
    ),
)

BOARD_LINTS = (
    # the board lints (`aicad.kits.framing.kernel.board_lints`, `aicad.kits.framing.board_rules`, the timber card's sheets)
    LintInfo(
        "board-stock", "info", ("board",),
        "the sheet a board part is cut from: its product (the timber card's plywood or OSB, else its material), its "
        "thickness, its cut size (length along its grain by width), its cut-outs (a raked or shaped outline, "
        "openings) and its mass",
        "nothing: it is the sheet cut list's line (boards.md)",
    ),
    LintInfo(
        "board-size", "warning", ("board",),
        "a board part bigger than every sheet sold ([board] sheets, else its product's), turned across the sheet "
        "only where its grain lets it",
        "split it into pieces that meet over a member, or allow('board-size', reason=...) naming the larger sheet",
    ),
)

# sawn to length from a timber merchant's stock section, notched and trimmed where it bears, nailed into a frame
# (`aicad.kits.framing`, `aicad.kits.framing.kernel.timber_lints`, `aicad.kits.framing.framing_rules`); its cut list
# in `timber.md`
TIMBER = Process("timber", "sawn timber: cut to length from a merchant's stock section (the timber card), notched "
                 "and trimmed where it bears, nailed (aicad.kits.framing)", "timber",
                 ("timber-stock", "timber-length", "hole-edge"),
                 lints_module="aicad.kits.framing.kernel.timber_lints", lint_infos=TIMBER_LINTS, machined=True,
                 bom="aicad.kits.framing.kernel.fab_timber:bom_rows",
                 pack="aicad.kits.framing.kernel.fab_timber",
                 drawing="aicad.kits.framing.kernel.fab_timber:drawing_notes",
                 colour="#C8A165", scopable=("hole-edge",), blank="aicad.kits.framing.kernel.timber_lints:blank",
                 places=0)

# sheet goods: plywood, OSB, MDF and cladding panels cut from the sheets a merchant sells, nested on them by the fab
# pack's `boards.md` (`aicad.kits.framing.kernel.board_lints`, `aicad.kits.framing.board_rules`); a framing kit
# `Board` placed on the members by its face and nailed (`aicad.kits.framing.sheet`)
BOARD = Process("board", "sheet goods: plywood, OSB, MDF and cladding panels cut from the sheets a merchant sells "
                "(the timber card's; aicad.kits.framing.sheet)", "board", ("board-stock", "board-size", "hole-edge"),
                lints_module="aicad.kits.framing.kernel.board_lints", lint_infos=BOARD_LINTS, part_file="step",
                pack="aicad.kits.framing.kernel.fab_boards",
                colour="#D6B97C", scopable=("hole-edge",), blank="aicad.kits.framing.kernel.board_lints:blank",
                places=0)

PROCESSES = (TIMBER, BOARD,)  # the kit's `processes`, in this order

"""The weld kit's processes (`process = "tube"`): each an `aicad.process.Process`, registered by the kit's
`Kit(processes=...)` (open core spec §4.3). Light: it imports `aicad.process` and `aicad.lints` alone (never OCP, `aicad.kernel` or the
kit's heavier modules); its kernel modules are named as strings, read on first use."""
from aicad.lints import LintInfo
from aicad.process import Process

# what each lint measures and its fix (`aicad.lints`, `aicad help lints`)
TUBE_LINTS = (
    # the tube lint (`aicad.kits.weld.kernel.tube_lints`, `aicad.kits.weld.tube_rules`)
    LintInfo(
        "tube-stock", "info", ("tube",),
        "the round tube a tube part is cut from: its OD and wall against the 4130 sizes a stockist lists (inch ODs in "
        "eighths, walls .028 to .120in), its cut length (the longest generator plus 3mm), each end square or coped, and "
        "its mass",
        "a listed OD and wall (or a butted set's profile), or allow('tube-stock', reason=...) naming the stock (a "
        "bought shell)",
    ),
    # the tube's bends on a rotary-draw bender (`aicad.kits.weld.kernel.tube_lints`, `aicad.kits.weld.tube_rules`)
    LintInfo(
        "tube-bend", "warning", ("tube",),
        "each bend of a bent tube: its D of bend (centreline radius over OD) against a shop's standard rotary-draw die "
        "(1.5 D; 3/4 D the tightest with special tooling), its wall factor (OD over wall) and the mandrel and wiper the "
        "two want (Tingley's chart, a rule of thumb), and its springback (a fully plastic section's elastic recovery: "
        "the overbend and the die to set); info unless too tight",
        "a larger bend=, or allow('tube-bend', reason=...) naming the bender and die that make it",
    ),
)

# cut from round tube stock and coped, slotted or socketed to be welded into a frame (`aicad.kits.weld`,
# `aicad.kits.weld.kernel.tube_lints`); its holes drilled as a milled part's
TUBE = Process("tube", "cut from round tube stock, its ends coped to the tubes it is welded to (aicad.kits.weld)",
               None, ("tube-stock", "tube-bend", "hole-edge"),
               lints_module="aicad.kits.weld.kernel.tube_lints", lint_infos=TUBE_LINTS, machined=True,
               pack="aicad.kits.weld.kernel.fab_welds", drawing="aicad.kits.weld.kernel.fab_welds:drawing_notes",
               scopable=("hole-edge",), blank="aicad.kits.weld.kernel.tube_lints:blank",
               unlisted_holes=False,  # its bore and vents: welds.md lists them
               grow="aicad.kits.weld.tube_rules:grow_rules")

PROCESSES = (TUBE,)  # the kit's `processes`, in this order

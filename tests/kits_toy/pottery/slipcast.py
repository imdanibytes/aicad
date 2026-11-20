"""The pottery kit's process (`process = "slipcast"`): an `aicad.process.Process` registered by the kit's
`Kit(processes=...)`, as a kit in `src/aicad/kits` declares one (open core spec §4.3). Light: it imports
`aicad.process` and `aicad.lints` alone; its kernel module is named as strings, read on first use.

Slip casting: liquid clay poured into a plaster mould, which draws water from it and builds a wall; the rest is poured
out, the piece released, dried, and fired in a kiln, where it shrinks. The hooks it uses: `lints`/`lints_module`/
`lint_infos` (`slip-wall`), `scopable` (so `allow(..., on=)` narrows it), `features` (`FootRing`), `drawing` (the
kiln note), `blank` (the BOM's words), `bom` (the slip to mix), `pack` (the fab pack's `slipcast.md`), `part_file`,
`places` and `colour`; its settings section, `[slipcast]` (`settings.py`: the least wall, the shrinkage), read by
its hooks through `profile.settings("slipcast")`."""
from aicad.lints import LintInfo
from aicad.process import Process

KERNEL = "tests.kits_toy.pottery.kernel"

LINTS = (
    LintInfo(
        "slip-wall", "warning", ("slipcast",),
        "a slip-cast wall under [slipcast] min_wall (3mm by default), read between opposite flat faces of the body "
        "(the printing lints' reading): a wall that thin slumps or cracks as the mould is opened",
        "thicken it, or allow('slip-wall', on=..., reason=...) where the potter casts it thicker by a longer dwell",
    ),
)

SLIPCAST = Process(
    "slipcast", "slip casting: clay slip poured into a plaster mould, drained, released and fired in a kiln",
    "slipcast", ("slip-wall",), lints_module=KERNEL, lint_infos=LINTS, scopable=("slip-wall",), part_file="step", places=1,
    colour="#C8A27A",  # a fired buff stoneware
    features=(("tests.kits_toy.pottery.features:FootRing", f"{KERNEL}:apply_foot"),),
    drawing=f"{KERNEL}:drawing_notes", blank=f"{KERNEL}:blank", unframed="slip cast", bom=f"{KERNEL}:bom_rows",
    pack=KERNEL)

PROCESSES = (SLIPCAST,)  # the kit's `processes`

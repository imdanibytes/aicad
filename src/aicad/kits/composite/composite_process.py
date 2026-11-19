"""The composite kit's processes (`process = "wound"`): each an `aicad.process.Process`, registered by the kit's
`Kit(processes=...)` (open core spec §4.3). Light: it imports `aicad.process` and `aicad.lints` alone (never OCP, `aicad.kernel` or the
kit's heavier modules); its kernel modules are named as strings, read on first use."""
from aicad.lints import LintInfo
from aicad.process import Process

# what each lint measures and its fix (`aicad.lints`, `aicad help lints`)
WOUND_LINTS = (
    # the winding lint (`aicad.kits.composite.kernel.wound_lints`)
    LintInfo(
        "wound-cut", "warning", ("wound",),
        "the faces of a filament-wound part that are not surfaces of revolution about its winding axis (its turn_axis, "
        "+z by default): a hole, a slot or a flat cut through the plies severs their fibres",
        "wind the opening in (a boss or an insert the fibres turn round), or allow('wound-cut', on=..., reason=...) "
        "naming why the cut fibres are carried (a doubler, a bonded patch)",
    ),
)

# filament wound: fibre tows wet with resin wound on a liner or mandrel turning about the part's axis (its
# `turn_axis`, +z by default), then cured (`aicad.kits.composite`, `aicad.kits.composite.kernel.wound_lints`)
WOUND = Process("wound", "filament winding: fibre tows wet with resin wound on a liner or mandrel turning about the "
                "part's axis (its turn_axis, +z by default), then cured in an oven (aicad.kits.composite)", None,
                ("wound-cut", "hole-edge"), lints_module="aicad.kits.composite.kernel.wound_lints", lint_infos=WOUND_LINTS, part_file="step",
                colour="#3C3C3C", scopable=("wound-cut", "hole-edge"), places=1)

PROCESSES = (WOUND,)  # the kit's `processes`, in this order

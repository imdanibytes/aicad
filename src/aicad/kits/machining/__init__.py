"""The machining kit (open core spec §4.3): the processes of a part cut on a machine tool, `process = "cnc"` (milled),
`"turn"` (turned on a lathe from round bar) and `"gear"` (a turned blank, its teeth hobbed or shaped), declared in
`processes`. The turned and gear parts share the milled part's lints.

- `cnc_rules`, `turn_rules`, `gear_rules`: the shop rules, each figure on its source;
- `kernel/cnc_lints`, `kernel/turn_lints`, `kernel/gear_lints`: the body lints and blanks (kernel).

Not the CNC machine kit (`aicad.kits.cnc`: a router's axes, spindles and controllers)."""
from aicad.kit import Kit, register
from aicad.kits.machining.machining_process import PROCESSES
from aicad.kits.machining.machining_settings import SETTINGS

__all__: list = []

# the kit's declaration (`aicad.kit`): found by `aicad/builtin_kits/machining.kit`
KIT = register(Kit(
    name="machining", module=__name__, requires=("mech",),
    summary=("machining: the cnc, turn and gear processes (milled, turned on a lathe, a gear's teeth cut), their "
             "lints and blanks"),
    processes=PROCESSES, settings=SETTINGS))

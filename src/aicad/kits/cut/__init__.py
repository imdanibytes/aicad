"""The cut kit (open core spec §4.3): `process = "cut"`, a 2D profile cut from plate by a laser, a waterjet or a plasma
torch, and `"wire"`, wire EDM, declared in `processes`.

- `cut_rules`: the cutting rules, each figure on its source;
- `kernel/cut_lints`: the body lints; `kernel/fab_cut`: the fab pack's `cut/` profiles at 1:1 (kernel);
- `wire_rules`, `kernel/wire_lints`, `kernel/fab_wire`: the same for wire EDM."""
from aicad.kit import Kit, register
from aicad.kits.cut.cut_process import PROCESSES
from aicad.kits.cut.cut_settings import SETTINGS

__all__: list = []

# the kit's declaration (`aicad.kit`): found by `aicad/builtin_kits/cut.kit`
KIT = register(Kit(
    name="cut", module=__name__, requires=("sheet", "formed"),
    summary=("profile cutting: the cut process (laser, waterjet or plasma from plate), and wire EDM (the "
             "wire process), their lints and the fab pack's cut/ and wire/"),
    processes=PROCESSES, settings=SETTINGS))

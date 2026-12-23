"""The forge kit: `process = "forge"`, a closed-die forging, its flash trimmed, machined where `Part.machined()` marks and
where its `Holes` drill, declared in `processes`.

- `forge_rules`: the forging rules, each figure on its source;
- `kernel/forge_lints`: the body lints; `kernel/fab_forge`: the fab pack's `forgings/` (kernel)."""
from aicad.kit import Kit, register
from aicad.kits.forge.forge_process import PROCESSES
from aicad.kits.forge.forge_settings import SETTINGS

__all__: list = []

# the kit's declaration (`aicad.kit`): found by `aicad/builtin_kits/forge.kit`
KIT = register(Kit(
    name="forge", module=__name__, requires=("machining",),
    summary=("forging: the forge process (closed dies, machined where marked), its lints and the fab pack's "
             "forgings/"),
    processes=PROCESSES, settings=SETTINGS))

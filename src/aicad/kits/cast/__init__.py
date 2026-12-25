"""The cast kit (open core spec §4.3): `process = "cast"`, a sand casting machined where `Part.machined()` marks and
where its `Holes` drill, declared in `processes`.

- `cast_rules`: the casting rules, each figure on its source;
- `kernel/cast_lints`: the body lints and blank; `kernel/fab_cast`: the fab pack's `cast/` (kernel)."""
from aicad.kit import Kit, register
from aicad.kits.cast.cast_process import PROCESSES
from aicad.kits.cast.cast_settings import SETTINGS

__all__: list = []

# the kit's declaration (`aicad.kit`): found by `aicad/builtin_kits/cast.kit`
KIT = register(Kit(
    name="cast", module=__name__, requires=("formed", "grown"),
    summary="casting: the cast process (sand cast, machined where marked), its lints, blanks and the fab pack's cast/",
    processes=PROCESSES, settings=SETTINGS))

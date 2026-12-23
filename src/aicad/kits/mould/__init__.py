"""The mould kit (open core spec §4.3): `process = "mould"`, a part moulded in an elastomer or a plastic and read
against its mould's pieces, declared in `processes`.

- `rib`: `Rib`, a moulding's stiffener (`mould.Rib`); its `Mould` and `Parting` are every formed part's (`aicad.kits.formed`);
- `mould_rules`: the moulding rules, each figure on its source;
- `kernel/mould_lints`: the body lints; `kernel/fab_mould`: the fab pack's `mould/` pieces (kernel)."""
from aicad.kit import Kit, register
from aicad.kits.mould import mould_materials
from aicad.kits.mould.mould_process import PROCESSES
from aicad.kits.mould.mould_settings import SETTINGS
from aicad.kits.mould.rib import Rib

__all__ = ["Rib"]

# the kit's declaration (`aicad.kit`): found by `aicad/builtin_kits/mould.kit`
KIT = register(Kit(
    name="mould", module=__name__, requires=("formed",),
    summary=("moulding: the mould process (rubber or plastic moulded in a mould's pieces), its lints and "
             "the fab pack's mould/"),
    processes=PROCESSES, settings=SETTINGS, materials=mould_materials.MATERIALS))

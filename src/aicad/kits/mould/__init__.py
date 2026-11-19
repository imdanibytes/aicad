"""The mould kit (open core spec §4.3): `process = "mould"`, a part moulded in an elastomer or a plastic and read
against its mould's pieces, declared in `processes`.

- `mould`: `Mould` and `Parting`, a part's mould and its parting surface (`aicad.Mould`);
- `mould_rules`: the moulding rules, each figure on its source;
- `kernel/mould_lints`: the body lints; `kernel/fab_mould`: the fab pack's `mould/` pieces (kernel)."""
from aicad.kit import Kit, register
from aicad.kits.mould.mould_process import PROCESSES

__all__: list = []

# the kit's declaration (`aicad.kit`): found by `aicad/builtin_kits/mould.kit`
KIT = register(Kit(
    name="mould", module=__name__, requires=("cast",),
    summary=("moulding: the mould process (rubber or plastic moulded in a mould's pieces), Mould and Parting, its "
             "lints and the fab pack's mould/"),
    processes=PROCESSES))

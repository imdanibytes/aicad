"""The formed kit: what the processes that form a part between pieces drawn off it share (the cast, mould and forge kits;
the cut kit reads its corners). It has no process of its own.

- `mould`: `Mould` and `Parting`, how the pieces open and where they part, set on a part's class: `mould =
  Mould.two_plate("+z", parting=...)`;
- `kernel/pieces`: each face's draft and way out against the piece that forms it (kernel);
- `kernel/formed`: the lints every such process shares: draft, undercuts, thin walls, inside and outside corners (kernel);
- `kernel/fab_blanks`: the fab pack's blanks, as they leave the mould or the die (kernel)."""
from aicad.kit import Kit, register
from aicad.kits.formed.mould import Mould, Parting

__all__ = ["Mould", "Parting"]

# the kit's declaration (`aicad.kit`): found by `aicad/builtin_kits/formed.kit`
KIT = register(Kit(
    name="formed", module=__name__,
    summary="parts formed between pieces that draw off them: the mould or die model the cast, mould and forge kits share"))

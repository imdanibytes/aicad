"""Parts formed between pieces that draw off them (a casting, a moulding, a forging): `from aicad import Mould, Parting`, set on the part's class as `mould = Mould.two_plate("+z", parting=...)`.

- `mould`: how the mould opens and where it parts;
- `kernel/pieces`: each face's draft and way out against the piece that forms it (kernel);
- `kernel/formed`: the lints every such process shares, draft, undercuts, thin walls and inside corners (kernel);
- `kernel/fab_blanks`: the fab pack's blanks, as they leave the mould or the die (kernel).

The processes themselves are the kits': `cast`, `mould`, `forge`."""

"""What the gdt kit puts in a part's STEP file (`Kit(step_marks=...)`): its datums and tolerances, as `kernel.pmi` marks,
and the way back."""
from aicad.core.iso286 import num
from aicad.errors import AicadError
from aicad.kernel.pmi import DatumFace, ZoneMark, places
from aicad.kits.gdt import OF_AXIS, tolerances
from aicad.kits.gdt.kernel.toleranced import Surfaces


def marks(node) -> list:
    letters, tols = tolerances(node.part)
    found, on = Surfaces(node), {}
    for said in (*letters.values(), *tols):
        try:
            _, is_round, faces = found.meant(said.target)
        except AicadError:
            continue  # a face cut away: the drawing's note and a stack-up's error say so
        on[id(said)] = places(node, [f for f, _ in faces]), is_round
    asked = {x for t in tols for d in t.to for x in d.split("-")}  # (a datum no tolerance reads says nothing)
    out = [DatumFace(on[id(m)][0], m.letter) for m in letters.values() if id(m) in on and m.letter in asked]
    held = {m.letter for m in out}
    for t in tols:
        if id(t) in on and held.issuperset(x for d in t.to for x in d.split("-")):
            at, is_round = on[id(t)]
            out.append(ZoneMark(at, t.kind, t.t, is_round and t.kind in OF_AXIS, t.to, t.mmc, t.shift))
    return out


def lines(marks, face) -> list:
    """The lines that say `marks` again, datums first: `gdt.position(self, self.body.faces["d20"], 0.05*mm, "A")`."""
    said = [f"gdt.datum(self, \"{m.letter}\", {face(m)})" for m in marks if isinstance(m, DatumFace)]
    for m in marks:
        if isinstance(m, ZoneMark):
            more = [f"\"{d}\"" for d in m.to] + ["mmc=True"] * m.mmc
            if m.shift:
                more.append(f"shift={num(m.shift, 6)}*mm")
            call = "cylindrical" if m.kind == "round" else m.kind
            said.append(f"gdt.{call}(self, {', '.join([face(m), f'{num(m.t, 6)}*mm', *more])})")
    return [*(["from aicad.kits import gdt"] if said else []), *said]

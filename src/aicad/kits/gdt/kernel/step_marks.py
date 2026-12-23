"""What the gdt kit puts in a part's STEP file (`Kit(step_marks=...)`): its datums and tolerances, as `kernel.pmi` marks,
and the way back."""
from dataclasses import replace

from aicad.core.iso286 import num
from aicad.errors import AicadError
from aicad.kernel.export import ExportFailed
from aicad.kernel.pmi import places
from aicad.kits.gdt import OF_AXIS, TURNS, WORDS, tolerances
from aicad.kits.gdt.kernel.toleranced import Surfaces
from aicad.pmi_text import DatumFace, SizeMark, ZoneMark


def marks(node) -> list:
    letters, tols = tolerances(node.part)
    found, on = Surfaces(node), {}
    for said in (*letters.values(), *tols):
        try:
            _, is_round, faces = found.meant(said.target)
        except AicadError as err:  # a face cut away: a file without its tolerance would ask less than the part does
            raise ExportFailed(f"{node.part.path}: {err}") from None
        on[id(said)] = places(node, [f for f, _ in faces]), is_round
    asked = {x for t in tols for d in t.to for x in d.split("-")}  # (a datum no tolerance reads says nothing)
    out = [DatumFace(on[id(m)][0], m.letter) for m in letters.values() if id(m) in on and m.letter in asked]
    held = {m.letter for m in out}
    for t in tols:
        if id(t) in on and held.issuperset(x for d in t.to for x in d.split("-")):
            at, is_round = on[id(t)]
            out.append(ZoneMark(at, t.kind, t.t, is_round and t.kind in OF_AXIS, t.to, t.mmc, t.shift))
    return out


def lines(marks, face, notes: list) -> list:
    """The lines that say `marks` again, datums first: `gdt.position(self, self.body.faces["d20"], 0.05*mm, "A")`. What
    another system says and `gdt` refuses is read as the nearest thing that asks no less, or left out, and noted."""
    said = [f"gdt.datum(self, \"{m.letter}\", {face(m)})" for m in marks if isinstance(m, DatumFace)]
    letters, sized = ({m.letter for m in marks if isinstance(m, DatumFace)}, {m.faces for m in marks if isinstance(m, SizeMark)})
    zones: dict = {}
    for m in marks:
        if not isinstance(m, ZoneMark):
            continue
        what = f"{WORDS[m.kind]} {num(m.t, 6)}"
        asked = [x for d in m.to for x in d.split("-")]
        if missing := sorted(set(asked) - letters):
            notes.append(f"{what}: left out, as datum {', '.join(missing)} is not on the faces of this part")
            continue
        if len(set(asked)) != len(asked) or len(m.to) > 3 or (not m.to and m.kind in (*TURNS, "runout")):
            notes.append(f"{what}: left out, as it is from no datums or from one twice")
            continue
        if m.mmc and m.faces not in sized:
            notes.append(f"{what}: held to at every size, as the file gives its hole no limits to grow by")
            m = replace(m, mmc=False)
        if not m.t and not m.mmc:
            notes.append(f"{what}: left out: a zone of no width")
            continue
        same = (m.faces, m.kind, m.to)
        if same in zones and zones[same] != m:
            notes.append(f"{what}: said twice from the same datums, the tighter is kept")
            m = min(m, zones[same], key=lambda z: (z.t, not z.mmc))
        zones[same] = m
    for m in zones.values():
        more = [f"\"{d}\"" for d in m.to] + ["mmc=True"] * m.mmc
        if m.shift:
            more.append(f"shift={num(m.shift, 6)}*mm")
        call = "cylindrical" if m.kind == "round" else m.kind
        said.append(f"gdt.{call}(self, {', '.join([face(m), f'{num(m.t, 6)}*mm', *more])})")
    return [*(["from aicad.kits import gdt"] if said else []), *said]

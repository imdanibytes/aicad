"""A STEP file written again as an aicad project: `project("robot.step", out)` makes a part file for each different body, on
a STEP file of its own (`StepFile`), and an assembly for each assembly, its parts placed as the file has them. The sizes,
datums and tolerances the file ties to faces (`kernel.pmi`) become the lines that declare them, so a drawing, a stack-up
and the next STEP file read them as they do a part designed here.

What comes out is source to read and change, as an engineer's own. What the file held and it does not say is listed:
`notes`."""
import math
import re
from pathlib import Path
from types import SimpleNamespace

import numpy as np
from OCP.BRepAdaptor import BRepAdaptor_Surface
from OCP.BRepClass import BRepClass_FaceClassifier
from OCP.BRepTools import BRepTools
from OCP.gp import gp_Pnt2d
from OCP.OCP.collections import (
    Sequence_TDF_Label,  # OCP 8.0.1: no OCP.TDF.TDF_LabelSequence (OCCT-068)
)
from OCP.TDF import TDF_Label
from OCP.TopAbs import TopAbs_IN
from OCP.XCAFDoc import XCAFDoc_DocumentTool

from aicad.core.iso286 import num
from aicad.core.placement import AXIS_NAMES, axis_frame
from aicad.errors import AicadError
from aicad.kernel.export import step_of, write_file
from aicad.kernel.face_place import face_place
from aicad.kernel.faces import bore_of, faces_of, solids_of
from aicad.kernel.pmi import entry, read, taken
from aicad.kernel.xcaf import _label_name
from aicad.kit.output_section import each
from aicad.pmi_text import DatumFace, SizeMark

VENDOR = "vendor"  # where each body's own STEP file goes
GRIDS = (1, 3, 9, 27, 81)  # how finely a face is searched for a point on it
HEAD = '"""Read from {file} by aicad: its shapes and what the file says of them. Give each part its material and process."""\n'


class _Names:
    """Names made of a file's words, each once."""

    def __init__(self):
        self.used = set()

    def made(self, text: str, as_class: bool) -> str:
        words = re.findall(r"[A-Za-z0-9]+", text) or ["part"]
        name = "".join(w[0].upper() + w[1:] for w in words) if as_class else "_".join(w.lower() for w in words)
        name = name if name[0].isalpha() else ("P" if as_class else "p_") + name
        tried, k = name, 2
        while tried in self.used:
            tried, k = f"{name}{'' if as_class else '_'}{k}", k + 1
        self.used.add(tried)
        return tried


def _on(face) -> tuple:
    """A point on `face`, inside its edges."""
    u0, u1, v0, v1 = BRepTools.UVBounds_s(face)
    surface = BRepAdaptor_Surface(face)
    for n in GRIDS:
        for i in range(n):
            for j in range(n):
                u, v = u0 + (u1 - u0) * (i + 0.5) / n, v0 + (v1 - v0) * (j + 0.5) / n
                if BRepClass_FaceClassifier(face, gp_Pnt2d(u, v), 1e-7).State() == TopAbs_IN:
                    p = surface.Value(u, v)
                    return p.X(), p.Y(), p.Z()
    raise AicadError("a face with no inside", code="bad-step-file")


def _one_surface(faces, places) -> list:
    """`places` of faces, one for each surface they are on (a round another system split in two is one)."""
    kept, seen = [], []
    for i in places:
        kind, where, _ = face_place(faces[i])
        if not any(kind == k and len(w) == len(where) and np.allclose(w, where, atol=1e-6) for k, w in seen):
            seen.append((kind, where))
            kept.append(i)
    return kept


def _part_lines(solid, marks: list, file: str, notes: list) -> list:
    """The body of one part's `build()`."""
    faces, named = faces_of(solid), {}
    singles = []
    for m in marks:
        on = _one_surface(faces, m.faces)
        if isinstance(m, DatumFace) and len(on) > 1:
            notes.append(f"{file}: datum {m.letter} is made of {len(on)} surfaces: only the first is read")
            on = on[:1]
        if isinstance(m, SizeMark) and (flat := [i for i in on if bore_of(faces[i]) is None]):
            notes.append(f"{file}: a diameter on a face that is no cylinder, ⌀{num(m.value, 6)}: left out")
            on = [i for i in on if i not in flat]
        singles += [type(m)((i,), *(getattr(m, f) for f in m.__match_args__[1:])) for i in on]

    def face(m) -> str:
        i = m.faces[0]
        if i not in named:
            word = {None: "face", True: "bore", False: "round"}[bore_of(faces[i])]
            named[i] = f"{word}_{sum(n.startswith(word) for n in named.values()) + 1}"
        return f'self.body.faces["{named[i]}"]'

    said, sized = [], set()
    for m in singles:
        if isinstance(m, SizeMark) and m.faces in sized:
            notes.append(f"{file}: a second size for one face, ⌀{num(m.value, 6)}: left out")
        elif isinstance(m, SizeMark):
            sized.add(m.faces)
            side = "hole" if bore_of(faces[m.faces[0]]) else "shaft"
            said.append(f"self.fit({face(m)}, Tolerance.{side}({num(m.upper, 6)}*mm, {num(m.lower, 6)}*mm))")
    kits = []
    for lines in each("step_lines"):
        got = lines(singles, face, notes)
        kits += [x for x in got if x.startswith("from ")]
        said += [x for x in got if not x.startswith("from ")]
    points = ", ".join(f'"{n}": ({", ".join(f"{num(c, 6)}*mm" for c in _on(faces[i]))})' for i, n in named.items())
    return kits, [f'self.body = StepFile("{file}"{f", faces={{{points}}}" if points else ""})', *said]


def placed_at(trsf) -> str:
    """The `.at(...)` that puts a part where `trsf` does."""
    m = np.array([[trsf.Value(r, c) for c in range(1, 5)] for r in range(1, 4)])
    way = m[:, 2]
    name = next((n for n, v in AXIS_NAMES.items() if np.allclose(v, way, atol=1e-9)), None)
    axis = name or tuple(float(c) for c in way)
    u, v, _ = (np.array(x) for x in axis_frame(axis))
    turn = math.degrees(math.atan2(m[:, 0] @ v, m[:, 0] @ u))
    more = [f"turn={num(turn, 9)}*deg"] * (abs(turn) > 1e-9) + [f"axis={axis!r}"] * (name != "+z")
    return f".at({', '.join([f'{num(c, 6)}*mm' for c in m[:, 3]] + more)})"


def project(path, out) -> dict:
    """Write the project of the STEP file at `path` below `out`: `{"main": its part file, "files", "parts", "assemblies",
    "notes"}`."""
    found, out, stem = read(path), Path(out), Path(path).stem
    if found is None:
        raise AicadError(f"{path} cannot be read as STEP", code="bad-step-file")
    doc, reader = found
    marks, notes = taken(doc, reader, path)
    shapes = XCAFDoc_DocumentTool.ShapeTool_s(doc.Main())
    classes, files, blocks, imports, made = _Names(), [], [], set(), {}
    count = {"parts": 0, "assemblies": 0}

    def labels(ask) -> list:
        found = Sequence_TDF_Label()
        ask(found)
        return [found.Value(i) for i in range(1, found.Length() + 1)]

    def part(label) -> list:
        """The classes of a body product: one for each of its solids."""
        shape, said = shapes.GetShape_s(label), marks.get(entry(label), [])
        solids, name = solids_of(shape), _label_name(label)
        if not solids:
            notes.append(f"{name}: surfaces only, no solid: left out")
        if len(solids) > 1 and said:
            notes.append(f"{name}: {len(solids)} solids in one part: its {len(said)} sizes and tolerances are left out")
        out_of = []
        for solid in solids:
            cls = classes.made(name, True)
            file = f"{VENDOR}/{cls}.step"
            write_file(out / file, _one_step(solid, cls))
            files.append(str(out / file))
            kits, lines = _part_lines(solid, said if len(solids) == 1 else [], file, notes)
            imports.update(kits)
            blocks.append(f"class {cls}(Part):\n    def build(self):\n" + "".join(f"        {x}\n" for x in lines))
            count["parts"] += 1
            out_of.append(cls)
        return out_of

    def of(label) -> list:
        key = entry(label)
        if key not in made:
            made[key] = [assembly(label)] if shapes.IsAssembly_s(label) else part(label)
        return made[key]

    def assembly(label) -> str:
        names, lines = _Names(), []
        names.used |= {"build", "checks", "at", "on", "name", "path", "fit", "note"}
        for at in labels(lambda seq: shapes.GetComponents_s(label, seq, False)):
            whole = TDF_Label()
            shapes.GetReferredShape_s(at, whole)
            where = shapes.GetLocation_s(at).Transformation()
            if where.IsNegative():
                notes.append(f"{_label_name(at)}: placed as a mirror image, which no part can be: left out")
                continue
            for cls in of(whole):
                last = _label_name(at).rsplit(".", 1)[-1] or cls
                lines.append(f"self.{names.made(last, False)} = {cls}(){placed_at(where)}")
        cls = classes.made(_label_name(label) or stem, True)
        blocks.append(f"class {cls}(Assembly):\n    def build(self):\n" + "".join(f"        {x}\n" for x in lines or ["pass"]))
        count["assemblies"] += 1
        return cls

    tops = [cls for label in labels(shapes.GetFreeShapes) for cls in of(label)]
    if not tops:
        raise AicadError(f"{path} holds no solid", code="bad-step-file")
    if len(tops) > 1:
        notes.append(f"{len(tops)} separate things are in the file: the last, {tops[-1]}, is the one built")
    main = out / "parts" / f"{_Names().made(stem, False)}.py"
    text = HEAD.format(file=Path(path).name) + "".join(
        f"{x}\n" for x in ("from aicad import *", *sorted(imports))) + "\n\n" + "\n\n".join(blocks) + \
        f"\n\n__main_part__ = {tops[-1]}\n"
    write_file(main, text.encode())
    return {"main": str(main), "files": files, **count, "notes": list(dict.fromkeys(notes))}


def _one_step(solid, name: str) -> bytes:
    return step_of([(SimpleNamespace(part=SimpleNamespace(path=name)), SimpleNamespace(shape=solid))], name)

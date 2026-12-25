"""Sizes, datums and geometric tolerances in a STEP file, tied to the faces they are of (ISO 10303-242, "semantic PMI"):
what another CAD system, a CAM program or a measuring machine reads as data where a drawing gives it to a person.

`marks_of(node)` is what one part says: its fits' limits as sizes (the core's `self.fit`), and each kit's own
(`Kit(step_marks=...)`). `put` writes marks on a product of an XCAF document and `taken` reads a product's back; a mark
names its faces by their places in `faces_of` its body, which copying, moving, writing and reading a body all keep.

A profile whose zone is shifted (ISO 1101's UZ) is not in OpenCascade's document: it is written into the file's text
(`finished`). Reading takes nothing but the faces from OpenCascade; what is said of them is read from the text
(`aicad.pmi_text`)."""
import re
from collections import Counter
from dataclasses import replace
from pathlib import Path

from OCP.BRepAdaptor import BRepAdaptor_Surface
from OCP.BRepBuilderAPI import BRepBuilderAPI_Transform
from OCP.IFSelect import IFSelect_RetDone
from OCP.OCP.collections import (
    Sequence_TDF_Label,  # OCP 8.0.1: no OCP.TDF.TDF_LabelSequence (OCCT-068)
)
from OCP.STEPCAFControl import STEPCAFControl_Reader, STEPCAFControl_Writer
from OCP.STEPControl import STEPControl_AsIs
from OCP.StepShape import StepShape_AdvancedFace
from OCP.TCollection import TCollection_AsciiString, TCollection_ExtendedString, TCollection_HAsciiString
from OCP.TDF import TDF_Tool
from OCP.TDocStd import TDocStd_Document
from OCP.TopLoc import TopLoc_Location
from OCP.XCAFApp import XCAFApp_Application
from OCP.XCAFDimTolObjects import (
    XCAFDimTolObjects_DatumObject, XCAFDimTolObjects_DimensionObject, XCAFDimTolObjects_DimensionType,
    XCAFDimTolObjects_GeomToleranceMatReqModif, XCAFDimTolObjects_GeomToleranceObject,
    XCAFDimTolObjects_GeomToleranceType, XCAFDimTolObjects_GeomToleranceTypeValue,
)
from OCP.XCAFDoc import XCAFDoc_Datum, XCAFDoc_Dimension, XCAFDoc_DocumentTool, XCAFDoc_GeomTolerance

from aicad.core.graph import Ref
from aicad.core.iso286 import limits
from aicad.core.part_joints import allow_covers
from aicad.kernel.common import quiet
from aicad.kernel.faces import bore_of, faces_of
from aicad.kit.output_section import each
from aicad.pmi_text import DatumFace, SizeMark, ZoneMark, said

SCHEMA = "AP242DIS"
KINDS = {"position": "Position", "profile": "ProfileOfSurface", "perpendicular": "Perpendicularity",
         "parallel": "Parallelism", "angular": "Angularity", "runout": "TotalRunout", "flat": "Flatness",
         "round": "Cylindricity"}  # aicad's word: OpenCascade's
_TYPE = {k: getattr(XCAFDimTolObjects_GeomToleranceType, f"XCAFDimTolObjects_GeomToleranceType_{v}")
         for k, v in KINDS.items()}
_FACE = re.compile(r"#(\d+)\s*=\s*ADVANCED_FACE\s*\(")
_DIAMETER = XCAFDimTolObjects_DimensionType.XCAFDimTolObjects_DimensionType_Size_Diameter
_ROUND_ZONE = XCAFDimTolObjects_GeomToleranceTypeValue.XCAFDimTolObjects_GeomToleranceTypeValue_Diameter
_MAX_MATERIAL = XCAFDimTolObjects_GeomToleranceMatReqModif.XCAFDimTolObjects_GeomToleranceMatReqModif_M



# --- what a part says ------------------------------------------------------------------------------------

def faces_named(node, target) -> list:
    """`(face, its tags)` for each face `target` (a feature, instance or face of `node`'s part) names on its placed
    body."""
    table = node.body.table.faces
    if isinstance(target, Ref):
        return [(key.face, table.get(key, ())) for key in node.faces(target)]
    return [(key.face, tags) for key, tags in table.items() if any(allow_covers(target, t) for t in tags)]


def places(node, named) -> tuple:
    """Where the faces `named` stand in `faces_of` the node's body: what a mark names them by."""
    return tuple(i for i, f in enumerate(faces_of(node.body.shape)) if any(f.IsSame(n) for n in named))


def fit_sizes(node) -> list:
    """`(face's place, the fit, diameter, upper, lower)` for each face of `node`'s part's fits, in the faces' order. A round
    two features share, each with its own fit (a seat beside a run of the same nominal diameter), is one face, of which no
    one size can be said: it is left out, never given a wrong one."""
    faces, found = faces_of(node.body.shape), {}
    for fit in node.part.declared_fits:
        for i in places(node, [f for f, _ in faces_named(node, fit.target)]):
            if (bore := bore_of(faces[i])) is not None and bore != fit.shaft:
                d = round(2 * BRepAdaptor_Surface(faces[i]).Cylinder().Radius(), 6)
                found.setdefault(i, {})[(d, *limits(fit.cls, d))] = fit
    return [(i, fit, *size) for i, said in sorted(found.items()) if len(said) == 1 for size, fit in said.items()]


def marks_of(node) -> tuple:
    """Everything `node`'s part says of its faces: its sizes, then each kit's marks."""
    if node.body is None:
        return ()
    said = [m for mark in each("step_marks") for m in mark(node)]
    if not said and not node.part.declared_fits:
        return ()
    sizes = [SizeMark((i,), *size) for i, _, *size in fit_sizes(node)]
    return tuple(dict.fromkeys((*sizes, *said)))  # two features on one face may say the same


# --- written ---------------------------------------------------------------------------------------------

def put(doc, label, marks) -> None:
    """Write `marks` on the product at `label`, each on its own faces of the shape there."""
    shapes, table = XCAFDoc_DocumentTool.ShapeTool_s(doc.Main()), XCAFDoc_DocumentTool.DimTolTool_s(doc.Main())
    faces = faces_of(shapes.GetShape_s(label))

    def on(places) -> Sequence_TDF_Label:
        found = Sequence_TDF_Label()
        for i in places:
            found.Append(shapes.AddSubShape(label, faces[i]))
        return found

    letters, own = {m.letter: m for m in marks if isinstance(m, DatumFace)}, entry(label)
    for m in marks:
        if isinstance(m, SizeMark):
            at, size = table.AddDimension(), XCAFDimTolObjects_DimensionObject()
            size.SetType(_DIAMETER)
            size.SetValue(m.value)
            size.SetUpperTolValue(m.upper)
            size.SetLowerTolValue(-m.lower)  # it writes this the other way round (OCCT-1082)
            XCAFDoc_Dimension.Set_s(at).SetObject(size)
            table.SetDimension(on(m.faces), Sequence_TDF_Label(), at)
        elif isinstance(m, ZoneMark):
            at, zone = table.AddGeomTolerance(), XCAFDimTolObjects_GeomToleranceObject()
            zone.SetType(_TYPE[m.kind])
            zone.SetValue(m.t)
            if m.round_zone:
                zone.SetTypeOfValue(_ROUND_ZONE)
            if m.mmc:
                zone.SetMaterialRequirementModifier(_MAX_MATERIAL)
            XCAFDoc_GeomTolerance.Set_s(at).SetObject(zone)
            table.SetGeomTolerance(on(m.faces), at)
            for place, system in enumerate(m.to, 1):
                for letter in system.split("-"):  # two datums at one place are one common datum
                    ref, datum = table.AddDatum(), XCAFDimTolObjects_DatumObject()
                    datum.SetName(TCollection_HAsciiString(f"{letter}@{own}"))  # OCCT-1081: `finished`
                    datum.SetPosition(place)
                    XCAFDoc_Datum.Set_s(ref).SetObject(datum)
                    table.SetDatum(on(letters[letter].faces), ref)
                    table.SetDatumToGeomTol(ref, at)


def unplaced(shape):
    """A copy of `shape` whose own placement is in its geometry: a document takes a placed shape apart, and its faces are
    then not the product's, so no mark finds them."""
    whole = shape.Located(TopLoc_Location())
    return BRepBuilderAPI_Transform(whole, shape.Location().Transformation(), True).Shape()


def one_part(shape, marks) -> STEPCAFControl_Writer:
    """A writer holding `shape` alone, one product, with its `marks`."""
    doc = TDocStd_Document(TCollection_ExtendedString("MDTV-XCAF"))
    XCAFApp_Application.GetApplication_s().InitDocument(doc)
    shapes = XCAFDoc_DocumentTool.ShapeTool_s(doc.Main())
    label = shapes.AddShape(unplaced(shape), False, False)
    put(doc, label, marks)
    writer = STEPCAFControl_Writer()
    writer.SetDimTolMode(True)
    writer.Transfer(doc, STEPControl_AsIs)
    return writer


_ZONE = re.compile(r"#\d+ ?= ?(?:\( ?GEOMETRIC|(?!PLUS_MINUS)[A-Z_]+)_TOLERANCE\([^;]*;")
_WIDTH = re.compile(r"TOLERANCE\('[^']*',(?:'[^']*'|\$),#(\d+)")


def finished(text: str, marks: list) -> str:
    """`text` (a STEP file) as `marks` (every mark `put` in it, in that order) have it: the zones' widths in mm, which
    OpenCascade calls metres when the file has no size (OCCT-1080); each datum by its letter alone (it takes two parts'
    datums of one letter for one datum, OCCT-1081, so `put` names them apart); and each shifted zone saying so, as an
    `UNEQUALLY_DISPOSED_GEOMETRIC_TOLERANCE`."""
    if marks:
        text = text.replace("SI_UNIT($,.METRE.)", "SI_UNIT(.MILLI.,.METRE.)")
        text = re.sub(r"'([A-Z])@[\d:]+'", r"'\1'", text)
    zones = [m for m in marks if isinstance(m, ZoneMark)]
    if not any(m.shift for m in zones):
        return text
    found = list(_ZONE.finditer(text))
    if len(found) != len(zones):
        raise RuntimeError(f"{len(zones)} tolerances were put in the STEP file and {len(found)} are in it")
    free = max(map(int, re.findall(r"^#(\d+)", text, re.M))) + 1
    out, end = [], 0
    for m, hit in zip(zones, found):
        if not m.shift:
            continue
        entity = hit.group()
        width = re.search(rf"^#{_WIDTH.search(entity).group(1)} ?= ?([^;]*);", text, re.M).group(1)
        close = entity.rindex(")")
        out += [text[end:hit.start()], entity[:close], f"UNEQUALLY_DISPOSED_GEOMETRIC_TOLERANCE(#{free}) );\n#{free} = ",
                re.sub(r"(LENGTH_MEASURE\()[^)]*", rf"\g<1>{m.shift!r}", width), ";"]
        end, free = hit.end(), free + 1
    return "".join(out) + text[end:]


# --- read back -------------------------------------------------------------------------------------------

def read(path) -> tuple | None:
    """`(document, its reader)` of the STEP file at `path`, names, colours, sizes and tolerances included; None for a file
    the kernel cannot read. The reader is kept: `taken` asks it which face is which."""
    doc = TDocStd_Document(TCollection_ExtendedString("MDTV-XCAF"))
    XCAFApp_Application.GetApplication_s().InitDocument(doc)
    reader = STEPCAFControl_Reader()
    for mode in (reader.SetNameMode, reader.SetColorMode, reader.SetGDTMode):
        mode(True)
    with quiet():
        fine = reader.ReadFile(str(path)) == IFSelect_RetDone and reader.Transfer(doc)
    return (doc, reader) if fine else None


def bodies(doc) -> list:
    """`[(label, shape)]`: the products of a document that are bodies, not assemblies, each once."""
    shapes, found = XCAFDoc_DocumentTool.ShapeTool_s(doc.Main()), Sequence_TDF_Label()
    shapes.GetShapes(found)
    every = [found.Value(i) for i in range(1, found.Length() + 1)]
    return [(at, shapes.GetShape_s(at)) for at in every if not shapes.IsAssembly_s(at) and not shapes.IsReference_s(at)]


def lost(path, marks) -> str | None:
    """What the STEP file at `path` says otherwise than `marks`, all those written in it: read back and compared, by all
    but which faces they are on. A tolerance silently wrong is worse than no file."""
    found = read(path)
    if found is None:
        return "it cannot be read back"
    got, notes = taken(*found, path)
    said, back = (Counter(replace(m, faces=len(m.faces)) for m in every)
                  for every in (marks, [m for its in got.values() for m in its]))
    wrong = [*(said - back), *(back - said)]
    return f"{wrong[0]} is not what was read back ({len(wrong)} such; {'; '.join(notes) or 'no notes'})" if wrong else None


def taken(doc, reader, path) -> tuple:
    """`({product label's entry: marks}, notes)` of a document read from the STEP file at `path` by `reader`: what every
    product's faces are said to be, read from the file's own text (`pmi_text.said`). `notes` says what was there and could
    not be used."""
    marks, notes = said(Path(path).read_bytes().decode("latin-1"))
    basic = reader.ChangeReader()
    model, transfer = basic.StepModel(), basic.WS().TransferReader()
    every = (model.Value(i) for i in range(1, model.NbEntities() + 1))
    number = {e: n for e, n in zip((e for e in every if isinstance(e, StepShape_AdvancedFace)),
                                   _FACE.findall(Path(path).read_bytes().decode("latin-1")), strict=True)}
    where = {}  # the file's number of a face: (its product, its place there)
    for label, shape in bodies(doc):
        for i, face in enumerate(faces_of(shape)):
            if (e := transfer.EntityFromShapeResult(face, 1)) in number:
                where[int(number[e])] = (entry(label), i)
    found: dict = {}
    for mark in marks:
        at = [where[n] for n in mark.faces if n in where]
        if len({name for name, _ in at}) != 1 or len(at) != len(mark.faces):
            notes.append(f"{_word(mark)}: not on the faces of one part")
            continue
        its, mark = found.setdefault(at[0][0], []), replace(mark, faces=tuple(sorted({i for _, i in at})))
        if mark not in its:
            its.append(mark)
    return found, notes


def _word(mark) -> str:
    return f"datum {mark.letter}" if isinstance(mark, DatumFace) else \
        f"diameter {mark.value:g}" if isinstance(mark, SizeMark) else f"{mark.kind} {mark.t:g}"


def entry(label) -> str:
    """A label's address in its document (`0:1:1:2`), the same for equal labels."""
    text = TCollection_AsciiString()
    TDF_Tool.Entry_s(label, text)
    return text.ToCString()

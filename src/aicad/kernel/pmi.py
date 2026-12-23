"""Sizes, datums and geometric tolerances in a STEP file, tied to the faces they are of (ISO 10303-242, "semantic PMI"):
what another CAD system, a CAM program or a measuring machine reads as data where a drawing gives it to a person.

`marks_of(node)` is what one part says: its fits' limits as sizes (the core's `self.fit`), and each kit's own
(`Kit(step_marks=...)`). `put` writes marks on a product of an XCAF document and `taken` reads a product's back; a mark
names its faces by their places in `faces_of` its body, which copying, moving, writing and reading a body all keep.

A profile whose zone is shifted (ISO 1101's UZ) is not in OpenCascade's document, only in its STEP model: it is written
into the file's text (`finished`) and read from the model."""
import re
from collections import Counter
from dataclasses import dataclass, replace

from OCP.BRepAdaptor import BRepAdaptor_Surface
from OCP.BRepBuilderAPI import BRepBuilderAPI_Transform
from OCP.IFSelect import IFSelect_RetDone
from OCP.OCP.collections import (
    Sequence_TDF_Label,  # OCP 8.0.1: no OCP.TDF.TDF_LabelSequence (OCCT-068)
)
from OCP.STEPCAFControl import STEPCAFControl_Reader, STEPCAFControl_Writer
from OCP.STEPControl import STEPControl_AsIs
from OCP.StepDimTol import StepDimTol_GeometricTolerance, StepDimTol_GeoTolAndGeoTolWthDatRefAndUneqDisGeoTol
from OCP.StepShape import (
    StepShape_DimensionalCharacteristicRepresentation, StepShape_DimensionalLocation, StepShape_DimensionalSize,
    StepShape_PlusMinusTolerance,
)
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

SCHEMA = "AP242DIS"
KINDS = {"position": "Position", "profile": "ProfileOfSurface", "perpendicular": "Perpendicularity",
         "parallel": "Parallelism", "angular": "Angularity", "runout": "TotalRunout", "flat": "Flatness",
         "round": "Cylindricity"}  # aicad's word: OpenCascade's
_TYPE = {k: getattr(XCAFDimTolObjects_GeomToleranceType, f"XCAFDimTolObjects_GeomToleranceType_{v}")
         for k, v in KINDS.items()}
_WORD = {v: k for k, v in _TYPE.items()}
_DIAMETER = XCAFDimTolObjects_DimensionType.XCAFDimTolObjects_DimensionType_Size_Diameter
_ROUND_ZONE = XCAFDimTolObjects_GeomToleranceTypeValue.XCAFDimTolObjects_GeomToleranceTypeValue_Diameter
_MAX_MATERIAL = XCAFDimTolObjects_GeomToleranceMatReqModif.XCAFDimTolObjects_GeomToleranceMatReqModif_M


@dataclass(frozen=True)
class SizeMark:
    """The diameter of the round `faces`, `value` mm between `lower` and `upper` from it."""

    faces: tuple
    value: float
    upper: float
    lower: float


@dataclass(frozen=True)
class DatumFace:
    """The `faces` that are datum `letter`."""

    faces: tuple
    letter: str


@dataclass(frozen=True)
class ZoneMark:
    """A geometric tolerance on `faces`: its `kind` (`KINDS`), the zone's width `t` mm (`round_zone`: a diameter), its
    datums `to` in order (`"A-B"`: one made of two), `mmc` and `shift` as `gdt` says them."""

    faces: tuple
    kind: str
    t: float
    round_zone: bool = False
    to: tuple = ()
    mmc: bool = False
    shift: float = 0.0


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


def _sizes(node) -> list:
    """The limits of `node`'s part's fits. A round two features share, each with its own fit (a seat beside a run of the
    same nominal diameter), is one face, which STEP can give one size only: it gets none, never a wrong one."""
    faces, found = faces_of(node.body.shape), {}
    for fit in node.part.declared_fits:
        for i in places(node, [f for f, _ in faces_named(node, fit.target)]):
            if (bore := bore_of(faces[i])) is not None and bore != fit.shaft:
                d = round(2 * BRepAdaptor_Surface(faces[i]).Cylinder().Radius(), 6)
                found.setdefault(i, set()).add((d, *limits(fit.cls, d)))
    return [SizeMark((i,), *next(iter(said))) for i, said in sorted(found.items()) if len(said) == 1]


def marks_of(node) -> tuple:
    """Everything `node`'s part says of its faces: its sizes, then each kit's marks."""
    if node.body is None:
        return ()
    said = [m for mark in each("step_marks") for m in mark(node)]
    if not said and not node.part.declared_fits:
        return ()
    return tuple(dict.fromkeys((*_sizes(node), *said)))  # two features on one face may say the same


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

def _labels(ask) -> list:
    found = Sequence_TDF_Label()
    ask(found)
    return [found.Value(i) for i in range(1, found.Length() + 1)]


def _entities(model) -> list:
    return [model.Value(i) for i in range(1, model.NbEntities() + 1)]


def _shifts(model) -> list:
    """The shift of every geometric tolerance of a reader's STEP model, in the file's order."""
    return [e.GetUnequallyDisposedGeometricTolerance().Displacement().ValueComponent()
            if isinstance(e, StepDimTol_GeoTolAndGeoTolWthDatRefAndUneqDisGeoTol) else 0.0
            for e in _entities(model) if isinstance(e, StepDimTol_GeometricTolerance)]


def _bounds(model) -> list:
    """`(value, upper, lower)` of every dimension of a reader's STEP model, in the file's order; None for one that is
    not a value with its deviations."""
    every, value, limits = _entities(model), {}, {}
    for e in every:
        if isinstance(e, StepShape_DimensionalCharacteristicRepresentation):
            held = e.Representation()
            items = [held.ItemsValue(i) for i in range(1, held.NbItems() + 1)]
            sizes = [i.GetMeasureWithUnit().ValueComponent() for i in items if hasattr(i, "GetMeasureWithUnit")]
            value[e.Dimension().Value()] = sizes[0] if len(sizes) == 1 else None
        elif isinstance(e, StepShape_PlusMinusTolerance) and (said := e.Range().ToleranceValue()) is not None:
            limits[e.TolerancedDimension().Value()] = [b.ValueComponent() for b in (said.UpperBound(), said.LowerBound())]
    dims = [e for e in every if isinstance(e, (StepShape_DimensionalSize, StepShape_DimensionalLocation))]
    return [tuple(round(v, 6) for v in (value[d], *limits[d])) if value.get(d) is not None and d in limits else None
            for d in dims]


def read(path) -> tuple | None:
    """`(document, its reader)` of the STEP file at `path`, names, colours, sizes and tolerances included; None for a file
    the kernel cannot read. The reader is kept: `taken` reads its model."""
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
    got, notes = taken(found[0], found[1].ChangeReader().StepModel())
    said, back = (Counter(replace(m, faces=len(m.faces)) for m in every)
                  for every in (marks, [m for its in got.values() for m in its]))
    wrong = [*(said - back), *(back - said)]
    return f"{wrong[0]} is not what was read back ({len(wrong)} such; {'; '.join(notes) or 'no notes'})" if wrong else None


def taken(doc, model) -> tuple:
    """`({product label's entry: marks}, notes)` of a document read from a STEP file, `model` its reader's: what every
    product's faces are said to be. `notes` says what was there and could not be used."""
    shapes, table = XCAFDoc_DocumentTool.ShapeTool_s(doc.Main()), XCAFDoc_DocumentTool.DimTolTool_s(doc.Main())
    found, notes, bodies = {}, [], {}

    def on(labels) -> tuple | None:
        """The product those sub-shapes are of, and where its faces they are stand in it."""
        parts = {entry(at.Father()): at.Father() for at in labels}
        if len(parts) != 1:
            return None
        (name, product), = parts.items()
        faces = bodies.setdefault(name, faces_of(shapes.GetShape_s(product)))
        mine = [f for at in labels for f in faces_of(shapes.GetShape_s(at))]
        return name, tuple(i for i, f in enumerate(faces) if any(f.IsSame(m) for m in mine))

    def said(label, what: str) -> tuple | None:
        first, second = Sequence_TDF_Label(), Sequence_TDF_Label()
        table.GetRefShapeLabel_s(label, first, second)
        at = on([first.Value(i) for i in range(1, first.Length() + 1)]) if second.Length() == 0 else None
        if at is None or not at[1]:
            notes.append(f"{what}: not on the faces of one part")
            return None
        return at

    def keep(name: str, mark) -> None:
        marks = found.setdefault(name, [])
        if mark not in marks:
            marks.append(mark)

    sizes, bounds = _labels(table.GetDimensionLabels), _bounds(model)  # (the document's own are wrong: OCCT-1082)
    if len(sizes) != len(bounds):
        notes.append(f"the limits of {len(sizes)} dimensions could not be matched to them: none is read")
        sizes = []
    for label, limit in zip(sizes, bounds):
        size = XCAFDoc_Dimension.Set_s(label).GetObject()
        what = f"dimension {size.GetType().name.rsplit('Type_', 1)[-1]} {size.GetValue():g}"
        if size.GetType() != _DIAMETER or limit is None:
            notes.append(f"{what}: only a diameter with its limits is read")
        elif (at := said(label, what)) is not None:
            keep(at[0], SizeMark(at[1], *limit))
    zones, shifts = _labels(table.GetGeomToleranceLabels), _shifts(model)
    if len(zones) != len(shifts):
        if any(shifts):
            notes.append("a shifted profile zone could not be matched to its face: every zone is read as centred")
        shifts = [0.0] * len(zones)
    for label, shift in zip(zones, shifts):
        zone = XCAFDoc_GeomTolerance.Set_s(label).GetObject()
        kind = _WORD.get(zone.GetType())
        what = f"{zone.GetType().name.rsplit('Type_', 1)[-1]} {zone.GetValue():g}"
        if kind is None:
            notes.append(f"{what}: aicad has no such tolerance")
            continue
        if (at := said(label, what)) is None:
            continue
        systems: dict = {}
        for ref in _labels(lambda seq, at=label: table.GetDatumWithObjectOfTolerLabels_s(at, seq)):
            datum = XCAFDoc_Datum.Set_s(ref).GetObject()
            letter = datum.GetName().ToCString()
            systems.setdefault(datum.GetPosition(), []).append(letter)
            its = Sequence_TDF_Label()
            table.GetRefShapeLabel_s(ref, its, Sequence_TDF_Label())
            where = on([its.Value(i) for i in range(1, its.Length() + 1)])
            if where is not None and where[1]:
                keep(where[0], DatumFace(where[1], letter))
            else:
                notes.append(f"datum {letter}: not on the faces of one part")
        keep(at[0], ZoneMark(at[1], kind, round(zone.GetValue(), 6), zone.GetTypeOfValue() == _ROUND_ZONE,
                             tuple("-".join(systems[k]) for k in sorted(systems)),
                             zone.GetMaterialRequirementModifier() == _MAX_MATERIAL, round(shift, 6)))
    return found, list(dict.fromkeys(notes))


def entry(label) -> str:
    """A label's address in its document (`0:1:1:2`), the same for equal labels."""
    text = TCollection_AsciiString()
    TDF_Tool.Entry_s(label, text)
    return text.ToCString()

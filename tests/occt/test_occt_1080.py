"""OCCT-1080: `STEPCAFControl_Writer` gives a geometric tolerance's width in metres when the file holds no dimension.

What: a 10 x 20 x 30mm box, one face parallel to datum A within 0.1, written as AP242 in mm.
Expected: `LENGTH_MEASURE_WITH_UNIT(LENGTH_MEASURE(0.1), <the file's millimetre>)`.
Actual: its unit is a new `SI_UNIT($,.METRE.)`: a zone 100mm wide to whoever reads the file. With a size anywhere in the
file the width takes that size's unit, the millimetre.

Pure OCP, no aicad import.
"""
import re
from importlib.metadata import PackageNotFoundError, version

from OCP.BRepPrimAPI import BRepPrimAPI_MakeBox
from OCP.Interface import Interface_Static
from OCP.OCP.collections import Sequence_TDF_Label
from OCP.STEPCAFControl import STEPCAFControl_Writer
from OCP.STEPControl import STEPControl_AsIs, STEPControl_Controller
from OCP.TCollection import TCollection_ExtendedString, TCollection_HAsciiString
from OCP.TDocStd import TDocStd_Document
from OCP.TopAbs import TopAbs_FACE
from OCP.TopExp import TopExp_Explorer
from OCP.XCAFApp import XCAFApp_Application
from OCP.XCAFDimTolObjects import (
    XCAFDimTolObjects_DatumObject, XCAFDimTolObjects_GeomToleranceObject, XCAFDimTolObjects_GeomToleranceType,
)
from OCP.XCAFDoc import XCAFDoc_Datum, XCAFDoc_DocumentTool, XCAFDoc_GeomTolerance

ENTRY = "OCCT-1080"
GUARD = "kernel/pmi.py `finished` makes every metre in the file a millimetre"


def occt_version() -> str:
    try:
        return f"cadquery-ocp {version('cadquery-ocp')}"
    except PackageNotFoundError:
        return "unknown"


FIXED = f"{ENTRY} appears fixed in this OCP version ({{}}): remove the guard ({GUARD}) and update the entry"


def written(tmp_path, parts: int) -> str:
    """The AP242 text of `parts` boxes, one face of each parallel to its own datum A within 0.1mm."""
    doc = TDocStd_Document(TCollection_ExtendedString("MDTV-XCAF"))
    XCAFApp_Application.GetApplication_s().InitDocument(doc)
    shapes = XCAFDoc_DocumentTool.ShapeTool_s(doc.Main())
    table = XCAFDoc_DocumentTool.DimTolTool_s(doc.Main())
    for i in range(parts):
        box = BRepPrimAPI_MakeBox(10.0 + i, 20.0, 30.0).Shape()
        label = shapes.AddShape(box, False, False)
        faces = TopExp_Explorer(box, TopAbs_FACE)
        on = []
        for _ in range(2):  # the two ends along x
            on.append(Sequence_TDF_Label())
            on[-1].Append(shapes.AddSubShape(label, faces.Current()))
            faces.Next()
        zone, at = XCAFDimTolObjects_GeomToleranceObject(), table.AddGeomTolerance()
        zone.SetType(XCAFDimTolObjects_GeomToleranceType.XCAFDimTolObjects_GeomToleranceType_Parallelism)
        zone.SetValue(0.1)
        XCAFDoc_GeomTolerance.Set_s(at).SetObject(zone)
        table.SetGeomTolerance(on[1], at)
        datum, ref = XCAFDimTolObjects_DatumObject(), table.AddDatum()
        datum.SetName(TCollection_HAsciiString("A"))
        datum.SetPosition(1)
        XCAFDoc_Datum.Set_s(ref).SetObject(datum)
        table.SetDatum(on[0], ref)
        table.SetDatumToGeomTol(ref, at)
    STEPControl_Controller.Init_s()
    before = {key: Interface_Static.CVal_s(key) for key in ("write.step.schema", "write.step.unit")}
    Interface_Static.SetCVal_s("write.step.schema", "AP242DIS")
    Interface_Static.SetCVal_s("write.step.unit", "MM")
    try:
        writer = STEPCAFControl_Writer()
        writer.SetDimTolMode(True)
        assert writer.Transfer(doc, STEPControl_AsIs)
        writer.Write(str(tmp_path / "out.step"))
    finally:
        for key, value in before.items():
            Interface_Static.SetCVal_s(key, value)
    return (tmp_path / "out.step").read_text()


def test_a_tolerance_with_no_size_beside_it_is_in_metres(tmp_path):
    text = " ".join(written(tmp_path, 1).split())
    unit = re.search(r"= LENGTH_MEASURE_WITH_UNIT\(LENGTH_MEASURE\(0\.1\),(#\d+)\)", text).group(1)
    entity = re.search(rf"{unit} = ([^;]*);", text).group(1)
    assert "SI_UNIT(.MILLI.,.METRE.)" in text  # the shape's
    assert "SI_UNIT($,.METRE.)" in entity, FIXED.format(occt_version())

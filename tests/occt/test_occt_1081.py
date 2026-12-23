"""OCCT-1081: `STEPCAFControl_Writer` takes the datums of one letter on two parts for one datum.

What: two boxes in one document, each with a face parallel to its own datum A, written as AP242.
Expected: two `DATUM` entities, each of its own product.
Actual: one, of the first product: the second part's tolerance is measured from a face of the first.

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

ENTRY = "OCCT-1081"
GUARD = "kernel/pmi.py `put` names each part's datums apart and `finished` takes the names off again"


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


def test_two_parts_share_the_first_ones_datum(tmp_path):
    text = " ".join(written(tmp_path, 2).split())
    assert text.count("PARALLELISM_TOLERANCE") == 2
    assert len(re.findall(r"= DATUM\(", text)) == 1, FIXED.format(occt_version())

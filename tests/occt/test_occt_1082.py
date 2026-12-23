"""OCCT-1082: a dimension's lower limit goes to STEP with its sign turned, and comes back with none.

What: a 20mm diameter written with `SetLowerTolValue(0.002)` (a k6 shaft, +0.015/+0.002) as AP242, and files of
20 +0.015/+0.002 and 20 0/-0.013 read.
Expected: `LOWER_BOUND` 0.002 in the file; +0.002 and -0.013 read.
Actual: `STEPCAFControl_Writer` writes -0.002, a limit on the other side of the nominal size, and `STEPCAFControl_Reader`
gives 0.002 and 0.013: the two together look right for a k6 and hide both.

Pure OCP, no aicad import.
"""
from importlib.metadata import PackageNotFoundError, version

import pytest
from OCP.BRepPrimAPI import BRepPrimAPI_MakeCylinder
from OCP.Interface import Interface_Static
from OCP.OCP.collections import Sequence_TDF_Label
from OCP.STEPCAFControl import STEPCAFControl_Reader, STEPCAFControl_Writer
from OCP.STEPControl import STEPControl_AsIs, STEPControl_Controller
from OCP.StepShape import StepShape_PlusMinusTolerance
from OCP.TCollection import TCollection_ExtendedString
from OCP.TDocStd import TDocStd_Document
from OCP.TopAbs import TopAbs_FACE
from OCP.TopExp import TopExp_Explorer
from OCP.XCAFApp import XCAFApp_Application
from OCP.XCAFDimTolObjects import XCAFDimTolObjects_DimensionObject, XCAFDimTolObjects_DimensionType
from OCP.XCAFDoc import XCAFDoc_Dimension, XCAFDoc_DocumentTool

ENTRY = "OCCT-1082"
GUARD = "kernel/pmi.py `put` turns the lower limit's sign and `pmi_text.py` reads the limits from the file's text"


def occt_version() -> str:
    try:
        return f"cadquery-ocp {version('cadquery-ocp')}"
    except PackageNotFoundError:
        return "unknown"


FIXED = f"{ENTRY} appears fixed in this OCP version ({{}}): remove the guard ({GUARD}) and update the entry"


def document() -> TDocStd_Document:
    doc = TDocStd_Document(TCollection_ExtendedString("MDTV-XCAF"))
    XCAFApp_Application.GetApplication_s().InitDocument(doc)
    return doc


def through_step(tmp_path, upper: float, lower: float) -> tuple:
    """`(the file's lower bound, the reader's)` of a 20mm diameter given `upper` and `lower`."""
    doc, rod = document(), BRepPrimAPI_MakeCylinder(10.0, 20.0).Shape()
    shapes = XCAFDoc_DocumentTool.ShapeTool_s(doc.Main())
    table = XCAFDoc_DocumentTool.DimTolTool_s(doc.Main())
    label, on = shapes.AddShape(rod, False, False), Sequence_TDF_Label()
    on.Append(shapes.AddSubShape(label, TopExp_Explorer(rod, TopAbs_FACE).Current()))
    size, at = XCAFDimTolObjects_DimensionObject(), table.AddDimension()
    size.SetType(XCAFDimTolObjects_DimensionType.XCAFDimTolObjects_DimensionType_Size_Diameter)
    size.SetValue(20.0)
    size.SetUpperTolValue(upper)
    size.SetLowerTolValue(lower)
    XCAFDoc_Dimension.Set_s(at).SetObject(size)
    table.SetDimension(on, Sequence_TDF_Label(), at)
    STEPControl_Controller.Init_s()
    before = Interface_Static.CVal_s("write.step.schema")
    Interface_Static.SetCVal_s("write.step.schema", "AP242DIS")
    try:
        writer = STEPCAFControl_Writer()
        writer.SetDimTolMode(True)
        assert writer.Transfer(doc, STEPControl_AsIs)
        writer.Write(str(tmp_path / "out.step"))
    finally:
        Interface_Static.SetCVal_s("write.step.schema", before)
    back, reader = document(), STEPCAFControl_Reader()
    reader.SetGDTMode(True)
    reader.ReadFile(str(tmp_path / "out.step"))
    assert reader.Transfer(back)
    model = reader.ChangeReader().StepModel()
    limits, = (e for e in map(model.Value, range(1, model.NbEntities() + 1))
               if isinstance(e, StepShape_PlusMinusTolerance))
    found = Sequence_TDF_Label()
    XCAFDoc_DocumentTool.DimTolTool_s(back.Main()).GetDimensionLabels(found)
    read = XCAFDoc_Dimension.Set_s(found.Value(1)).GetObject()
    return limits.Range().ToleranceValue().LowerBound().ValueComponent(), read.GetLowerTolValue()


def test_the_lower_limit_is_written_with_its_sign_turned(tmp_path):
    written, _ = through_step(tmp_path, 0.015, 0.002)
    assert written == pytest.approx(-0.002), FIXED.format(occt_version())


def test_the_lower_limit_is_read_without_its_sign(tmp_path):
    written, read = through_step(tmp_path, 0.0, 0.013)
    assert written == pytest.approx(-0.013)  # as a h6 shaft's should be
    assert read == pytest.approx(0.013), FIXED.format(occt_version())

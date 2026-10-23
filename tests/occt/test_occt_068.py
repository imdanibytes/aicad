"""OCCT-068: OCP 8.0.1 binds `XCAFDoc_ColorTool.GetColor` for a shape only, and has no `OCP.TDF.TDF_LabelSequence`.

What: an XCAF document's colour read back by its product's label, and the label sequence `GetFreeShapes` fills.
Expected: OCCT's C++ API: `GetColor(const TDF_Label&, XCAFDoc_ColorType, Quantity_Color&)` and `TDF_LabelSequence`
in `TDF`.
Actual: `GetColor(label, XCAFDoc_ColorGen, colour)` raises `TypeError` (only the `TopoDS_Shape` overloads and the static
`GetColor_s(colour_label, colour)` are bound); `hasattr(OCP.TDF, "TDF_LabelSequence")` is False, and the sequence is
`OCP.OCP.collections.Sequence_TDF_Label`.

Pure OCP, no aicad import. It is OCP's binding, not OCCT's C++.
"""
from importlib.metadata import PackageNotFoundError, version

import OCP.TDF
import pytest
from OCP.BRepPrimAPI import BRepPrimAPI_MakeBox
from OCP.OCP.collections import Sequence_TDF_Label
from OCP.Quantity import Quantity_Color, Quantity_TOC_sRGB
from OCP.TCollection import TCollection_ExtendedString
from OCP.TDocStd import TDocStd_Document
from OCP.XCAFApp import XCAFApp_Application
from OCP.XCAFDoc import XCAFDoc_ColorGen, XCAFDoc_DocumentTool

ENTRY = "OCCT-068"
GUARD = "kernel/xcaf.py imports Sequence_TDF_Label from OCP.OCP.collections and reads colours by shape"


def occt_version() -> str:
    try:
        return f"cadquery-ocp {version('cadquery-ocp')}"
    except PackageNotFoundError:
        return "unknown"


FIXED = f"{ENTRY} appears fixed in this OCP version ({{}}): remove the guard ({GUARD}) and update the entry"


def test_the_label_sequence_is_not_in_tdf():
    assert not hasattr(OCP.TDF, "TDF_LabelSequence"), FIXED.format(occt_version())
    assert Sequence_TDF_Label().Length() == 0


def test_get_color_by_label_is_unbound_and_by_shape_works():
    doc = TDocStd_Document(TCollection_ExtendedString("MDTV-XCAF"))
    XCAFApp_Application.GetApplication_s().InitDocument(doc)
    shapes = XCAFDoc_DocumentTool.ShapeTool_s(doc.Main())
    colours = XCAFDoc_DocumentTool.ColorTool_s(doc.Main())
    box = BRepPrimAPI_MakeBox(10, 10, 10).Shape()
    label = shapes.AddShape(box, False, False)
    colours.SetColor(label, Quantity_Color(0.2, 0.4, 0.6, Quantity_TOC_sRGB), XCAFDoc_ColorGen)
    got = Quantity_Color()
    try:
        colours.GetColor(label, XCAFDoc_ColorGen, got)
        bound = True
    except TypeError as err:
        bound = False
        assert "incompatible function arguments" in str(err)
    assert not bound, FIXED.format(occt_version())
    assert colours.GetColor(box, XCAFDoc_ColorGen, got)  # the shape overload, which aicad uses
    assert got.Values(Quantity_TOC_sRGB) == pytest.approx((0.2, 0.4, 0.6), abs=1e-6)

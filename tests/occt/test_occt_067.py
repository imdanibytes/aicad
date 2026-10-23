"""OCCT-067 (aicad-level: a colour set on a compound's product reads back on its solids, never on the compound).

What: a compound of two boxes added as one XCAF product (`AddShape(compound, False, False)`: a simple shape, not an
assembly), coloured with `XCAFDoc_ColorGen`, written by `STEPCAFControl_Writer` and read back by
`STEPCAFControl_Reader`. A cable's body in aicad is such a compound.
Expected (as aicad's first read-back assumed): `ColorTool.GetColor(product shape, XCAFDoc_ColorGen, c)` True on the
read-back product.
Actual: STEP has no style for a compound, so the writer styles each solid (two STYLED_ITEMs) and the reader puts the
colour on each solid: `GetColor` on the compound is False for ColorGen and ColorSurf, and True, with the colour, on each
of its solids. Setting the colour on each solid's sub-shape label as well changes nothing. A viewer shows the colour;
only a reader asking the compound misses it. Documented STEP behaviour, so aicad-level: aicad reads a compound
product's colour from its solids.

Pure OCP, no aicad import; no crash, so it runs in pytest's process.
"""
import os
import tempfile
from importlib.metadata import PackageNotFoundError, version

import pytest
from OCP.BRep import BRep_Builder
from OCP.BRepPrimAPI import BRepPrimAPI_MakeBox
from OCP.gp import gp_Trsf, gp_Vec
from OCP.IFSelect import IFSelect_RetDone
from OCP.OCP.collections import Sequence_TDF_Label
from OCP.Quantity import Quantity_Color, Quantity_TOC_sRGB
from OCP.STEPCAFControl import STEPCAFControl_Reader, STEPCAFControl_Writer
from OCP.STEPControl import STEPControl_AsIs, STEPControl_Controller
from OCP.TCollection import TCollection_ExtendedString
from OCP.TDF import TDF_Label
from OCP.TDocStd import TDocStd_Document
from OCP.TopAbs import TopAbs_COMPOUND, TopAbs_SOLID
from OCP.TopExp import TopExp_Explorer
from OCP.TopLoc import TopLoc_Location
from OCP.TopoDS import TopoDS_Compound
from OCP.XCAFApp import XCAFApp_Application
from OCP.XCAFDoc import XCAFDoc_ColorGen, XCAFDoc_ColorSurf, XCAFDoc_DocumentTool

ENTRY = "OCCT-067"
GUARD = "aicad.kernel.xcaf._colour_leaves (a compound product's colour read from its solids)"
RGB = (0.2, 0.4, 0.6)


def occt_version() -> str:
    try:
        return f"cadquery-ocp {version('cadquery-ocp')}"
    except PackageNotFoundError:
        return "unknown"


def _doc():
    doc = TDocStd_Document(TCollection_ExtendedString("MDTV-XCAF"))
    XCAFApp_Application.GetApplication_s().InitDocument(doc)
    return doc, XCAFDoc_DocumentTool.ShapeTool_s(doc.Main()), XCAFDoc_DocumentTool.ColorTool_s(doc.Main())


def _solids(shape):
    out, explorer = [], TopExp_Explorer(shape, TopAbs_SOLID)
    while explorer.More():
        out.append(explorer.Current())
        explorer.Next()
    return out


def _round_trip(on_solids: bool):
    """`(compound has a colour, [each solid's sRGB or None], STYLED_ITEMs written)` after a write and a read."""
    doc, shapes, colours = _doc()
    compound, builder = TopoDS_Compound(), BRep_Builder()
    builder.MakeCompound(compound)
    builder.Add(compound, BRepPrimAPI_MakeBox(10, 10, 10).Shape())
    move = gp_Trsf()
    move.SetTranslation(gp_Vec(20, 0, 0))
    builder.Add(compound, BRepPrimAPI_MakeBox(5, 5, 5).Shape().Moved(TopLoc_Location(move)))
    top = shapes.NewShape()
    product = shapes.AddShape(compound, False, False)
    colour = Quantity_Color(*RGB, Quantity_TOC_sRGB)
    colours.SetColor(product, colour, XCAFDoc_ColorGen)
    if on_solids:
        for solid in _solids(compound):
            colours.SetColor(shapes.AddSubShape(product, solid), colour, XCAFDoc_ColorGen)
    shapes.AddComponent(top, product, TopLoc_Location())
    shapes.UpdateAssemblies()
    STEPControl_Controller.Init_s()
    writer = STEPCAFControl_Writer()
    writer.SetColorMode(True)
    assert writer.Transfer(doc, STEPControl_AsIs)
    fd, path = tempfile.mkstemp(suffix=".step")
    os.close(fd)
    try:
        assert writer.Write(path) == IFSelect_RetDone
        with open(path) as f:
            styled = f.read().count("STYLED_ITEM(")
        back, shapes2, colours2 = _doc()
        reader = STEPCAFControl_Reader()
        reader.SetColorMode(True)
        assert reader.ReadFile(path) == IFSelect_RetDone and reader.Transfer(back)
    finally:
        os.unlink(path)
    free, components, ref = Sequence_TDF_Label(), Sequence_TDF_Label(), TDF_Label()
    shapes2.GetFreeShapes(free)
    shapes2.GetComponents_s(free.Value(1), components, False)
    shapes2.GetReferredShape_s(components.Value(1), ref)
    shape = shapes2.GetShape_s(ref)
    assert shape.ShapeType() == TopAbs_COMPOUND
    got = Quantity_Color()
    on_compound = colours2.GetColor(shape, XCAFDoc_ColorGen, got) or colours2.GetColor(shape, XCAFDoc_ColorSurf, got)
    each = []
    for solid in _solids(shape):
        c = Quantity_Color()
        each.append(c.Values(Quantity_TOC_sRGB) if colours2.GetColor(solid, XCAFDoc_ColorGen, c)
                    or colours2.GetColor(solid, XCAFDoc_ColorSurf, c) else None)
    return on_compound, each, styled


@pytest.mark.parametrize("on_solids", [False, True], ids=["on the product", "on the product and each solid"])
def test_a_compound_products_colour_reads_back_on_its_solids_only(on_solids):
    on_compound, each, styled = _round_trip(on_solids)
    fixed = (f"{ENTRY} appears fixed in this OCCT version ({occt_version()}): the compound reads its colour back; "
             f"re-check the guard ({GUARD}) and update the entry")
    assert not on_compound, fixed
    assert styled == 2 and len(each) == 2, (styled, each)
    assert all(c is not None and c == pytest.approx(RGB, abs=1e-6) for c in each), each

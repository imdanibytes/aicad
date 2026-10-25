"""OCCT-081: `STEPCAFControl_Writer` names two components of one product at the empty location, in two assemblies,
as one: the second's name lands on the first NAUO and the second NAUO is left unnamed.

What: an XCAF document of a box product `P` and two sub-assemblies `S0`, `S1` (placed apart in `Top`), each holding
`P` as a component at `TopLoc_Location()` (the empty location), the components named `own0` and `own1`; written with
names on, read back with `STEPCAFControl_Reader`.
Expected: the NAUOs under `S0` and `S1` named `own0` and `own1`, as the components are.
Actual: the writer keys the component names on the located shape, and the two components are the same located shape
(one `TShape`, the empty location), so the NAUO under `S0` is named `own1` and the one under `S1` is unnamed (the
reader then names it by its id). With an identity location made from a `gp_Trsf` (`TopLoc_Location(gp_Trsf())`, a
datum of its own each time) both are named right, which is aicad's guard.

Pure OCP, no aicad import; no crash, so it runs in pytest's process. The test passes while the bug is there.
"""
import os
import tempfile
from importlib.metadata import PackageNotFoundError, version

from OCP.BRepPrimAPI import BRepPrimAPI_MakeBox
from OCP.gp import gp_Trsf, gp_Vec
from OCP.IFSelect import IFSelect_RetDone
from OCP.OCP.collections import Sequence_TDF_Label
from OCP.STEPCAFControl import STEPCAFControl_Reader, STEPCAFControl_Writer
from OCP.STEPControl import STEPControl_AsIs, STEPControl_Controller
from OCP.TCollection import TCollection_AsciiString, TCollection_ExtendedString
from OCP.TDataStd import TDataStd_Name
from OCP.TDF import TDF_Label
from OCP.TDocStd import TDocStd_Document
from OCP.TopLoc import TopLoc_Location
from OCP.XCAFApp import XCAFApp_Application
from OCP.XCAFDoc import XCAFDoc_DocumentTool

ENTRY = "OCCT-081"
GUARD = "aicad.kernel.xcaf.build_doc's own-body TopLoc_Location(gp_Trsf())"


def occt_version() -> str:
    try:
        return f"cadquery-ocp {version('cadquery-ocp')}"
    except PackageNotFoundError:
        return "unknown"


def _named(label, name):
    TDataStd_Name.Set_s(label, TCollection_ExtendedString(name))
    return label


def _name(label) -> str:
    attr = TDataStd_Name()
    return TCollection_AsciiString(attr.Get()).ToCString() if label.FindAttribute(TDataStd_Name.GetID_s(), attr) else ""


def _round_trip(location) -> list[tuple[str, str]]:
    """`[(sub-assembly, its component's name)]` read back, `location()` making each component's location."""
    doc = TDocStd_Document(TCollection_ExtendedString("MDTV-XCAF"))
    XCAFApp_Application.GetApplication_s().InitDocument(doc)
    shapes = XCAFDoc_DocumentTool.ShapeTool_s(doc.Main())
    shapes.SetAutoNaming_s(False)
    part = _named(shapes.AddShape(BRepPrimAPI_MakeBox(10, 10, 10).Shape(), False, False), "P")
    top = _named(shapes.NewShape(), "Top")
    for i in range(2):
        sub = _named(shapes.NewShape(), f"S{i}")
        _named(shapes.AddComponent(sub, part, location()), f"own{i}")
        move = gp_Trsf()
        move.SetTranslation(gp_Vec(100 * i, 0, 0))
        _named(shapes.AddComponent(top, sub, TopLoc_Location(move)), f"sub{i}")
    shapes.UpdateAssemblies()
    STEPControl_Controller.Init_s()
    writer = STEPCAFControl_Writer()
    writer.SetNameMode(True)
    writer.SetColorMode(False)
    assert writer.Transfer(doc, STEPControl_AsIs)
    fd, path = tempfile.mkstemp(suffix=".step")
    os.close(fd)
    try:
        assert writer.Write(path) == IFSelect_RetDone
        back = TDocStd_Document(TCollection_ExtendedString("MDTV-XCAF"))
        XCAFApp_Application.GetApplication_s().InitDocument(back)
        reader = STEPCAFControl_Reader()
        reader.SetNameMode(True)
        assert reader.ReadFile(path) == IFSelect_RetDone and reader.Transfer(back)
    finally:
        os.unlink(path)
    tool = XCAFDoc_DocumentTool.ShapeTool_s(back.Main())
    free, subs = Sequence_TDF_Label(), Sequence_TDF_Label()
    tool.GetFreeShapes(free)
    tool.GetComponents_s(free.Value(1), subs, False)
    out = []
    for i in range(1, subs.Length() + 1):
        ref, own = TDF_Label(), Sequence_TDF_Label()
        tool.GetReferredShape_s(subs.Value(i), ref)
        tool.GetComponents_s(ref, own, False)
        out.append((_name(ref), _name(own.Value(1))))
    return out


def test_two_components_at_the_empty_location_are_named_as_one():
    got = _round_trip(TopLoc_Location)
    fixed = (f"{ENTRY} appears fixed in this OCCT version ({occt_version()}): the guard ({GUARD}) may stay, but "
             f"update the entry (read back {got})")
    assert got[0] == ("S0", "own1"), fixed  # the second component's name, on the first NAUO
    assert got[1][0] == "S1" and got[1][1] != "own1", fixed  # the second NAUO unnamed (named by its id)


def test_an_identity_location_from_a_trsf_is_named_right():
    assert _round_trip(lambda: TopLoc_Location(gp_Trsf())) == [("S0", "own0"), ("S1", "own1")]

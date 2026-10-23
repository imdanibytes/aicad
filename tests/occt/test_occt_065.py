"""OCCT-065: `STEPCAFControl_Writer` numbers each NEXT_ASSEMBLY_USAGE_OCCURRENCE's id from a process-wide counter.

What: one XCAF assembly of two named boxes (its labels named, no colours) written twice in one process by two fresh
`STEPCAFControl_Writer`s.
Expected: identical files, as for any deterministic writer.
Actual: the files differ only in `NEXT_ASSEMBLY_USAGE_OCCURRENCE('<n>'`: the first write numbers them 1, 2, the second
carries on from the counter (3, 4), so a second write in one process never gives the first's bytes.

Pure OCP, no aicad import; no crash, so it runs in pytest's process. The test passes while the counter is process-wide.
"""
import os
import re
import tempfile
from importlib.metadata import PackageNotFoundError, version

from OCP.BRepPrimAPI import BRepPrimAPI_MakeBox
from OCP.gp import gp_Trsf, gp_Vec
from OCP.IFSelect import IFSelect_RetDone
from OCP.STEPCAFControl import STEPCAFControl_Writer
from OCP.STEPControl import STEPControl_AsIs, STEPControl_Controller
from OCP.TCollection import TCollection_ExtendedString
from OCP.TDataStd import TDataStd_Name
from OCP.TDocStd import TDocStd_Document
from OCP.TopLoc import TopLoc_Location
from OCP.XCAFApp import XCAFApp_Application
from OCP.XCAFDoc import XCAFDoc_DocumentTool

ENTRY = "OCCT-065"
GUARD = "aicad.fab.canon.renumber_nauo"
NAUO = re.compile(r"NEXT_ASSEMBLY_USAGE_OCCURRENCE\('(\d+)'")


def occt_version() -> str:
    try:
        return f"cadquery-ocp {version('cadquery-ocp')}"
    except PackageNotFoundError:
        return "unknown"


def _named(label, name):
    TDataStd_Name.Set_s(label, TCollection_ExtendedString(name))
    return label


def _write() -> str:
    doc = TDocStd_Document(TCollection_ExtendedString("MDTV-XCAF"))
    XCAFApp_Application.GetApplication_s().InitDocument(doc)
    shapes = XCAFDoc_DocumentTool.ShapeTool_s(doc.Main())
    shapes.SetAutoNaming_s(False)
    top = _named(shapes.NewShape(), "top")
    a = _named(shapes.AddShape(BRepPrimAPI_MakeBox(10, 10, 10).Shape(), False, False), "a")
    b = _named(shapes.AddShape(BRepPrimAPI_MakeBox(5, 5, 5).Shape(), False, False), "b")
    move = gp_Trsf()
    move.SetTranslation(gp_Vec(20, 0, 0))
    _named(shapes.AddComponent(top, a, TopLoc_Location()), "top.a")
    _named(shapes.AddComponent(top, b, TopLoc_Location(move)), "top.b")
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
        with open(path) as f:
            return f.read()
    finally:
        os.unlink(path)


def test_a_second_write_in_one_process_numbers_its_nauos_on_from_the_first():
    first, second = _write(), _write()
    ids = [[int(n) for n in NAUO.findall(t)] for t in (first, second)]
    assert len(ids[0]) == len(ids[1]) == 2, ids
    fixed = (f"{ENTRY} appears fixed in this OCCT version ({occt_version()}): remove the guard ({GUARD}) and update "
             f"the entry (NAUO ids {ids})")
    assert ids[1][0] > ids[0][0], fixed
    # everything else is the same: only the counter's digits differ
    assert NAUO.sub("NAUO(", first) == NAUO.sub("NAUO(", second)

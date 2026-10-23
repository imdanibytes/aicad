"""OCCT-066: `STEPCAFControl_Writer` writes the colour block (STYLED_ITEM, PRESENTATION_STYLE_ASSIGNMENT, COLOUR_RGB,
...) in an order that depends on the process.

What: one XCAF assembly of two named boxes, each product coloured (`XCAFDoc_ColorGen`), written by
`STEPCAFControl_Writer` in fresh subprocesses.
Expected: identical files from identical documents.
Actual (the header's time stamp fixed): the text is identical up to the colour block (its presentation
representation, then the first STYLED_ITEM) and differs after it: the style entities come out of a map
keyed on shape pointers, so their order, and so their entity numbers, change from one process to the next (4 distinct
files in 5 runs, measured on Linux x86_64).

Pure OCP, no aicad import. Each write runs in its own subprocess, so the pointers differ as they do between two
`aicad export` runs. If 5 runs agree, the test skips: the order is a pointer's, so it is not certain to differ.
"""
import subprocess
import sys
from importlib.metadata import PackageNotFoundError, version

import pytest

ENTRY = "OCCT-066"
GUARD = "aicad.fab.canon.canonical_tail"
RUNS = 5


def occt_version() -> str:
    try:
        return f"cadquery-ocp {version('cadquery-ocp')}"
    except PackageNotFoundError:
        return "unknown"


SCRIPT = """
import os, sys, tempfile
from OCP.APIHeaderSection import APIHeaderSection_MakeHeader
from OCP.BRepPrimAPI import BRepPrimAPI_MakeBox
from OCP.IFSelect import IFSelect_RetDone
from OCP.Quantity import Quantity_Color, Quantity_TOC_sRGB
from OCP.STEPCAFControl import STEPCAFControl_Writer
from OCP.STEPControl import STEPControl_AsIs, STEPControl_Controller
from OCP.TCollection import TCollection_ExtendedString, TCollection_HAsciiString
from OCP.TDataStd import TDataStd_Name
from OCP.TDocStd import TDocStd_Document
from OCP.TopLoc import TopLoc_Location
from OCP.XCAFApp import XCAFApp_Application
from OCP.XCAFDoc import XCAFDoc_ColorGen, XCAFDoc_DocumentTool
from OCP.gp import gp_Trsf, gp_Vec

def named(label, name):
    TDataStd_Name.Set_s(label, TCollection_ExtendedString(name))
    return label

doc = TDocStd_Document(TCollection_ExtendedString("MDTV-XCAF"))
XCAFApp_Application.GetApplication_s().InitDocument(doc)
shapes = XCAFDoc_DocumentTool.ShapeTool_s(doc.Main())
colours = XCAFDoc_DocumentTool.ColorTool_s(doc.Main())
shapes.SetAutoNaming_s(False)
top = named(shapes.NewShape(), "top")
a = named(shapes.AddShape(BRepPrimAPI_MakeBox(10, 10, 10).Shape(), False, False), "a")
b = named(shapes.AddShape(BRepPrimAPI_MakeBox(5, 5, 5).Shape(), False, False), "b")
colours.SetColor(a, Quantity_Color(0.2, 0.4, 0.6, Quantity_TOC_sRGB), XCAFDoc_ColorGen)
colours.SetColor(b, Quantity_Color(0.9, 0.5, 0.1, Quantity_TOC_sRGB), XCAFDoc_ColorGen)
move = gp_Trsf()
move.SetTranslation(gp_Vec(20, 0, 0))
named(shapes.AddComponent(top, a, TopLoc_Location()), "top.a")
named(shapes.AddComponent(top, b, TopLoc_Location(move)), "top.b")
shapes.UpdateAssemblies()
STEPControl_Controller.Init_s()
writer = STEPCAFControl_Writer()
writer.SetNameMode(True)
writer.SetColorMode(True)
assert writer.Transfer(doc, STEPControl_AsIs)
header = APIHeaderSection_MakeHeader(writer.ChangeWriter().Model())
header.SetTimeStamp(TCollection_HAsciiString("2000-01-01T00:00:00"))
fd, path = tempfile.mkstemp(suffix=".step")
os.close(fd)
assert writer.Write(path) == IFSelect_RetDone
with open(path) as f:
    text = f.read()
os.unlink(path)
sys.stderr.write("@@FILE@@" + text)
"""


def _write() -> str:
    proc = subprocess.run([sys.executable, "-c", SCRIPT], capture_output=True, text=True, timeout=120, check=False)
    assert proc.returncode == 0, proc.stderr[-2000:]
    return proc.stderr.split("@@FILE@@", 1)[1]


def _head(text: str) -> str:
    """The text before the colour block: before its first entity (the presentation representation that lists the
    styled items, or the first STYLED_ITEM)."""
    cut = min(text.index(k) for k in ("MECHANICAL_DESIGN_GEOMETRIC_PRESENTATION_REPRESENTATION", "STYLED_ITEM("))
    return text[:cut].rsplit("\n", 1)[0]


def test_two_processes_write_the_colour_block_in_different_orders():
    texts = [_write() for _ in range(RUNS)]
    heads = {_head(t) for t in texts}
    assert len(heads) == 1, "the text before the colour block differs between processes"
    if len(set(texts)) == 1:
        pytest.skip(f"{ENTRY} not reproduced in {RUNS} runs (pointer order); if it never is again on "
                    f"{occt_version()}, remove the guard ({GUARD}) and update the entry")
    assert all(t.count("STYLED_ITEM") == texts[0].count("STYLED_ITEM") for t in texts)  # same content, other order

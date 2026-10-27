"""OCCT-200: `BRepOffsetAPI_MakeDraft` raises `Standard_OutOfRange` ("NCollection_Array1::Value") drafting the outline
of a font's "C" (DejaVu Sans Bold), where the "I", "O", "S" and "D" of the same font draft.

What: DejaVu Sans Bold (matplotlib's copy) registered with `Font_FontMgr`; the glyph "C" at 10mm rendered by
`StdPrs_BRepFont::RenderGlyph` (one planar face in z = 0); its outer wire swept by `MakeDraft` along +z at 2deg
(right corners, `SetDraft(True)`) up to the plane z = 1.
Expected: a drafted sweep of the outline, as for the other letters.
Actual: `Perform` raises `Standard_OutOfRange`.
The input it was found on: the drill housing's lettering (`examples/drill`), drafted for its mould, 2026-10-27.

Pure OCP (and the font file), no aicad import.
"""
import math
import os
from importlib.metadata import PackageNotFoundError, version

import pytest
from OCP.BRepBuilderAPI import BRepBuilderAPI_MakeFace, BRepBuilderAPI_RightCorner
from OCP.BRepOffsetAPI import BRepOffsetAPI_MakeDraft
from OCP.BRepTools import BRepTools
from OCP.Font import Font_FA_Bold, Font_FontMgr
from OCP.gp import gp_Dir, gp_Pln, gp_Pnt
from OCP.NCollection import NCollection_String
from OCP.StdPrs import StdPrs_BRepFont
from OCP.TopAbs import TopAbs_FACE
from OCP.TopExp import TopExp_Explorer
from OCP.TopoDS import TopoDS

ENTRY = "OCCT-200"
GUARD = "kernel/lettering.py `glyph_prism` and core/features.py `Extrude` (both refuse a tapered text sketch, naming OCCT-200)"
mpl = pytest.importorskip("matplotlib")


def occt_version() -> str:
    try:
        return f"cadquery-ocp {version('cadquery-ocp')}"
    except PackageNotFoundError:
        return "unknown"


def _fixed(what: str) -> str:
    return (f"{ENTRY} appears fixed in this OCCT version ({occt_version()}): {what}; re-check the catalog entry and "
            f"{GUARD}")


def _font():
    path = os.path.join(os.path.dirname(mpl.__file__), "mpl-data", "fonts", "ttf", "DejaVuSans-Bold.ttf")
    mgr = Font_FontMgr.GetInstance_s()
    system = mgr.CheckFont(path)
    mgr.RegisterFont(system, True)
    return StdPrs_BRepFont(NCollection_String(system.FontName().ToCString()), Font_FA_Bold, 10.0)


def _draft(font, letter):
    ex = TopExp_Explorer(font.RenderGlyph(letter), TopAbs_FACE)
    wire = BRepTools.OuterWire_s(TopoDS.Face(ex.Current()))
    op = BRepOffsetAPI_MakeDraft(wire, gp_Dir(0, 0, 1), math.radians(2))
    op.SetOptions(BRepBuilderAPI_RightCorner)
    op.SetDraft(True)
    op.Perform(BRepBuilderAPI_MakeFace(gp_Pln(gp_Pnt(0, 0, 1), gp_Dir(0, 0, 1))).Face(), True)
    return op


def test_the_c_cannot_be_drafted():
    font = _font()
    try:
        op = _draft(font, "C")
    except Exception as e:  # noqa: BLE001  (OCP's Standard_OutOfRange derives from Exception: OCCT-064)
        assert "OutOfRange" in type(e).__name__
        return
    pytest.fail(_fixed(f"MakeDraft swept the C (done: {op.IsDone()})"))


@pytest.mark.parametrize("letter", ["I", "O", "S", "D"])
def test_other_letters_draft(letter):
    assert _draft(_font(), letter).IsDone()


if __name__ == "__main__":
    pytest.main([__file__, "-v"])

"""OCCT-1112: `BRepClass3d_SolidClassifier` calls a point 4mm deep in a round boss outside the solid.

What: `data/occt_1112_tray.brep.gz`, a printed tray with four Ø8 bosses, each touching a wall along a line; a point on
the axis of each, at half its height.
Expected: IN at all four.
Actual: OUT at the two on the +x side, whose seams lie on the touching line; 1mm to the side of the axis it is IN.

Pure OCP, no aicad import.
"""
import gzip
from pathlib import Path

from OCP.BRep import BRep_Builder
from OCP.BRepCheck import BRepCheck_Analyzer
from OCP.BRepClass3d import BRepClass3d_SolidClassifier
from OCP.BRepTools import BRepTools
from OCP.gp import gp_Pnt
from OCP.TopAbs import TopAbs_IN, TopAbs_OUT
from OCP.TopoDS import TopoDS_Shape

ENTRY = "OCCT-1112"
GUARD = "kernel/faces.py `ray_inside`"
TRAY = Path(__file__).parent / "data" / "occt_1112_tray.brep.gz"


def test_a_point_on_a_bosss_axis_is_called_outside(tmp_path):
    file = tmp_path / "tray.brep"
    file.write_bytes(gzip.decompress(TRAY.read_bytes()))
    tray = TopoDS_Shape()
    assert BRepTools.Read_s(tray, str(file), BRep_Builder()) and BRepCheck_Analyzer(tray).IsValid()

    def state(x, y):
        return BRepClass3d_SolidClassifier(tray, gp_Pnt(x, y, 5), 1e-6).State()

    assert [state(x, y) for x in (-26.5, 26.5) for y in (-24, 24)] == [TopAbs_IN] * 2 + [TopAbs_OUT] * 2, (
        f"{ENTRY}: the classifier changed; look again at the entry and at {GUARD}")
    assert state(26.5, -23) == TopAbs_IN

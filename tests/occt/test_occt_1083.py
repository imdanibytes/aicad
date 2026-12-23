"""OCCT-1083: the STEP writer leaves out, silently, every face bounded by an offset curve.

What: a prism whose outline is a `Geom_OffsetCurve` (an ellipse grown by 1mm), written by `STEPControl_Writer`.
Expected: 3 `ADVANCED_FACE`s, or a status that says the shape could not be written.
Actual: `IFSelect_RetDone` from both calls and no face in the file: `ShapeAnalysis` calls it a solid, STEP gets a shell
of what is left. With the edges as B-splines all 3 are written.

Pure OCP, no aicad import.
"""
from importlib.metadata import PackageNotFoundError, version

from OCP.BRepBuilderAPI import BRepBuilderAPI_MakeEdge, BRepBuilderAPI_MakeFace, BRepBuilderAPI_MakeWire
from OCP.BRepPrimAPI import BRepPrimAPI_MakePrism
from OCP.Geom import Geom_Ellipse, Geom_OffsetCurve
from OCP.GeomAbs import GeomAbs_C2
from OCP.GeomConvert import GeomConvert_ApproxCurve
from OCP.gp import gp_Ax2, gp_Dir, gp_Pnt, gp_Vec
from OCP.IFSelect import IFSelect_RetDone
from OCP.STEPControl import STEPControl_AsIs, STEPControl_Writer

ENTRY = "OCCT-1083"
GUARD = "kernel/step_body.py `writable` makes such edges splines and `unwritten` counts every file's faces"


def occt_version() -> str:
    try:
        return f"cadquery-ocp {version('cadquery-ocp')}"
    except PackageNotFoundError:
        return "unknown"


FIXED = f"{ENTRY} appears fixed in this OCP version ({{}}): remove the guard ({GUARD}) and update the entry"


def _faces_written(curve, tmp_path) -> int:
    outline = BRepBuilderAPI_MakeWire(BRepBuilderAPI_MakeEdge(curve).Edge()).Wire()
    solid = BRepPrimAPI_MakePrism(BRepBuilderAPI_MakeFace(outline).Face(), gp_Vec(0, 0, 10)).Shape()
    writer, file = STEPControl_Writer(), tmp_path / "prism.step"
    assert writer.Transfer(solid, STEPControl_AsIs) == IFSelect_RetDone
    assert writer.Write(str(file)) == IFSelect_RetDone
    return file.read_text().count("ADVANCED_FACE(")


def test_faces_on_an_offset_curve_are_left_out(tmp_path):
    up = gp_Ax2(gp_Pnt(0, 0, 0), gp_Dir(0, 0, 1))
    grown = Geom_OffsetCurve(Geom_Ellipse(up, 15, 9), 1.0, gp_Dir(0, 0, 1))
    spline = GeomConvert_ApproxCurve(grown, 1e-6, GeomAbs_C2, 1000, 8).Curve()
    assert _faces_written(spline, tmp_path) == 3, "the control: the same prism on a spline"
    assert _faces_written(grown, tmp_path) == 0, FIXED.format(occt_version())

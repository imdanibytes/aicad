"""A body as a STEP writer can take it, and the proof that the whole of it was written.

`STEPControl_Writer` leaves out, and says nothing of, every face bounded by an edge whose curve STEP has no word for
(OCCT-1083): a drafted ellipse went to the workshop as one flat face. So such edges are written as splines, and every
file's faces are counted against the body's before the file is handed over."""
from OCP.BRep import BRep_Builder, BRep_Tool
from OCP.BRepAdaptor import BRepAdaptor_Curve
from OCP.BRepBuilderAPI import BRepBuilderAPI_Copy
from OCP.GeomAbs import GeomAbs_C2, GeomAbs_OffsetCurve, GeomAbs_OtherCurve
from OCP.GeomConvert import GeomConvert_ApproxCurve
from OCP.TopLoc import TopLoc_Location

from aicad.kernel.faces import edges_of, faces_of

NEAR = 1e-6  # mm: how far an edge's spline may leave the curve it stands for
UNSAID = (GeomAbs_OffsetCurve, GeomAbs_OtherCurve)


def writable(shape):
    """A copy of `shape` for a STEP writer (which changes flags on what it writes): the same faces in the same order,
    each edge STEP cannot say made a spline within `NEAR` of it."""
    copy = BRepBuilderAPI_Copy(shape, True, False).Shape()
    for edge in edges_of(copy):
        if BRep_Tool.Degenerated_s(edge) or BRepAdaptor_Curve(edge).GetType() not in UNSAID:
            continue
        place = TopLoc_Location()
        first, last = BRep_Tool.Range_s(edge)
        spline = GeomConvert_ApproxCurve(BRep_Tool.Curve_s(edge, place, first, last), NEAR, GeomAbs_C2, 1000, 8)
        if spline.HasResult():
            BRep_Builder().UpdateEdge(edge, spline.Curve(), place, max(BRep_Tool.Tolerance_s(edge), spline.MaxError()))
            BRep_Builder().Range(edge, first, last)
    return copy


def unwritten(text: str, shapes) -> str | None:
    """What the STEP `text` lacks of `shapes`, one for each product: it holds a face for each of theirs, or it is not
    them."""
    said, meant = text.count("ADVANCED_FACE("), sum(len(faces_of(s)) for s in shapes)
    return None if said == meant else f"the kernel wrote {said} of its {meant} faces to STEP, so the file is not the model"

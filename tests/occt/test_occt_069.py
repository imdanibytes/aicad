"""OCCT-069: OCP 8.0.1's `Bnd_Box.Get()` cannot return: its C++ result type, `Bnd_Box::Limits`, is not bound.

What: a box's extent read with `Bnd_Box.Get()`, after `BRepBndLib.AddOptimal_s` on a 1 x 2 x 3 box.
Expected: OCCT's C++ API: `Get()` returns the six limits (OCCT 7.x's `Get(xmin, ..., zmax)` came back as a 6-tuple).
Actual: `TypeError: Unable to convert function return value to a Python type! The signature was (self:
OCP.OCP.Bnd.Bnd_Box) -> Bnd_Box::Limits`. `CornerMin()` and `CornerMax()` read the same box.

Pure OCP, no aicad import. It is OCP's binding, not OCCT's C++.
"""
from importlib.metadata import PackageNotFoundError, version

from OCP.Bnd import Bnd_Box
from OCP.BRepBndLib import BRepBndLib
from OCP.BRepPrimAPI import BRepPrimAPI_MakeBox

ENTRY = "OCCT-069"
GUARD = "tests/examples/test_router_fab_pack.py `_box` reads CornerMin and CornerMax; nothing under src/aicad calls Get()"


def occt_version() -> str:
    try:
        return f"cadquery-ocp {version('cadquery-ocp')}"
    except PackageNotFoundError:
        return "unknown"


def test_bnd_box_get_cannot_return_its_limits():
    box = Bnd_Box()
    BRepBndLib.AddOptimal_s(BRepPrimAPI_MakeBox(1.0, 2.0, 3.0).Shape(), box, False, False)
    try:
        box.Get()
        bound = True
    except TypeError as err:
        bound = False
        assert "Bnd_Box::Limits" in str(err), err
    assert not bound, f"{ENTRY} appears fixed in this OCP version ({occt_version()}): use Get() if wanted ({GUARD})"
    lo, hi = box.CornerMin(), box.CornerMax()  # the way round it
    assert (lo.X(), lo.Y(), lo.Z(), hi.X(), hi.Y(), hi.Z()) == (0.0, 0.0, 0.0, 1.0, 2.0, 3.0)

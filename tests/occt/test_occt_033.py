"""OCCT-033: primitive builders accept degenerate sizes, or refuse near-equal radii.

What: `BRepPrimAPI_MakeCylinder` with a zero radius or height builds without
complaint (`IsDone()` true, no exception) a shape that `BRepCheck` rejects and
whose volume is 0, while `MakeBox` with a zero side raises. `MakeCone` with two
radii 1e-8 apart raises "cone with two identic radii" instead of building
the (near-)cylinder.
Input: `MakeCylinder(0, 10)`, `MakeCylinder(5, 0)`; `MakeCone(5, 5 + 1e-8, 10)`.
Expected: a degenerate cylinder refused like a degenerate box.
Actual: an invalid zero-volume cylinder reported done; the cone raises.
"""
from importlib.metadata import PackageNotFoundError, version

import pytest
from OCP.BRepCheck import BRepCheck_Analyzer
from OCP.BRepGProp import BRepGProp
from OCP.BRepPrimAPI import BRepPrimAPI_MakeBox, BRepPrimAPI_MakeCone, BRepPrimAPI_MakeCylinder
from OCP.GProp import GProp_GProps
from OCP.Standard import Standard_Failure


def occt_version() -> str:
    try:
        return f"cadquery-ocp {version('cadquery-ocp')}"
    except PackageNotFoundError:
        return "unknown"


FIXED = ("OCCT-033 appears fixed in this OCCT version ({}): re-check the guard at "
         "src/aicad/kernel/ops.py:_require_positive (and CONE_MIN_DR) and the catalog entry")


def volume(shape) -> float:
    props = GProp_GProps()
    BRepGProp.VolumeProperties_s(shape, props)
    return props.Mass()


@pytest.mark.parametrize(("radius", "height"), [(0.0, 10.0), (5.0, 0.0)], ids=["zero-radius", "zero-height"])
def test_a_degenerate_cylinder_is_built_and_reported_done(radius, height):
    with pytest.raises(Standard_Failure):  # the box refuses a zero side
        BRepPrimAPI_MakeBox(0.0, 10.0, 10.0).Shape()
    try:
        maker = BRepPrimAPI_MakeCylinder(radius, height)
        shape = maker.Shape()
    except Standard_Failure as e:
        raise AssertionError(FIXED.format(occt_version()) + f" (now raises: {e})") from e
    assert maker.IsDone(), FIXED.format(occt_version())
    assert not BRepCheck_Analyzer(shape).IsValid(), FIXED.format(occt_version())
    assert volume(shape) == 0.0


def test_a_cone_with_radii_1e8_apart_is_refused():
    cone = BRepPrimAPI_MakeCone(5.0, 5.0 + 1e-7, 10.0)
    cone.Shape()
    assert cone.IsDone()  # 1e-7 apart builds
    try:
        BRepPrimAPI_MakeCone(5.0, 5.0 + 1e-8, 10.0).Shape()
    except Standard_Failure as e:
        assert "identic radii" in str(e), str(e)
    else:
        raise AssertionError(FIXED.format(occt_version()) + " (a cone with radii 1e-8 apart now builds)")

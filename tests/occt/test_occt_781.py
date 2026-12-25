"""OCCT-781: `BRepGProp.VolumeProperties_s` of a straight prism on a face bounded by lines and two clamped cubic
B-splines swings by about 1.5% as the requested accuracy changes, and is off at every accuracy tried, though the face's
own area (at 1e-9) is right and the volume is that area times the height.

What: a planar face in z = 0 (`data/occt_781_face.brep.gz`: two 7.2mm squares joined by a smoothed strip, 6 lines and
2 interpolating cubic B-splines of 18 poles with chord-length knots, `BRepCheck` valid), extruded 12mm along +z
(`BRepPrimAPI_MakePrism`); its volume at relative accuracies 1e-6, 1e-8, 1e-10 and 1e-12.
Expected: the face's area times 12, 2157.79mm3, to about the accuracy asked.
Actual: 2160.5, 2180.8, 2162.5 and 2149.4: never within 1e-3, and 1.5% apart. The face's area reads the same as the
polygon it was drawn from (to 2e-7, the saved face's rounding).
The input it was found on: grown bodies T3's fuzz, a smooth-form region (`kits/grown/kernel/form.py` `smooth`), 2026-11-28.

Pure OCP, no aicad import (the face is aicad's, saved by `BRepTools.Write_s`).
"""
import gzip
import tempfile
from importlib.metadata import PackageNotFoundError, version
from pathlib import Path

from OCP.BRep import BRep_Builder
from OCP.BRepCheck import BRepCheck_Analyzer
from OCP.BRepGProp import BRepGProp
from OCP.BRepPrimAPI import BRepPrimAPI_MakePrism
from OCP.BRepTools import BRepTools
from OCP.gp import gp_Vec
from OCP.GProp import GProp_GProps
from OCP.TopoDS import TopoDS_Shape

ENTRY = "OCCT-781"
GUARD = ("kits/grown/kernel/apply.py `volumes` (a grown body's volume and mass read from its region's area, not OCCT's "
         "integral) and tests/grow/test_fuzz_grow_feature.py (reads the caps' areas)")
DATA = Path(__file__).parent / "data"
HEIGHT = 12.0


def occt_version() -> str:
    try:
        return f"cadquery-ocp {version('cadquery-ocp')}"
    except PackageNotFoundError:
        return "unknown"


def _fixed(what: str) -> str:
    return (f"{ENTRY} appears fixed in this OCCT version ({occt_version()}): {what}; re-check the catalog entry and "
            f"{GUARD}")


def _face():
    with tempfile.TemporaryDirectory() as tmp:
        path = Path(tmp) / "face.brep"
        path.write_bytes(gzip.decompress((DATA / "occt_781_face.brep.gz").read_bytes()))
        shape = TopoDS_Shape()
        assert BRepTools.Read_s(shape, str(path), BRep_Builder())
    return shape


def _area(face) -> float:
    props = GProp_GProps()
    BRepGProp.SurfaceProperties_s(face, props, 1e-9)
    return props.Mass()


def _volume(shape, eps: float) -> float:
    props = GProp_GProps()
    BRepGProp.VolumeProperties_s(shape, props, eps)
    return props.Mass()


def test_the_face_is_valid_and_its_area_is_right():
    face = _face()
    assert BRepCheck_Analyzer(face).IsValid()
    assert abs(_area(face) - 179.8157) < 1e-3  # the polygon it was drawn from: 179.81573


def test_the_prisms_volume_swings_with_the_accuracy_asked():
    face = _face()
    prism = BRepPrimAPI_MakePrism(face, gp_Vec(0, 0, HEIGHT)).Shape()
    assert BRepCheck_Analyzer(prism).IsValid()
    want = _area(face) * HEIGHT
    read = [_volume(prism, eps) for eps in (1e-6, 1e-8, 1e-10, 1e-12)]
    errors = [abs(v - want) / want for v in read]
    assert min(errors) > 1e-3 or max(read) - min(read) > 1e-2 * want, _fixed(
        f"the volume reads {', '.join(f'{v:.2f}' for v in read)} for {want:.2f}")

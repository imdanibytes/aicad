"""OCCT-005: `ShapeType()` of a null shape segfaults.

What: asking a null `TopoDS_Shape` for its type dereferences a null handle and
kills the process, where a `Standard_NullObject` exception would be expected.
Input: a 2 x 3 rectangle in the XZ plane with one side on the Z axis, revolved
360deg about Z by `BRepPrimAPI_MakeRevol`; `Revol().Shape(edge)` of the
on-axis edge is a null shape (that edge sweeps nothing). A bare
`TopoDS_Shape()` does the same.
Expected: `ShapeType()` raises (or the null shape is never handed out).
Actual: SIGSEGV inside `ShapeType()`.

Pure OCP, no aicad import. The snippet runs in a subprocess so the crash
cannot take pytest down; the test passes while OCCT still crashes.
"""
import signal
import subprocess
import sys
from importlib.metadata import PackageNotFoundError, version

import pytest

pytestmark = pytest.mark.crash

ENTRY = "OCCT-005"
GUARD = "src/aicad/kernel/sweeps.py:revolve (asks only IsNull() of an on-axis edge's sweep)"

# On macOS route fatal signals straight to _exit(signum): the child exits with
# the signal's number instead of opening a crash report dialog.
QUIET = """
import ctypes, sys
if sys.platform == "darwin":
    libc = ctypes.CDLL(None)
    libc.signal.argtypes = [ctypes.c_int, ctypes.c_void_p]
    libc.signal.restype = ctypes.c_void_p
    for sig in (4, 6, 7, 8, 10, 11):
        libc.signal(sig, ctypes.cast(libc._exit, ctypes.c_void_p))
"""

REVOLVED = """
from OCP.BRepBuilderAPI import BRepBuilderAPI_MakeFace, BRepBuilderAPI_MakePolygon
from OCP.BRepPrimAPI import BRepPrimAPI_MakeRevol
from OCP.gp import gp_Ax1, gp_Dir, gp_Pnt
from OCP.TopAbs import TopAbs_EDGE
from OCP.TopExp import TopExp_Explorer

rect = BRepBuilderAPI_MakePolygon(gp_Pnt(0, 0, 0), gp_Pnt(2, 0, 0), gp_Pnt(2, 0, 3), gp_Pnt(0, 0, 3), True)
face = BRepBuilderAPI_MakeFace(rect.Wire()).Face()
sweep = BRepPrimAPI_MakeRevol(face, gp_Ax1(gp_Pnt(0, 0, 0), gp_Dir(0, 0, 1)))
edges = TopExp_Explorer(face, TopAbs_EDGE)
while edges.More():
    swept = sweep.Revol().Shape(edges.Current())
    if swept.IsNull():  # the edge on the axis
        print("calling ShapeType on the on-axis edge's null sweep", flush=True)
        print("ShapeType", swept.ShapeType(), flush=True)
    edges.Next()
print("no null sweep", flush=True)
"""

BARE = """
from OCP.TopoDS import TopoDS_Shape

shape = TopoDS_Shape()
assert shape.IsNull()
print("calling ShapeType on TopoDS_Shape()", flush=True)
print("ShapeType", shape.ShapeType(), flush=True)
"""


def occt_version() -> str:
    try:
        return f"cadquery-ocp {version('cadquery-ocp')}"
    except PackageNotFoundError:
        return "unknown"


def crash_signals() -> set[int]:
    """Exit codes of a child killed by SIGSEGV or SIGBUS: the signal's number
    on macOS (QUIET's _exit), minus it elsewhere."""
    sigs = {int(signal.SIGSEGV), int(getattr(signal, "SIGBUS", signal.SIGSEGV))}
    return sigs | {-s for s in sigs}


@pytest.mark.parametrize(("snippet", "last"), [
    (REVOLVED, "calling ShapeType on the on-axis edge's null sweep"),
    (BARE, "calling ShapeType on TopoDS_Shape()"),
], ids=["revolve-on-axis-edge", "bare-null-shape"])
def test_shape_type_of_a_null_shape_segfaults(snippet, last):
    proc = subprocess.run([sys.executable, "-c", QUIET + snippet], capture_output=True, text=True, timeout=60)
    out = proc.stdout.strip().splitlines()
    fixed = (f"{ENTRY} appears fixed in this OCCT version ({occt_version()}): re-check the guard at {GUARD} "
             f"and the catalog entry (exit {proc.returncode}; stdout {out[-2:]}; stderr {proc.stderr[-1500:]})")
    assert proc.returncode in crash_signals(), fixed
    assert out and out[-1] == last, fixed  # it died in ShapeType itself

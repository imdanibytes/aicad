"""OCCT-050: `BRepBuilderAPI_MakeFace(plane, wire, True)` segfaults on a small circle far from the origin.

What: a 34.65mm circle (`gp_Circ`) in the XZ plane centred at x = X, its edge and wire, then a face on its own plane
(`BRepBuilderAPI_MakeFace(gp_Pln(gp_Ax3(...)), wire, True)`, OnlyPlane), as `kernel.sketch.sketch_face` makes one.
Expected: a face, or a face not done (`IsDone()` False), or a raised `Standard_Failure`.
Actual: at X = 1e200 the process dies with SIGSEGV inside the call (`PerformApprox` in TKGeomBase, projecting the
edge on the plane); at X = 1e50 it raises `Standard_Failure` ("NCollection_Array1::Resize"); at X = 1e30 the face
is done. A DragChain of a 2e291mm stroke put its bend's ring 5e290mm out (fuzz B21).

Pure OCP, no aicad import. The snippet runs in a subprocess so the crash cannot take pytest down; the test passes
while OCCT still crashes.
"""
import signal
import subprocess
import sys
from importlib.metadata import PackageNotFoundError, version

import pytest

pytestmark = pytest.mark.crash

ENTRY = "OCCT-050"
GUARD = ("src/aicad/kernel/sketch.py:_check_far (a sketch past parts.bought.SIZE_LIMIT is refused) and "
         "parts.bought.check_size")

# On macOS route fatal signals straight to _exit(signum): the child exits with the signal's number instead of opening
# a crash report dialog.
QUIET = """
import ctypes, sys
if sys.platform == "darwin":
    libc = ctypes.CDLL(None)
    libc.signal.argtypes = [ctypes.c_int, ctypes.c_void_p]
    libc.signal.restype = ctypes.c_void_p
    for sig in (4, 6, 7, 8, 10, 11):
        libc.signal(sig, ctypes.cast(libc._exit, ctypes.c_void_p))
"""

REPRO = """
import sys
from OCP.BRepBuilderAPI import BRepBuilderAPI_MakeEdge, BRepBuilderAPI_MakeFace, BRepBuilderAPI_MakeWire
from OCP.gp import gp_Ax2, gp_Ax3, gp_Circ, gp_Dir, gp_Pln, gp_Pnt

X = float(sys.argv[1])
origin = gp_Pnt(X, 0.0, 0.0)
edge = BRepBuilderAPI_MakeEdge(gp_Circ(gp_Ax2(origin, gp_Dir(0, 1, 0), gp_Dir(1, 0, 0)), 34.65)).Edge()
wire = BRepBuilderAPI_MakeWire(edge).Wire()
print("calling BRepBuilderAPI_MakeFace", flush=True)
try:
    maker = BRepBuilderAPI_MakeFace(gp_Pln(gp_Ax3(origin, gp_Dir(0, 1, 0), gp_Dir(1, 0, 0))), wire, True)
    print("returned, IsDone", maker.IsDone(), flush=True)
except Exception as err:
    print("raised", type(err).__name__, flush=True)
"""


def occt_version() -> str:
    try:
        return f"cadquery-ocp {version('cadquery-ocp')}"
    except PackageNotFoundError:
        return "unknown"


def crash_signals() -> set[int]:
    """Exit codes of a child killed by SIGSEGV or SIGBUS: the signal's number on macOS (QUIET's _exit), minus it
    elsewhere."""
    sigs = {int(signal.SIGSEGV), int(getattr(signal, "SIGBUS", signal.SIGSEGV))}
    return sigs | {-s for s in sigs}


def _run(x: float):
    proc = subprocess.run([sys.executable, "-c", QUIET + REPRO, repr(x)], capture_output=True, text=True, timeout=60)
    return proc, proc.stdout.strip().splitlines()


def test_a_face_on_a_small_circle_far_out_segfaults():
    near, out = _run(1e30)  # control: done
    assert near.returncode == 0 and out[-1] == "returned, IsDone True", (near.returncode, out, near.stderr[-500:])
    farther, out = _run(1e50)  # raises, which the kernel catches
    # macOS arm64 reports the base class; on Linux x86_64 (OCP 8.0.1) the subclass Standard_RangeError survives
    raised = "Standard_Failure" if sys.platform == "darwin" else "Standard_RangeError"
    assert farther.returncode == 0 and out[-1] == f"raised {raised}", (farther.returncode, out)
    proc, out = _run(1e200)
    fixed = (f"{ENTRY} appears fixed in this OCCT version ({occt_version()}): re-check the guard at {GUARD} and the "
             f"catalog entry (exit {proc.returncode}; stdout {out[-2:]}; stderr {proc.stderr[-1500:]})")
    assert proc.returncode in crash_signals(), fixed
    assert out and out[-1] == "calling BRepBuilderAPI_MakeFace", fixed  # it died in the call itself

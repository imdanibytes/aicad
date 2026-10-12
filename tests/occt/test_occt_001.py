"""OCCT-001: `BRepFilletAPI_MakeFillet::Build` segfaults on some bodies.

What: filleting the outer loop of a face of a thin-walled shelled box crashes
the process (SIGSEGV) inside `BRepFilletAPI_MakeFillet::Build`.
Input: a 10mm cube hollowed by `BRepOffsetAPI_MakeThickSolid::MakeThickSolidByJoin`
(the +X face removed, offset -1mm, tolerance 1e-3), then all four edges of
its -Y face (one of them on the open rim) filleted r1mm (the wall thickness).
Expected: `Build` returns, done or not done (`IsDone()` false is fine).
Actual: the process dies with SIGSEGV in `Build`.

Pure OCP, no aicad import. The snippet runs in a subprocess so the crash
cannot take pytest down; the test passes while OCCT still crashes.
"""
import signal
import subprocess
import sys
from importlib.metadata import PackageNotFoundError, version

import pytest

pytestmark = pytest.mark.crash

ENTRY = "OCCT-001"
GUARD = "src/aicad/kernel/ops.py:fillet (contained by the worker; tests/kernel/fuzz_isolation.py KNOWN_CRASHES['fillet'])"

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

REPRO = """
from OCP.BRepFilletAPI import BRepFilletAPI_MakeFillet
from OCP.BRepGProp import BRepGProp
from OCP.BRepOffsetAPI import BRepOffsetAPI_MakeThickSolid
from OCP.BRepPrimAPI import BRepPrimAPI_MakeBox
from OCP.collections import List_TopoDS_Shape
from OCP.GProp import GProp_GProps
from OCP.TopAbs import TopAbs_EDGE, TopAbs_FACE
from OCP.TopExp import TopExp_Explorer
from OCP.TopoDS import TopoDS


def subshapes(shape, kind, cast):
    out, ex = [], TopExp_Explorer(shape, kind)
    while ex.More():
        s = cast(ex.Current())
        if not any(s.IsSame(o) for o in out):
            out.append(s)
        ex.Next()
    return out


def face_at(shape, axis, value):
    # the one face whose centroid has coordinate `axis` == value
    found = []
    for f in subshapes(shape, TopAbs_FACE, TopoDS.Face):
        g = GProp_GProps()
        BRepGProp.SurfaceProperties_s(f, g)
        c = g.CentreOfMass()
        if abs((c.X(), c.Y(), c.Z())[axis] - value) < 1e-6:
            found.append(f)
    assert len(found) == 1, len(found)
    return found[0]


wall = 1.0
box = BRepPrimAPI_MakeBox(10.0, 10.0, 10.0).Shape()
removed = List_TopoDS_Shape()
removed.Append(face_at(box, 0, 10.0))  # open at +X
thick = BRepOffsetAPI_MakeThickSolid()
thick.MakeThickSolidByJoin(box, removed, -wall, 1e-3)
body = thick.Shape()

fillet = BRepFilletAPI_MakeFillet(body)
for edge in subshapes(face_at(body, 1, 0.0), TopAbs_EDGE, TopoDS.Edge):  # the -Y face's 4 edges
    fillet.Add(wall, edge)
print("calling BRepFilletAPI_MakeFillet::Build", flush=True)
fillet.Build()
print("returned, IsDone", fillet.IsDone(), flush=True)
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


def test_fillet_of_a_thin_shells_face_segfaults():
    proc = subprocess.run([sys.executable, "-c", QUIET + REPRO], capture_output=True, text=True, timeout=60)
    out = proc.stdout.strip().splitlines()
    fixed = (f"{ENTRY} appears fixed in this OCCT version ({occt_version()}): re-check the guard at {GUARD} "
             f"and the catalog entry (exit {proc.returncode}; stdout {out[-2:]}; stderr {proc.stderr[-1500:]})")
    assert proc.returncode in crash_signals(), fixed
    # it died in the call itself, not while building the input
    assert out and out[-1] == "calling BRepFilletAPI_MakeFillet::Build", fixed

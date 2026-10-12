"""OCCT-002: `StripeStatus` of a failed fillet's contour segfaults.

What: after a fillet fails, asking `BRepFilletAPI_MakeFillet::StripeStatus`
about the contour that `FaultyContour(1)` names crashes the process.
Input: a 10 x 30 x 50 box with two stacked 12 x 12 x 8.5 boss boxes fused on
top (the upper one overhanging the lower), then the four edges of the upper
boss's -X face (three convex, one concave on the lower boss) filleted r0.5.
`Build` fails (`IsDone()` false, `NbContours()` 4, `NbFaultyContours()` 1)
and `FaultyContour(1)` returns 5, past the last contour.
Expected: `StripeStatus(FaultyContour(1))` returns an error status (or raises).
Actual: SIGSEGV inside `StripeStatus`.

Pure OCP, no aicad import. The snippet runs in a subprocess so the crash
cannot take pytest down; the test passes while OCCT still crashes.
"""
import signal
import subprocess
import sys
from importlib.metadata import PackageNotFoundError, version

import pytest

pytestmark = pytest.mark.crash

ENTRY = "OCCT-002"
GUARD = "src/aicad/kernel/ops.py:_builder_status (never asks StripeStatus)"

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
from OCP.BRepAlgoAPI import BRepAlgoAPI_Fuse
from OCP.BRepFilletAPI import BRepFilletAPI_MakeFillet
from OCP.BRepGProp import BRepGProp
from OCP.BRepPrimAPI import BRepPrimAPI_MakeBox
from OCP.GProp import GProp_GProps
from OCP.gp import gp_Pnt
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


body = BRepPrimAPI_MakeBox(10.0, 30.0, 50.0).Shape()
x1 = 0.7 * 10.0  # lower boss: 70% along the base, on its top
body = BRepAlgoAPI_Fuse(body, BRepPrimAPI_MakeBox(gp_Pnt(x1, 0.2 * 30.0, 50.0), 12.0, 12.0, 8.5).Shape()).Shape()
x2 = 0.7 * (x1 + 12.0)  # upper boss: 70% along the lower one's extent, on its top
body = BRepAlgoAPI_Fuse(body, BRepPrimAPI_MakeBox(gp_Pnt(x2, 0.2 * 30.0, 58.5), 12.0, 12.0, 8.5).Shape()).Shape()

fillet = BRepFilletAPI_MakeFillet(body)
for edge in subshapes(face_at(body, 0, x2), TopAbs_EDGE, TopoDS.Edge):  # the upper boss's -X face
    fillet.Add(0.499995, edge)
fillet.Build()
print("IsDone", fillet.IsDone(), "NbContours", fillet.NbContours(), "NbFaultyContours", fillet.NbFaultyContours(),
      flush=True)
ic = fillet.FaultyContour(1)
print("FaultyContour(1)", ic, flush=True)
print("calling StripeStatus", flush=True)
print("StripeStatus", fillet.StripeStatus(ic), flush=True)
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


def test_stripe_status_of_a_failed_fillets_faulty_contour_segfaults():
    proc = subprocess.run([sys.executable, "-c", QUIET + REPRO], capture_output=True, text=True, timeout=60)
    out = proc.stdout.strip().splitlines()
    fixed = (f"{ENTRY} appears fixed in this OCCT version ({occt_version()}): re-check the guard at {GUARD} "
             f"and the catalog entry (exit {proc.returncode}; stdout {out}; stderr {proc.stderr[-1500:]})")
    assert proc.returncode in crash_signals(), fixed
    # it died in StripeStatus, after the fillet failed with a contour index past the last contour
    assert out[:3] == ["IsDone False NbContours 4 NbFaultyContours 1", "FaultyContour(1) 5", "calling StripeStatus"], fixed

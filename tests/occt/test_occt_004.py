"""OCCT-004: `BRepOffsetAPI_DraftAngle::Build` segfaults.

What: drafting one planar face of a valid solid by a small angle crashes the
process (SIGSEGV) inside `BRepOffsetAPI_DraftAngle::Build`.
Input: a 10mm cube with the four +Y edges chamfered 0.5mm, then all edges of
the -X face chamfered 0.5mm; the -X face drafted 0.0797865rad (4.57deg),
pull direction +Z, neutral plane z = 9.5 (through the top chamfer's edge).
Expected: `Build` returns, done or not done.
Actual: the process dies with SIGSEGV in `Build` (`Draft_Modification::Perform`,
or `BRepTools::EvalAndUpdateTol` under it). The same body drafted 2deg builds.

Pure OCP, no aicad import. The snippet runs in a subprocess so the crash
cannot take pytest down; the test passes while OCCT still crashes.
"""
import signal
import subprocess
import sys
from importlib.metadata import PackageNotFoundError, version

import pytest

pytestmark = pytest.mark.crash

ENTRY = "OCCT-004"
GUARD = "src/aicad/kernel/faceops.py:draft (contained by the worker; tests/kernel/fuzz_isolation.py KNOWN_CRASHES['draft'])"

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
from OCP.BRepFilletAPI import BRepFilletAPI_MakeChamfer
from OCP.BRepGProp import BRepGProp
from OCP.BRepOffsetAPI import BRepOffsetAPI_DraftAngle
from OCP.BRepPrimAPI import BRepPrimAPI_MakeBox
from OCP.GProp import GProp_GProps
from OCP.gp import gp_Dir, gp_Pln, gp_Pnt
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


def chamfer_face(shape, axis, value):
    op = BRepFilletAPI_MakeChamfer(shape)
    for edge in subshapes(face_at(shape, axis, value), TopAbs_EDGE, TopoDS.Edge):
        op.Add(0.5, edge)
    return op.Shape()


body = chamfer_face(BRepPrimAPI_MakeBox(10.0, 10.0, 10.0).Shape(), 1, 10.0)  # the +Y face's edges
body = chamfer_face(body, 0, 0.0)  # then the -X face's edges

draft = BRepOffsetAPI_DraftAngle(body)
draft.Add(face_at(body, 0, 0.0), gp_Dir(0, 0, 1), 0.07978648009116934, gp_Pln(gp_Pnt(0.0, 0.5, 9.5), gp_Dir(0, 0, 1)))
print("calling BRepOffsetAPI_DraftAngle::Build", flush=True)
draft.Build()
print("returned, IsDone", draft.IsDone(), flush=True)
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


def test_draft_of_a_face_between_chamfers_segfaults():
    proc = subprocess.run([sys.executable, "-c", QUIET + REPRO], capture_output=True, text=True, timeout=60)
    out = proc.stdout.strip().splitlines()
    fixed = (f"{ENTRY} appears fixed in this OCCT version ({occt_version()}): re-check the guard at {GUARD} "
             f"and the catalog entry (exit {proc.returncode}; stdout {out[-2:]}; stderr {proc.stderr[-1500:]})")
    assert proc.returncode in crash_signals(), fixed
    # it died in the call itself, not while building the input
    assert out and out[-1] == "calling BRepOffsetAPI_DraftAngle::Build", fixed

"""OCCT-059: `BRepOffsetAPI_MakeOffset(face, GeomAbs_Intersection).Perform(-t)` segfaults on a valid holed disc.

What: a disc r20 (one circle edge) with two holes: an obround slot 12 long, r1, centred at (4, 12) (two lines and two
`GC_MakeArcOfCircle` arcs, the wire reversed), and a circle r5 at (10, -5). The face is valid under
`BRepCheck_Analyzer`; no hole comes within 3.3mm of the outline or of the other hole.
Expected: an offset (done, or not done), as for any valid face.
Actual: the process dies with SIGSEGV inside `Perform`, at every t tried (0.2 to 3: no pinch at the smaller). The
same face with either hole alone is done; `GeomAbs_Arc` is done. Found by the R2 fix C2 re-run of the re-review's
realistic-wall probe (1 face in about 12,000).

Pure OCP, no aicad import. The snippet runs in a subprocess so the crash cannot take pytest down; the test passes
while OCCT still crashes.
"""
import signal
import subprocess
import sys
from importlib.metadata import PackageNotFoundError, version

import pytest

pytestmark = pytest.mark.crash

ENTRY = "OCCT-059"
GUARD = ("src/aicad/kernel/sections.py:region (a holed face is read loop by loop, `_loops_core`; the whole-face "
         "offset only when a loop alone will not offset)")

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
from OCP.BRepCheck import BRepCheck_Analyzer
from OCP.BRepOffsetAPI import BRepOffsetAPI_MakeOffset
from OCP.GC import GC_MakeArcOfCircle
from OCP.GeomAbs import GeomAbs_Arc, GeomAbs_Intersection
from OCP.TopoDS import TopoDS
from OCP.gp import gp_Ax2, gp_Circ, gp_Dir, gp_Pln, gp_Pnt

t, holes, join = float(sys.argv[1]), sys.argv[2], sys.argv[3]
def circle(r, cx, cy, hole):
    axis = gp_Ax2(gp_Pnt(cx, cy, 0), gp_Dir(0, 0, -1 if hole else 1))
    return BRepBuilderAPI_MakeWire(BRepBuilderAPI_MakeEdge(gp_Circ(axis, r)).Edge()).Wire()
a, b, cy, r = -2.0, 10.0, 12.0, 1.0
p = [gp_Pnt(a, cy - r, 0), gp_Pnt(b, cy - r, 0), gp_Pnt(b + r, cy, 0), gp_Pnt(b, cy + r, 0), gp_Pnt(a, cy + r, 0),
     gp_Pnt(a - r, cy, 0)]
slot = BRepBuilderAPI_MakeWire(BRepBuilderAPI_MakeEdge(p[0], p[1]).Edge(),
                               BRepBuilderAPI_MakeEdge(GC_MakeArcOfCircle(p[1], p[2], p[3]).Value()).Edge(),
                               BRepBuilderAPI_MakeEdge(p[3], p[4]).Edge(),
                               BRepBuilderAPI_MakeEdge(GC_MakeArcOfCircle(p[4], p[5], p[0]).Value()).Edge()).Wire()
made = BRepBuilderAPI_MakeFace(gp_Pln(), circle(20, 0, 0, False))
if "slot" in holes:
    made.Add(TopoDS.Wire(slot.Reversed()))
if "round" in holes:
    made.Add(circle(5, 10, -5, True))
face = made.Face()
print("valid", BRepCheck_Analyzer(face).IsValid(), flush=True)
op = BRepOffsetAPI_MakeOffset(face, GeomAbs_Arc if join == "arc" else GeomAbs_Intersection)
print("calling Perform", flush=True)
op.Perform(-t)
print("returned, IsDone", op.IsDone(), flush=True)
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


def _run(t: float, holes: str, join: str = "intersection"):
    proc = subprocess.run([sys.executable, "-c", QUIET + REPRO, repr(t), holes, join], capture_output=True, text=True,
                          timeout=60)
    return proc, proc.stdout.strip().splitlines()


def test_a_valid_disc_with_a_slot_and_a_round_hole_segfaults_in_its_mitred_offset():
    for holes, join in (("slot", "intersection"), ("round", "intersection"), ("slot+round", "arc")):  # controls
        proc, out = _run(1.0, holes, join)
        assert proc.returncode == 0 and out[-1] == "returned, IsDone True", (holes, join, proc.returncode, out,
                                                                             proc.stderr[-500:])
    for t in (0.2, 1.0):
        proc, out = _run(t, "slot+round")
        fixed = (f"{ENTRY} appears fixed in this OCCT version ({occt_version()}): re-check the guard at {GUARD} and "
                 f"the catalog entry (t {t}: exit {proc.returncode}; stdout {out[-2:]}; stderr {proc.stderr[-1500:]})")
        assert out and out[0] == "valid True", fixed
        assert proc.returncode in crash_signals(), fixed
        assert out[-1] == "calling Perform", fixed  # it died in the call itself

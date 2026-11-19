"""OCCT-062: `BRepAlgoAPI_Cut` segfaults or never returns cutting a grown one-edge ellipse from a rectangle.

What: a small one-edge ellipse (semi-axes 0.494 and 0.440, turned), its wire reversed (as a hole's loop runs in its
face), made a face by `BRepBuilderAPI_MakeFace(wire, True)` and grown by `BRepOffsetAPI_MakeOffset(face,
GeomAbs_Intersection).Perform(t)`: the offset's one wire makes a valid face (an offset curve, not an ellipse). A
rectangle 2X by 2Y shrunk by t is valid too. `BRepAlgoAPI_Cut(rectangle, grown)` then dies with SIGSEGV at t 2.6, and
at t 2.7 is still running after minutes (at 2.6327 it did either, run to run), as aicad's `kernel/sections.py`
`_loops_core` cut a printed member's slice before R2 fix H1 (the final review's I6).
Expected: the rectangle less the grown ellipse, as at t 2.5.
Actual: a native crash (t 2.6) or a hang (t 2.7). Controls: t 2.5 is done; the forward (anticlockwise) wire grown at
2.6 is done; the grown face NURBS-converted first (`BRepBuilderAPI_NurbsConvert`) is cut at 2.6 and 2.7. Found by the
final review's C3 deep-dive (`c3rev-13273/rev/fz.py`, seed 3: 5 events in 571 faces, all flat faces with an ellipse
hole of semi-major 0.22 to 0.99 and walls 1.1 to 2.63; `min364.py` the minimal case).

Pure OCP, no aicad import. The snippet runs in a subprocess so the crash or the hang cannot take pytest down; the test
passes while OCCT still crashes and hangs.
"""
import signal
import subprocess
import sys
from importlib.metadata import PackageNotFoundError, version

import pytest

pytestmark = pytest.mark.crash

ENTRY = "OCCT-062"
GUARD = ("src/aicad/structure/kernel/sections_solved.py:_loop_offset (a loop with an edge other than a line or a circle is never "
         "offset: the face is eroded, `_eroded`)")
HANG = 15.0  # s: still cutting after this is the hang (it ran over 5 minutes; every control is done in under 1s)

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
from OCP.BRepAlgoAPI import BRepAlgoAPI_Cut
from OCP.BRepBuilderAPI import (BRepBuilderAPI_MakeEdge, BRepBuilderAPI_MakeFace, BRepBuilderAPI_MakePolygon,
                                BRepBuilderAPI_MakeWire, BRepBuilderAPI_NurbsConvert)
from OCP.BRepCheck import BRepCheck_Analyzer
from OCP.BRepOffsetAPI import BRepOffsetAPI_MakeOffset
from OCP.GeomAbs import GeomAbs_Intersection
from OCP.TopAbs import TopAbs_WIRE
from OCP.TopExp import TopExp_Explorer
from OCP.TopoDS import TopoDS
from OCP.gp import gp_Ax2, gp_Dir, gp_Elips, gp_Pnt

t, sense, nurbs = float(sys.argv[1]), sys.argv[2], sys.argv[3] == "nurbs"
X, Y = 9.825816551900282, 7.818908221146451
ax = gp_Ax2(gp_Pnt(1.7504858144947306, -2.264521343736785, 0), gp_Dir(0, 0, 1),
            gp_Dir(-0.13687789511192316, 0.9905879273591666, 0))
wire = BRepBuilderAPI_MakeWire(BRepBuilderAPI_MakeEdge(gp_Elips(ax, 0.4943541779997582, 0.4404524112915817)).Edge()).Wire()
if sense == "reversed":
    wire = TopoDS.Wire(wire.Reversed())
grow = BRepOffsetAPI_MakeOffset(BRepBuilderAPI_MakeFace(wire, True).Face(), GeomAbs_Intersection)
grow.Perform(t)
grown = BRepBuilderAPI_MakeFace(TopoDS.Wire(TopExp_Explorer(grow.Shape(), TopAbs_WIRE).Current()), True).Face()
if nurbs:
    grown = TopoDS.Face(BRepBuilderAPI_NurbsConvert(grown, True).Shape())
p = BRepBuilderAPI_MakePolygon()
for x, y in ((-X + t, -Y + t), (X - t, -Y + t), (X - t, Y - t), (-X + t, Y - t)):
    p.Add(gp_Pnt(x, y, 0))
p.Close()
rect = BRepBuilderAPI_MakeFace(p.Wire(), True).Face()
print("valid", BRepCheck_Analyzer(rect).IsValid(), BRepCheck_Analyzer(grown).IsValid(), flush=True)
print("calling Cut", flush=True)
cut = BRepAlgoAPI_Cut(rect, grown)
print("returned, IsDone", cut.IsDone(), flush=True)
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


def _run(t: float, sense: str = "reversed", nurbs: str = "plain"):
    """`(exit code or "hang", stdout lines)`: the cut in a child, killed after `HANG` seconds."""
    try:
        proc = subprocess.run([sys.executable, "-c", QUIET + REPRO, repr(t), sense, nurbs], capture_output=True,
                              text=True, timeout=HANG)
    except subprocess.TimeoutExpired as err:
        out = err.stdout.decode() if isinstance(err.stdout, bytes) else (err.stdout or "")
        return "hang", out.strip().splitlines()
    return proc.returncode, proc.stdout.strip().splitlines()


def test_a_grown_small_ellipse_cut_from_a_rectangle_segfaults_or_hangs():
    for args in ((2.5,), (2.6, "forward"), (2.6, "reversed", "nurbs"), (2.7, "reversed", "nurbs")):  # controls
        code, out = _run(*args)
        assert code == 0 and out[-1] == "returned, IsDone True", (args, code, out)
    # macOS arm64: t 2.6 crashes, t 2.7 hangs. Linux x86_64 (OCP 8.0.1): both crash (SIGSEGV, exit -11), run after run.
    for t, wanted in ((2.6, "crash"), (2.7, "hang" if sys.platform == "darwin" else "crash")):
        code, out = _run(t)
        fixed = (f"{ENTRY} appears fixed in this OCCT version ({occt_version()}): re-check the guard at {GUARD} and "
                 f"the catalog entry (t {t}: exit {code}; stdout {out[-2:]})")
        assert out and out[0] == "valid True True", fixed  # both faces valid
        assert out[-1] == "calling Cut", fixed  # it died, or is stuck, in the call itself
        assert (code in crash_signals()) if wanted == "crash" else code == "hang", fixed
